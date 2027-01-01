package dev.nxnative.android;

/** 3DECKER-NX: ShortcutKeys (every console's home-screen shortcut: its key, its record, one game at a time) on a plain JVM */
public final class ShortcutKeysJvmTest {
    private static void eq(Object want, Object got) {
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError("want " + want + ", got " + got);
    }

    public static void main(String[] args) {
        // Switch and Switch 2: the title ID, upper case; the id the game's own page pins
        eq("s1-0100000000010000", ShortcutKeys.switchKey("0100000000010000"));
        eq("s1-01006F8002326000", ShortcutKeys.switchKey(" 01006f8002326000 "));
        eq(null, ShortcutKeys.switchKey("0100"));
        eq(null, ShortcutKeys.switchKey(null));
        eq("s2-0400341027E14000", ShortcutKeys.switch2Key("0400341027e14000"));
        eq("switch", ShortcutKeys.console("s1-0100000000010000"));
        eq("switch2", ShortcutKeys.console("s2-0400341027E14000"));
        eq("0400341027E14000", ShortcutKeys.titleIdOf("s2-0400341027e14000"));
        eq("game-0100000000010000", ShortcutKeys.shortcutId("s1-0100000000010000"));
        eq("game-0400341027E14000", ShortcutKeys.shortcutId("s2-0400341027E14000"));
        // the other consoles: console and 16 hex digits, the same for the same place, never the place itself
        String place = "content://com.android.externalstorage.documents/tree/primary%3AGames/document/primary%3AGames%2FZelda.rvz";
        String k = ShortcutKeys.otherKey("gc", place);
        eq(true, k.matches("gc-[0-9a-f]{16}"));
        eq(k, ShortcutKeys.otherKey("gc", place));
        eq(false, k.equals(ShortcutKeys.otherKey("wiiu", place)));
        eq(false, k.equals(ShortcutKeys.otherKey("gc", place + "x")));
        eq(false, k.contains("Zelda"));
        eq("gc", ShortcutKeys.console(k));
        eq(null, ShortcutKeys.titleIdOf(k));
        eq("game-" + k, ShortcutKeys.shortcutId(k));
        eq("3ds", ShortcutKeys.console(ShortcutKeys.otherKey("3ds", "/storage/emulated/0/3ds/a.3ds")));
        eq("gba", ShortcutKeys.console(ShortcutKeys.otherKey("gba", "x")));
        eq(null, ShortcutKeys.otherKey("switch", "x"));
        eq(null, ShortcutKeys.otherKey("gc", ""));
        eq(null, ShortcutKeys.otherKey("atari", "x"));
        // keys of no known shape
        for (String bad : new String[] {null, "", "gc", "gc-", "gc-1234", "gc-0123456789ABCDEF", "atari-0123456789abcdef", "s1-0100", "s3-0100000000010000", "/storage/x"})
            eq(null, ShortcutKeys.console(bad));
        // a record survives tabs, line breaks, backslashes and missing fields
        ShortcutKeys.Record r = new ShortcutKeys.Record("3ds", "/a\tb\\c\nd", "Name: \"x\"", null, "GBA", "{\"title\":\"t\\n\"}");
        ShortcutKeys.Record back = ShortcutKeys.decode(ShortcutKeys.encode(r));
        eq(r.console, back.console);
        eq(r.place, back.place);
        eq(r.name, back.name);
        eq(null, back.file);
        eq(r.sub, back.sub);
        eq(r.azahar, back.azahar);
        eq(null, ShortcutKeys.decode(null));
        eq(null, ShortcutKeys.decode("gc\tx"));
        eq(null, ShortcutKeys.decode(ShortcutKeys.encode(new ShortcutKeys.Record("switch", "x", "n", null, null, null))));
        eq(null, ShortcutKeys.decode(ShortcutKeys.encode(new ShortcutKeys.Record("gc", "", "n", null, null, null))));
        // game screens and their processes
        eq("switch", ShortcutKeys.consoleOfScreen("dev.nxnative.android.GameActivity"));
        eq("switch2", ShortcutKeys.consoleOfScreen("dev.nxnative.android.s2.GameActivity"));
        eq("gc", ShortcutKeys.consoleOfScreen("org.dolphinemu.dolphinemu.activities.EmulationActivity"));
        eq("wiiu", ShortcutKeys.consoleOfScreen("info.cemu.cemu.emulation.EmulationActivity"));
        eq("3ds", ShortcutKeys.consoleOfScreen("org.citra.citra_emu.activities.EmulationActivity"));
        eq("gba", ShortcutKeys.consoleOfScreen("dev.nxnative.android.GbaActivity"));
        eq(null, ShortcutKeys.consoleOfScreen("dev.nxnative.android.MainActivity"));
        eq(null, ShortcutKeys.consoleOfScreen(null));
        eq(":game", ShortcutKeys.processOf("switch"));
        eq(":game_s2", ShortcutKeys.processOf("switch2"));
        eq(":retro", ShortcutKeys.processOf("gba"));
        eq(":retro", ShortcutKeys.processOf("nds"));   // Nintendo DS games run on the Game Boy's screen
        eq(":n64", ShortcutKeys.processOf("n64"));
        for (String con : new String[] {"nes", "snes", "sega", "ps1", "psp", "dc", "ws", "ngp", "lynx", "pce", "ps2", "saturn", "x360"}) {   // 3DECKER-NX: on the Game Boy's screen too
            eq(":retro", ShortcutKeys.processOf(con));
            eq(con, ShortcutKeys.console(ShortcutKeys.otherKey(con, "x")));
            eq(ShortcutKeys.Act.BACK, ShortcutKeys.decide(con, "gba", true));
            eq(ShortcutKeys.Act.BUSY, ShortcutKeys.decide(con, "gba", false));
        }
        eq("n64", ShortcutKeys.consoleOfScreen("dev.nxnative.android.N64Activity"));
        eq("nds", ShortcutKeys.console(ShortcutKeys.otherKey("nds", "x")));
        eq("n64", ShortcutKeys.console(ShortcutKeys.otherKey("n64", "x")));
        // one game at a time
        eq(ShortcutKeys.Act.START, ShortcutKeys.decide("gc", null, false));
        eq(ShortcutKeys.Act.START, ShortcutKeys.decide("switch", "switch", false));
        eq(ShortcutKeys.Act.START, ShortcutKeys.decide("switch2", "switch2", false));
        eq(ShortcutKeys.Act.BUSY, ShortcutKeys.decide("switch", "switch2", false));
        eq(ShortcutKeys.Act.BUSY, ShortcutKeys.decide("switch2", "gc", false));
        eq(ShortcutKeys.Act.BACK, ShortcutKeys.decide("gc", "gc", true));
        eq(ShortcutKeys.Act.BUSY, ShortcutKeys.decide("gc", "gc", false));
        eq(ShortcutKeys.Act.BUSY, ShortcutKeys.decide("gba", "gc", true));
        eq(ShortcutKeys.Act.BACK, ShortcutKeys.decide("nds", "gba", true));   // the DS game that runs on the Game Boy's screen
        eq(ShortcutKeys.Act.BUSY, ShortcutKeys.decide("nds", "gba", false));
        eq(ShortcutKeys.Act.BUSY, ShortcutKeys.decide("n64", "gba", true));
        System.out.println("ok");
    }
}
