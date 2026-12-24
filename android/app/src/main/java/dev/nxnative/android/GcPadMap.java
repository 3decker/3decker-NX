package dev.nxnative.android;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX: a connected controller's buttons for Dolphin's first GameCube port, as the text of its GCPadNew.ini. Dolphin on Android maps nothing by itself, so a controller
 * did nothing until the player set each button by hand. Written only while the port has no button of its own, or still has exactly what this class wrote for another
 * controller: a player's own mapping, and one the player cleared, stay. No Android classes (JVM test); GcPads reads the controller
 */
final class GcPadMap {
    private GcPadMap() {}

    static final String SECTION = "[GCPad1]";
    /** MotionEvent's axis numbers, which Dolphin's input names carry ("Axis 0+") */
    static final int X = 0, Y = 1, RX = 12, RY = 13, Z = 11, RZ = 14, HAT_X = 15, HAT_Y = 16, LTRIGGER = 17, RTRIGGER = 18, GAS = 22, BRAKE = 23;

    private static final String[] GROUPS = {"Buttons/", "Main Stick/", "C-Stick/", "D-Pad/", "Triggers/"};
    private static final List<String> TUNING = Arrays.asList("Calibration", "Center", "Dead Zone", "Gate Size", "Virtual Notches", "Threshold");
    private static final String COIN = "Triforce/Coin", SELECT = "`Select` | ", SHAKE = "pulse(`Android/0/Device Sensors:Accel Down` > 15, 0.1)";

    /** The port's lines for a controller: its Dolphin device ("Android/1/name") and the axes it has */
    static Map<String, String> lines(String device, Set<Integer> axes) {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("Device", device);
        for (String b : new String[] {"A", "B", "X", "Y"}) m.put("Buttons/" + b, "`Button " + b + "`");
        m.put("Buttons/Z", "`Button R1` | `Button L1`");
        m.put("Buttons/Start", "`Start`");
        stick(m, "Main Stick", X, Y);
        boolean zrz = axes.contains(Z) && axes.contains(RZ);   // most controllers' right stick; some older ones have it on RX and RY
        if (zrz || axes.contains(RX) && axes.contains(RY)) stick(m, "C-Stick", zrz ? Z : RX, zrz ? RZ : RY);
        trigger(m, "L", "`Button L2`", axes.contains(LTRIGGER) ? LTRIGGER : axes.contains(BRAKE) ? BRAKE : -1);
        trigger(m, "R", "`Button R2`", axes.contains(RTRIGGER) ? RTRIGGER : axes.contains(GAS) ? GAS : -1);
        boolean hat = axes.contains(HAT_X) && axes.contains(HAT_Y);
        String[] way = {"Up", "Down", "Left", "Right"}, on = {axis(HAT_Y, '-'), axis(HAT_Y, '+'), axis(HAT_X, '-'), axis(HAT_X, '+')};
        for (int i = 0; i < 4; i++) m.put("D-Pad/" + way[i], hat ? on[i] : "`" + way[i] + "`");
        return m;
    }

    private static String axis(int a, char sign) { return "`Axis " + a + sign + "`"; }

    private static void stick(Map<String, String> m, String name, int x, int y) {
        m.put(name + "/Up", axis(y, '-'));
        m.put(name + "/Down", axis(y, '+'));
        m.put(name + "/Left", axis(x, '-'));
        m.put(name + "/Right", axis(x, '+'));
        m.put(name + "/Calibration", "100.00");
        m.put(name + "/Dead Zone", "8.");
    }

    private static void trigger(Map<String, String> m, String name, String button, int axis) {
        m.put("Triggers/" + name, axis < 0 ? button : button + " | (" + axis(axis, '+') + " > 0.9)");   // a controller whose triggers are axes only has no button for them
        m.put("Triggers/" + name + "-Analog", axis < 0 ? button : axis(axis, '+'));
    }

    /** The port's own lines in the file, by name; empty when it has none */
    static Map<String, String> read(String ini) {
        Map<String, String> m = new LinkedHashMap<>();
        boolean in = false;
        for (String l : ini.split("\r?\n")) {
            String t = l.trim();
            if (t.startsWith("[")) { in = t.equalsIgnoreCase(SECTION); continue; }
            int eq = t.indexOf('=');
            if (in && eq > 0) m.put(t.substring(0, eq).trim(), t.substring(eq + 1).trim());
        }
        return m;
    }

    /** The lines that say what a button does: not the device, a stick's tuning, the rumble or the coin */
    private static Map<String, String> buttons(Map<String, String> port) {
        Map<String, String> m = new LinkedHashMap<>();
        for (Map.Entry<String, String> e : port.entrySet())
            for (String g : GROUPS)
                if (e.getKey().startsWith(g) && !e.getValue().isEmpty() && !TUNING.contains(e.getKey().substring(g.length()))) m.put(e.getKey(), e.getValue());
        return m;
    }

    /**
     * The file with the port set for this controller, or null when it stays as it is. last: what this class wrote before (kept), "" for never; it says a mapping is not
     * the player's own, and that an empty port was emptied by the player
     */
    static String apply(String ini, String last, Map<String, String> want) {
        Map<String, String> port = read(ini), before = read(last), now = buttons(port);
        boolean same = want.get("Device").equals(before.get("Device"));
        if (now.isEmpty() ? same : !now.equals(buttons(before)) || same) return null;
        Map<String, String> out = new LinkedHashMap<>(want);
        for (Map.Entry<String, String> e : port.entrySet())
            if (!out.containsKey(e.getKey()) && !now.containsKey(e.getKey())) out.put(e.getKey(), e.getValue());
        String coin = port.getOrDefault(COIN, SHAKE);
        out.put(COIN, coin.startsWith(SELECT) ? coin : coin.isEmpty() ? "`Select`" : SELECT + coin);
        out.putIfAbsent("Rumble/Motor", "`Android/0/Device Sensors:Motor 0`");
        List<String> rest = new ArrayList<>();
        boolean in = false;
        for (String l : ini.split("\r?\n")) {
            if (l.trim().startsWith("[")) in = l.trim().equalsIgnoreCase(SECTION);
            if (!in && !(rest.isEmpty() && l.isEmpty())) rest.add(l);
        }
        String others = String.join("\n", rest);
        return text(out) + (others.isEmpty() ? "" : others + "\n");
    }

    static String text(Map<String, String> port) {
        StringBuilder s = new StringBuilder(SECTION).append('\n');
        for (Map.Entry<String, String> e : port.entrySet()) s.append(e.getKey()).append(" = ").append(e.getValue()).append('\n');
        return s.toString();
    }
}
