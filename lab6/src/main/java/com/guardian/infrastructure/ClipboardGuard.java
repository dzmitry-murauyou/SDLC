package com.guardian.infrastructure;

import java.util.function.Consumer;

/**
 * Копирование секрета с очисткой буфера обмена (REQ-SEC-004).
 *
 * <p>Очистка выполняется при блокировке хранилища, если ОС позволяет управлять буфером;
 * для учебного запуска используется подключаемый приёмник.</p>
 */
public final class ClipboardGuard {

    private final Consumer<String> sink;
    private boolean holdsSecret;

    public ClipboardGuard(Consumer<String> sink) {
        this.sink = sink;
    }

    public void copy(char[] secret) {
        sink.accept(new String(secret));
        holdsSecret = true;
    }

    /** Очистка буфера; возвращает true, если содержимое было очищено. */
    public boolean clear() {
        if (!holdsSecret) {
            return false;
        }
        sink.accept("");
        holdsSecret = false;
        return true;
    }

    public boolean holdsSecret() {
        return holdsSecret;
    }
}
