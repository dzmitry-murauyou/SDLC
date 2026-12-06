package com.guardian.security;

import java.security.GeneralSecurityException;
import java.util.Arrays;

/**
 * Проверка мастер-пароля по сохранённой соли и хешу KDF.
 *
 * <p>Мастер-пароль не сохраняется; хранится только соль и значение KDF (REQ-SEC-002).</p>
 */
public final class MasterPasswordVerifier {

    private final CryptoProvider crypto;
    private final byte[] salt;
    private final byte[] verifier;

    public MasterPasswordVerifier(CryptoProvider crypto, byte[] salt, byte[] verifier) {
        this.crypto = crypto;
        this.salt = salt.clone();
        this.verifier = verifier.clone();
    }

    /** Первичная регистрация: вычисляет соль и значение KDF. */
    public static MasterPasswordVerifier enroll(CryptoProvider crypto, char[] masterPassword)
            throws GeneralSecurityException {
        byte[] salt = crypto.randomBytes(JceCryptoProvider.SALT_BYTES);
        byte[] verifier = crypto.hash(crypto.deriveKey(masterPassword, salt).getEncoded());
        return new MasterPasswordVerifier(crypto, salt, verifier);
    }

    public boolean verify(char[] masterPassword) {
        try {
            byte[] candidate = crypto.hash(crypto.deriveKey(masterPassword, salt).getEncoded());
            try {
                return ConstantTime.equals(candidate, verifier);
            } finally {
                Arrays.fill(candidate, (byte) 0);
            }
        } catch (GeneralSecurityException e) {
            return false;
        }
    }

    public byte[] salt() {
        return salt.clone();
    }

    public byte[] verifierValue() {
        return verifier.clone();
    }
}
