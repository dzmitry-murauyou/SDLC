package com.guardian.domain;

import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Хранилище Guardian: набор записей, категорий и состояние доступа.
 *
 * <p>Экземпляр создаётся только сервисом хранилища; добавление, удаление и поиск
 * выполняются через него (DES-CMP-001). Секреты записей затираются при блокировке.</p>
 */
public final class Vault {

    private final String id;
    private final Instant createdAt;
    private final Map<RecordId, VaultRecord> records = new LinkedHashMap<>();
    private final Map<String, Category> categories = new LinkedHashMap<>();
    private VaultState state = VaultState.LOCKED;

    public Vault(String id, Instant createdAt) {
        this.id = id;
        this.createdAt = createdAt == null ? Instant.now() : createdAt;
    }

    public String id() {
        return id;
    }

    public Instant createdAt() {
        return createdAt;
    }

    public VaultState state() {
        return state;
    }

    public void setState(VaultState state) {
        this.state = state;
    }

    public boolean isUnlocked() {
        return state == VaultState.UNLOCKED;
    }

    public void requireUnlocked() {
        if (!isUnlocked()) {
            throw new IllegalStateException("Хранилище заблокировано");
        }
    }

    public VaultRecord add(VaultRecord record) {
        requireUnlocked();
        if (records.containsKey(record.id())) {
            throw new IllegalArgumentException("Запись уже существует: " + record.id());
        }
        records.put(record.id(), record);
        if (record.category() != null) {
            categories.putIfAbsent(record.category().name(), record.category());
        }
        return record;
    }

    /**
     * Восстановление записи из расшифрованного снимка.
     *
     * <p>Не проверяет состояние: вызывается только при сборке модели из данных,
     * целостность которых подтверждена расшифрованием.</p>
     */
    public VaultRecord restore(VaultRecord record) {
        records.put(record.id(), record);
        if (record.category() != null) {
            categories.putIfAbsent(record.category().name(), record.category());
        }
        return record;
    }

    public VaultRecord remove(RecordId id) {
        requireUnlocked();
        VaultRecord removed = records.remove(id);
        if (removed != null) {
            removed.clearSecrets();
        }
        return removed;
    }

    public VaultRecord get(RecordId id) {
        requireUnlocked();
        VaultRecord record = records.get(id);
        if (record == null) {
            throw new IllegalArgumentException("Запись не найдена: " + id);
        }
        return record;
    }

    public List<VaultRecord> records() {
        return new ArrayList<>(records.values());
    }

    public int size() {
        return records.size();
    }

    /** Поиск только по несекретным полям (REQ-FUNC-003, REQ-SEC-006). */
    public List<RecordView> search(String query) {
        requireUnlocked();
        List<RecordView> result = new ArrayList<>();
        for (VaultRecord record : records.values()) {
            if (record.matchesQuery(query)) {
                result.add(record.view());
            }
        }
        return result;
    }

    public List<Category> categories() {
        return new ArrayList<>(categories.values());
    }

    public Category category(String name) {
        if (name == null) {
            return null;
        }
        return categories.computeIfAbsent(name.trim(), Category::new);
    }

    public void removeCategory(String name) {
        categories.remove(name);
    }

    /** Затирает секреты всех записей. */
    public void clearSecrets() {
        for (VaultRecord record : records.values()) {
            record.clearSecrets();
        }
    }
}
