package com.guardian.cli;

import com.guardian.application.AutofillService;
import com.guardian.application.BackupService;
import com.guardian.application.PasswordGenerator;
import com.guardian.application.RecordDraft;
import com.guardian.application.RecordService;
import com.guardian.application.TotpGenerator;
import com.guardian.application.TotpService;
import com.guardian.application.VaultService;
import com.guardian.domain.Origin;
import com.guardian.domain.RecordId;
import com.guardian.domain.RecordView;
import com.guardian.domain.Secret;
import com.guardian.domain.TotpSecret;
import com.guardian.domain.VaultRecord;
import com.guardian.infrastructure.BackupCodec;
import com.guardian.infrastructure.BrowserAutofillAdapter;
import com.guardian.infrastructure.ClipboardGuard;
import com.guardian.infrastructure.FileVaultRepository;
import com.guardian.security.Assertion;
import com.guardian.security.InMemoryFido2Authenticator;
import com.guardian.security.JceCryptoProvider;
import java.io.Console;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Instant;
import java.util.List;

/**
 * Консольный интерфейс учебной реализации Guardian 1.0 (основной функционал ЛР №6).
 *
 * <p>Команды: create, unlock, lock, add, wallet, note, list, find, reveal, totp,
 * gen, autofill, backup, restore, status, demo.</p>
 */
public final class GuardianCli {

    private final Path vaultPath;
    private final JceCryptoProvider crypto = new JceCryptoProvider();
    private final InMemoryFido2Authenticator authenticator = new InMemoryFido2Authenticator();
    private final FileVaultRepository repository;
    private final VaultService vaultService;
    private final RecordService recordService;
    private final TotpService totpService = new TotpService(java.time.Clock.systemUTC());
    private final PasswordGenerator generator = new PasswordGenerator();
    private final BrowserAutofillAdapter autofillAdapter = new BrowserAutofillAdapter();
    private final AutofillService autofillService;
    private final BackupService backupService;
    private final ClipboardGuard clipboard;
    private String masterPasswordForBackup;
    private boolean interactive;

    public GuardianCli(Path vaultPath) {
        this.vaultPath = vaultPath;
        this.repository = new FileVaultRepository(vaultPath, crypto);
        this.vaultService = new VaultService(repository, crypto, authenticator);
        this.recordService = new RecordService(vaultService);
        this.autofillService = new AutofillService(vaultService, autofillAdapter);
        this.backupService = new BackupService(vaultService, new BackupCodec(crypto));
        this.clipboard = new ClipboardGuard(text -> { });
    }

    public static void main(String[] args) {
        Path vault = Paths.get(System.getProperty("guardian.vault", defaultVaultPath()));
        GuardianCli cli = new GuardianCli(vault);
        if (args.length > 0) {
            cli.run(args);
            return;
        }
        cli.session(new java.io.BufferedReader(new java.io.InputStreamReader(System.in,
                java.nio.charset.StandardCharsets.UTF_8)));
    }

    /** Каталог данных по умолчанию: {@code ~/.guardian/vault.gvault}. */
    static String defaultVaultPath() {
        return Paths.get(System.getProperty("user.home"), ".guardian", "vault.gvault").toString();
    }

    /**
     * Сессия команд: разблокированный доступ живёт в процессе Guardian, поэтому
     * последовательность команд выполняется в одном запуске (как в GUI-сеансе).
     */
    void session(java.io.BufferedReader input) {
        interactive = true;
        System.out.println("Guardian 1.0 — сессия. Команда help выводит список, exit — выход.");
        try {
            while (true) {
                System.out.print("guardian> ");
                System.out.flush();
                String line = input.readLine();
                if (line == null) {
                    break;
                }
                String[] args = tokenize(line);
                if (args.length == 0) {
                    continue;
                }
                if ("exit".equalsIgnoreCase(args[0]) || "quit".equalsIgnoreCase(args[0])) {
                    lock();
                    break;
                }
                run(args);
            }
        } catch (java.io.IOException e) {
            System.out.println("Ошибка чтения команд: " + e.getMessage());
        }
    }

