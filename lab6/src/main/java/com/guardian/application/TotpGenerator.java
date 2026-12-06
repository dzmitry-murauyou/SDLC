package com.guardian.application;

import java.nio.ByteBuffer;
import java.security.GeneralSecurityException;
import java.time.Instant;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/** Вычисление TOTP-кода по RFC 6238 (REQ-FUNC-007). */
public final class TotpGenerator {

    private TotpGenerator() {
    }

    public static String code(byte[] secret, Instant at, int digits, int period, String algorithm) {
        long counter = at.getEpochSecond() / period;
        byte[] hash = hmac(secret, counter, algorithm);
        int offset = hash[hash.length - 1] & 0x0f;
        int binary = ((hash[offset] & 0x7f) << 24)
                | ((hash[offset + 1] & 0xff) << 16)
                | ((hash[offset + 2] & 0xff) << 8)
                | (hash[offset + 3] & 0xff);
        int mod = (int) Math.pow(10, digits);
        return String.format("%0" + digits + "d", binary % mod);
    }

    public static int remainingSeconds(Instant at, int period) {
        return (int) (period - (at.getEpochSecond() % period));
    }

    private static byte[] hmac(byte[] secret, long counter, String algorithm) {
        try {
            String alg = algorithm == null ? "HmacSHA1" : algorithm;
            Mac mac = Mac.getInstance(alg);
            mac.init(new SecretKeySpec(secret, alg));
            return mac.doFinal(ByteBuffer.allocate(8).putLong(counter).array());
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC недоступен: " + algorithm, e);
        }
    }
}
