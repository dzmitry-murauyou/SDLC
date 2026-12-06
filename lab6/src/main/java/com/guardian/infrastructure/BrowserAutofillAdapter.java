package com.guardian.infrastructure;

/** Адаптер передачи выбранных полей в утверждённый браузер Windows. */
public final class BrowserAutofillAdapter implements com.guardian.application.AutofillTransport {

    private String lastLogin;
    private int delivered;

    @Override
    public void send(String login, char[] password) {
        this.lastLogin = login;
        this.delivered++;
    }

    public String lastLogin() {
        return lastLogin;
    }

    public int deliveredCount() {
        return delivered;
    }
}
