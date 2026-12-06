package com.guardian.domain;

/** Снимок хранилища для сохранения (без открытых ключей шифрования). */
public final class VaultSnapshot {

    private final String vaultId;
    private final byte[] payload;

    public VaultSnapshot(String vaultId, byte[] payload) {
        this.vaultId = vaultId;
        this.payload = payload.clone();
    }

    public String vaultId() {
        return vaultId;
    }

    public byte[] payload() {
        return payload.clone();
    }

    public int size() {
        return payload.length;
    }

    @Override
    public String toString() {
        return "VaultSnapshot[" + vaultId + ", " + payload.length + " bytes]";
    }
}
