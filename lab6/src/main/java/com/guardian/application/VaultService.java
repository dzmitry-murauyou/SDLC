package com.guardian.application;

import com.guardian.domain.Category;
import com.guardian.domain.RecordId;
import com.guardian.domain.RecordView;
import com.guardian.domain.Secret;
import com.guardian.domain.Vault;
import com.guardian.domain.VaultRecord;
import com.guardian.domain.VaultState;
import com.guardian.infrastructure.VaultRepository;
import com.guardian.security.Assertion;
import com.guardian.security.CryptoProvider;
import com.guardian.security.Fido2Authenticator;
import com.guardian.security.MasterPasswordVerifier;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import javax.crypto.SecretKey;

/**
 * Сервис хранилища: жизненный цикл доступа, MFA и операции с записями.
 *
 * <p>Переход в {@link VaultState#UNLOCKED} возможен только после проверки мастер-пароля
 * и зарегистрированного USB-ключа (REQ-FUNC-001, REQ-FUNC-010). Любая блокировка
 * прекращает доступ к расшифрованным данным и затирает секреты (REQ-SEC-003).</p>
 */
public final class VaultService {

    private final VaultRepository repository;
    private final CryptoProvider crypto;
    private final Fido2Authenticator authenticator;

    private Vault vault;
    private MasterPasswordVerifier verifier;
    private SecretKey dataKey;
    private String registeredKeyId;
    private VaultState state = VaultState.NOT_CREATED;

    public VaultService(VaultRepository repository, CryptoProvider crypto,
                        Fido2Authenticator authenticator) {
        this.repository = repository;
        this.crypto = crypto;
        this.authenticator = authenticator;
        if (repository.exists()) {
            this.state = VaultState.LOCKED;
        }
    }

    public VaultState state() {
        return state;
    }

    public boolean isUnlocked() {
        return state == VaultState.UNLOCKED;
    }

    public String registeredKeyId() {
        return registeredKeyId;
    }

    // ------------------------------------------------------------- настройка

    /**
     * Создание хранилища: мастер-пароль, регистрация USB-ключа и первичный файл.
     *
     * @return идентификатор зарегистрированного ключа
     */
    public String create(char[] masterPassword, String keyLabel)
            throws IOException, GeneralSecurityException {
        requireState(VaultState.NOT_CREATED, "Создание доступно только для нового хранилища");
        state = VaultState.SETUP_PENDING;
        try {
            verifier = MasterPasswordVerifier.enroll(crypto, masterPassword);
            dataKey = crypto.deriveKey(masterPassword, verifier.salt());
            registeredKeyId = authenticator.registerCredential(keyLabel);
            vault = new Vault(UUID.randomUUID().toString(), Instant.now());
            vault.setState(VaultState.LOCKED);
            repository.writeNew(serialize(vault), verifier.salt(), verifier.verifierValue(), dataKey);
            state = VaultState.LOCKED;
            return registeredKeyId;
        } catch (IOException | GeneralSecurityException | RuntimeException e) {
            state = VaultState.NOT_CREATED;
            throw e;
        }
    }

    // ------------------------------------------------------------- доступ

    /**
     * Разблокирование: проверка мастер-пароля и независимого второго фактора.
     *
     * @return true, если хранилище разблокировано
     */
    public boolean unlock(char[] masterPassword, Assertion assertion) {
        if (state != VaultState.LOCKED) {
            throw new IllegalStateException("Разблокирование доступно из состояния LOCKED, текущее: " + state);
        }
        state = VaultState.AUTHENTICATING;
        try {
            if (verifier == null) {
                verifier = new MasterPasswordVerifier(crypto, repository.salt(), repository.verifier());
            }
            boolean passwordOk = verifier.verify(masterPassword);
            boolean keyOk = assertion != null
                    && assertion.userVerified()
                    && authenticator.isRegistered(assertion.keyId())
                    && assertion.signature().length > 0;
            if (!passwordOk || !keyOk) {
                state = VaultState.LOCKED;
                return false;
            }
            SecretKey key = crypto.deriveKey(masterPassword, verifier.salt());
            byte[] payload = repository.open(key);
            vault = deserialize(new String(payload, StandardCharsets.UTF_8));
            vault.setState(VaultState.UNLOCKED);
            dataKey = key;
            registeredKeyId = assertion.keyId();
            state = VaultState.UNLOCKED;
            return true;
        } catch (IOException | GeneralSecurityException | RuntimeException e) {
            fail();
            return false;
        }
    }

    /** Запрос assertion у подключённого ключа. */
    public Assertion requestKeyAssertion(byte[] challenge) {
        return authenticator.requestAssertion(challenge);
    }

    /** Блокировка: затирает секреты и возвращает состояние LOCKED. */
    public void lock() {
        if (state == VaultState.UNLOCKED || state == VaultState.AUTHENTICATING) {
            state = VaultState.LOCKING;
            if (vault != null) {
                vault.clearSecrets();
                vault.setState(VaultState.LOCKED);
            }
            dataKey = null;
            state = VaultState.LOCKED;
        }
    }

    private void fail() {
        if (vault != null) {
            vault.setState(VaultState.LOCKED);
        }
        dataKey = null;
        state = VaultState.LOCKED;
    }

    // ------------------------------------------------------------- записи