    /** Разбор строки команды с поддержкой кавычек. */
    static String[] tokenize(String line) {
        List<String> result = new java.util.ArrayList<>();
        StringBuilder current = new StringBuilder();
        char quote = 0;
        for (char c : line.toCharArray()) {
            if (quote != 0) {
                if (c == quote) {
                    quote = 0;
                } else {
                    current.append(c);
                }
            } else if (c == '"' || c == '\'') {
                quote = c;
            } else if (Character.isWhitespace(c)) {
                if (current.length() > 0) {
                    result.add(current.toString());
                    current.setLength(0);
                }
            } else {
                current.append(c);
            }
        }
        if (current.length() > 0) {
            result.add(current.toString());
        }
        return result.toArray(new String[0]);
    }

    private void run(String[] args) {
        try {
            switch (args[0]) {
                case "create" -> create(args);
                case "unlock" -> unlock(args);
                case "lock" -> lock();
                case "add" -> add(args);
                case "wallet" -> wallet(args);
                case "note" -> note(args);
                case "list" -> list();
                case "find" -> find(args);
                case "reveal" -> reveal(args);
                case "totp" -> totp(args);
                case "gen" -> gen(args);
                case "autofill" -> autofill(args);
                case "backup" -> backup(args);
                case "restore" -> restore(args);
                case "status" -> status();
                case "demo" -> demo();
                default -> help();
            }
        } catch (Exception e) {
            System.out.println("Ошибка: " + e.getMessage());
            if (interactive) {
                return;
            }
            System.exit(2);
        }
    }

    // ------------------------------------------------------------------ команды

    private void create(String[] args) throws Exception {
        char[] password = readPassword(args.length > 1 ? args[1] : null, "Мастер-пароль: ");
        String keyId = vaultService.create(password, "primary");
        masterPasswordForBackup = new String(password);
        System.out.println("Хранилище создано: " + vaultPath);
        System.out.println("Зарегистрирован USB-ключ: " + keyId);
        System.out.println("Состояние: " + vaultService.state());
    }

    private void unlock(String[] args) throws Exception {
        char[] password = readPassword(args.length > 1 ? args[1] : null, "Мастер-пароль: ");
        Assertion assertion = vaultService.requestKeyAssertion("challenge".getBytes());
        boolean ok = vaultService.unlock(password, assertion);
        if (ok) {
            masterPasswordForBackup = new String(password);
        }
        System.out.println(ok ? "Хранилище разблокировано" : "Отказ: неверный пароль или ключ");
        System.out.println("Состояние: " + vaultService.state());
    }

    private void lock() {
        vaultService.lock();
        clipboard.clear();
        System.out.println("Хранилище заблокировано, буфер обмена очищен");
        System.out.println("Состояние: " + vaultService.state());
    }

    private void add(String[] args) throws Exception {
        if (args.length < 3) {
            throw new IllegalArgumentException("add <название> <url> [логин] [категория]");
        }
        String url = args[2];
        String login = args.length > 3 ? args[3] : "user";
        String category = args.length > 4 ? args[4] : "Личное";
        String password = generator.generate(PasswordGenerator.Config.recommended());
        RecordDraft draft = RecordDraft.of(args[1], login, password, url).withCategory(category);
        RecordId id = recordService.create(draft);
        System.out.println("Добавлена запись " + id + ": " + args[1] + " (" + url + ")");
        System.out.println("Сгенерированный пароль: " + password);
    }

    private void wallet(String[] args) throws Exception {
        if (args.length < 4) {
            throw new IllegalArgumentException("wallet <название> <сеть> <seed-фраза>");
        }
        RecordDraft draft = new RecordDraft(args[1]).withWallet(args[2], Secret.of(args[3]))
                .withCategory("Криптокошельки");
        RecordId id = recordService.create(draft);
        System.out.println("Добавлена запись кошелька " + id + " (секрет скрыт)");
    }

    private void note(String[] args) throws Exception {
        if (args.length < 3) {
            throw new IllegalArgumentException("note <название> <текст>");
        }
        RecordId id = recordService.create(new RecordDraft(args[1])
                .withExtraNote(Secret.of(args[2])).withCategory("Заметки"));
        System.out.println("Добавлена заметка " + id);
    }

