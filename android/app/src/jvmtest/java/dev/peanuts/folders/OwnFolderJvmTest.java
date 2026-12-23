// 3DECKER-NX: OwnFolder on the JVM (peanuts/tests/test_own_folder.py), in the empty folder given; prints "ok <n>" or throws
package dev.peanuts.folders;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class OwnFolderJvmTest {
    private static int n;

    private static void eq(Object want, Object got) {
        n++;
        if (!String.valueOf(want).equals(String.valueOf(got))) throw new AssertionError("\nwant: " + want + "\n got: " + got);
    }

    public static void main(String[] a) throws Exception {
        File root = new File(a[0]);
        List<String> all = Arrays.asList("Switch", "Game Boy", "Nintendo DS");

        // no file access, or the storage is out: nothing is made
        File one = new File(root, "one");
        eq(true, one.mkdir());
        eq(OwnFolder.Made.NO_ACCESS, OwnFolder.make(one, false, true, all));
        eq(OwnFolder.Made.FAILED, OwnFolder.make(one, true, false, all));
        eq(0, one.list().length);

        // made, with the consoles' folders, and no other file (no .nomedia)
        eq(OwnFolder.Made.READY, OwnFolder.make(one, true, true, all));
        File d = new File(one, "3decker-NX/Games");
        eq(d, OwnFolder.dir(one));
        String[] in = d.list();
        Arrays.sort(in);
        eq("[Game Boy, Nintendo DS, Switch]", Arrays.toString(in));
        eq(1, new File(one, "3decker-NX").list().length);
        eq(all, OwnFolder.ready(one, all));

        // there already, with the player's files: used as it is, only what is missing is made
        File game = new File(d, "Switch/mine.nsp");
        Files.write(game.toPath(), "x".getBytes(StandardCharsets.UTF_8));
        eq(true, new File(d, "Game Boy").delete());
        eq(OwnFolder.Made.READY, OwnFolder.make(one, true, true, all));
        eq("x", new String(Files.readAllBytes(game.toPath()), StandardCharsets.UTF_8));
        eq(true, new File(d, "Game Boy").isDirectory());

        // a file with a console's name: that console is left out, the file stays
        File two = new File(root, "two");
        eq(true, new File(two, "3decker-NX/Games").mkdirs());
        File odd = new File(two, "3decker-NX/Games/Switch");
        eq(true, odd.createNewFile());
        eq(OwnFolder.Made.READY, OwnFolder.make(two, true, true, all));
        eq("[Game Boy, Nintendo DS]", OwnFolder.ready(two, all));
        eq(true, odd.isFile());

        // a file with the folder's own name: said, and left there
        File three = new File(root, "three");
        eq(true, three.mkdir());
        File name = new File(three, "3decker-NX");
        eq(true, name.createNewFile());
        eq(OwnFolder.Made.BLOCKED, OwnFolder.make(three, true, true, all));
        eq(true, name.isFile());

        // offered until it is in the list, and only offered after the player takes it off
        String own = OwnFolder.dir(one).getPath();
        eq(true, OwnFolder.offered(Collections.emptyList(), one));
        eq(true, OwnFolder.offered(Arrays.asList("/storage/emulated/0/Games", one.getPath()), one));
        List<String> list = new ArrayList<>(Arrays.asList("/a", own + "/"));
        eq(false, OwnFolder.offered(list, one));
        eq(true, OwnFolder.offered(FolderList.remove(list, own), one));

        // another console's file in it, in any case; not Switch's, nor a folder of the player's with the same name
        eq(true, OwnFolder.otherConsole("/storage/emulated/0/3decker-NX/Games/Nintendo DS/a.zip"));
        eq(true, OwnFolder.otherConsole("/storage/emulated/0/3decker-nx/games/game boy/a/b.zip"));
        eq(false, OwnFolder.otherConsole("/storage/emulated/0/3decker-NX/Games/Switch/a.zip"));
        eq(false, OwnFolder.otherConsole("/storage/emulated/0/3decker-NX/Games/a.zip"));
        eq(false, OwnFolder.otherConsole("/storage/emulated/0/Nintendo DS/a.zip"));
        System.out.println("ok " + n);
    }
}
