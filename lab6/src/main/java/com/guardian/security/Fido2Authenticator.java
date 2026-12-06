package com.guardian.security;

/** Адаптер второго фактора: USB-ключ FIDO2/WebAuthn (REQ-FUNC-010). */
public interface Fido2Authenticator {

    Assertion requestAssertion(byte[] challenge);

    boolean isRegistered(String keyId);

    String registerCredential(String label);
}
