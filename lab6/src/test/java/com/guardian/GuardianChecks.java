package com.guardian;

import com.guardian.application.AutofillService;
import com.guardian.application.BackupService;
import com.guardian.application.PasswordGenerator;
import com.guardian.application.RecordDraft;
import com.guardian.application.RecordService;
import com.guardian.application.TotpGenerator;
import com.guardian.application.VaultService;
import com.guardian.domain.Origin;
import com.guardian.domain.RecordId;
import com.guardian.domain.RecordKind;
import com.guardian.domain.RecordView;
import com.guardian.domain.Secret;
import com.guardian.domain.VaultRecord;
import com.guardian.domain.VaultState;
import com.guardian.infrastructure.BackupCodec;
import com.guardian.infrastructure.BrowserAutofillAdapter;
import com.guardian.infrastructure.FileVaultRepository;
import com.guardian.security.InMemoryFido2Authenticator;
import com.guardian.security.JceCryptoProvider;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * Проверки основного функционала без внешних библиотек.
 *
 * <p>Каждая проверка соответствует требованию SRS и печатает результат; код возврата
 * равен числу неудачных проверок. Может быть перенесён в JUnit без изменения логики.</p>
 */
public final class GuardianChecks {

    private static int passed;
    private static final List<String> failed = new ArrayList<>();

