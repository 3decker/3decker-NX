package dev.peanuts.controllers;

/**
 * 3DECKER-NX: the lines of the Controllers page and of the Players window that are made from parts, each written as whole phrases the language tables have a row for (a {} row
 * takes names and numbers only, never a piece of English). Plain Java: PadTextJvmTest makes every line there is and looks each one up in all the tables. A new line made
 * from parts goes here, not beside its view.
 */
final class PadText {
    private PadText() { }

    // ---- Names ----

    /** What the kernel adds to a controller's name for the parts it makes devices of (hid-sony, hid-playstation, hid-nintendo). Android joins them, under any one of the names */
    static final String[] PARTS = {" Touchpad", " Motion Sensors", " IMU"};

    /** The controller's own name: "Wireless Controller Touchpad" is the Wireless Controller */
    static String name(String device) {
        String n = device == null ? "" : device.trim();
        for (String p : PARTS) if (n.length() > p.length() && n.endsWith(p)) return n.substring(0, n.length() - p.length()).trim();
        return n;
    }

    // ---- The page ----

    static String player(int n, String name) { return name == null ? "Player " + n : "Player " + n + ": " + name; }

    static String everyGame(int n, String name) { return "Player " + n + ": " + name + ", for every game"; }

    static String tab(int n, String name) { return name == null ? "Player " + n + ", no controller" : "Player " + n + ", " + name; }

    static String connected(int n) { return n <= 0 ? "None connected" : n == 1 ? "1 connected" : n + " connected"; }

    /** Who is connected, by the order that gives them players */
    static String summary(java.util.List<String> names) {
        switch (names.size()) {
            case 0: return "No controller connected. Buttons, set-up, sticks and rumble for each one";
            case 1: return "1 connected: " + names.get(0);
            case 2: return "2 connected: " + names.get(0) + " is player 1, " + names.get(1) + " is player 2";
            case 3: return "3 connected: " + names.get(0) + " is player 1, " + names.get(1) + " is player 2, " + names.get(2) + " is player 3";
            default: return connected(names.size());
        }
    }

    /** Its battery (-1: not known), and how many other connected ones share its settings */
    static String status(int battery, int same) {
        String shares = same <= 0 ? "" : same == 1 ? "The other one connected shares these settings." : "The others connected share these settings.";
        return battery < 0 ? shares : shares.isEmpty() ? "Battery " + battery + " %" : "Battery " + battery + " %. " + shares;
    }

    static String buttons(int layout, boolean setUp, boolean aByLabel) {
        switch (layout) {
            case PadSetup.XBOX: return aByLabel ? "Xbox layout, A is the button labelled A" : "Xbox layout, A is the right button, as on a Switch";
            case PadSetup.PLAYSTATION: return aByLabel ? "PlayStation layout, A is the bottom button" : "PlayStation layout, A is the right button, as on a Switch";
            case PadSetup.NINTENDO: return setUp ? "Nintendo layout, found by the set-up" : "Nintendo layout, as labelled";
            default: return "Layout not known yet";
        }
    }

    static String layout(int layout, boolean setUp) {
        switch (layout) {
            case PadSetup.NINTENDO: return setUp ? "Nintendo: A on the right, found by the set-up" : "Nintendo: A on the right, as labelled";
            case PadSetup.XBOX: return setUp ? "Xbox: A at the bottom, found by the set-up" : "Xbox: A at the bottom, as labelled";
            case PadSetup.PLAYSTATION: return setUp ? "PlayStation: symbols, found by the set-up" : "PlayStation: symbols, as labelled";
            default: return "Not known yet. Set up finds it.";
        }
    }

    static String sticks(float left, float right, boolean inverted) {
        return "Dead zone " + PadSetup.percent(left) + " and " + PadSetup.percent(right) + (inverted ? ". Right stick inverted" : "");
    }

    // ---- Its buttons ----

    /** What the Switch button is for, beside its name; "" for one that says it all */
    static final String[] WHAT = {"Confirm in most games", "Back", "", "", "", "", "", "", "Left stick press", "Right stick press", "", ""};

    static String button(int row) { return PadSetup.switchName(PadSetup.SWITCH_ROWS[row]) + (WHAT[row].isEmpty() ? "" : "   " + WHAT[row]); }

    /** What presses the Switch button sw: a drawing's part (null: nothing does). A face button by its place: "A is A" says nothing */
    static String pressedBy(String sw, boolean none, String part, int layout, String drawing) {
        String b = PadSetup.switchName(sw);
        if (none) return b + " is on no button";
        if ("north".equals(part)) return b + " is the top button";
        if ("east".equals(part)) return b + " is the right button";
        if ("south".equals(part)) return b + " is the bottom button";
        if ("west".equals(part)) return b + " is the left button";
        return b + ": " + PadSetup.partName(part, layout, drawing);   // not "{} is {}": a row so wide would take half the app's sentences
    }

    static String capture(String sw) {
        return "Press the button you want for " + PadSetup.switchName(sw) + ". The one it had moves to the button that is free. To keep it, press the button it has now or touch the row again.";
    }

    /** The two buttons held together to leave the test, in the controller's own words */
    static String leave(int layout, String drawing) { return PadSetup.partName("plus", layout, drawing) + " and " + PadSetup.partName("minus", layout, drawing); }

    static String testHint(String leave) { return "Here every press only lights up. To leave, tap the arrow or hold " + leave + " together."; }

    static String testHalf(String leave) { return "Every press only lights up. Hold " + leave + " to leave."; }

    // ---- The set-up ----

    static String setUp(String name) { return "Set up " + name; }

    static String of(int i, int n) { return i + " of " + n; }

    static String found(int found, int skipped) { return found + " found, " + skipped + " skipped"; }

    /** left, right: how many of a stick's two pushes were found */
    static String sticksFound(int left, int right) {
        return left == 2 && right == 2 ? "Both found" : left == 0 && right == 0 ? "Both skipped" : left == 2 && right == 0 ? "Left found, right skipped"
                : right == 2 && left == 0 ? "Right found, left skipped" : "Partly found";
    }

    static String rumbleMotion(boolean rumble, boolean motion) {
        return rumble ? motion ? "Rumble yes, motion yes" : "Rumble yes, motion no" : motion ? "Rumble no, motion yes" : "Rumble no, motion no";
    }

    static String next(String name) { return "The next " + name + " you connect is known at once, on any player."; }

    // ---- The Players window: a place's card, spoken ----

    /** name: who holds the place, null: open. tag: "Needed" or "Optional", or null */
    static String place(int player, String name, String tag, boolean touch) {
        String p = "Player " + player + ". ";
        if (name != null) return p + name + (touch ? " is ready. You can also play with touch." : " is ready.");
        if ("Needed".equals(tag)) return p + (touch ? "Needed. Open. Press L and R together on a controller to join, or play with touch." : "Needed. Open. Press L and R together on a controller to join.");
        if ("Optional".equals(tag)) return p + (touch ? "Optional. Open. Press L and R together on a controller to join, or play with touch." : "Optional. Open. Press L and R together on a controller to join.");
        return p + (touch ? "Open. Press L and R together on a controller to join, or play with touch." : "Open. Press L and R together on a controller to join.");
    }
}
