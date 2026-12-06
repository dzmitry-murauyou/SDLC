package com.guardian.security;

/** Ответ USB-ключа FIDO2/WebAuthn на запрос проверки. */
public final class Assertion {

    private final String keyId;
    private final byte[] signature;
    private final boolean userVerified;

    public Assertion(String keyId, byte[] signature, boolean userVerified) {
        this.keyId = keyId;
        this.signature = signature.clone();
        this.userVerified = userVerified;
    }

    public static Assertion absent() {
        return new Assertion(null, new byte[0], false);
    }

    public String keyId() {
        return keyId;
    }

    public byte[] signature() {
        return signature.clone();
    }

    public boolean userVerified() {
        return userVerified;
    }

    @Override
    public String toString() {
        return "Assertion[" + keyId + ", verified=" + userVerified + "]";
    }
}
