package com.guardian.security;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Учебный адаптер FIDO2: имитирует USB-ключ с зарегистрированными учётными данными.
 *
 * <p>Регистрация хранится в самом ключе (а не в процессе приложения), поэтому после
 * перезапуска Guardian тот же ключ продолжает работать. В продуктовой версии адаптер
 * заменяется реализацией поверх CTAP2 без изменения контракта {@link Fido2Authenticator}.</p>
 */
public final class InMemoryFido2Authenticator implements Fido2Authenticator {

    /** Реестр «физических» ключей: имя устройства -> зарегистрированные учётные данные. */
    private static final Map<String, Set<String>> DEVICES = new ConcurrentHashMap<>();

    private final String device;
    private boolean present = true;
    private int counter;

    public InMemoryFido2Authenticator() {
        this("usb-key-1");
    }

    public InMemoryFido2Authenticator(String device) {
        this.device = device;
        DEVICES.computeIfAbsent(device, d -> java.util.Collections.synchronizedSet(new LinkedHashSet<>()));
    }

    @Override
    public Assertion requestAssertion(byte[] challenge) {
        Set<String> registered = DEVICES.get(device);
        if (!present || registered == null || registered.isEmpty()) {
            return Assertion.absent();
        }
        String keyId = registered.iterator().next();
        byte[] signature = (keyId + ":" + counter++ + ":" + new String(challenge, StandardCharsets.UTF_8))
                .getBytes(StandardCharsets.UTF_8);
        return new Assertion(keyId, signature, true);
    }

    @Override
    public boolean isRegistered(String keyId) {
        Set<String> registered = DEVICES.get(device);
        return keyId != null && registered != null && registered.contains(keyId);
    }

    @Override
    public String registerCredential(String label) {
        String keyId = "fido2:" + (label == null || label.trim().isEmpty() ? "key" : label.trim());
        DEVICES.get(device).add(keyId);
        return keyId;
    }

    public void plug() {
        present = true;
    }

    public void unplug() {
        present = false;
    }

    public String device() {
        return device;
    }
}
