package com.guardian.domain;

import java.util.Arrays;

/**
 * Секретное значение (пароль, seed-фраза, приватный ключ, заметка).
 *
 * <p>Значение никогда не попадает в {@code toString()}, не индексируется поиском и
 * стирается методом {@link #clear()} при блокировке хранилища (REQ-SEC-006).</p>
 */
public final class Secret {

    private static final String MASK = "\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022";

    private char[] value;

    public Secret(char[] value) {
        this.value = value == null ? new char[0] : value.clone();
    }

    public static Secret of(String plain) {
        return new Secret(plain == null ? new char[0] : plain.toCharArray());
    }

    public boolean isEmpty() {
        return value.length == 0;
    }

    /** Возвращает копию значения для явного раскрытия пользователю. */
    public char[] reveal() {
        return value.clone();
    }

    /** Маскированное представление для списков и поисковой выдачи. */
    public String masked() {
        return isEmpty() ? "" : MASK;
    }

    /** Затирает значение в памяти. */
    public void clear() {
        Arrays.fill(value, '\u0000');
        value = new char[0];
    }

    @Override
    public String toString() {
        return "Secret[masked]";
    }
}
