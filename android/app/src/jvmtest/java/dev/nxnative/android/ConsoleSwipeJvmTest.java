package dev.nxnative.android;

import java.util.Arrays;
import java.util.HashSet;
import java.util.List;

/** 3DECKER-NX: ConsoleSwipe (Console order, the swipe's stops) and GbaFiles (a Game Boy file's kind, a Nintendo DS file, a .zip's first entry, a save's name) on a plain JVM */
public final class ConsoleSwipeJvmTest {
    private static void eq(Object want, Object got) {
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want " + want + ", got " + got);
    }

    public static void main(String[] args) {
        // the order: kept keys first, unknown and repeated ones dropped, missing ones after in the default order
        eq(Arrays.asList("switch", "switch2", "gc", "wiiu", "3ds", "gba", "nds", "n64", "nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"), ConsoleSwipe.order(null));
        eq(Arrays.asList("gba", "3ds", "n64", "switch", "switch2", "gc", "wiiu", "nds", "nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"), ConsoleSwipe.order("gba,3ds,n64,gba,x"));
        eq(Arrays.asList("nds", "gba", "switch", "switch2", "gc", "wiiu", "3ds", "n64", "nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"), ConsoleSwipe.order("nds,gba"));
        // the stops: All, Favorites when any, then consoles with games in that order
        List<String> order = ConsoleSwipe.order("gba,switch");
        List<String> st = ConsoleSwipe.stops(order, new HashSet<>(Arrays.asList("switch", "gba", "wiiu")), true);
        eq(Arrays.asList(null, "favorites", "gba", "switch", "wiiu"), st);
        eq(Arrays.asList(null, "switch", "wiiu"), ConsoleSwipe.stops(ConsoleSwipe.order(null), new HashSet<>(Arrays.asList("switch", "wiiu")), false));
        // a step: next and before, none past the ends, a filter no longer there counts as All
        eq(1, ConsoleSwipe.next(st, null, 1));
        eq(-1, ConsoleSwipe.next(st, null, -1));
        eq(3, ConsoleSwipe.next(st, "gba", 1));
        eq(1, ConsoleSwipe.next(st, "gba", -1));
        eq(-1, ConsoleSwipe.next(st, "wiiu", 1));
        eq(1, ConsoleSwipe.next(st, "gc", 1));
        // moving a console: among the APK's own, the others after them
        List<String> all = ConsoleSwipe.order(null);
        List<String> mine = Arrays.asList("switch", "gc", "gba");
        eq(Arrays.asList("gc", "switch", "gba", "switch2", "wiiu", "3ds", "nds", "n64", "nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"), ConsoleSwipe.moved(mine, all, 1, -1));
        eq(Arrays.asList("switch", "gc", "gba", "switch2", "wiiu", "3ds", "nds", "n64", "nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"), ConsoleSwipe.moved(mine, all, 2, 1));
        // Game Boy files
        eq("GBA", GbaFiles.kind("Game (USA).GBA"));
        eq("GBC", GbaFiles.kind("a.gbc"));
        eq("GB", GbaFiles.kind("a.gb"));
        eq(null, GbaFiles.kind("a.gbx"));
        eq(null, GbaFiles.kind(null));
        byte[] h = new byte[64];
        h[0] = 'P'; h[1] = 'K'; h[2] = 3; h[3] = 4;
        byte[] name = "dir/Game.gbc".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        h[26] = (byte) name.length;
        System.arraycopy(name, 0, h, 30, name.length);
        eq("dir/Game.gbc", GbaFiles.zipFirstName(h, h.length));
        eq("GBC", GbaFiles.kind(GbaFiles.zipFirstName(h, h.length)));
        eq(null, GbaFiles.zipFirstName(h, 35));
        h[0] = 'X';
        eq(null, GbaFiles.zipFirstName(h, h.length));
        // Nintendo DS files: .nds only, never a Game Boy kind
        eq(true, GbaFiles.ndsGame("New Super Mario Bros. (USA).NDS"));
        eq(true, GbaFiles.ndsGame("dir/homebrew.nds"));
        eq(false, GbaFiles.ndsGame("a.dsi"));
        eq(false, GbaFiles.ndsGame("a.nds.zip"));
        eq(false, GbaFiles.ndsGame(null));
        eq(null, GbaFiles.kind("a.nds"));
        eq("Game (USA)", GbaFiles.saveName("Game (USA).nds"));
        eq("Pokemon - Emerald Version (USA, Europe)", GbaFiles.saveName("Pokemon - Emerald Version (USA, Europe).gba"));
        eq("a_b_c", GbaFiles.saveName("a/b:c.gb"));
        eq("game", GbaFiles.saveName(""));
        eq("game", GbaFiles.saveName(null));
        // Consoles to show
        java.util.Map<String, java.util.Set<String>> hid = ConsoleHide.parse("gc=?;psp=;nope=?;;x");
        eq("[gc, psp]", hid.keySet().toString());
        eq("gc=?;psp=", ConsoleHide.format(hid));
        eq(false, ConsoleHide.read(hid, "gc", java.util.Arrays.asList("a"), false));   // a folder that could not be read: not kept yet
        eq(true, ConsoleHide.read(hid, "gc", java.util.Arrays.asList("a", "b"), true));
        eq(true, hid.containsKey("gc"));
        hid = ConsoleHide.parse(ConsoleHide.format(hid));
        eq(false, ConsoleHide.read(hid, "gc", java.util.Arrays.asList("b"), true));   // one gone
        eq(false, ConsoleHide.read(hid, "gc", java.util.Arrays.asList(), true));   // the card out
        eq(false, ConsoleHide.read(hid, "gc", java.util.Arrays.asList("b", "a"), true));   // and back
        eq(false, ConsoleHide.read(hid, "nes", java.util.Arrays.asList("n"), true));   // not hidden
        eq(true, ConsoleHide.read(hid, "gc", java.util.Arrays.asList("a", "c"), true));   // a new game
        eq(false, hid.containsKey("gc"));
        eq(true, ConsoleHide.read(hid, "psp", java.util.Arrays.asList("p"), true));   // hidden with none: its first game
        eq("", ConsoleHide.format(hid));
        eq(0, ConsoleHide.parse(null).size());
        eq(true, ConsoleHide.may(java.util.Arrays.asList("gc", "nes"), java.util.Arrays.asList(), "gc"));
        eq(false, ConsoleHide.may(java.util.Arrays.asList("gc", "nes"), java.util.Arrays.asList("nes", "psp"), "gc"));   // the last one stays
        System.out.println("ok");
    }
}
