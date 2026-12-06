package com.guardian.domain;

import java.util.Objects;

/** Пользовательская категория записей (REQ-FUNC-003). */
public final class Category {

    private String name;
    private String color = "#6C7A89";

    public Category(String name) {
        rename(name);
    }

    public Category(String name, String color) {
        this(name);
        setColor(color);
    }

    /** Цвет метки категории в UI (HEX, #RRGGBB). */
    public String color() {
        return color;
    }

    public void setColor(String color) {
        if (color == null || !color.matches("#[0-9A-Fa-f]{6}")) {
            throw new IllegalArgumentException("Цвет должен быть в формате #RRGGBB: " + color);
        }
        this.color = color.toUpperCase(java.util.Locale.ROOT);
    }

    public String name() {
        return name;
    }

    public void rename(String newName) {
        if (newName == null || newName.trim().isEmpty()) {
            throw new IllegalArgumentException("Название категории не может быть пустым");
        }
        this.name = newName.trim();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Category && name.equalsIgnoreCase(((Category) other).name);
    }

    @Override
    public int hashCode() {
        return Objects.hash(name.toLowerCase(java.util.Locale.ROOT));
    }

    @Override
    public String toString() {
        return name;
    }
}
