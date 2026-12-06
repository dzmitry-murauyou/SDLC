package com.guardian.infrastructure;

import com.guardian.domain.VaultSnapshot;
import com.guardian.security.CryptoProvider;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.SecretKey;

/**
 * Файловое хранилище: атомарная запись снимка и проверка формата (REQ-REL-001).
 *
 * <p>Файл состоит из магической строки, версии, соли, значения KDF и шифротекста.
 * Запись выполняется через временный файл и атомарное перемещение, поэтому прерывание
 * не приводит к частично принятой записи.</p>
 */
public final class FileVaultRepository implements VaultRepository {

    private static final byte[] MAGIC = "GUARDIAN-VAULT".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
    private static final byte VERSION = 1;
    private static final int VERIFIER_BYTES = 32;

    private final Path path;
    private final CryptoProvider crypto;

    public FileVaultRepository(Path path, CryptoProvider crypto) {
        this.path = path;
        this.crypto = crypto;
    }

    @Override
    public boolean exists() {
        return Files.exists(path);
    }

    @Override
    public String location() {
        return path.toString();
    }

    /** Создаёт новый файл хранилища с солью и verifier, зашифрованным ключом. */
    @Override
    public void writeNew(byte[] payload, byte[] salt, byte[] verifier, SecretKey key)
            throws IOException, GeneralSecurityException {
        byte[] cipher = crypto.encrypt(payload, key);
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        out.write(MAGIC);
        out.write(VERSION);
        out.write(salt);
        out.write(verifier);
        out.write(cipher);
        writeAtomically(out.toByteArray());
    }

    @Override
    public VaultSnapshot replace(byte[] payload, SecretKey key)
            throws IOException, GeneralSecurityException {
        byte[] cipher = crypto.encrypt(payload, key);
        byte[] header = readHeader();
        byte[] body = new byte[header.length + cipher.length];
        System.arraycopy(header, 0, body, 0, header.length);
        System.arraycopy(cipher, 0, body, header.length, cipher.length);
        writeAtomically(body);
        return new VaultSnapshot("vault", payload);
    }

    @Override
    public VaultSnapshot load() throws IOException {
        throw new UnsupportedOperationException(
                "Загрузка выполняется методом open(SecretKey) после проверки факторов");
    }

    @Override
    public void save(VaultSnapshot snapshot) throws IOException {
        writeAtomically(snapshot.payload());
    }

    /** Расшифровывает полезную нагрузку проверенным ключом. */
    @Override
    public byte[] open(SecretKey key) throws IOException, GeneralSecurityException {
        byte[] all = Files.readAllBytes(path);
        int header = headerLength();
        if (all.length <= header) {
            throw new IOException("Файл хранилища повреждён");
        }
        verifyMagic(all);
        return crypto.decrypt(Arrays.copyOfRange(all, header, all.length), key);
    }

    @Override
    public byte[] salt() throws IOException {
        byte[] all = Files.readAllBytes(path);
        verifyMagic(all);
        return Arrays.copyOfRange(all, MAGIC.length + 1, MAGIC.length + 1 + com.guardian.security
                .JceCryptoProvider.SALT_BYTES);
    }

    @Override
    public byte[] verifier() throws IOException {
        byte[] all = Files.readAllBytes(path);
        verifyMagic(all);
        int from = MAGIC.length + 1 + com.guardian.security.JceCryptoProvider.SALT_BYTES;
        return Arrays.copyOfRange(all, from, from + VERIFIER_BYTES);
    }

    private byte[] readHeader() throws IOException {
        byte[] all = Files.readAllBytes(path);
        verifyMagic(all);
        return Arrays.copyOfRange(all, 0, headerLength());
    }

    private int headerLength() {
        return MAGIC.length + 1 + com.guardian.security.JceCryptoProvider.SALT_BYTES
                + VERIFIER_BYTES;
    }

    private void verifyMagic(byte[] all) throws IOException {
        if (all.length < headerLength()) {
            throw new IOException("Файл хранилища слишком короткий");
        }
        for (int i = 0; i < MAGIC.length; i++) {
            if (all[i] != MAGIC[i]) {
                throw new IOException("Неизвестный формат файла хранилища");
            }
        }
        if (all[MAGIC.length] != VERSION) {
            throw new IOException("Неподдерживаемая версия хранилища: " + all[MAGIC.length]);
        }
    }

    private void writeAtomically(byte[] data) throws IOException {
        Path parent = path.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Path tmp = Files.createTempFile(parent, "vault-", ".tmp");
        try {
            Files.write(tmp, data);
            try {
                move(tmp, path);
            } catch (java.nio.file.AtomicMoveNotSupportedException e) {
                Files.move(tmp, path, StandardCopyOption.REPLACE_EXISTING);
            } catch (java.nio.file.FileSystemException e) {
                // Windows не позволяет заменить открытый файл — повтор после короткой паузы
                try {
                    Thread.sleep(50);
                } catch (InterruptedException ie) {
                    Thread.currentThread().interrupt();
                }
                move(tmp, path);
            }
        } finally {
            Files.deleteIfExists(tmp);
        }
    }

    private static void move(Path from, Path to) throws IOException {
        Files.move(from, to, StandardCopyOption.REPLACE_EXISTING,
                StandardCopyOption.ATOMIC_MOVE);
    }
}