    public static void main(String[] args) throws Exception {
        Path dir = Files.createTempDirectory("guardian-checks");
        Path vaultFile = dir.resolve("vault.dat");

        check("REQ-FUNC-001 создание и состояние LOCKED", () -> {
            Harness h = new Harness(dir.resolve("create.dat"));
            h.service.create("master-pass-1".toCharArray(), "primary");
            expect(h.service.state() == VaultState.LOCKED, "состояние " + h.service.state());
            expect(h.repository.exists(), "файл хранилища создан");
        });

        check("REQ-FUNC-010 разблокирование требует мастер-пароль и USB-ключ", () -> {
            Harness h = new Harness(dir.resolve("unlock.dat"));
            h.service.create("master-pass-1".toCharArray(), "primary");
            expect(!h.service.unlock("wrong".toCharArray(), h.assertion()), "неверный пароль отклонён");
            h.key.unplug();
            expect(!h.service.unlock("master-pass-1".toCharArray(),
                    h.service.requestKeyAssertion("x".getBytes())), "отсутствующий ключ отклонён");
            h.key.plug();
            expect(h.service.unlock("master-pass-1".toCharArray(), h.assertion()), "пароль и ключ приняты");
        });

        check("REQ-FUNC-002 добавление, изменение, удаление записи", () -> {
            Harness h = new Harness(dir.resolve("crud.dat"));
            h.setup();
            RecordId id = h.records.create(RecordDraft.of("Почта", "ivan", "P@ssw0rd!",
                    "https://mail.example.org"));
            expect(h.service.size() == 1, "запись добавлена");
            h.records.update(id, RecordDraft.of("Почта (работа)", "ivan", "New#Pass1",
                    "https://mail.example.org"));
            expect(h.records.record(id).title().equals("Почта (работа)"), "название изменено");
            h.records.delete(id);
            expect(h.service.size() == 0, "запись удалена");
        });

        check("REQ-FUNC-003 поиск только по несекретным полям", () -> {
            Harness h = new Harness(dir.resolve("search.dat"));
            h.setup();
            h.records.create(RecordDraft.of("Почта", "ivan", "SuperSecret123",
                    "https://mail.example.org"));
            expect(h.records.find("mail").size() == 1, "поиск по домену");
            expect(h.records.find("P@ssw0rd!").isEmpty(), "пароль не участвует в поиске");
            expect(h.records.find("Почта").size() == 1, "поиск по названию");
        });

        check("REQ-FUNC-004 генератор паролей", () -> {
            PasswordGenerator generator = new PasswordGenerator();
            String p = generator.generate(PasswordGenerator.Config.recommended());
            expect(p.length() == 20, "длина 20");
            expect(p.chars().anyMatch(Character::isUpperCase), "есть заглавные");
            expect(p.chars().anyMatch(Character::isLowerCase), "есть строчные");
            expect(p.chars().anyMatch(Character::isDigit), "есть цифры");
            expect(!p.equals(generator.generate(PasswordGenerator.Config.recommended())),
                    "разные вызовы дают разные пароли");
        });

        check("REQ-FUNC-005 защищённые заметки", () -> {
            Harness h = new Harness(dir.resolve("note.dat"));
            h.setup();
            RecordId id = h.records.create(new RecordDraft("Коды восстановления")
                    .withExtraNote(Secret.of("1234-5678")));
            VaultRecord record = h.records.record(id);
            expect(record.kind() == RecordKind.NOTE, "тип NOTE");
            expect(new String(record.noteText().reveal()).equals("1234-5678"), "текст сохранён");
            expect(!record.toString().contains("1234"), "текст не попадает в toString");
        });

        check("REQ-FUNC-006/REQ-SEC-005 автозаполнение только для точного источника", () -> {
            Harness h = new Harness(dir.resolve("autofill.dat"));
            h.setup();
            RecordId id = h.records.create(RecordDraft.of("Почта", "ivan", "P@ssw0rd!",
                    "https://mail.example.org"));
            AutofillService autofill = new AutofillService(h.service, new BrowserAutofillAdapter());
            autofill.fill(id, Origin.parse("https://mail.example.org/login"));
            expectThrows(SecurityException.class,
                    () -> autofill.fill(id, Origin.parse("https://mail.example.org.evil.test")),
                    "подменный домен отклонён");
            expectThrows(SecurityException.class,
                    () -> autofill.fill(id, Origin.parse("http://mail.example.org")),
                    "другая схема отклонена");
            expectThrows(SecurityException.class,
                    () -> autofill.fill(id, Origin.parse("https://mail.example.org:8443")),
                    "другой порт отклонён");
        });

        check("REQ-FUNC-007 TOTP по RFC 6238", () -> {
            byte[] secret = "12345678901234567890".getBytes();
            expect(TotpGenerator.code(secret, Instant.ofEpochSecond(59), 8, 30, "HmacSHA1")
                    .equals("94287082"), "вектор T=59");
            expect(TotpGenerator.code(secret, Instant.ofEpochSecond(1111111109L), 8, 30, "HmacSHA1")
                    .equals("07081804"), "вектор T=1111111109");
            expect(TotpGenerator.remainingSeconds(Instant.ofEpochSecond(60), 30) == 30, "остаток периода");
        });

        check("REQ-FUNC-008/REQ-REL-002 резервная копия и проверка до восстановления", () -> {
            Harness h = new Harness(dir.resolve("backup.dat"));
            h.setup();
            h.records.create(RecordDraft.of("Почта", "ivan", "P@ssw0rd!",
                    "https://mail.example.org"));
            BackupService backup = new BackupService(h.service, new BackupCodec(h.crypto));
            Path file = dir.resolve("backup.gvb");
            backup.export(file, Secret.of("master-pass-1"));
            expect(backup.validate(file), "формат копии корректен");
            expect(backup.verify(file, Secret.of("master-pass-1")).accepted(), "копия принята");
            expect(!backup.verify(file, Secret.of("other")).accepted(), "неверный пароль отклонён");
            byte[] broken = Files.readAllBytes(file);
            broken[broken.length - 1] ^= 0x7f;
            Files.write(file, broken);
            expect(!backup.verify(file, Secret.of("master-pass-1")).accepted(),
                    "повреждённая копия отклонена");
        });

        check("REQ-SEC-003 блокировка затирает секреты в памяти", () -> {
            Harness h = new Harness(dir.resolve("lock.dat"));
            h.setup();
            RecordId id = h.records.create(RecordDraft.of("Почта", "ivan", "P@ssw0rd!",
                    "https://mail.example.org"));
            Secret password = h.records.record(id).password();
            h.service.lock();
            expect(h.service.state() == VaultState.LOCKED, "состояние LOCKED");
            expect(password.isEmpty(), "пароль затирается объектом Secret");
            expectThrows(IllegalStateException.class, () -> h.records.list(),
                    "доступ к записям закрыт");
        });

        check("REQ-SEC-006 wallet-секрет не раскрывается в представлении", () -> {
            Harness h = new Harness(dir.resolve("wallet.dat"));
            h.setup();
            RecordId id = h.records.create(new RecordDraft("MetaMask")
                    .withWallet("Ethereum", Secret.of("abandon ability able")));
            RecordView view = h.records.list().get(0);
            expect(view.hasWalletSecret(), "признак наличия секрета");
            expect(!view.toString().contains("abandon"), "секрет не попадает в представление");
            expect(h.records.record(id).walletSecret().masked().length() == 8, "маскирование");
            expect(new String(h.records.record(id).walletSecret().reveal()).startsWith("abandon"),
                    "явное раскрытие доступно");
        });

        check("REQ-REL-001 сохранение и повторная загрузка хранилища", () -> {
            Harness h = new Harness(dir.resolve("persist.dat"));
            h.setup();
            h.records.create(RecordDraft.of("Почта", "ivan", "P@ssw0rd!",
                    "https://mail.example.org").withCategory("Работа"));
            Harness reopened = new Harness(dir.resolve("persist.dat"));
            expect(reopened.repository.exists(), "файл хранилища существует");
            expect(reopened.service.state() == VaultState.LOCKED, "новый экземпляр заблокирован");
            expect(reopened.service.unlock("master-pass-1".toCharArray(), reopened.assertion()),
                    "разблокировка после перезапуска, состояние " + reopened.service.state()
                            + ", файл " + openedSize(dir.resolve("persist.dat")));
            List<RecordView> views = reopened.records.list();
            expect(views.size() == 1, "запись восстановлена");
            expect("Работа".equals(views.get(0).category()), "категория восстановлена");
            expect(reopened.records.find("mail.example.org").size() == 1, "источник восстановлен");
        });

        check("REQ-SEC-003 блокировка сеанса Windows закрывает хранилище", () -> {
            Harness h = new Harness(dir.resolve("session.dat"));
            h.setup();
            com.guardian.infrastructure.WindowsSessionListener listener =
                    new com.guardian.infrastructure.WindowsSessionListener(reason -> h.service.lock());
            listener.start();
            expect(h.service.isUnlocked(), "хранилище открыто до события");
            listener.onSessionLock("workstation-lock");
            expect(h.service.state() == VaultState.LOCKED, "событие сеанса блокирует хранилище");
        });

        check("REQ-SEC-004 буфер обмена очищается", () -> {
            com.guardian.infrastructure.ClipboardGuard guard =
                    new com.guardian.infrastructure.ClipboardGuard(text -> { });
            guard.copy("P@ssw0rd!".toCharArray());
            expect(guard.holdsSecret(), "секрет в буфере");
            expect(guard.clear(), "очистка выполнена");
            expect(!guard.holdsSecret(), "буфер пуст");
            expect(!guard.clear(), "повторная очистка не требуется");
        });

        check("TOTP: модель TotpSecret и сервис дают одинаковый код", () -> {
            com.guardian.domain.TotpSecret secret = com.guardian.domain.TotpSecret
                    .defaults("0123456789".getBytes());
            Instant at = Instant.ofEpochSecond(1700000000L);
            String fromModel = secret.code(at);
            String fromService = com.guardian.application.TotpGenerator.code(
                    secret.secret(), at, 6, 30, "HmacSHA1");
            expect(fromModel.equals(fromService), "код модели равен коду сервиса");
            expect(fromModel.length() == 6, "шесть цифр");
        });

        check("Повреждённый файл хранилища не открывается", () -> {
            Harness h = new Harness(vaultFile);
            h.setup();
            Files.write(vaultFile, "not a vault".getBytes());
            Harness broken = new Harness(vaultFile);
            expect(!broken.service.unlock("master-pass-1".toCharArray(), broken.assertion()),
                    "повреждённый файл отклонён");
        });

        System.out.printf("%nИтого: успешно %d, провалено %d%n", passed, failed.size());
        for (String name : failed) {
            System.out.println("  ПРОВАЛ: " + name);
        }
        System.exit(failed.size());
    }

