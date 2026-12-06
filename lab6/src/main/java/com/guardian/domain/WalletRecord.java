package com.guardian.domain;

/**
 * Запись криптокошелька: метаданные и предоставленный пользователем секрет
 * (seed-фраза или приватный ключ). Guardian не создаёт и не использует его для транзакций.
 */
public final class WalletRecord extends VaultRecord {

    WalletRecord(RecordId id, String title, String network) {
        super(id, RecordKind.WALLET, title);
        setNetworkInternal(network);
    }

    public Secret revealSecret() {
        return walletSecret();
    }

    public void setWalletSecret(Secret secret) {
        setWalletSecretInternal(secret);
    }

    public void clearSecret() {
        if (walletSecret() != null) {
            walletSecret().clear();
        }
    }
}
