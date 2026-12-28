package dev.nxnative.android;

/** OtherApp on the JVM (s2/dm/tools/tests/test_android_other_app_job.py): whose Android/data folder a job's pack is in */
public final class OtherAppJvmTest {
    private static void eq(Object want, Object got, String what) {
        if (want == null ? got != null : !want.equals(got)) throw new AssertionError(what + ": " + got + ", expected " + want);
    }

    public static void main(String[] a) {
        String own = "org.example.own";
        eq("org.example.other", OtherApp.owner("/storage/emulated/0/Android/data/org.example.other/files/packs/0400486024DEC000-ab"), "another app's pack");
        eq(true, OtherApp.foreign("/storage/emulated/0/Android/data/org.example.other/files/packs/0400486024DEC000-ab", own), "another app's pack");
        eq(true, OtherApp.foreign("/storage/emulated/0/Android/data/org.example.own.test/files/packs/x", own), "a package whose name starts with this one's");
        eq(false, OtherApp.foreign("/storage/emulated/0/Android/data/org.example.own/files/packs/x", own), "this app's own pack");
        eq(false, OtherApp.foreign("/storage/6A11-00EE/Android/data/org.example.own/files/packs/x", own), "this app's folder on an SD card");
        eq(false, OtherApp.foreign("/data/user/0/org.example.own/no_backup/code-packs/x/pack", own), "a pack with mods, in the app's private folder");
        eq(false, OtherApp.foreign("/storage/emulated/0/Games/0400486024DEC000-work/android-pack", own), "a pack beside the game");
        eq(false, OtherApp.foreign("", own), "a job that names no pack");
        eq(null, OtherApp.owner(null), "no path");
        eq(null, OtherApp.owner("/storage/emulated/0/Android/data/"), "the data folder itself");
        System.out.println("ok");
    }
}
