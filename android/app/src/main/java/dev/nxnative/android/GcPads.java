package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.Log;
import android.view.InputDevice;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/** 3DECKER-NX: before Dolphin's game screen opens (EmuMenus), the connected controller's buttons are set for its first GameCube port when nobody set any (GcPadMap) */
final class GcPads {
    private GcPads() {}

    private static final String PREFS = dev.peanuts.PrefsFiles.GC_PADS, LAST = "last";

    static void beforeGame(Context c) {
        File ext = c.getExternalFilesDir(null);
        InputDevice pad = first();
        if (ext == null || pad == null) return;
        File f = new File(ext, "dolphin/Config/GCPadNew.ini"), tmp = new File(f.getPath() + ".tmp");
        try {
            String ini = f.isFile() ? new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8) : "";
            SharedPreferences p = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            Set<Integer> axes = new HashSet<>();
            for (InputDevice.MotionRange r : pad.getMotionRanges()) if ((r.getSource() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK) axes.add(r.getAxis());
            Map<String, String> want = GcPadMap.lines("Android/" + pad.getControllerNumber() + "/" + pad.getName(), axes);   // Dolphin's name for it: its ID is the controller number
            String out = GcPadMap.apply(ini, p.getString(LAST, ""), want);
            if (out == null) return;
            Files.createDirectories(f.getParentFile().toPath());
            Files.write(tmp.toPath(), out.getBytes(StandardCharsets.UTF_8));
            Files.move(tmp.toPath(), f.toPath(), StandardCopyOption.REPLACE_EXISTING);
            p.edit().putString(LAST, GcPadMap.text(want)).apply();
            Log.i("3decker-nx", "GameCube port 1: buttons set for a connected controller");
        } catch (Exception e) {
            tmp.delete();
            Log.w("3decker-nx", "GameCube controller: " + e);   // the game still opens; the buttons can be set in Dolphin's settings
        }
    }

    /** The connected controller with the lowest number (player 1) */
    private static InputDevice first() {
        InputDevice best = null;
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d == null || d.isVirtual() || d.getControllerNumber() <= 0 || !d.supportsSource(InputDevice.SOURCE_GAMEPAD)) continue;
            if (best == null || d.getControllerNumber() < best.getControllerNumber()) best = d;
        }
        return best;
    }
}
