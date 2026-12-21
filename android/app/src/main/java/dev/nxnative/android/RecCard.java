package dev.nxnative.android;

import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.List;
import java.util.Map;

/**
 * 3DECKER-NX: the game page's "Recommended for your GPU" card, over the tiles, so a player sees what this game's profile recommends on their phone without opening
 * Game settings. It reads the same recommendations as Game settings' "Recommended for this phone" card (game.tsv recommend rows: Recommend, Prefs.recommended), which
 * rest only on measurements written in the game's note (dm/games/README.md).
 * <ul>
 * <li>With a recommendation: the values in a line ("Turnip · 30 fps cap"), then "In use" or how many of them the player changed and Use recommended, which removes
 *     the game's own values of those settings after a confirm (Prefs.backToRecommended, as Game settings does); the other settings stay.</li>
 * <li>A driver row whose driver this phone lacks (the launcher then leaves the row out): which driver it asks for, and GPU driver to install one.</li>
 * <li>Nothing for this GPU: one muted line.</li>
 * </ul>
 */
final class RecCard {
    private RecCard() {}

    static View build(MainActivity a, Game g, Runnable again) {
        String id = g.titleId;
        Profile p = Profile.of(id);
        if (p == null) return null;
        String gpu = gpu(a);
        List<Recommend.State> st = Prefs.recStates(a, id);
        String line = Recommend.line(st, (s, v) -> Prefs.recCardName(a, id, s, v));
        String lacks = lackedDriver(a, id);
        LinearLayout card = Ui.card(a);
        card.setPadding(Ui.dp(a, 14), Ui.dp(a, 12), Ui.dp(a, 14), Ui.dp(a, 12));
        if (line == null && lacks == null) {   // 3DECKER-NX: still the card, for what works for others and Share / Import (CommunitySettings)
            card.addView(Ui.small(a, gpu != null ? "No recommended settings for your " + gpu + " yet." : "No recommended settings for this phone yet."));
            CommunitySettings.addTo(a, card, g, gpu, again);
            return card;
        }
        card.addView(Ui.text(a, gpu != null ? "Recommended for your " + gpu : "Recommended for this phone", 15, R.color.bn_text, 700));
        if (line != null) {
            TextView values = Ui.add(card, Ui.body(a, line), 8);
            values.setTextSize(14);
            int n = Recommend.changedCount(st);
            if (n == 0) Ui.add(card, dev.peanuts.ui.PUi.status(a, dev.peanuts.ui.Lang.any(a, "In use"), R.color.bn_leaf), 8);
            else {
                Ui.add(card, Ui.small(a, Recommend.changedLine(n)), 6);
                Ui.add(card, Ui.button(a, "Use recommended", Ui.Kind.TONAL, v -> new dev.peanuts.ui.Sheet(a).setTitle("Use recommended · " + g.name)
                        .setMessage("The settings you changed for this game that have a recommendation for this phone take it again. Your other settings stay.")
                        .setPositiveButton("Use recommended", (x, w) -> { Prefs.backToRecommended(a, id); again.run(); })
                        .setNegativeButton("Cancel", null).show()), 10);
            }
            Ui.add(card, Ui.small(a, "From tests written down for this game."), 8);
        }
        if (lacks != null) {
            Ui.add(card, Ui.small(a, lackLine(a, lacks)), 8);
            Ui.add(card, Ui.button(a, "GPU driver", Ui.Kind.TONAL, v -> dev.peanuts.ui.DriverActivity.openForGame(a, id, g.name)), 10);
        }
        CommunitySettings.addTo(a, card, g, gpu, again);   // 3DECKER-NX: what works for others, Share my settings, Import settings
        return card;
    }

    /** 3DECKER-NX: what the card says when the recommended driver is not installed */
    static String lackLine(MainActivity a, String lacks) {
        String q = Recommend.qualcommVersion(lacks);
        if (q != null) return dev.peanuts.ui.Lang.any(a, "A newer Qualcomm driver ({} or later) works better in this game on your GPU: your phone's own driver closes it. Install one to use it.").replace("{}", q);
        return "18".equals(lacks) ? "Turnip works better in this game on your GPU. Install a Turnip driver to use it." : "Another GPU driver works better in this game on your GPU. Install one to use it.";
    }

    /** The driver a matching driver row asks for (a VkDriverId, or "system") when no driver this phone has is known to report it; null otherwise */
    static String lackedDriver(MainActivity a, String id) {
        Profile p = Profile.of(id);
        if (p == null || p.recommend.isEmpty()) return null;
        Map<String, String> sys = Prefs.facts(a, Recommend.SYSTEM);
        String want = Recommend.driver(Recommend.parse(p.recommend), sys);
        if (want == null || "system".equals(want)) return null;
        return Prefs.recommendedDriver(a, id) == null ? want : null;
    }

    /** The phone's GPU by name ("Adreno 750"), from GLES at the app's start (GpuGl: the kept Vulkan facts leave names out); null before it answered */
    static String gpu(MainActivity a) {
        String n = GpuGl.name();
        if (n == null) return null;
        n = n.replaceFirst("(?i)^(Qualcomm\\s+)", "");
        return n.length() > 24 ? null : n;
    }
}
