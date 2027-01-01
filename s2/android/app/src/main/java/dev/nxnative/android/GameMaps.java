// SPDX-License-Identifier: GPL-3.0-or-later
package dev.nxnative.android;

import android.content.Context;
import android.view.View;

/** 3DECKER-NX: the games with a map of their own for the lower screen, in place of its usual page: Mario Kart World's race (KartCompanionView) and Ocarina of Time (OcarinaMapView) */
final class GameMaps {
    private GameMaps() {}

    static boolean has(String titleId) { return KartCompanionView.has(titleId) || OcarinaMapView.has(titleId); }
    /** The map is the page to show. The race map is until the player leaves it; Ocarina's only once they open it */
    static boolean wanted(Context c, String titleId) { return KartCompanionView.wanted(c, titleId) || OcarinaMapView.wanted(c, titleId); }
    static void want(Context c, String titleId, boolean on) {
        if (OcarinaMapView.has(titleId)) Prefs.of(c).edit().putBoolean(Prefs.gameKey(OcarinaMapView.CHOICE, titleId), on).apply();
        else if (KartCompanionView.has(titleId)) KartCompanionView.want(c, titleId, on);
    }
    /** The usual page has a button to the map. Not Ocarina's on a screen the player keeps black: they have not asked for it */
    static boolean button(String titleId, int mode) { return has(titleId) && (mode != Prefs.LOWER_OFF || !OcarinaMapView.has(titleId)); }
    /** That button's text, in English (S2Hooks.t) */
    static String name(String titleId) { return OcarinaMapView.has(titleId) ? "Map" : "Race map"; }
    static View view(Context c, String titleId, Runnable leave) { return OcarinaMapView.has(titleId) ? new OcarinaMapView(c, titleId, leave) : new KartCompanionView(c, titleId, leave); }
}
