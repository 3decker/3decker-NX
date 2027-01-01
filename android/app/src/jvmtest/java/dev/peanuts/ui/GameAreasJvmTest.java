// PEANUTS: GameAreas on the JVM (peanuts/tests/test_game_page.py); prints "ok <n>" or throws
package dev.peanuts.ui;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class GameAreasJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    private static void yes(boolean b, String what) { n++; if (!b) throw new AssertionError(what); }

    public static void main(String[] a) {
        // the ten areas, in the tiles' order, each with its icon and its line (amiibo only shows for a game that uses amiibo)
        List<String> labels = new ArrayList<>();
        Set<String> icons = new HashSet<>();
        for (GameAreas.Area ar : GameAreas.ALL) {
            labels.add(ar.label);
            yes(ar.icon != null && !ar.icon.isEmpty(), ar.key + " has an icon");
            yes(icons.add(ar.icon), ar.key + "'s icon is its own");
            yes(ar.line != null && ar.line.endsWith("."), ar.key + " has a line");
            yes(!ar.line.contains("·") && !ar.line.contains("—") && !ar.line.contains("–"), ar.key + "'s line has no separator glyph or dash");
            eq(ar, GameAreas.area(ar.key));
        }
        eq("[Graphics, Mods & Cheats, Saves, Game options, Controls, amiibo, Companion, Build, Files, Help, 3decker-NX Online, Advanced]", labels);   // PEANUTS: the Build area (3DECKER-NX: rebrand)
        eq(null, GameAreas.area("nope"));

        // L1 / R1: round, among the areas the page has
        List<String> shown = Arrays.asList(GameAreas.GRAPHICS, GameAreas.MODS, GameAreas.SAVES, GameAreas.FILES);
        eq(GameAreas.MODS, GameAreas.step(shown, GameAreas.GRAPHICS, 1));
        eq(GameAreas.FILES, GameAreas.step(shown, GameAreas.GRAPHICS, -1));
        eq(GameAreas.GRAPHICS, GameAreas.step(shown, GameAreas.FILES, 1));
        eq(GameAreas.GRAPHICS, GameAreas.step(shown, GameAreas.HELP, 1));   // an area the page lacks: its first
        eq("x", GameAreas.step(new ArrayList<>(), "x", 1));

        // upstream's rows, by their titles, whatever heading they were built under
        eq("graphics/Most used/driver", GameAreas.place("GPU driver", "Speed", "🎮"));
        eq("graphics/Picture/upscale", GameAreas.place("Upscaler", "Picture", "🔍"));
        eq("graphics/Most used/scale", GameAreas.place("Resolution scale", "Picture", "🔍"));
        eq("graphics/Picture/docked", GameAreas.place("Console mode", null, "📺"));
        eq("graphics/Picture/display", GameAreas.place("Display", "Picture", "📺"));
        // 3DECKER-NX: the picture's, the speed's and the driver's rows are in their own group, not at the end under More; a try of the scale right after the scale
        for (String t : new String[] {"Picture touch-ups", "Distant textures", "CRT filter"}) eq("Picture", GameAreas.place(t, "Picture", "").group);
        for (String t : new String[] {"Battery saver", "When the phone gets hot", "Frame generation (experimental)"}) eq("Speed and heat", GameAreas.place(t, "Speed", "").group);
        eq("Most used", GameAreas.place("Turnip render mode", "Speed", "").group);
        eq("Controls", GameAreas.place("Invert motion", "Controls", "").group);
        eq(1, GameAreas.place("Try the scale in this game", null, null).order - GameAreas.place("Resolution scale", null, null).order);
        eq("graphics/Speed and heat/lock", GameAreas.place("Hold 60 fps", "Speed", "🎯"));
        eq("graphics/Speed and heat/frame-gen", GameAreas.place("Frame generation", "Speed", "✨"));   // on / off for this game (#893)
        eq("controls/Controls/aim", GameAreas.place("Motion sensitivity", "Controls", "🎯"));
        eq("controls/Controls/aim", GameAreas.place("Tilt with buttons", "Controls", "\u2696\ufe0f"));   // 3DECKER-NX
        eq("controls/Controls/touch-controls", GameAreas.place("On-screen controller", "Controls", "🎮"));
        eq("options/Game options/cartridge", GameAreas.place("Switch 2 Edition", null, "🎮"));
        eq("options/Game options/language", GameAreas.place("Game language", "Game options", "🌐"));
        eq("saves/Saves/save-up", GameAreas.place("Back up saves", null, "💾"));
        eq("saves/Saves/users", GameAreas.place("Copy to another user", null, ""));
        eq("build/Prepare/prism", GameAreas.place("Prepare again", "Pack", "🔁"));   // PEANUTS: upstream's Prepare rows in the Build area
        eq("build/Prepare/hourglass", GameAreas.place("Preparing", "Pack", "⏳"));
        eq("files/Pack/pack-out", GameAreas.place("Export pack…", "Pack", "📦"));
        eq("files/On this device/shortcut", GameAreas.place("Add to home screen", "More", "🏠"));
        eq("help/Help/clock", GameAreas.place("Played", "More", "⏱️"));
        eq("help/Help/share", GameAreas.place("Share log…", "More", "📨"));
        eq("advanced/Advanced/search", GameAreas.place("Advanced switches", "Advanced", "🛠️"));
        eq("advanced/Advanced/memory", GameAreas.place("RAM saver", "Advanced", "💾"));
        eq("companion/Companion/companion", GameAreas.place("Dual-screen companion", null, "🖥️"));   // PEANUTS: the row's title
        eq("companion/Companion/pack-in", GameAreas.place("Install from file", null, "📦"));
        eq("companion/Companion/screens-cover", GameAreas.place("Second screen", null, "📱"));

        // a profile's own switch: Game options, its icon by its emoji (GameSettings.optionIcon)
        eq("options/Game options/resolution", GameAreas.place("A game's own switch", "Game options", "🔭"));
        eq("options/Game options/memory", GameAreas.place("Bigger pool", "Game options", "🧠"));
        // a row the table does not know: the area of its heading, in More, its emoji kept
        eq("graphics/More/null", GameAreas.place("A new picture row", "Picture", "🖼️"));
        eq("advanced/More/null", GameAreas.place("A new tester row", "advanced", "🧪"));
        eq("files/More/null", GameAreas.place("A new pack row", "Pack", "📦"));
        eq("help/More/null", GameAreas.place("A new row", "More", "x"));
        eq("options/More/null", GameAreas.place("A row with no heading", null, null));

        // 3DECKER-NX: Graphics' options of 2.1.7, before its rows were put in another order (and before any was folded): every one is still there, once, and none is new
        String[] before = {"GPU driver", "Turnip render mode", "Resolution", "Window", "3D scene", "Console mode", "Resolution scale", "Try the scale in this game", "Upscaler", "Motion clarity", "Sharpness", "Temporal sharpness", "FSR sharpness",
                "Display", "Aspect ratio", "Picture touch-ups", "Distant textures", "CRT filter", "Frame rate cap", "Hold 60 fps", "Full game speed", "Dynamic resolution", "Frame generation", "Frame generation (experimental)", "Battery saver", "When the phone gets hot"};
        Set<String> now = new java.util.TreeSet<>();
        for (String t : GameAreas.titles()) {
            GameAreas.Place p = GameAreas.place(t, null, null);
            if (!p.area.equals(GameAreas.GRAPHICS)) continue;
            now.add(t);
            yes(GameAreas.groups(GameAreas.GRAPHICS).contains(p.group), t + " is in a group the page shows");
        }
        eq(new java.util.TreeSet<>(Arrays.asList(before)), now);
        List<String> most = new ArrayList<>();
        for (String t : before) if (GameAreas.place(t, null, null).group.equals(GameAreas.MOST_USED)) most.add(t);
        most.sort((x, y) -> GameAreas.place(x, null, null).order - GameAreas.place(y, null, null).order);
        eq("[Resolution, Window, 3D scene, Resolution scale, Try the scale in this game, Frame rate cap, GPU driver, Turnip render mode]", most);

        // two columns on an unfolded phone and a tablet, not on a phone on its side; without the game's panel where they would be too narrow
        eq("false true true true false", GameAreas.columns(360, 360) + " " + GameAreas.columns(673, 673) + " " + GameAreas.columns(841, 673) + " " + GameAreas.columns(1280, 800) + " " + GameAreas.columns(853, 480));
        eq("false true false false", GameAreas.alone(360, 360) + " " + GameAreas.alone(673, 673) + " " + GameAreas.alone(1280, 800) + " " + GameAreas.alone(853, 480));

        // every known row has an icon, and each title has its own (a few share a meaning: the sharpness rows, the two Share log titles)
        for (String t : GameAreas.titles()) yes(GameAreas.place(t, null, null).icon != null, t + " has an icon");

        // the groups of an area in their order, More last
        eq("[Most used, Picture, Speed and heat, More]", GameAreas.groups(GameAreas.GRAPHICS));
        eq("[Pack, On this device, More]", GameAreas.groups(GameAreas.FILES));
        eq("[Prepare, More]", GameAreas.groups(GameAreas.BUILD));   // PEANUTS: upstream's Prepare rows, in the Build area
        eq("[More]", GameAreas.groups(GameAreas.MODS));

        // icons that follow the value
        GameAreas.Place cm = GameAreas.place("Console mode", null, null);
        eq("docked", GameAreas.icon(cm, "Console mode", "Docked (default)", null));
        eq("console", GameAreas.icon(cm, "Console mode", "Handheld", null));
        eq("docked", GameAreas.icon(cm, "Console mode", "Something new", null));   // other words: the table's
        GameAreas.Place ss = GameAreas.place("Second screen", null, null);
        eq("screens-android", GameAreas.icon(ss, "Second screen", "Off: no second display found, the companion does not load", null));
        eq("screens-cover", GameAreas.icon(ss, "Second screen", "On: the companion shows on the second screen", null));
        eq(null, GameAreas.icon(null, "x", null, null));

        // the tiles' lines
        eq("Fit", GameAreas.shortValue("Fit (keep aspect)"));
        eq("As in Settings", GameAreas.shortValue("As in Settings: Custom (4 buttons moved)"));
        eq("Catalog not loaded", GameAreas.shortValue("Catalog not loaded. Check the connection."));
        eq("Never drops to 30", GameAreas.shortValue("Never drops to 30; less even under 60"));
        eq("Phone's language", GameAreas.shortValue("Phone's language · English (US)"));   // upstream's own separator is cut, not shown on a tile
        eq(null, GameAreas.shortValue("  "));
        eq(null, GameAreas.shortValue(null));
        yes(GameAreas.shortValue("A value that is far too long to fit on a tile at all").length() <= 28, "a long value is cut");
        eq("Recommended, SGSR 1, 30 fps", GameAreas.line("Recommended", null, "SGSR 1", "", "30 fps"));
        eq("German", GameAreas.line("German", "German"));
        eq("", GameAreas.line());

        System.out.println("ok " + n);
    }
}
