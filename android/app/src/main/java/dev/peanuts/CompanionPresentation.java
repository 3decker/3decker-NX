package dev.peanuts;

import android.app.Presentation;
import android.content.Context;
import android.os.Bundle;
import android.view.Display;
import android.view.WindowManager;

/** The companion page (CompanionPage) on the second display, owned by the game's activity */
final class CompanionPresentation extends Presentation {
    private final CompanionPage page;

    CompanionPresentation(Context outer, Display display, String gameName) {
        super(outer, display, android.R.style.Theme_DeviceDefault_NoActionBar_Fullscreen);   // 3DECKER-NX: the whole display on every handheld (peanuts-native #3038 by gabrie, GPL-3.0)
        page = new CompanionPage(getContext(), getWindow(), gameName).alone(display);
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setLayout(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT);
        dev.nxnative.android.Compat.edgeToEdge(getWindow());
        setContentView(page.create());
        dev.peanuts.ui.Rtl.window(getWindow(), false);
    }

    @Override protected void onStart() { super.onStart(); page.start(); }
    @Override protected void onStop() { page.stop(); super.onStop(); }

    /** show() failed: Android started the dialog before it refused the window, and does not stop it, so its page would go on polling with no window */
    void refused() { page.stop(); }
}
