package dev.nxnative.android;

import android.app.Activity;
import android.content.Intent;

/**
 * 3DECKER: GameCube and Wii, Dolphin 2609b (GPL-2.0-or-later, android/gclib) inside this app, in its own process :gc (Dolphin's manifest there). An APK built
 * without it (no android/gclib/dolphin-gc.aar) has no such classes: present() asks by name, so this side compiles either way.
 */
final class Gc {
    private static final String MAIN = "org.dolphinemu.dolphinemu.ui.main.MainActivity";
    private Gc() {}

    static boolean present() {
        return BuildConfig.NX_GC && Pieces.has("libmain.so");
    }

    /**
     * 3DECKER-NX: Dolphin's own RetroAchievements page (Settings › Config › Achievements): turning them on, logging in (Dolphin's LoginDialog: the password
     * goes to RetroAchievements once, only the name and a token are kept, in Dolphin's RetroAchievements.ini), hardcore. Asked by name: the MenuTag enum is Dolphin's.
     * False when this APK has no Dolphin or the page could not be opened
     */
    @SuppressWarnings({"unchecked", "rawtypes"})
    static boolean openAchievements(Activity from) {
        if (!present()) return false;
        try {
            Class tag = Class.forName("org.dolphinemu.dolphinemu.features.settings.ui.MenuTag");
            Object v = Enum.valueOf(tag, "CONFIG_ACHIEVEMENTS");
            from.startActivity(new Intent().setClassName(from, "org.dolphinemu.dolphinemu.features.settings.ui.SettingsActivity")
                    .putExtra("menu_tag", (java.io.Serializable) v).putExtra("is_wii", true));
            return true;
        } catch (ReflectiveOperationException | RuntimeException e) {
            android.util.Log.w(dev.peanuts.LogTags.APP, "Dolphin's achievements page: " + e);
            return false;
        }
    }

    /** The RetroAchievements state Dolphin keeps (its RetroAchievements.ini): null when off, else the user name ("" before a login) and hardcore */
    static String[] achievements(android.content.Context c) {
        java.io.File ext = c.getExternalFilesDir(null);
        if (ext == null) return null;
        java.util.Map<String, String> m = new java.util.HashMap<>();
        try {
            for (String l : java.nio.file.Files.readAllLines(new java.io.File(ext, "dolphin/Config/RetroAchievements.ini").toPath(), java.nio.charset.StandardCharsets.UTF_8)) {
                int eq = l.indexOf('=');
                if (eq > 0) m.put(l.substring(0, eq).trim(), l.substring(eq + 1).trim());
            }
        } catch (java.io.IOException | RuntimeException e) { return null; }
        if (!"True".equalsIgnoreCase(m.get("Enabled"))) return null;
        boolean token = m.get("ApiToken") != null && !m.get("ApiToken").isEmpty();
        return new String[] { token ? m.getOrDefault("Username", "") : "", String.valueOf("True".equalsIgnoreCase(m.get("HardcoreEnabled"))) };
    }

    /** 3DECKER-NX: Dolphin's own Settings (MenuTag SETTINGS, as its game list's Settings button), for Home's Consoles sheet; false when it could not be opened */
    @SuppressWarnings({"unchecked", "rawtypes"})
    static boolean openSettings(Activity from) {
        if (!present()) return false;
        try {
            Class tag = Class.forName("org.dolphinemu.dolphinemu.features.settings.ui.MenuTag");
            Object v = Enum.valueOf(tag, "SETTINGS");
            from.startActivity(new Intent().setClassName(from, "org.dolphinemu.dolphinemu.features.settings.ui.SettingsActivity")
                    .putExtra("menu_tag", (java.io.Serializable) v).putExtra("is_wii", true));
            return true;
        } catch (ReflectiveOperationException | RuntimeException e) {
            android.util.Log.w(dev.peanuts.LogTags.APP, "Dolphin's settings: " + e);
            return false;
        }
    }

    /** Dolphin's game list (its own screen, in the process :gc, started there by its ThreeDeckerInit) */
    static void open(Activity from) {
        from.startActivity(new Intent().setClassName(from, MAIN));
    }
}
