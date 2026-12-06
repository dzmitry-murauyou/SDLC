package com.guardian.domain;

/** Защищённая заметка (REQ-FUNC-005). */
public final class Note extends VaultRecord {

    Note(RecordId id, String title) {
        super(id, RecordKind.NOTE, title);
    }

    public Secret text() {
        return noteText();
    }

    @Override
    public RecordView masked() {
        return view();
    }

    public void setText(Secret text) {
        setNoteTextInternal(text);
    }
}
