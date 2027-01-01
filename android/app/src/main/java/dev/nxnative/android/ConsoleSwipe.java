package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Set;

/**
 * 3DECKER-NX: All consoles' order of consoles (Console order) and the stops a sideways swipe moves through (AllGamesActivity). Pure, for the JVM test
 * (dm/tools/tests/test_android_console_swipe.py): the keys are AllGamesActivity's and OtherGames' own (the test checks they match).
 */
final class ConsoleSwipe {
    private ConsoleSwipe() {}

    static final String FAVORITES = "favorites";
    /** Every console's key, in the default order: Switch 1, Switch 2, GameCube / Wii, Wii U, 3DS, Game Boy, Nintendo DS, Nintendo 64 (a prototype, N64.present), NES, Super Nintendo, Sega, PlayStation, PSP, Dreamcast, WonderSwan, Neo Geo Pocket, Atari Lynx, PC Engine, PlayStation 2, Saturn and Xbox 360 (off, Ps2.present, Saturn.present, X360.present) */
    static final String[] DEFAULT_ORDER = {"switch", "switch2", "gc", "wiiu", "3ds", "gba", "nds", "n64", "nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"};

    /** The order kept ("switch,gc,…"): its known keys first, as kept, then any console it lacks in the default order */
    static List<String> order(String kept) {
        List<String> out = new ArrayList<>();
        if (kept != null) for (String k : kept.split(",")) {
            k = k.trim();
            if (!out.contains(k) && Arrays.asList(DEFAULT_ORDER).contains(k)) out.add(k);
        }
        for (String k : DEFAULT_ORDER) if (!out.contains(k)) out.add(k);
        return out;
    }

    /** The swipe's stops: All (null), Favorites when there are any, then each console that has games, in the player's order */
    static List<String> stops(List<String> order, Set<String> withGames, boolean favorites) {
        List<String> out = new ArrayList<>();
        out.add(null);
        if (favorites) out.add(FAVORITES);
        for (String k : order) if (withGames.contains(k)) out.add(k);
        return out;
    }

    /** The index of the stop a swipe moves to: step +1 (the next) or -1 (the one before) from the current one; -1 when there is none that way */
    static int next(List<String> stops, String current, int step) {
        int i = stops.indexOf(current);
        if (i < 0) i = 0;
        int j = i + step;
        return j < 0 || j >= stops.size() ? -1 : j;
    }

    /** The order after moving the console at index at by dir (-1 up, +1 down) among those this APK has (mine); the ones it lacks keep their place after them */
    static List<String> moved(List<String> mine, List<String> all, int at, int dir) {
        List<String> m = new ArrayList<>(mine);
        if (at + dir >= 0 && at + dir < m.size()) java.util.Collections.swap(m, at, at + dir);
        for (String k : all) if (!m.contains(k)) m.add(k);
        return m;
    }
}
