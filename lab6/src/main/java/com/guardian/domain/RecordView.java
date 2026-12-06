package com.guardian.domain;

/** Представление записи для списков и поиска: без секретных полей. */
public final class RecordView {

    private final RecordId id;
    private final RecordKind kind;
    private final String title;
    private final String login;
    private final String source;
    private final String category;
    private final boolean hasTotp;
    private final boolean hasWalletSecret;

    public RecordView(RecordId id, RecordKind kind, String title, String login, String source,
                      String category, boolean hasTotp, boolean hasWalletSecret) {
        this.id = id;
        this.kind = kind;
        this.title = title;
        this.login = login;
        this.source = source;
        this.category = category;
        this.hasTotp = hasTotp;
        this.hasWalletSecret = hasWalletSecret;
    }

    public RecordId id() {
        return id;
    }

    public RecordKind kind() {
        return kind;
    }

    public String title() {
        return title;
    }

    public String login() {
        return login;
    }

    public String source() {
        return source;
    }

    public String category() {
        return category;
    }

    public boolean hasTotp() {
        return hasTotp;
    }

    public boolean hasWalletSecret() {
        return hasWalletSecret;
    }

    @Override
    public String toString() {
        return title + " (" + kind + ") -> " + (source == null ? "—" : source);
    }
}
