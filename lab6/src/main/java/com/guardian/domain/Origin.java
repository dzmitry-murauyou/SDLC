package com.guardian.domain;

import java.util.Locale;
import java.util.Objects;

/**
 * Источник записи: схема, имя хоста и эффективный порт.
 *
 * <p>Сравнение источников выполняется точно (REQ-SEC-005): поддомены, другие порты,
 * схемы и неоднозначные адреса не считаются совпадением.</p>
 */
public final class Origin {

    private final String scheme;
    private final String host;
    private final int port;

    public Origin(String scheme, String host, int port) {
        if (scheme == null || scheme.trim().isEmpty()) {
            throw new IllegalArgumentException("Схема источника обязательна");
        }
        if (host == null || host.trim().isEmpty()) {
            throw new IllegalArgumentException("Хост источника обязателен");
        }
        if (port <= 0 || port > 65535) {
            throw new IllegalArgumentException("Порт вне диапазона: " + port);
        }
        this.scheme = scheme.trim().toLowerCase(Locale.ROOT);
        this.host = host.trim().toLowerCase(Locale.ROOT);
        this.port = port;
    }

    /** Разбор адреса вида {@code https://example.org:8443/path}. */
    public static Origin parse(String url) {
        if (url == null) {
            throw new IllegalArgumentException("Адрес не задан");
        }
        String trimmed = url.trim();
        int schemeEnd = trimmed.indexOf("://");
        if (schemeEnd <= 0) {
            throw new IllegalArgumentException("Адрес без схемы: " + url);
        }
        String scheme = trimmed.substring(0, schemeEnd);
        String rest = trimmed.substring(schemeEnd + 3);
        int slash = rest.indexOf('/');
        String authority = slash >= 0 ? rest.substring(0, slash) : rest;
        if (authority.isEmpty() || authority.contains("@")) {
            throw new IllegalArgumentException("Неоднозначный адрес: " + url);
        }
        int colon = authority.lastIndexOf(':');
        String host = colon >= 0 ? authority.substring(0, colon) : authority;
        int port = colon >= 0 ? Integer.parseInt(authority.substring(colon + 1)) : defaultPort(scheme);
        return new Origin(scheme, host, port);
    }

    private static int defaultPort(String scheme) {
        String s = scheme.toLowerCase(Locale.ROOT);
        if ("https".equals(s)) {
            return 443;
        }
        if ("http".equals(s)) {
            return 80;
        }
        throw new IllegalArgumentException("Порт не указан для схемы " + scheme);
    }

    public String scheme() {
        return scheme;
    }

    public String host() {
        return host;
    }

    public int port() {
        return port;
    }

    /** Точное совпадение схемы, хоста и эффективного порта. */
    public boolean matches(Origin other) {
        return other != null
                && scheme.equals(other.scheme)
                && host.equals(other.host)
                && port == other.port;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Origin && matches((Origin) other);
    }

    @Override
    public int hashCode() {
        return Objects.hash(scheme, host, port);
    }

    @Override
    public String toString() {
        return scheme + "://" + host + ":" + port;
    }
}
