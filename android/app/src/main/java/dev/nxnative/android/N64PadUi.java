package dev.nxnative.android;

import android.app.Activity;
import android.app.AlertDialog;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.MotionEvent;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.IntConsumer;

import dev.peanuts.controllers.PadPrefs;
import dev.peanuts.controllers.PadSetup;
import dev.peanuts.controllers.PadView;
import dev.peanuts.controllers.ZAxes;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.Sheet;

/**
 * 3DECKER-NX: the Buttons screen of Nintendo 64 (N64PadMap), from Nintendo 64 on Home, Home's Consoles sheet and the game's pause menu: a row for each Nintendo 64 button with the controller
 * button that presses it, named as that controller names it. A row waits for a press; Clear, beside it, leaves it without a button. Kept with Save, for every controller
 * of that model.
 */
final class N64PadUi {
    private N64PadUi() {}

    /** last: the controller used last, 0 for none; saved: after a change was kept; closed: the game goes on. Both null outside a game */
    static void open(Activity a, int last, Runnable saved, Runnable closed) {
        Map<String, InputDevice> models = new LinkedHashMap<>();   // two of one model share their buttons
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (PadPrefs.gamepad(d) && (id == last || !models.containsKey(PadPrefs.key(d)))) models.put(PadPrefs.key(d), d);
        }
        List<InputDevice> pads = new ArrayList<>(models.values());
        Runnable end = closed == null ? () -> {} : closed;
        if (pads.isEmpty()) {
            new Sheet(a).setTitle(Lang.any(a, "Buttons")).setMessage(Lang.any(a, "Connect a controller by Bluetooth or USB, then open this again."))
                    .setPositiveButton(Lang.any(a, "Close"), null).setOnDismissListener(x -> end.run()).show();
            return;
        }
        if (pads.size() == 1) { edit(a, pads.get(0), saved, end); return; }
        pads.sort((p, q) -> Boolean.compare(q.getId() == last, p.getId() == last));
        String[] names = new String[pads.size()];
        for (int i = 0; i < names.length; i++) names[i] = PadPrefs.name(pads.get(i));
        boolean[] picked = {false};
        new Sheet(a).setTitle(Lang.any(a, "Choose a controller"))
                .setItems(names, (x, i) -> { picked[0] = true; edit(a, pads.get(i), saved, end); })
                .setOnDismissListener(x -> { if (!picked[0]) end.run(); }).show();
    }

    private static void edit(Activity a, InputDevice d, Runnable saved, Runnable closed) {
        N64PadMap m = N64PadMap.parse(PadPrefs.n64(a, d));
        Sheet.Body box = new Sheet.Body(a);
        box.text(Lang.any(a, "Choose a Nintendo 64 button, then press the button you want on your controller."));
        box.note(Lang.any(a, "The analog stick is the left stick. The right stick always works as the C buttons."));
        int n = N64PadMap.TARGETS.length;
        Ui.Setting[] rows = new Ui.Setting[n];
        Button[] clear = new Button[n];
        Runnable show = () -> {
            for (int t = 0; t < n; t++) {
                rows[t].value(value(a, d, m, t));
                clear[t].setVisibility(m.source[t] == N64PadMap.NONE ? View.INVISIBLE : View.VISIBLE);
            }
        };
        for (int i = 0; i < n; i++) {
            int t = i;
            String name = Lang.any(a, N64PadMap.NAMES[t]);
            rows[t] = new Ui.Setting(a, "🎮", name, v -> capture(a, d, name, src -> {
                int other = m.assign(t, src);
                show.run();
                if (other == N64PadMap.NONE) return;
                String o = Lang.any(a, N64PadMap.NAMES[other]);
                say(a, m.source[other] == N64PadMap.NONE ? Lang.format(a, "{} has no button now.", o) : Lang.format(a, "{} is now on {}.", o, button(a, d, m.source[other])));
            }));
            clear[t] = Ui.button(a, Lang.any(a, "Clear"), Ui.Kind.QUIET, v -> { m.clear(t); rows[t].view.requestFocus(); show.run(); });
            clear[t].setContentDescription(Lang.any(a, "Clear") + ": " + name);
            LinearLayout line = new LinearLayout(a);
            line.setGravity(Gravity.CENTER_VERTICAL);
            line.setClipChildren(false);
            LinearLayout.LayoutParams lp = Ui.weight();
            lp.setMarginStart(-rows[t].view.getPaddingStart());   // its icon on the sheet's edge, as a row alone (Sheet.Body.row)
            line.addView(rows[t].view, lp);
            line.addView(clear[t], Ui.wrap());
            box.row(line);
        }
        show.run();
        new Sheet(a).setTitle(Lang.any(a, "Buttons") + " · " + PadPrefs.name(d)).setView(box)
                .setPositiveButton(Lang.any(a, "Save"), (x, w) -> keep(a, d, m, saved))
                .setNeutralButton(Lang.any(a, "Reset to default"), (x, w) -> { m.reset(); keep(a, d, m, saved); })
                .setNegativeButton(Lang.any(a, "Cancel"), null)
                .setOnDismissListener(x -> closed.run()).show();
    }

    private static void keep(Activity a, InputDevice d, N64PadMap m, Runnable saved) {
        PadPrefs.n64(a, d, m.spec());
        if (saved != null) saved.run();
    }

    private static void say(Activity a, String s) { dev.peanuts.ui.Toasts.makeText(a, s, Toast.LENGTH_LONG).show(); }

    /** What presses a Nintendo 64 button now, as its row says it */
    private static String value(Activity a, InputDevice d, N64PadMap m, int target) {
        int s = m.source[target];
        if (!N64PadMap.isC(target)) return s == N64PadMap.NONE ? Lang.any(a, "None") : button(a, d, s);
        return s == N64PadMap.NONE ? Lang.any(a, "Right stick") : Lang.format(a, "{} or the right stick", button(a, d, s));
    }

    /** A source as this controller names it: ZL on a Switch Pro Controller, LT on an Xbox one */
    private static String button(Activity a, InputDevice d, int src) {
        String kind = PadView.kind(PadPrefs.kind(d));
        String part = PadSetup.parts(kind, d.getVendorId(), d.getProductId(), PadPrefs.parts(a, d)).get(PadMap.SOURCES[src]);
        return part == null ? PadMap.label(src) : Lang.any(a, PadSetup.partName(part, PadPrefs.get(a, d).layout, kind));
    }

    /** Waits for one button of the controller (a key, an analog trigger or the hat) and hands it on when it is let go, so it does nothing in the screen behind */
    private static void capture(Activity a, InputDevice d, String name, IntConsumer picked) {
        AlertDialog[] shown = {null};
        boolean[] done = {false};
        N64Pad.Held held = new N64Pad.Held((src, down) -> {
            if (down || done[0]) return;
            done[0] = true;
            shown[0].dismiss();
            picked.accept(src);
        });
        TextView t = Ui.small(a, Lang.format(a, "Press the button on your controller for {}. Triggers work too.", name));
        t.setTextSize(16);
        t.setFocusable(true);
        t.setFocusableInTouchMode(true);
        t.setOnGenericMotionListener((v, e) -> {
            if ((e.getSource() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK || e.getAction() != MotionEvent.ACTION_MOVE) return false;
            if (e.getDeviceId() == d.getId()) held.axes(trigger(e, true), trigger(e, false), e.getAxisValue(MotionEvent.AXIS_HAT_X), e.getAxisValue(MotionEvent.AXIS_HAT_Y));
            return true;
        });
        shown[0] = new Sheet(a).setTitle(name).setView(t).setNegativeButton(Lang.any(a, "Cancel"), null)
                .setOnKeyListener((x, code, e) -> {   // before the dialog's views: the D-pad would move the focus, B would close it
                    int src = N64PadMap.sourceOfKey(code);
                    if (src == N64PadMap.NONE || !PadPrefs.gamepad(e.getDevice())) return false;   // Back, a keyboard: the dialog's own
                    if (e.getDeviceId() == d.getId() && e.getRepeatCount() == 0) held.key(src, e.getAction() == android.view.KeyEvent.ACTION_DOWN);
                    return true;
                }).show();
        t.requestFocus();
    }

    /** A trigger's pull, 0..1, wherever the controller has it: its own axis, the brake or gas one, or Z / RZ on a pad Android has no layout for (ZAxes) */
    static float trigger(MotionEvent e, boolean left) {
        if (PadView.zTriggers(e)) return ZAxes.pressed(e.getAxisValue(left ? MotionEvent.AXIS_Z : MotionEvent.AXIS_RZ));
        return Math.max(e.getAxisValue(left ? MotionEvent.AXIS_LTRIGGER : MotionEvent.AXIS_RTRIGGER), e.getAxisValue(left ? MotionEvent.AXIS_BRAKE : MotionEvent.AXIS_GAS));
    }
}
