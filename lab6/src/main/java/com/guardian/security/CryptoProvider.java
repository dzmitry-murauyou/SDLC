package com.guardian.security;

import java.security.GeneralSecurityException;
import javax.crypto.SecretKey;

/**
 * Граница криптографии (DES-CMP-001): единственная точка вызова проверенной библиотеки.
 *
 * <p>Конкретные алгоритмы и параметры — предмет ADR-0002 и не «зашиты» в интерфейс.</p>
 */
public interface CryptoProvider {

    byte[] encrypt(byte[] plain, SecretKey key) throws GeneralSecurityException;

    byte[] decrypt(byte[] cipher, SecretKey key) throws GeneralSecurityException;

    /** KDF: мастер-пароль + соль -> ключ шифрования (REQ-SEC-002). */
    SecretKey deriveKey(char[] masterPassword, byte[] salt) throws GeneralSecurityException;

    byte[] randomBytes(int length);

    byte[] hash(byte[] data) throws GeneralSecurityException;
}
