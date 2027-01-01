package dev.nxnative.android;

import android.content.Context;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/**
 * 3DECKER-NX: Game settings › Mali speed-ups (Mali APK, Switch 1 games): one choice for the Mali engine's savings nobody has measured in a game yet, so a player with a Mali
 * phone can compare the same scene with it off and on. Off by default, from the next start; lines of the player's come later and win. Not among them:
 * DM_VK_MALI_DRV_STAMP_GUARD (it keeps sizes read from the texture pool)
 */
final class MaliTry {
    private MaliTry() {}

    static final String KEY = "mali_try", TITLE = "Mali speed-ups", ON = "On trial: it may show a wrong picture in some games. If so, turn it off", OFF = "The usual";

    static boolean fits(String flavor, String id) { return "mali".equals(flavor) && id != null && id.startsWith("01"); }
    static boolean of(Context c, String id) { return Prefs.of(c).getBoolean(Prefs.gameKey("mali_try", id), false); }
    static void set(Context c, String id, boolean on) {
        if (on) Prefs.of(c).edit().putBoolean(Prefs.gameKey(KEY, id), true).commit(); else Prefs.of(c).edit().remove(Prefs.gameKey(KEY, id)).commit();
    }

    /** Off adds no line */
    static List<String> lines(boolean on) {
        return !on ? Collections.<String>emptyList() : Arrays.asList("DM_VK_MALI_LOCAL_UBO=1", "DM_VK_MALI_UBO_WAY2=1", "DM_VK_MALI_SET_REUSE=1", "DM_VK_MALI_BC_REUSE=1", "DM_VK_MALI_BC4_SET=1",
                "DM_VK_MALI_COMPWAKE=1", "DM_VK_MALI_SW_HASH_OPT=1", "DM_VK_MALI_VIN_STAMP_GUARD=1", "DM_VK_CHUNK_COST=3000",   // (microseconds a submit)
                "DM_VK_MALI_UPLOAD_OPT=1", "DM_VK_MALI_UPLOAD_HOT=1");   // game memory copied again only once it changed: on for FC 27 already (GameActivity.maliDefaults)
    }

    static Ui.Setting row(MainActivity a, String id) {
        return new Ui.Setting(a, "\ud83d\ude80", TITLE, null).toggle(a, of(a, id), (b, on) -> set(a, id, on)).says(ON, OFF);
    }
}