    private void list() {
        List<RecordView> views = recordService.list();
        System.out.println("Записей: " + views.size());
        for (RecordView v : views) {
            System.out.printf("  %s | %-18s | %-28s | %-16s | TOTP:%s | wallet:%s%n",
                    v.id().value().substring(0, 8), v.title(),
                    v.source() == null ? "—" : v.source(), v.category() == null ? "—" : v.category(),
                    v.hasTotp() ? "да" : "нет", v.hasWalletSecret() ? "да" : "нет");
        }
    }

    private void find(String[] args) {
        String query = args.length > 1 ? args[1] : "";
        for (RecordView v : recordService.find(query)) {
            System.out.println("  найдено: " + v);
        }
    }

    private void reveal(String[] args) {
        VaultRecord record = recordService.record(RecordId.of(args[1]));
        if (record.walletSecret() != null) {
            clipboard.copy(record.walletSecret().reveal());
            System.out.println("Wallet-секрет скопирован (очистка при блокировке)");
        } else if (record.password() != null) {
            clipboard.copy(record.password().reveal());
            System.out.println("Пароль скопирован в буфер обмена");
        } else if (record.noteText() != null) {
            System.out.println("Текст заметки: " + new String(record.noteText().reveal()));
        } else {
            System.out.println("У записи нет секрета");
        }
    }

    private void totp(String[] args) {
        TotpSecret secret;
        if (args.length > 1) {
            TotpSecret fromRecord = recordService.record(RecordId.of(args[1])).totp();
            secret = fromRecord != null ? fromRecord : totpService.createSecret("JBSWY3DPEHPK3PXP");
        } else {
            secret = totpService.createSecret("JBSWY3DPEHPK3PXP");
        }
        System.out.println("TOTP-код: " + totpService.currentCode(secret)
                + " (осталось " + totpService.remaining(secret) + " с)");
        System.out.println("Тестовый вектор RFC 6238 (T=59): "
                + TotpGenerator.code("12345678901234567890".getBytes(), Instant.ofEpochSecond(59),
                8, 30, "HmacSHA1"));
    }

    private void gen(String[] args) {
        int length = args.length > 1 ? Integer.parseInt(args[1]) : 20;
        System.out.println(generator.generate(new PasswordGenerator.Config(length, true, true, true, true)));
    }

    private void autofill(String[] args) {
        autofillService.fill(RecordId.of(args[1]), Origin.parse(args[2]));
        System.out.println("Поля переданы в адаптер браузера для " + args[2]);
    }

    private void backup(String[] args) throws Exception {
        Path target = Paths.get(args[1]);
        backupService.export(target, Secret.of(currentMasterPassword()));
        System.out.println("Резервная копия создана: " + target);
        System.out.println("Проверка копии: " + (backupService.validate(target)
                ? "формат корректен" : "ошибка формата"));
    }

    private void restore(String[] args) throws Exception {
        Path source = Paths.get(args[1]);
        System.out.println("Проверка копии перед восстановлением: "
                + backupService.verify(source, Secret.of(currentMasterPassword())));
        System.out.println("Действующее хранилище не изменено до подтверждения пользователя");
    }

    private void status() {
        System.out.println("Файл хранилища: " + vaultPath.toAbsolutePath());
        System.out.println("Существует: " + repository.exists());
        System.out.println("Состояние: " + vaultService.state());
    }

    private String currentMasterPassword() {
        return masterPasswordForBackup != null ? masterPasswordForBackup : "demo-master-password";
    }

