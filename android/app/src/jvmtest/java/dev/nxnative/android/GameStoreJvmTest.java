package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.ArrayList;
import java.util.List;

/**
 * Game's stored list, run on the JVM by dm/tools/tests/test_android_game_store.py with small stand-ins for the preferences and org.json: an entry that does not read
 * takes none of the others with it and its text is kept, and the list in memory always is what the preferences hold, whoever wrote them.
 */
public final class GameStoreJvmTest {
    private static int checks;

    private static void eq(Object want, Object got, String what) {
        checks++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError(what + ": wanted " + want + ", got " + got);
    }

    private static String entry(String id, String name) { return "{\"title_id\":\"" + id + "\",\"name\":\"" + name + "\",\"game\":\"/g/" + name + "\",\"pack\":\"/p/" + name + "\"}"; }

    private static String names(List<Game> l) {
        List<String> n = new ArrayList<>();
        for (Game g : l) n.add(g.name);
        return n.toString();
    }

    private static void disk(String key, String text) { SharedPreferences.DISK.put(key, text); }   // as another process's write
    private static String disk(String key) { return SharedPreferences.DISK.get(key); }

    public static void main(String[] args) {
        Context c = new Context();
        String a = entry("0100000000AA0000", "A"), b = entry("0100000000BB0000", "B"), d = entry("0100000000DD0000", "D");
        String broken = "{\"title_id\":\"0100000000CC0000\",\"game\":\"/g/C\"}";

        // an entry without its name and pack, and one that is no object, between the others
        disk("list", "[" + a + "," + broken + ",7," + b + "]");
        eq("[A, B]", names(Game.load(c)), "the entries after an unreadable one");
        eq(null, disk("unreadable"), "reading writes nothing");
        Game.touch(c, Game.load(c).get(1));
        eq("[A, B]", names(Game.load(c)), "after a save");
        eq(true, Game.load(c).get(1).used > 0, "the save itself");
        eq("[\"" + broken.replace("\"", "\\\"") + "\",\"7\"]", disk("unreadable"), "the unreadable texts are kept");
        eq(false, disk("list").contains("CC0000"), "the list reads whole again (FrontendFolder reads it strictly)");

        // a later save neither loses nor repeats them; the same entry again is kept once
        Game.touch(c, Game.load(c).get(0));
        disk("list", "[" + broken + "," + a + "]");
        Game.touch(c, Game.load(c).get(0));
        eq("[\"" + broken.replace("\"", "\\\"") + "\",\"7\"]", disk("unreadable"), "kept once");

        // a text that is no list at all
        disk("list", "[" + a + ",{\"title");
        eq("[]", names(Game.load(c)), "no list");
        Game.put(c, new Game("0100000000BB0000", "B", "/g/B", "/p/B"));
        eq("[B]", names(Game.load(c)), "an add to it");
        eq(true, disk("unreadable").contains("{\\\"title\"]"), "the damaged text is kept whole");

        // the copies' places (Game.remove puts a replaced copy back)
        disk("list", "[" + a + "," + d + "]");
        disk("replaced", "[{\"by\":\"/g/X\"},{\"by\":\"/g/A\",\"was\":" + entry("0100000000AA0000", "A2") + "}]");
        PickedNup.all = true;
        eq(true, Game.remove(c, x -> x.name.equals("A")), "removed");
        eq("[A2, D]", names(Game.load(c)), "a replaced copy comes back past an unreadable one");
        eq(true, disk("unreadable").contains("/g/X"), "the unreadable place is kept");

        // another process's writes are seen at once, and a text is read once
        disk("list", "[" + a + "]");
        eq("[A]", names(Game.load(c)), "another process's list");
        int read = org.json.JSONArray.parsed;
        for (int i = 0; i < 50; i++) Game.load(c);
        eq(read, org.json.JSONArray.parsed, "50 reads of the same text");
        disk("list", "[" + b + "," + a + "]");
        eq("[B, A]", names(Game.load(c)), "another process's change");
        disk("list", "[" + a + "]");
        eq("[A]", names(Game.load(c)), "and its change back");
        SharedPreferences.DISK.remove("list");
        eq("[]", names(Game.load(c)), "no list yet");

        // what a caller does to its list stays its own
        disk("list", "[" + a + "," + b + "]");
        Game.load(c).clear();
        eq("[A, B]", names(Game.load(c)), "a caller's own copy");
        System.out.println("ok " + checks);
    }
}
