package com.guardian.application;

import com.guardian.domain.Secret;
import com.guardian.infrastructure.BackupCodec;
import java.io.IOException;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.util.Objects;

/**
 * Резервное копирование и восстановление (REQ-FUNC-008, REQ-REL-002).
 *
 * <p>Копия проверяется до восстановления; повреждённый файл не заменяет действующее
 * хранилище.</p>
 */
public final class BackupService {

    private final VaultService vaultService;
    private final BackupCodec codec;

    public BackupService(VaultService vaultService, BackupCodec codec) {
        this.vaultService = Objects.requireNonNull(vaultService, "vaultService");
        this.codec = Objects.requireNonNull(codec, "codec");
    }

    public void export(Path path, Secret masterPassword) throws IOException, GeneralSecurityException {
        byte[] payload = vaultService.exportBackup();
        codec.write(path, codec.encode(payload, masterPassword));
    }

    /** Проверка копии без восстановления (REQ-REL-002). */
    public boolean validate(Path path) throws IOException {
        return codec.validate(codec.read(path));
    }

    /**
     * Проверка копии перед восстановлением. Возвращает отчёт, но не меняет хранилище —
     * замена выполняется отдельным подтверждённым действием.
     */
    public RestoreReport verify(Path path, Secret masterPassword) throws IOException {
        byte[] backup = codec.read(path);
        if (!codec.validate(backup)) {
            return RestoreReport.rejected("Формат не является резервной копией Guardian");
        }
        try {
            byte[] payload = codec.decode(backup, masterPassword);
            return RestoreReport.accepted(payload.length);
        } catch (GeneralSecurityException | RuntimeException e) {
            return RestoreReport.rejected("Копия повреждена или пароль неверен");
        }
    }

    /** Отчёт о проверке резервной копии. */
    public static final class RestoreReport {
        private final boolean accepted;
        private final int bytes;
        private final String reason;

        private RestoreReport(boolean accepted, int bytes, String reason) {
            this.accepted = accepted;
            this.bytes = bytes;
            this.reason = reason;
        }

        static RestoreReport accepted(int bytes) {
            return new RestoreReport(true, bytes, "Копия проверена");
        }

        static RestoreReport rejected(String reason) {
            return new RestoreReport(false, 0, reason);
        }

        public boolean accepted() {
            return accepted;
        }

        public int bytes() {
            return bytes;
        }

        public String reason() {
            return reason;
        }

        @Override
        public String toString() {
            return accepted ? "OK: " + bytes + " bytes" : "REJECTED: " + reason;
        }
    }
}
