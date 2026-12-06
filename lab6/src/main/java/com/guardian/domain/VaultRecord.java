package com.guardian.domain;

import java.util.Objects;

/**
 * Запись хранилища: обычные данные, заметка или данные криптокошелька.
 *
 * <p>Пароль, текст заметки и wallet-secret хранятся в {@link Secret}: не выводятся в
 * {@code toString()}, не участвуют в поиске и раскрываются только явным вызовом.</p>
 */
public class VaultRecord {

    private final RecordId id;
    private final RecordKind kind;
    private String title;
    private String login;
    private Origin source;
    private Category category;
    private Secret password;
    private Secret noteText;
    private TotpSecret totp;
    private String network;
    private Secret walletSecret;
    private final java.util.Map<String, String> extraFields = new java.util.LinkedHashMap<>();

    protected VaultRecord(RecordId id, RecordKind kind, String title) {
        this.id = Objects.requireNonNull(id, "id");
        this.kind = Objects.requireNonNull(kind, "kind");
        setTitle(title);
    }

    public static VaultRecord credential(RecordId id, String title) {
        return new VaultRecord(id, RecordKind.CREDENTIAL, title);
    }

    public static Note note(RecordId id, String title, Secret text) {
        Note n = new Note(id, title);
        n.setText(text);
        return n;
    }

    public static WalletRecord wallet(RecordId id, String title, String network, Secret walletSecret) {
        WalletRecord w = new WalletRecord(id, title, network);
        w.setWalletSecret(walletSecret);
        return w;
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

    public final void setTitle(String title) {
        if (title == null || title.trim().isEmpty()) {
            throw new IllegalArgumentException("Название записи обязательно");
        }
        this.title = title.trim();
    }

    public String login() {
        return login;
    }

    public void setLogin(String login) {
        this.login = login == null ? null : login.trim();
    }

    public Origin source() {
        return source;
    }

    public void setSource(Origin source) {
        this.source = source;
    }

    public Category category() {
        return category;
    }

    public void setCategory(Category category) {
        this.category = category;
    }

    public Secret password() {
        return password;
    }

    public void setPassword(Secret password) {
        this.password = password;
    }

    public Secret noteText() {
        return noteText;
    }

    protected void setNoteTextInternal(Secret noteText) {
        this.noteText = noteText;
    }

    public TotpSecret totp() {
        return totp;
    }

    public void setTotp(TotpSecret totp) {
        this.totp = totp;
    }

    public String network() {
        return network;
    }

    protected void setNetworkInternal(String network) {
        this.network = network;
    }

    public Secret walletSecret() {
        return walletSecret;
    }

    protected void setWalletSecretInternal(Secret walletSecret) {
        this.walletSecret = walletSecret;
    }

    public java.util.Map<String, String> extraFields() {
        return extraFields;
    }

    public void putExtraField(String key, String value) {
        if (key != null && !key.trim().isEmpty()) {
            extraFields.put(key.trim(), value);
        }
    }

    /** Поиск по несекретным полям: название, логин, категория, источник. */
    public boolean matchesQuery(String query) {
        if (query == null || query.trim().isEmpty()) {
            return true;
        }
        String q = query.trim().toLowerCase(java.util.Locale.ROOT);
        return contains(title, q)
                || contains(login, q)
                || contains(category == null ? null : category.name(), q)
                || contains(source == null ? null : source.host(), q)
                || contains(source == null ? null : source.toString(), q);
    }

    private static boolean contains(String value, String query) {
        return value != null && value.toLowerCase(java.util.Locale.ROOT).contains(query);
    }

    /** Представление без секретов: то же, что {@link #view()}, под именем из SDD. */
    public RecordView masked() {
        return view();
    }

    /** Представление без секретов — исключает утечку в списки и выдачу поиска. */
    public RecordView view() {
        return new RecordView(id, kind, title, login,
                source == null ? null : source.toString(),
                category == null ? null : category.name(),
                totp != null,
                walletSecret != null && !walletSecret.isEmpty());
    }

    /** Затирает все секретные поля (вызывается при блокировке). */
    public void clearSecrets() {
        if (password != null) {
            password.clear();
        }
        if (noteText != null) {
            noteText.clear();
        }
        if (walletSecret != null) {
            walletSecret.clear();
        }
        if (totp != null) {
            totp.clear();
        }
    }

    @Override
    public String toString() {
        return "VaultRecord[" + kind + " " + title + "]";
    }
}
