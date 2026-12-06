package com.guardian.application;

import com.guardian.domain.Origin;
import com.guardian.domain.Secret;

/** Данные для создания или изменения записи (UI передаёт черновик сервису). */
public final class RecordDraft {

    private final String title;
    private String login;
    private Secret password;
    private Origin origin;
    private String category;
    private Secret noteText;
    private String network;
    private Secret walletSecret;
    private com.guardian.domain.TotpSecret totp;

    public RecordDraft(String title) {
        this.title = title;
    }

    public static RecordDraft of(String title, String login, String password, String url) {
        RecordDraft draft = new RecordDraft(title);
        draft.login = login;
        draft.password = Secret.of(password);
        draft.origin = url == null ? null : Origin.parse(url);
        return draft;
    }

    public RecordDraft withCategory(String category) {
        this.category = category;
        return this;
    }

    public RecordDraft withExtraNote(Secret text) {
        this.noteText = text;
        return this;
    }

    public RecordDraft withTotp(com.guardian.domain.TotpSecret totp) {
        this.totp = totp;
        return this;
    }

    public com.guardian.domain.TotpSecret totp() {
        return totp;
    }

    public RecordDraft withWallet(String network, Secret secret) {
        this.network = network;
        this.walletSecret = secret;
        return this;
    }

    public String title() {
        return title;
    }

    public String login() {
        return login;
    }

    public Secret password() {
        return password;
    }

    public Origin origin() {
        return origin;
    }

    public String category() {
        return category;
    }

    public Secret noteText() {
        return noteText;
    }

    public String network() {
        return network;
    }

    public Secret walletSecret() {
        return walletSecret;
    }
}
