// SPDX-License-Identifier: GPL-3.0-or-later
package dev.nxnative.android;

import java.util.ArrayList;
import java.util.List;

/**
 * What the map page of Ocarina of Time knows (OcarinaMapView), with no Android in it for its test (OcarinaMapJvmTest): where the player is and what an area holds, as the host says them
 * (dm/host/android/oot_map.c), where that is on a picture, and which of the game's pictures to ask for. The names of the game's pictures and how a dungeon's floors are named are from
 * Alpine 2.0.1021 (GPL-3.0-or-later; s2/android/NOTICE.md).
 */
final class OcarinaMap {
    private OcarinaMap() {}

    /** Gold Skulltula, Piece of Heart, Great Fairy, chest: in the order the page lists them */
    static final String KINDS = "SHFT";
    private static final String FOLDER = "UI/CustomTex/Map/", END = ".bntx.zs";

    /** Where the player is */
    static final class Live {
        boolean other;          // another version of the game: nothing is read
        String area = "";       // "": no save is loaded
        boolean placed, turned;
        float x, y, z, yaw;
        boolean same(Live o) { return o != null && other == o.other && area.equals(o.area) && placed == o.placed && turned == o.turned && Math.abs(x - o.x) < .02f && Math.abs(y - o.y) < .02f && Math.abs(z - o.z) < .02f && Math.abs(yaw - o.yaw) < .01f; }
    }
    /** null: nothing was said (no game yet) */
    static Live live(String s) {
        if (s == null || s.isEmpty()) return null;
        Live l = new Live();
        if (s.equals("other")) { l.other = true; return l; }
        if (s.equals("none")) return l;
        String[] w = s.split(" ");
        if (w.length != 7) return null;
        try {
            l.placed = w[1].equals("1"); l.x = Float.parseFloat(w[2]); l.y = Float.parseFloat(w[3]); l.z = Float.parseFloat(w[4]); l.turned = w[5].equals("1"); l.yaw = Float.parseFloat(w[6]);
        } catch (NumberFormatException e) { return null; }
        l.area = w[0];
        return l;
    }

    static final class Pin { char kind; float x, y, z; int floor, has; }   // floor: -1 outdoors. has: 1 the player has it, 0 not yet, -1 not known
    static final class Area {
        String name = "";
        float cx, cz, wide;     // what the picture shows: its middle, and the world across it (0: there is no map)
        int first, in;          // the floors' indices: 1F's, and the one with the way in
        float[] floors = {};    // each one's height, the lowest first
        final List<Pin> pins = new ArrayList<>();

        /** Where a place is across the picture and down it, 0 to 1; tall: the picture's height by its width */
        float u(float x) { return .5f + (x - cx) / wide; }
        float v(float z, float tall) { return .5f + (z - cz) / (wide * tall); }

        /** The floor the player stands on: the highest one that is not above them. -1: an area without floors */
        int floor(Live l) {
            if (floors.length == 0) return -1;
            if (l == null || !l.placed) return Math.min(in, floors.length - 1);
            int at = -1, low = 0;
            for (int i = 0; i < floors.length; i++) {
                if (floors[i] < floors[low]) low = i;
                if (floors[i] <= l.y + .5f && (at < 0 || floors[i] > floors[at])) at = i;
            }
            return at < 0 ? low : at;
        }
        /** As the game names a floor: 1F, 2F, B1 */
        String floorName(int i) { return i < 0 ? "" : i >= first ? i - first + 1 + "F" : "B" + (first - i); }

        /** {how many the player has, how many there are, how many of those the game says nothing of} */
        int[] count(char kind) {
            int[] n = new int[3];
            for (Pin p : pins) if (p.kind == kind) { n[1]++; if (p.has == 1) n[0]++; if (p.has < 0) n[2]++; }
            return n;
        }
        /** Everything the area holds is found, and the game says so of each */
        boolean done() { for (Pin p : pins) if (p.has != 1) return false; return !pins.isEmpty(); }
    }
    /** null: not an area of the game's maps */
    static Area area(String s) {
        if (s == null || !s.startsWith("MAP ")) return null;
        Area a = new Area(); List<Float> floors = new ArrayList<>();
        try {
            for (String line : s.split("\n")) {
                String[] w = line.split(" ");
                if (w[0].equals("MAP") && w.length == 8) { a.name = w[1]; a.cx = Float.parseFloat(w[2]); a.cz = Float.parseFloat(w[3]); a.wide = Float.parseFloat(w[4]); a.first = Integer.parseInt(w[5]); a.in = Integer.parseInt(w[6]); }
                else if (w[0].equals("FL") && w.length == 2) floors.add(Float.parseFloat(w[1]));
                else if (w[0].equals("P") && w.length == 7 && w[1].length() == 1) {
                    Pin p = new Pin(); p.kind = w[1].charAt(0); p.x = Float.parseFloat(w[2]); p.y = Float.parseFloat(w[3]); p.z = Float.parseFloat(w[4]); p.floor = Integer.parseInt(w[5]); p.has = Integer.parseInt(w[6]);
                    a.pins.add(p);
                }
            }
        } catch (NumberFormatException e) { return null; }
        if (a.name.isEmpty()) return null;
        a.floors = new float[floors.size()];
        for (int i = 0; i < a.floors.length; i++) a.floors[i] = floors.get(i);
        return a;
    }

    /** The game's pictures of an area, or of one floor of a dungeon, in the order to try them. A floor can have one for each water level (_Lv1) and for before and after something changes (_State00) */
    static List<String> pictures(Area a, int floor) {
        List<String> o = new ArrayList<>();
        if (floor < 0) { for (String era : new String[]{"", "_Child", "_Adult"}) o.add(FOLDER + "Field/" + a.name + era + "_00" + END); return o; }
        for (String level : new String[]{"", "_Lv1", "_Lv2", "_Lv3"}) for (String state : new String[]{"", "_State00", "_State01", "_State02", "_State03"})
            o.add(FOLDER + "Dungeon/" + a.name + "_" + a.floorName(floor) + level + state + "_Main" + END);
        return o;
    }

    /** An area's name to read: "Graveyard/Graveyard_Adult" is Graveyard, HountedWasteland is Haunted Wasteland */
    static String title(String area) {
        String s = area.substring(area.lastIndexOf('/') + 1).replaceAll("_(Adult|Child)$", "").replace("Hounted", "Haunted").replace('_', ' ');
        return s.replaceAll("(?<=[a-z0-9])(?=[A-Z])", " ").replace(" The ", " the ").replace(" Of ", " of ").trim();
    }

    /** How far to turn an arrow that points up so that it looks the player's way, in degrees: yaw 0 looks down the map (+Z), a quarter turn looks right (+X) */
    static float turn(float yaw) { return 180 - (float) Math.toDegrees(yaw); }
}
