package com.guardian.application;

import com.guardian.domain.RecordId;
import com.guardian.domain.RecordView;
import com.guardian.domain.VaultRecord;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.List;
import java.util.Objects;

/**
 * Сценарии работы с записями поверх {@link VaultService} (DES-CMP-001).
 *
 * <p>Сервис не хранит секреты: любое изменение проходит через доменную модель и
 * фиксируется атомарно (REQ-FUNC-002, REQ-REL-001).</p>
 */
public final class RecordService {

    private final VaultService vaultService;

    public RecordService(VaultService vaultService) {
        this.vaultService = Objects.requireNonNull(vaultService, "vaultService");
    }

    public RecordId create(RecordDraft draft) throws IOException, GeneralSecurityException {
        return vaultService.addRecord(draft);
    }

    public void update(RecordId id, RecordDraft draft)
            throws IOException, GeneralSecurityException {
        vaultService.updateRecord(id, draft);
    }

    public void delete(RecordId id) throws IOException, GeneralSecurityException {
        vaultService.deleteRecord(id);
    }

    public List<RecordView> list() {
        return vaultService.listRecords();
    }

    public List<RecordView> find(String query) {
        return vaultService.find(query);
    }

    public VaultRecord record(RecordId id) {
        return vaultService.record(id);
    }
}
