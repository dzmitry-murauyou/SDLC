package com.guardian.domain;

/**
 * Параметры TOTP-секрета записи (REQ-FUNC-007).
 *
 * <p>По умолчанию: 6 цифр, шаг 30 секунд, HMAC-SHA-1 согласно RFC 6238.</p>
 */
public final class TotpSecret {

    private byte[] secret;
    private final int digits;
    private final int period;
    private final String algorithm;

    public TotpSecret(byte[] secret, int digits, int period, String algorithm) {
        if (digits < 6 || digits > 10) {
            throw new IllegalArgumentException("Число цифр TOTP должно быть 6..10");
        }
        if (period < 15 || period > 120) {
            throw new IllegalArgumentException("Шаг TOTP должен быть 15..120 секунд");
        }
        this.secret = secret.clone();
        this.digits = digits;
        this.period = period;
        this.algorithm = algorithm == null ? "HmacSHA1" : algorithm;
    }

    public static TotpSecret defaults(byte[] secret) {
        return new TotpSecret(secret, 6, 30, "HmacSHA1");
    }

    /** Копия секрета: используется только вычислителем кода. */
    public byte[] secret() {
        return secret.clone();
    }

    public int digits() {
        return digits;
    }

    public int period() {
        return period;
    }

    public String algorithm() {
        return algorithm;
    }

    /** Код на момент времени (RFC 6238); вычисление дублирует сервис, чтобы модель была самодостаточной. */
    public String code(java.time.Instant at) {
        long counter = at.getEpochSecond() / period;
        try {
            javax.crypto.Mac mac = javax.crypto.Mac.getInstance(algorithm);
            mac.init(new javax.crypto.spec.SecretKeySpec(secret, algorithm));
            byte[] hash = mac.doFinal(java.nio.ByteBuffer.allocate(8).putLong(counter).array());
            int offset = hash[hash.length - 1] & 0x0f;
            int binary = ((hash[offset] & 0x7f) << 24) | ((hash[offset + 1] & 0xff) << 16)
                    | ((hash[offset + 2] & 0xff) << 8) | (hash[offset + 3] & 0xff);
            return String.format("%0" + digits + "d", binary % (int) Math.pow(10, digits));
        } catch (java.security.GeneralSecurityException e) {
            throw new IllegalStateException("HMAC недоступен: " + algorithm, e);
        }
    }

    public void clear() {
        java.util.Arrays.fill(secret, (byte) 0);
    }
}
