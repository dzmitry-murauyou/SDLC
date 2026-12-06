package com.guardian.security;

import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * Реализация {@link CryptoProvider} на стандартной библиотеке Java (JCE).
 *
 * <p>KDF — PBKDF2-HMAC-SHA-256, шифрование — AES-256/GCM. Параметры (число итераций,
 * размер соли и тега) фиксированы константами и подлежат утверждению в ADR-0002; смена
 * параметров не меняет контракт интерфейса.</p>
 */
public final class JceCryptoProvider implements CryptoProvider {

    public static final int SALT_BYTES = 16;
    public static final int IV_BYTES = 12;
    public static final int TAG_BITS = 128;
    public static final int KEY_BITS = 256;
    public static final int ITERATIONS = 210_000;

    private final String transformation;
    private final String kdf;
    private final SecureRandom random = new SecureRandom();

    /** Параметры по умолчанию: AES-256/GCM и PBKDF2-HMAC-SHA-256 (черновые до ADR-0002). */
    public JceCryptoProvider() {
        this("AES/GCM/NoPadding", "PBKDF2WithHmacSHA256");
    }

    public JceCryptoProvider(String transformation, String kdf) {
        this.transformation = transformation;
        this.kdf = kdf;
    }

    @Override
    public byte[] encrypt(byte[] plain, SecretKey key) throws GeneralSecurityException {
        byte[] iv = randomBytes(IV_BYTES);
        Cipher cipher = Cipher.getInstance(transformation);
        cipher.init(Cipher.ENCRYPT_MODE, key, new GCMParameterSpec(TAG_BITS, iv));
        byte[] sealed = cipher.doFinal(plain);
        byte[] out = new byte[iv.length + sealed.length];
        System.arraycopy(iv, 0, out, 0, iv.length);
        System.arraycopy(sealed, 0, out, iv.length, sealed.length);
        return out;
    }

    @Override
    public byte[] decrypt(byte[] cipherText, SecretKey key) throws GeneralSecurityException {
        if (cipherText.length <= IV_BYTES) {
            throw new GeneralSecurityException("Повреждённый шифротекст");
        }
        byte[] iv = Arrays.copyOfRange(cipherText, 0, IV_BYTES);
        Cipher cipher = Cipher.getInstance(transformation);
        cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(TAG_BITS, iv));
        return cipher.doFinal(cipherText, IV_BYTES, cipherText.length - IV_BYTES);
    }

    @Override
    public SecretKey deriveKey(char[] masterPassword, byte[] salt) throws GeneralSecurityException {
        PBEKeySpec spec = new PBEKeySpec(masterPassword, salt, ITERATIONS, KEY_BITS);
        try {
            byte[] key = SecretKeyFactory.getInstance(kdf).generateSecret(spec).getEncoded();
            try {
                return new SecretKeySpec(key, "AES");
            } finally {
                Arrays.fill(key, (byte) 0);
            }
        } finally {
            spec.clearPassword();
        }
    }

    @Override
    public byte[] randomBytes(int length) {
        byte[] bytes = new byte[length];
        random.nextBytes(bytes);
        return bytes;
    }

    @Override
    public byte[] hash(byte[] data) throws GeneralSecurityException {
        return java.security.MessageDigest.getInstance("SHA-256").digest(data);
    }
}
