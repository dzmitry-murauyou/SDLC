package com.guardian.domain;

/** Состояние жизненного цикла доступа к хранилищу (DES-DYN-STATE-001). */
public enum VaultState {
    NOT_CREATED,
    SETUP_PENDING,
    LOCKED,
    AUTHENTICATING,
    UNLOCKED,
    LOCKING
}
