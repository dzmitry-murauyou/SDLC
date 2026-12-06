package com.guardian.application;

/**
 * Порт передачи полей в браузер («IAutofillTransport»).
 *
 * <p>Реализуется адаптером конкретного браузера; смена транспорта не затрагивает
 * проверку источника в {@link AutofillService} (REQ-PORT-001).</p>
 */
public interface AutofillTransport {

    void send(String login, char[] password);
}