    private char[] readPassword(String argument, String prompt) {
        if (argument != null) {
            return argument.toCharArray();
        }
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException("Пароль не передан и консоль недоступна");
        }
        return console.readPassword(prompt);
    }

    private static void help() {
        System.out.println("Guardian 1.0 — консольный сценарий (учебная реализация ЛР №6)");
        System.out.println("  create <пароль>   unlock <пароль>   lock   status   demo");
        System.out.println("  add <название> <url> [логин] [категория]");
        System.out.println("  wallet <название> <сеть> <seed>    note <название> <текст>");
        System.out.println("  list | find <запрос> | reveal <id> | totp [id] | gen <длина>");
        System.out.println("  autofill <id> <url> | backup <файл> | restore <файл>");
    }

    // ------------------------------------------------------------------ демонстрация

    void demo() {
        try {
            Path demoDir = java.nio.file.Files.createTempDirectory("guardian-demo");
            Path demoVault = demoDir.resolve("vault.gvault");
            java.nio.file.Files.deleteIfExists(demoVault);
            GuardianCli cli = new GuardianCli(demoVault);
            cli.masterPasswordForBackup = "demo-master-password";
            char[] password = "demo-master-password".toCharArray();
            System.out.println("=== Guardian 1.0: демонстрация основного функционала ===");

            System.out.println("[1] Создание хранилища и регистрация USB-ключа");
            System.out.println("    ключ: " + cli.vaultService.create(password, "primary"));

            System.out.println("[2] Разблокировка мастер-паролем и USB-ключом");
            boolean ok = cli.vaultService.unlock(password,
                    cli.vaultService.requestKeyAssertion("c".getBytes()));
            System.out.println("    результат: " + ok + ", состояние: " + cli.vaultService.state());

            System.out.println("[3] Обычная запись со сгенерированным паролем");
            RecordId site = cli.recordService.create(RecordDraft.of("Почта", "ivan",
                    cli.generator.generate(PasswordGenerator.Config.recommended()),
                    "https://mail.example.org").withCategory("Работа"));
            System.out.println("    " + cli.recordService.record(site).view());

            System.out.println("[4] Данные криптокошелька: секрет скрыт по умолчанию");
            RecordId wallet = cli.recordService.create(new RecordDraft("MetaMask")
                    .withWallet("Ethereum", Secret.of("abandon ability able about above absent absorb"))
                    .withCategory("Криптокошельки"));
            System.out.println("    " + cli.recordService.record(wallet).view()
                    + ", masked=" + cli.recordService.record(wallet).walletSecret().masked());

            System.out.println("[5] Защищённая заметка");
            cli.recordService.create(new RecordDraft("Коды восстановления")
                    .withExtraNote(Secret.of("1234-5678-9012")).withCategory("Заметки"));

            System.out.println("[6] Поиск по несекретным полям");
            System.out.println("    найдено: " + cli.recordService.find("mail"));

            System.out.println("[7] Автозаполнение: точный источник и похожий домен");
            cli.autofillService.fill(site, Origin.parse("https://mail.example.org"));
            try {
                cli.autofillService.fill(site, Origin.parse("https://mail.example.org.evil.test"));
            } catch (SecurityException e) {
                System.out.println("    отказ: " + e.getMessage());
            }

            System.out.println("[8] TOTP по RFC 6238 (тестовый вектор T=59)");
            System.out.println("    "
                    + TotpGenerator.code("12345678901234567890".getBytes(), Instant.ofEpochSecond(59),
                    8, 30, "HmacSHA1") + " (ожидается 94287082)");

            System.out.println("[9] Резервная копия и проверка перед восстановлением");
            Path backupFile = demoVault.resolveSibling("guardian-demo-backup.gvb");
            cli.backupService.export(backupFile, Secret.of("demo-master-password"));
            System.out.println("    копия: " + backupFile.getFileName() + ", проверка: "
                    + cli.backupService.verify(backupFile, Secret.of("demo-master-password")));

            System.out.println("[10] Блокировка: доступ к записям закрыт");
            cli.vaultService.lock();
            cli.clipboard.clear();
            try {
                cli.recordService.list();
            } catch (IllegalStateException e) {
                System.out.println("    доступ закрыт: " + e.getMessage());
            }

            System.out.println("[11] Неверный мастер-пароль не разблокирует хранилище");
            System.out.println("    результат: " + cli.vaultService.unlock("wrong".toCharArray(),
                    cli.vaultService.requestKeyAssertion("c".getBytes()))
                    + ", состояние: " + cli.vaultService.state());
            System.out.println("=== демонстрация завершена ===");
        } catch (Exception e) {
            System.out.println("Демонстрация прервана: " + e);
        }
    }
}
