package com.guardian.application;

import com.guardian.domain.TotpSecret;
import java.time.Instant;

/**
 * Показ TOTP-кодов для сохранённых аккаунтов (REQ-FUNC-007).
 *
 * <p>Код вычисляется локально; секрет не покидает процесс и не пишется в журналы.</p>
 */
public final class TotpService {

    private final java.time.Clock clock;

    public TotpService(java.time.Clock clock) {
        this.clock = clock;
    }

    public String currentCode(TotpSecret secret) {
        return code(secret, clock.instant());
    }

    public String code(TotpSecret secret, Instant at) {
        return TotpGenerator.code(secret.secret(), at, secret.digits(), secret.period(),
                secret.algorithm());
    }

    public int remaining(TotpSecret secret) {
        return TotpGenerator.remainingSeconds(clock.instant(), secret.period());
    }

    /** Проверка формата секрета при добавлении TOTP к записи. */
    public TotpSecret createSecret(String base32) {
        return TotpSecret.defaults(decodeBase32(base32).getBytes(java.nio.charset.StandardCharsets.ISO_8859_1));
    }

    /** Минимальный декодер Base32 (RFC 4648) для otpauth-секретов. */
    public static String decodeBase32(String encoded) {
        String alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
        String clean = encoded.replace("=", "").replace(" ", "").toUpperCase(java.util.Locale.ROOT);
        int buffer = 0;
        int bits = 0;
        StringBuilder out = new StringBuilder();
        for (char c : clean.toCharArray()) {
            int value = alphabet.indexOf(c);
            if (value < 0) {
                throw new IllegalArgumentException("Недопустимый символ Base32: " + c);
            }
            buffer = (buffer << 5) | value;
            bits += 5;
            if (bits >= 8) {
                bits -= 8;
                out.append((char) ((buffer >> bits) & 0xff));
            }
        }
        return out.toString();
    }
}
