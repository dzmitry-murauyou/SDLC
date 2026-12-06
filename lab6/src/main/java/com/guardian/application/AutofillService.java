package com.guardian.application;

import com.guardian.domain.Origin;
import com.guardian.domain.RecordId;
import com.guardian.domain.VaultRecord;
import java.util.Objects;

/**
 * Безопасное автозаполнение (REQ-FUNC-006, REQ-SEC-005).
 *
 * <p>Передача возможна только для явно выбранной записи и только при точном совпадении
 * источника; после перенаправления проверка выполняется повторно.</p>
 */
public final class AutofillService {

    private final VaultService vaultService;
    private final AutofillTransport adapter;

    public AutofillService(VaultService vaultService, AutofillTransport adapter) {
        this.vaultService = Objects.requireNonNull(vaultService, "vaultService");
        this.adapter = Objects.requireNonNull(adapter, "adapter");
    }

    /** Проверка источника по правилам REQ-SEC-005. */
    public boolean checkOrigin(Origin recordSource, Origin target) {
        return recordSource != null && recordSource.matches(target);
    }

    /**
     * Передаёт выбранные поля адаптеру, если источник совпал.
     *
     * @throws SecurityException если источник не совпал
     */
    public void fill(RecordId id, Origin target) {
        VaultRecord record = vaultService.record(id);
        if (!checkOrigin(record.source(), target)) {
            throw new SecurityException("Источник не совпадает с сохранённым: " + target);
        }
        adapter.send(record.login(), record.password() == null ? new char[0] : record.password().reveal());
    }
}
