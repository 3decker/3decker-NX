package dev.peanuts.ui;

import java.util.function.UnaryOperator;

/**
 * 3DECKER-NX: what the search of a game's page (GamePage) finds a row by, and what it says of it. The match and the order are SettingsSearch's, as in
 * Settings. Plain Java, no Android: peanuts/tests/test_settings_search.py runs GameRowSearchJvmTest on it.
 */
public final class GameRowSearch {
    private GameRowSearch() {}

    /** Whether a row is offered: it shows, and its switch, if it has one (on: null without one), can be used. One that another option turned on counts */
    public static boolean offered(boolean visible, Boolean on, boolean enabled) { return visible && (on == null || enabled || on); }

    /** What the row does: the game page's help, else Settings' for a row both have; null when neither knows it */
    public static String help(String title) {
        String h = GameHelp.of(title);
        if (h != null) return h;
        SettingsHelp.Help s = title == null ? null : SettingsHelp.of(title.trim());
        return s == null ? null : s.text;
    }

    /** The text a row is found by: its title, area, group and help, each in English and in the app's language (lang), and the words it shows now */
    public static String text(String title, String area, String group, String help, String shown, UnaryOperator<String> lang) {
        StringBuilder b = new StringBuilder();
        for (String s : new String[] {title, area, group, GameAreas.kind(title, group), help}) if (s != null && !s.isEmpty()) b.append(s).append(' ').append(lang.apply(s)).append(' ');
        return shown == null ? b.toString() : b.append(shown).toString();
    }

    /** Where a row is, in the app's language: "Graphics, Speed"; the area alone when the group says no more; null for an area itself */
    public static String where(String title, String area, String group, UnaryOperator<String> lang) {
        boolean named = group != null && !group.isEmpty() && !group.equals(area) && !group.equals(GameAreas.MORE);
        if (area == null || !named && area.equals(title)) return null;
        return named ? lang.apply(area) + ", " + lang.apply(group) : lang.apply(area);
    }
}
