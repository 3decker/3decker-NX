package dev.nxnative.android;

import android.app.Activity;
import android.os.Bundle;

/**
 * The USB controllers' entry in the manifest (res/xml/usb_pads.xml): with it, Android's question whether the app may use such a controller (UsbPad) offers to keep the
 * answer for the device, and once kept the controller is the app's at every plug-in with no question. Android opens this at a plug-in then: it shows nothing and ends,
 * the game's UsbPad takes the controller from the attach broadcast. The manifest has it off: UsbPad turns it on after the first yes, so nobody else's plug-in opens it.
 * 3DECKER-NX: from Peanuts Native's open pull request #3658 by skirnefta (ltkien0105) with davdxpx, GPL-3.0
 */
public final class UsbAttach extends Activity {
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        finish();
    }
}
