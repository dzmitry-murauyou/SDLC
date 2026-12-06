package com.guardian.infrastructure;

import com.guardian.domain.VaultSnapshot;
import java.io.IOException;
import java.security.GeneralSecurityException;
import javax.crypto.SecretKey;

/**
 * Порт постоянного хранения vault (DES-CMP-001, «IVaultRepository»).
 *
 * <p>Верхние слои зависят только от этого интерфейса; конкретная реализация
 * (файл, иной носитель) подставляется при сборке приложения (REQ-PORT-001).</p>
 */
public interface VaultRepository {

    VaultSnapshot load() throws IOException;

    void save(VaultSnapshot snapshot) throws IOException;

    boolean exists();

    String location();

    /** Создаёт новый файл с солью, значением KDF и зашифрованной полезной нагрузкой. */
    void writeNew(byte[] payload, byte[] salt, byte[] verifier, SecretKey key)
            throws IOException, GeneralSecurityException;

    /** Перешифровывает полезную нагрузку тем же заголовком (атомарно). */
    VaultSnapshot replace(byte[] payload, SecretKey key) throws IOException, GeneralSecurityException;

    /** Расшифровывает сохранённую нагрузку проверенным ключом. */
    byte[] open(SecretKey key) throws IOException, GeneralSecurityException;

    byte[] salt() throws IOException;

    byte[] verifier() throws IOException;
}
