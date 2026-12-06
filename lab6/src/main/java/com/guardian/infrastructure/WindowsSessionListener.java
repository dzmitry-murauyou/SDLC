package com.guardian.infrastructure;

/**
 * Реакция на блокировку/выход из сеанса Windows (REQ-SEC-003).
 *
 * <p>Адаптер получает событие платформы и вызывает переданное действие блокировки;
 * в учебной реализации событие подаётся методом {@link #onSessionLock(String)}.</p>
 */
public final class WindowsSessionListener {

    /** Действие, которое следует выполнить при блокировке сеанса. */
    public interface LockHandler {
        void onLock(String reason);
    }

    private final LockHandler handler;
    private boolean started;

    public WindowsSessionListener(LockHandler handler) {
        this.handler = handler;
    }

    /** Подписка на события сеанса (в продуктовой версии — Win32 WTS APIs). */
    public void start() {
        started = true;
    }

    public boolean isStarted() {
        return started;
    }

    public void onSessionLock(String reason) {
        if (started) {
            handler.onLock(reason == null ? "Windows session lock" : reason);
        }
    }
}
