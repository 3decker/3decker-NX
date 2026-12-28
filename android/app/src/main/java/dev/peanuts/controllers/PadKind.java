package dev.peanuts.controllers;

import java.util.Locale;

/**
 * What kind of controller a device is, for its picture (res drawable pad_&lt;art&gt;): from what Android reports (InputDevice vendor and product ID, name,
 * isExternal). Plain Java, so ControllersJvmTest checks it on the JVM. A handheld's own controls: a device that is not external, or AYN's own (the AYN
 * Thor's "Odin Controller" is a USB device that says it is external). AYN's key mapping service takes every other controller that connects and sends it on
 * under AYN's vendor and product ID, keeping the controller's name: such a one is known by its name. The on-screen controls have no device. Unknown ones are generic.
 */
public enum PadKind {
    XBOX_360("xbox360"), XBOX_ONE("xboxone"), XBOX_SERIES("xboxseries"), PS4("ps4"), PS5("ps5"), SWITCH_PRO("switch_pro"), JOYCON("joycon"),
    WIIU_PRO("wiiu_pro"), STEAM_DECK("steamdeck"), STEAM("steam"), HANDHELD("handheld"), TOUCH("touch"), GENERIC("generic");

    /** The picture: res drawable pad_ + art */
    public final String art;

    PadKind(String art) { this.art = art; }

    static final int MICROSOFT = 0x045e, SONY = 0x054c, NINTENDO = 0x057e, VALVE = 0x28de, EIGHTBITDO = 0x2dc8, HORI = 0x0f0d, POWERA = 0x20d6, AYN = 0x2020;

    /**
     * Whether a device with AYN's vendor ID is AYN's own controls ("Odin Controller"). On the AYN Thor AYN's key mapping service (com.odin.mapping) takes
     * every controller that connects, hides it, and sends its input on through a device of its own with AYN's vendor and product ID (2020:0111) and the
     * controller's name, so a friend's Xbox controller arrives as "Xbox Wireless Controller" from AYN. Only the name tells them apart.
     */
    public static boolean aynOwn(String name) { return name != null && name.trim().toLowerCase(Locale.ROOT).startsWith("odin"); }

    /** Retroid's own controls (the Duo Lite Plus's "Retroid Pocket Controller"): a USB device that says it is external, like AYN's (Peanuts Native #3884, gabrie, GPL-3.0) */
    public static boolean retroidOwn(String name) { return name != null && name.trim().toLowerCase(Locale.ROOT).startsWith("retroid"); }

    /**
     * AYN's system Controller style (from BananaNative, MIT, OdinPad.java): the property AYN's settings, game assistant and touch mapping name. In the default
     * style the built-in "Odin Controller" sends its face buttons by the Nintendo letters printed on them (BUTTON_A is the right button; seen by BananaNative
     * on a Thor with dumpsys input). Its value 1 is the Xbox style, in which the pad is taken to send by position: inferred from AYN's own strings ("XBox
     * Style", "Flipped Gamepad"), not seen on a device.
     */
    static final String AYN_STYLE_PROPERTY = "persist.sys.gamepad.type", AYN_STYLE_XBOX = "1";

    /** Whether the style read is AYN's Xbox style */
    public static boolean aynXboxStyle(String style) { return AYN_STYLE_XBOX.equals(style == null ? "" : style.trim()); }

    /**
     * Whether this device is an AYN handheld whose own controls send by Nintendo's letters: the Thor (by its model, as before) and the Odin 2 / 2 Portal /
     * 2 Mini / 3 (made by AYN, or a model named Odin), unless the system's Controller style is Xbox
     */
    public static boolean aynByLetter(String maker, String model, String style) {
        String mk = maker == null ? "" : maker.trim().toLowerCase(Locale.ROOT), md = model == null ? "" : model.trim().toLowerCase(Locale.ROOT);
        boolean ayn = mk.equals("ayn") || md.contains("thor") || md.contains("odin");
        return ayn && !aynXboxStyle(style);
    }

    private static volatile String styleRead;
    private static volatile long styleAt;

    /** The system's Controller style, read again at most every 2 seconds ("" off an AYN device, or where the platform class is absent, as on the JVM) */
    public static String aynStyle() {
        long now = System.nanoTime();
        String s = styleRead;
        if (s != null && now - styleAt < 2_000_000_000L) return s;
        try {
            Object v = Class.forName("android.os.SystemProperties").getMethod("get", String.class, String.class).invoke(null, AYN_STYLE_PROPERTY, "");
            s = v instanceof String ? (String) v : "";
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            s = "";
        }
        styleRead = s;
        styleAt = now;
        return s;
    }

    public static PadKind of(int vendor, int product, String name, boolean external) {
        if (!external || vendor == AYN && aynOwn(name) || retroidOwn(name)) return HANDHELD;
        switch (vendor) {
            case MICROSOFT:
                if (in(product, 0x028e, 0x028f, 0x0291, 0x0719)) return XBOX_360;
                if (in(product, 0x0b12, 0x0b13, 0x0b20, 0x0b21, 0x0b22)) return XBOX_SERIES;
                return XBOX_ONE;
            case SONY:
                return in(product, 0x0ce6, 0x0df2) ? PS5 : PS4;
            case NINTENDO:
                if (in(product, 0x2006, 0x2007, 0x2008)) return JOYCON;
                return product == 0x0330 ? WIIU_PRO : SWITCH_PRO;
            case VALVE:
                return product == 0x1205 ? STEAM_DECK : STEAM;
            case EIGHTBITDO: case HORI: case POWERA:
                return SWITCH_PRO;
            default:
                break;
        }
        String n = name == null ? "" : name.toLowerCase(Locale.ROOT);
        if (n.contains("xbox")) return XBOX_ONE;
        if (n.contains("dualsense")) return PS5;
        if (n.contains("dualshock") || n.contains("playstation")) return PS4;
        if (n.contains("joy-con")) return JOYCON;
        if (n.contains("pro controller")) return SWITCH_PRO;
        return GENERIC;
    }

    private static boolean in(int v, int... set) { for (int s : set) if (s == v) return true; return false; }
}
