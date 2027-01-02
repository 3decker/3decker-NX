package dev.nxnative.android;

import android.app.Activity;
import android.graphics.RectF;
import android.view.View;
import android.widget.FrameLayout;

import com.swordfish.libretrodroid.GLRetroView;
import com.swordfish.libretrodroid.ShaderConfig;
import com.swordfish.libretrodroid.ViewportAlignment;

/** 3DECKER-NX: a console's Picture settings (RetroPicture) on LibretroDroid's view, for GbaActivity and N64Activity. STRETCH and FILL are android/gbalib's patch */
final class RetroView {
    private final Activity a;
    private final String console;
    private RectF part;   // what the view was last given
    private ViewportAlignment align;
    private int filter = -1;

    RetroView(Activity a, String console) { this.a = a; this.console = console; }

    static ShaderConfig shader(RetroLook l) {
        switch (l.filter) {
            case RetroLook.SHARP: return ShaderConfig.Sharp.INSTANCE;
            case RetroLook.LCD: return ShaderConfig.LCD.INSTANCE;
            case RetroLook.CRT: return ShaderConfig.CRT.INSTANCE;
            case RetroLook.GRILLE: return ShaderConfig.Grille.INSTANCE;   // these three: android/gbalib's libretrodroid-looks.patch
            case RetroLook.SLOT: return ShaderConfig.Slot.INSTANCE;
            case RetroLook.COLOR_LCD: return ShaderConfig.ColorLCD.INSTANCE;
            default: return ShaderConfig.Default.INSTANCE;
        }
    }

    /** The filter now, when it changed */
    void filter(GLRetroView view) {
        RetroLook l = RetroPicture.look(a, console);
        if (l.filter == filter) return;
        filter = l.filter;
        view.queueEvent(() -> view.setShader(shader(l)));
    }

    /** Stretch or Fill: true when the picture was placed so; false for Original, which each screen places itself (place) */
    boolean cover(GLRetroView view, boolean buttons) {
        RetroLook l = RetroPicture.look(a, console);
        if (l.screen == RetroLook.ORIGINAL) return false;
        FrameLayout.LayoutParams p = RetroPads.place(a, RetroPads.look(a, console), true);
        float high = RetroLook.height(view.getWidth(), view.getHeight(), p.height, p.bottomMargin, buttons);
        boolean stretch = l.screen == RetroLook.STRETCH || OtherGames.NDS.equals(console);   // a DS picture is never cut
        place(view, new RectF(0, 0, 1, high), stretch ? ViewportAlignment.STRETCH : ViewportAlignment.FILL);
        return true;
    }

    /** The part of the view (0..1, from the top left) the picture goes in, and how */
    void place(GLRetroView view, RectF to, ViewportAlignment how) {
        if (to.equals(part) && how == align) return;
        part = to;
        align = how;
        view.setViewportAlignment(how);
        view.setViewport(to);
    }

    /** Game Boy and Nintendo 64: covering the screen, or whole: at the top when it is held upright, else in the middle */
    void place(GLRetroView view, boolean portrait, boolean buttons) {
        if (view.getWidth() <= 0 || view.getHeight() <= 0 || cover(view, buttons)) return;
        place(view, new RectF(0, 0, 1, 1), portrait ? ViewportAlignment.TOP : ViewportAlignment.CENTER);
    }

    static boolean shown(View pads) { return pads != null && pads.getVisibility() == View.VISIBLE; }
}
