package com.guardian.infrastructure;

import com.guardian.domain.Secret;
import com.guardian.security.CryptoProvider;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.SecretKey;

/**
 * Собственный формат резервной копии Guardian (REQ-FUNC-008, REQ-REL-002).
 *
 * <p>Копия шифруется мастер-паролем Guardian; проверка выполняется до замены
 * действующего хранилища — повреждённая или неподдерживаемая копия отклоняется.</p>
 */
public final class BackupCodec {

    private static final byte[] MAGIC = "GUARDIAN-BACKUP".getBytes(StandardCharsets.US_ASCII);
    private static final byte VERSION = 1;
    private static final int SALT = com.guardian.security.JceCryptoProvider.SALT_BYTES;
    private static final int CHECKSUM = 32;
    private static final int SALT_FROM = MAGIC.length + 2;
    private static final int CHECKSUM_FROM = SALT_FROM + SALT;
    private static final int HEADER = CHECKSUM_FROM + CHECKSUM;

    private final CryptoProvider crypto;

    public BackupCodec(CryptoProvider crypto) {
        this.crypto = crypto;
    }

    public byte[] encode(byte[] payload, Secret masterPassword) throws GeneralSecurityException {
        byte[] salt = crypto.randomBytes(com.guardian.security.JceCryptoProvider.SALT_BYTES);
        SecretKey key = crypto.deriveKey(masterPassword.reveal(), salt);
        byte[] cipher = crypto.encrypt(payload, key);
        byte[] checksum = crypto.hash(payload);
        byte[] out = new byte[HEADER + cipher.length];
        System.arraycopy(MAGIC, 0, out, 0, MAGIC.length);
        out[MAGIC.length] = VERSION;
        out[MAGIC.length + 1] = 1;
        System.arraycopy(salt, 0, out, SALT_FROM, salt.length);
        System.arraycopy(checksum, 0, out, CHECKSUM_FROM, checksum.length);
        System.arraycopy(cipher, 0, out, HEADER, cipher.length);
        return out;
    }

    /** Проверяет формат и целостность копии без расшифрования. */
    public boolean validate(byte[] backup) {
        if (backup == null || backup.length <= HEADER) {
            return false;
        }
        for (int i = 0; i < MAGIC.length; i++) {
            if (backup[i] != MAGIC[i]) {
                return false;
            }
        }
        return backup[MAGIC.length] == VERSION;
    }

    public byte[] decode(byte[] backup, Secret masterPassword)
            throws GeneralSecurityException {
        if (!validate(backup)) {
            throw new IllegalArgumentException("Файл не является резервной копией Guardian");
        }
        byte[] salt = Arrays.copyOfRange(backup, SALT_FROM, SALT_FROM + SALT);
        SecretKey key = crypto.deriveKey(masterPassword.reveal(), salt);
        byte[] checksum = Arrays.copyOfRange(backup, CHECKSUM_FROM, CHECKSUM_FROM + CHECKSUM);
        byte[] payload = crypto.decrypt(Arrays.copyOfRange(backup, HEADER, backup.length), key);
        if (!com.guardian.security.ConstantTime.equals(checksum, crypto.hash(payload))) {
            throw new GeneralSecurityException("Целостность резервной копии нарушена");
        }
        return payload;
    }

    public void write(Path path, byte[] backup) throws IOException {
        Files.write(path, backup);
    }

    public byte[] read(Path path) throws IOException {
        return Files.readAllBytes(path);
    }
}
