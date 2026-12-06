package com.guardian.domain;

import java.util.Objects;
import java.util.UUID;

/** Идентификатор записи хранилища. */
public final class RecordId {

    private final String value;

    private RecordId(String value) {
        this.value = value;
    }

    public static RecordId random() {
        return new RecordId(UUID.randomUUID().toString());
    }

    public static RecordId of(String value) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("RecordId не может быть пустым");
        }
        return new RecordId(value.trim());
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof RecordId && value.equals(((RecordId) other).value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(value);
    }

    @Override
    public String toString() {
        return value;
    }
}