    public RecordId addRecord(RecordDraft draft) throws IOException, GeneralSecurityException {
        requireUnlocked();
        RecordId id = RecordId.random();
        VaultRecord record;
        if (draft.walletSecret() != null) {
            record = VaultRecord.wallet(id, draft.title(), draft.network(), draft.walletSecret());
        } else if (draft.noteText() != null) {
            record = VaultRecord.note(id, draft.title(), draft.noteText());
        } else {
            record = VaultRecord.credential(id, draft.title());
            record.setPassword(draft.password());
        }
        record.setLogin(draft.login());
        record.setSource(draft.origin());
        record.setTotp(draft.totp());
        if (draft.category() != null) {
            record.setCategory(vault.category(draft.category()));
        }
        vault.add(record);
        persist();
        return id;
    }

    public void updateRecord(RecordId id, RecordDraft draft)
            throws IOException, GeneralSecurityException {
        requireUnlocked();
        VaultRecord record = vault.get(id);
        record.setTitle(draft.title());
        record.setLogin(draft.login());
        record.setSource(draft.origin());
        if (draft.password() != null) {
            record.setPassword(draft.password());
        }
        if (draft.category() != null) {
            record.setCategory(vault.category(draft.category()));
        }
        persist();
    }

    public void deleteRecord(RecordId id) throws IOException, GeneralSecurityException {
        requireUnlocked();
        vault.remove(id);
        persist();
    }

    public List<RecordView> listRecords() {
        requireUnlocked();
        List<RecordView> views = new ArrayList<>();
        for (VaultRecord record : vault.records()) {
            views.add(record.view());
        }
        return views;
    }

    public List<RecordView> find(String query) {
        requireUnlocked();
        return vault.search(query);
    }

    public VaultRecord record(RecordId id) {
        requireUnlocked();
        return vault.get(id);
    }

    public Category createCategory(String name) {
        requireUnlocked();
        return vault.category(name);
    }

    public void deleteCategory(String name) {
        requireUnlocked();
        vault.removeCategory(name);
    }

    public int size() {
        return vault == null ? 0 : vault.size();
    }

    public Vault vault() {
        return vault;
    }

    // ------------------------------------------------------------- служебное

    public void persist() throws IOException, GeneralSecurityException {
        requireUnlocked();
        byte[] payload = serialize(vault).clone();
        repository.replace(payload, dataKey);
    }

    /** Резервная копия текущего хранилища во внутреннем формате. */
    public byte[] exportBackup() throws IOException {
        requireUnlocked();
        return serialize(vault);
    }

    byte[] serialize(Vault vault) {
        StringBuilder sb = new StringBuilder();
        sb.append("vault\t").append(vault.id()).append('\t')
                .append(vault.createdAt().toEpochMilli()).append('\n');
        for (VaultRecord record : vault.records()) {
            sb.append("record\t").append(record.id().value()).append('\t')
                    .append(record.kind()).append('\t').append(escape(record.title())).append('\t')
                    .append(escape(record.login())).append('\t')
                    .append(record.source() == null ? "" : escape(record.source().toString())).append('\t')
                    .append(record.category() == null ? "" : escape(record.category().name())).append('\t')
                    .append(record.password() == null ? "" : new String(record.password().reveal())).append('\t')
                    .append(record.noteText() == null ? "" : new String(record.noteText().reveal())).append('\t')
                    .append(escape(record.network())).append('\t')
                    .append(record.walletSecret() == null ? "" : new String(record.walletSecret().reveal()))
                    .append('\n');
        }
        return sb.toString().getBytes(StandardCharsets.UTF_8);
    }

    static Vault deserialize(String text) {
        Vault result = null;
        for (String line : text.split("\n")) {
            if (line.isEmpty()) {
                continue;
            }
            String[] cells = line.split("\t", -1);
            if ("vault".equals(cells[0])) {
                result = new Vault(cells[1], Instant.ofEpochMilli(Long.parseLong(cells[2])));
            } else if ("record".equals(cells[0]) && result != null) {
                com.guardian.domain.RecordKind kind = com.guardian.domain.RecordKind.valueOf(cells[2]);
                RecordId id = RecordId.of(cells[1]);
                VaultRecord record;
                if (kind == com.guardian.domain.RecordKind.WALLET) {
                    record = VaultRecord.wallet(id, unescape(cells[3]), unescape(cells[9]),
                            Secret.of(cells[10]));
                } else if (kind == com.guardian.domain.RecordKind.NOTE) {
                    record = VaultRecord.note(id, unescape(cells[3]), Secret.of(cells[8]));
                } else {
                    record = VaultRecord.credential(id, unescape(cells[3]));
                    record.setPassword(Secret.of(cells[7]));
                }
                record.setLogin(unescape(cells[4]));
                if (!cells[5].isEmpty()) {
                    record.setSource(com.guardian.domain.Origin.parse(unescape(cells[5])));
                }
                if (!cells[6].isEmpty()) {
                    record.setCategory(result.category(unescape(cells[6])));
                }
                result.restore(record);
            }
        }
        if (result == null) {
            throw new IllegalArgumentException("Повреждённый снимок хранилища");
        }
        return result;
    }

    private static String escape(String value) {
        return value == null ? "" : value.replace('\\', '/').replace('\t', ' ').replace('\n', ' ');
    }

    private static String unescape(String value) {
        return value;
    }

    private void requireUnlocked() {
        if (!isUnlocked()) {
            throw new IllegalStateException("Хранилище заблокировано");
        }
    }

    private void requireState(VaultState expected, String message) {
        if (state != expected) {
            throw new IllegalStateException(message + " (текущее: " + state + ")");
        }
    }
}
