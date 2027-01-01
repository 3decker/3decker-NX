package dev.peanuts.mods;

/**
 * 3DECKER-NX: the cheats known to damage a save. The page and the in-game tab ask before one is turned on; none is ever blocked. No Android classes:
 * test_cheat_harm.py runs it.
 * <p>
 * One row a cheat. A cheat is known by its code, not by its name, which every list writes in its own way: the row's words must stand in it in this order, one
 * after another. A new row needs a source: what was read in the game's code, or the words of the cheat's own author. Where each row comes from:
 * peanuts-docs/reference/cheats.md, "Cheats that can damage a save".
 */
public final class CheatHarm {
    private CheatHarm() {}

    /** Why a cheat is in the list. why: the sentence the player reads */
    public enum Why {
        NEW_ITEMS("Items you already have are usually fine. One you do not have yet, as when you visit a shop or get a Mega Stone, can end up in your bag in a way the game does not accept. Then the game closes each time it loads that save."),
        BAG("It can leave an item in your bag in a way the game does not accept. Then the game closes each time it loads that save."),
        AUTHOR("The person who made this cheat warns that it can damage the save.");
        public final String why;
        Why(String why) { this.why = why; }
    }

    public static final String CHIP = "Can damage the save";
    public static final String TITLE = "This cheat can damage your save";
    public static final String AFTER = "Turning it off later does not repair the save.";
    public static final String BACK_UP = "Back up your saves first. The cheat stays off until you turn it on.";
    public static final String IN_GAME = "Saves cannot be backed up while the game runs: stop the game and use Back up saves on its Saves tab first.";

    private static final String ZA = "0100F43008C44000", DIAMOND = "0100000011D90000";

    /** title ID, main's build ("" any: the words hold no address, or only one build has them), why, code words */
    private static final Object[][] KNOWN = {
        {ZA, "", Why.NEW_ITEMS, "B3607D42 52807CEA"},                                      // Max Item Quantity (On Access/Gain): 999 into any entry the game writes
        {ZA, "", Why.BAG, "0000A3E4 640F0000 00000008 00000384"},                    // Mega Shards x900: the count alone
        {ZA, "7222E13ECF6ADB32", Why.BAG, "0000A3BC 64000000 00000008 000003E7"},    // 999 MEGA SHARDS: the count alone
        {ZA, "7222E13ECF6ADB32", Why.AUTHOR, "00152794 14B9D2B0"},                   // All items 900 + Key Items
        {ZA, "7222E13ECF6ADB32", Why.AUTHOR, "00D1A344 52800020"},                   // All Pokémon Shiny temp
        {ZA, "7222E13ECF6ADB32", Why.AUTHOR, "065C8248 D503201F"},                   // all mod
        {ZA, "8A1C86C437394B69", Why.AUTHOR, "30000000 00000BB8 680F0000 00000384"}, // Unlock All Items Bag
        {DIAMOND, "EA058A067CBD6943", Why.AUTHOR, "0238B180 14250337"},              // Get All items
        {DIAMOND, "F87FC6075104EC4D", Why.AUTHOR, "01BBA6C0 143F261F"},              // Get All items
    };

    /** Why this cheat can damage the save of the game, null when it is not in the list */
    public static Why of(String titleId, String build, CheatFile.Cheat c) {
        if (titleId == null || c == null || c.words == null) return null;
        for (Object[] k : KNOWN) {
            String b = (String) k[1];
            if (!titleId.equalsIgnoreCase((String) k[0]) || !b.isEmpty() && (build == null || !build.regionMatches(true, 0, b, 0, 16))) continue;
            if (holds(c.words, ((String) k[3]).split(" "))) return (Why) k[2];
        }
        return null;
    }

    private static boolean holds(long[] words, String[] want) {
        for (int i = 0; i + want.length <= words.length; i++) {
            int n = 0;
            while (n < want.length && words[i + n] == Long.parseLong(want[n], 16)) n++;
            if (n == want.length) return true;
        }
        return false;
    }
}
