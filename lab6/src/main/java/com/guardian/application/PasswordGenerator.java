package com.guardian.application;

import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Генератор паролей (REQ-FUNC-004).
 *
 * <p>Источник случайности — {@link SecureRandom}; если класс символов выбран, результат
 * содержит минимум один символ из этого класса. Длина ограничена 8..128.</p>
 */
public final class PasswordGenerator {

    public static final String LOWER = "abcdefghijkmnopqrstuvwxyz";
    public static final String UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ";
    public static final String DIGITS = "23456789";
    public static final String SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?";

    private final SecureRandom random = new SecureRandom();

    /** Настройки генерации. */
    public static final class Config {
        private final int length;
        private final boolean lower;
        private final boolean upper;
        private final boolean digits;
        private final boolean symbols;

        public Config(int length, boolean lower, boolean upper, boolean digits, boolean symbols) {
            if (length < 8 || length > 128) {
                throw new IllegalArgumentException("Длина пароля должна быть 8..128 символов");
            }
            if (!lower && !upper && !digits && !symbols) {
                throw new IllegalArgumentException("Выберите хотя бы один класс символов");
            }
            this.length = length;
            this.lower = lower;
            this.upper = upper;
            this.digits = digits;
            this.symbols = symbols;
        }

        public static Config recommended() {
            return new Config(20, true, true, true, true);
        }

        public int length() {
            return length;
        }
    }

    public String generate(Config config) {
        List<String> pools = new ArrayList<>();
        if (config.lower) {
            pools.add(LOWER);
        }
        if (config.upper) {
            pools.add(UPPER);
        }
        if (config.digits) {
            pools.add(DIGITS);
        }
        if (config.symbols) {
            pools.add(SYMBOLS);
        }
        String all = String.join("", pools);
        List<Character> chars = new ArrayList<>(config.length);
        for (String pool : pools) {
            chars.add(pool.charAt(random.nextInt(pool.length())));
        }
        while (chars.size() < config.length) {
            chars.add(all.charAt(random.nextInt(all.length())));
        }
        Collections.shuffle(chars, random);
        StringBuilder sb = new StringBuilder(chars.size());
        for (char c : chars) {
            sb.append(c);
        }
        return sb.toString();
    }
}