    // ------------------------------------------------------------------ каркас

    private interface Body {
        void run() throws Exception;
    }

    private interface ThrowingRunnable {
        void run() throws Exception;
    }

    private static void check(String name, Body body) {
        try {
            body.run();
            passed++;
            System.out.println("  OK   " + name);
        } catch (Throwable e) {
            failed.add(name + " — " + e);
            System.out.println("  FAIL " + name + " — " + e);
        }
    }

    private static String openedSize(Path path) {
        try {
            return path.toFile().length() + " bytes";
        } catch (RuntimeException e) {
            return "н/д";
        }
    }

    private static void expect(boolean condition, String what) {
        if (!condition) {
            throw new AssertionError(what);
        }
    }

    private static void expectThrows(Class<? extends Throwable> type, ThrowingRunnable body,
                                     String what) {
        try {
            body.run();
        } catch (Throwable e) {
            if (type.isInstance(e)) {
                return;
            }
            throw new AssertionError(what + ": ожидалось " + type.getSimpleName()
                    + ", получено " + e.getClass().getSimpleName());
        }
        throw new AssertionError(what + ": исключение не возникло");
    }

    /** Связка «репозиторий + сервисы + ключ» для одной проверки. */
    private static final class Harness {
        final JceCryptoProvider crypto = new JceCryptoProvider();
        final InMemoryFido2Authenticator key = new InMemoryFido2Authenticator();
        final FileVaultRepository repository;
        final VaultService service;
        final RecordService records;

        Harness(Path path) {
            this.repository = new FileVaultRepository(path, crypto);
            this.service = new VaultService(repository, crypto, key);
            this.records = new RecordService(service);
        }

        /** Создаёт хранилище и разблокирует его. */
        void setup() throws Exception {
            service.create("master-pass-1".toCharArray(), "primary");
            expect(service.unlock("master-pass-1".toCharArray(), assertion()), "разблокировка");
        }

        com.guardian.security.Assertion assertion() {
            return service.requestKeyAssertion("challenge".getBytes());
        }
    }
}
