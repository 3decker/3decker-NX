// 3DECKER-NX: FolderPlace on the JVM (peanuts/tests/test_folder_list.py); prints "ok <n>" or throws
package dev.peanuts.folders;

import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class FolderPlaceJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    /** The folders that are there; one that starts with "x" is there and does not open */
    private static FolderPlace.Files files(String... dirs) {
        Set<String> open = new HashSet<>(), shut = new HashSet<>();
        for (String d : dirs) if (d.startsWith("x")) shut.add(d.substring(1)); else open.add(d);
        return new FolderPlace.Files() {
            @Override public boolean isDirectory(String p) { return open.contains(p) || shut.contains(p); }
            @Override public boolean opens(String p) { return open.contains(p); }
        };
    }

    private static FolderPlace.Volume card(String id, String root) { return new FolderPlace.Volume(id, root, false, false); }

    public static void main(String[] a) {
        String cardRoot = "/storage/1A2B-3C4D", games = cardRoot + "/Games/Switch", phone = "/storage/emulated/0";
        FolderPlace.Volume own = new FolderPlace.Volume(null, phone, true, false), card = card("1A2B-3C4D", cardRoot), other = card("9999-0000", "/storage/9999-0000");
        List<FolderPlace.Volume> in = Arrays.asList(own, card), out = Collections.singletonList(own);

        // the screen's cases
        eq("THERE", FolderPlace.look(games, in, files(cardRoot, games)));
        eq("THERE", FolderPlace.look(games + "/", in, files(cardRoot, games)));
        eq("NO_CARD", FolderPlace.look(games, out, files()));
        eq("NO_CARD", FolderPlace.look(games, Arrays.asList(own, card("1A2B-3C4D", null)), files()));   // listed, taken out in Android's settings
        eq("OTHER_CARD", FolderPlace.look(games, Arrays.asList(own, other), files("/storage/9999-0000")));   // formatted again, or another card
        eq("NOT_ON_CARD", FolderPlace.look(games, in, files(cardRoot)));
        eq("NOT_READABLE", FolderPlace.look(games, in, files("x" + cardRoot)));
        eq("NOT_READABLE", FolderPlace.look(games, in, files()));   // Android says it is mounted, and its folder is not there for the app
        eq("NOT_READABLE", FolderPlace.look(games, in, files(cardRoot, "x" + games)));
        eq("NOT_READABLE", FolderPlace.look(games, Arrays.asList(own, new FolderPlace.Volume("1A2B-3C4D", null, false, true)), files()));
        eq("NOT_READABLE", FolderPlace.look(games, Arrays.asList(own, new FolderPlace.Volume(null, null, false, true)), files()));   // a faulty card often has no ID
        eq("NOT_ON_PHONE", FolderPlace.look(phone + "/Games", in, files(phone)));
        eq("NOT_ON_PHONE", FolderPlace.look("/sdcard/Games", in, files(phone)));
        // a card Android mounts somewhere else than the path says: in, and the folder is offered there
        List<FolderPlace.Volume> moved = Arrays.asList(own, card("1a2b-3c4d", "/mnt/usb/one"));
        eq("NOT_ON_CARD", FolderPlace.look(games, moved, files("/mnt/usb/one", "/mnt/usb/one/Games/Switch")));
        eq("/mnt/usb/one/Games/Switch", FolderPlace.elsewhere(games, moved, files("/mnt/usb/one", "/mnt/usb/one/Games/Switch")));
        eq(cardRoot + "/Games/Switch", FolderPlace.elsewhere("/mnt/media_rw/1A2B-3C4D/Games/Switch", in, files(cardRoot, games)));

        // the same folder on another card: only when exactly one has it, and never a card's root
        List<FolderPlace.Volume> two = Arrays.asList(own, other, card("AAAA-BBBB", "/storage/AAAA-BBBB"));
        String there = "/storage/9999-0000/Games/Switch";
        eq(there, FolderPlace.elsewhere(games, two, files(there)));
        eq("null", FolderPlace.elsewhere(games, two, files(there, "/storage/AAAA-BBBB/Games/Switch")));
        eq("null", FolderPlace.elsewhere(games, two, files("x" + there)));
        eq("null", FolderPlace.elsewhere(games, two, files(phone + "/Games/Switch")));   // the phone's own storage is no card
        eq("null", FolderPlace.elsewhere(cardRoot, two, files("/storage/9999-0000")));
        eq("null", FolderPlace.elsewhere(games, in, files(cardRoot, games)));
        eq(games, FolderPlace.elsewhere(phone + "/Games/Switch", in, files(cardRoot, games)));

        // where the picker opens
        eq("1A2B-3C4D", FolderPlace.pickerCard(games, Arrays.asList(own, other, card)));
        eq("9999-0000", FolderPlace.pickerCard(games, Arrays.asList(own, other)));
        eq("null", FolderPlace.pickerCard(games, two));
        eq("null", FolderPlace.pickerCard(games, out));
        eq(true, FolderPlace.ownWithCard(phone + "/Games", in));
        eq(false, FolderPlace.ownWithCard(phone + "/Games", out));
        eq(false, FolderPlace.ownWithCard(games, in));

        // replace: in its place; one already in the list changes nothing; an entry gone meanwhile is not brought back
        eq("[/a, /n, /c]", FolderPlace.replace(Arrays.asList("/a", "/b", "/c"), "/b/", "/n/"));
        eq("[/a, /b]", FolderPlace.replace(Arrays.asList("/a", "/b"), "/b", "/b"));
        eq("null", FolderPlace.replace(Arrays.asList("/a", "/b"), "/b", "/a"));
        eq("[/a, /n]", FolderPlace.replace(Collections.singletonList("/a"), "/b", "/n"));
        eq("null", FolderPlace.replace(Collections.singletonList("/a"), "/a", "content://x"));
        System.out.println("ok " + n);
    }
}
