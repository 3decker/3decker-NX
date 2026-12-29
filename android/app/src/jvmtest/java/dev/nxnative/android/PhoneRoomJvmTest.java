package dev.nxnative.android;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Objects;

/** PhoneRoom (dm/tools/tests/test_android_phone_room.py): when Play speaks of the storage, and what a run's log says of it */
public final class PhoneRoomJvmTest {
    private static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }
    private static void log(File f, String text, String want) throws Exception {
        Files.write(f.toPath(), text.getBytes(StandardCharsets.UTF_8));
        check(Objects.equals(PhoneRoom.full(f), want), text + " -> " + PhoneRoom.full(f));
    }

    public static void main(String[] args) throws Exception {
        long gb = 1L << 30;
        check(PhoneRoom.says(0, -1, 100) && PhoneRoom.says(3 * gb - 1, -1, 100), "little room");
        check(!PhoneRoom.says(3 * gb, -1, 100) && !PhoneRoom.says(-1, -1, 100), "enough, or not known");
        check(!PhoneRoom.says(gb, 100, 100) && PhoneRoom.says(gb, 99, 100), "once a day");
        check(PhoneRoom.amount(3 * gb - 1).equals("2.9 GB") && PhoneRoom.amount(0).equals("0.0 GB") && PhoneRoom.amount(gb + gb / 2).equals("1.5 GB"), "the amount");
        File d = new File(args[0]), f = new File(d, "run.log");
        check(PhoneRoom.free(d) >= 0, "a folder's room"); check(PhoneRoom.free(new File(d, "none/none")) == -1, "no folder: not known");
        String pool = "[vk] [RED] file-backed pools: pool 0x7000+0x4000000 (texture): the file did not grow (%s): stays anonymous memory\n";
        log(f, "a\n" + String.format(pool, "No space left on device") + "b\n", PhoneRoom.FULL_SAVER);
        log(f, "[RED] file-backed pools: no unlinked file in TMPDIR /x (No space left on device): pools stay anonymous memory\n", PhoneRoom.FULL_SAVER);
        log(f, String.format(pool, "Invalid argument"), null);
        log(f, "[RED] save commit: clonefile /x failed errno=28 (committed version unchanged)\n", PhoneRoom.FULL);
        log(f, "[RED] save commit: clonefile /x failed errno=2 (committed version unchanged)\nframe 28\n", null);
        log(f, "[RED] save commit: failed errno=28\n" + String.format(pool, "No space left on device"), PhoneRoom.FULL_SAVER);
        log(f, "", null);
        check(PhoneRoom.full(null) == null && PhoneRoom.full(new File(d, "gone")) == null, "no log");
        System.out.println("ok");
    }
}
