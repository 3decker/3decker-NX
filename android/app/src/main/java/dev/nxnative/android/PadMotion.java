package dev.nxnative.android;

import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.view.InputDevice;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * A gamepad's own motion sensors (a DualSense's gyroscope and accelerometer) as the player's six-axis sensor: InputDevice.getSensorManager() of the pad (Android 12+; the
 * launcher's minSdk is 33), the samples to Native.padMotion (host: nxhost_input_motion, which takes the gyro's rest offset off and hands them to the six-axis sensor). Nothing
 * of the phone's own sensors is touched (the host's motion thread does that). A pad that gives no gyroscope (the kernel driver of its Bluetooth link does not expose it, or the
 * pad has none) is logged once: the phone's sensors stay player 1's until controller motion arrives. 3DECKER-NX: the sensors can come after the pad (Android adds the
 * kernel devices of one controller one by one), so a pad without them is looked at again when Android says it changed, and twice on its own; a pad with only an
 * accelerometer still tilts (the host works its turn out: pad_motion.h); each maker's axes are turned to the game's (PadFrame). Sensors run only while the screen is resumed and the game
 * is not paused, as the phone's do (GameActivity). Registered at 200 Hz, the most Android gives an app without the high-sampling-rate permission.
 */
final class PadMotion {
    private static final int PERIOD_US = 5000;
    private final Map<Integer, Pad> pads = new HashMap<>();   // main thread only
    private volatile HandlerThread thread;
    private volatile Handler handler;   // read by the sensor thread too
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Set<Integer> said = new HashSet<>();   // the pads whose missing sensors are in the log
    private volatile boolean on;

    /** One pad: its sensors (gyro null: it has none), and the last accelerometer sample (the gyroscope sample is sent with it) */
    private final class Pad implements SensorEventListener {
        final int id; int from; final String name;   // from: the device whose sensors these are (PadSibling)
        final SensorManager sm; final Sensor acc, gyro;
        final int turn;   // PadFrame
        private final float[] a = new float[3], w = new float[3]; private boolean haveA, dead;   // handler thread
        private volatile boolean registered;
        Pad(int id, String name, SensorManager sm, Sensor acc, Sensor gyro, int turn) { this.id = id; this.name = name; this.sm = sm; this.acc = acc; this.gyro = gyro; this.turn = turn; }
        @Override public void onSensorChanged(SensorEvent e) {
            if (dead) return;
            int type = e.sensor.getType();
            if (type == Sensor.TYPE_ACCELEROMETER) {
                PadFrame.turn(turn, e.values, a); haveA = true;
                if (gyro != null) return;
                w[0] = w[1] = w[2] = Float.NaN;   // no gyroscope: the host works the turn out from gravity
            } else if (type == Sensor.TYPE_GYROSCOPE && haveA) PadFrame.turn(turn, e.values, w);
            else return;
            if (!Native.padMotion(id, a[0], a[1], a[2], w[0], w[1], w[2])) {
                dead = true;   // the host takes no controller motion: stop asking
                if (handler != null) handler.post(() -> unregister(this));
            }
        }
        @Override public void onAccuracyChanged(Sensor s, int accuracy) {}
    }

    /** 3DECKER-NX: the motion a controller gives, for the Controllers page: 2 gyroscope and accelerometer, 1 accelerometer alone (tilt), 0 none through Android. Off the UI thread */
    static int gives(InputDevice d) {
        if (android.os.Build.VERSION.SDK_INT < 31) return 0;
        List<InputDevice> all = new java.util.ArrayList<>();
        List<String> names = new java.util.ArrayList<>();
        for (int id : InputDevice.getDeviceIds()) { InputDevice o = InputDevice.getDevice(id); if (o != null && id != d.getId()) { all.add(o); names.add(o.getName()); } }
        int at = PadSibling.of(d.getName(), names);
        SensorManager own = d.getSensorManager(), beside = at < 0 ? null : all.get(at).getSensorManager();
        for (SensorManager sm : new SensorManager[] {own, beside})
            if (sm != null && sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) != null && sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE) != null) return 2;
        return own != null && own.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) != null ? 1 : 0;
    }

    /** 3DECKER-NX: a sample of a controller the app reads over USB (UsbPad: PlayStation's, whose axes Android gives as they are); on its reader's thread */
    void feed(int id, float[] acc, float[] gyro) {
        if (!on) return;   // paused, or not on the screen
        if (usbTurn < 0) { String axes = android.system.Os.getenv("DM_MOTION_AXES"); usbTurn = PadFrame.of(PadFrame.SONY, axes != null && !axes.isEmpty()); }
        float[] a = new float[3], w = new float[3];
        PadFrame.turn(usbTurn, acc, a); PadFrame.turn(usbTurn, gyro, w);
        Native.padMotion(id, a[0], a[1], a[2], w[0], w[1], w[2]);
    }
    private volatile int usbTurn = -1;

    /** A gamepad with a player (GameActivity.padConnected) */
    void attach(int deviceId) {
        if (pads.containsKey(deviceId)) return;
        look(deviceId);
        if (pads.containsKey(deviceId) && pads.get(deviceId) == null) for (int ms : new int[] {500, 2500}) main.postDelayed(() -> again(deviceId), ms);
    }

    /** 3DECKER-NX: another look at a pad that had no sensors, or no gyroscope */
    private void again(int deviceId) {
        if (!pads.containsKey(deviceId)) return;   // gone
        Pad had = pads.get(deviceId);
        if (had != null && had.gyro != null) return;
        InputDevice d = InputDevice.getDevice(deviceId);
        if (d == null) return;
        if (had != null) { if (android.os.Build.VERSION.SDK_INT < 31 || d.getSensorManager().getDefaultSensor(Sensor.TYPE_GYROSCOPE) == null) return; unregister(had); }
        pads.remove(deviceId); look(deviceId);
    }

    /** 3DECKER-NX: Android changed a device (GameActivity.onInputDeviceChanged): perhaps it has its sensors now. Not at once: Android can lock up when a sensor is asked for
     *  while its devices are still changing (SDL waits the same way) */
    void changed(int deviceId) {
        if (pads.containsKey(deviceId)) main.postDelayed(() -> again(deviceId), 300);
    }

    private void look(int deviceId) {
        InputDevice d = InputDevice.getDevice(deviceId);
        if (d == null) return;
        SensorManager sm = android.os.Build.VERSION.SDK_INT >= 31 ? d.getSensorManager() : null;   // 3DECKER-NX: a pad's own sensors are Android 12+; none before

        Sensor acc = sm == null ? null : sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), gyro = sm == null ? null : sm.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
        // 3DECKER-NX: the sensors on a device of their own beside the controller (AYN handhelds, PadSibling)
        InputDevice own = d;
        if (acc == null || gyro == null) {
            InputDevice s = sibling(d);
            SensorManager m = s == null ? null : s.getSensorManager();
            Sensor sa = m == null ? null : m.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), sg = m == null ? null : m.getDefaultSensor(Sensor.TYPE_GYROSCOPE);
            if (sa != null && sg != null) { own = s; sm = m; acc = sa; gyro = sg; if (said.add(-1 - deviceId)) Native.note("padmotion: " + d.getName() + ": its sensors are on \"" + s.getName() + "\""); }
        }
        if (acc == null) {
            List<Sensor> all = sm == null ? null : sm.getSensorList(Sensor.TYPE_ALL);
            if (said.add(deviceId)) Native.note("padmotion: " + d.getName() + " has no " + (gyro == null ? "gyroscope or accelerometer" : "accelerometer") + " through Android (sensors: " + (all == null || all.isEmpty() ? "none" : all.size()) + ")");
            pads.put(deviceId, null);   // asked again when a device comes or changes (added, changed)
            return;
        }
        String axes = android.system.Os.getenv("DM_MOTION_AXES");   // the game's environment is set (GameActivity.hostSetup comes after Native.start)
        int turn = PadFrame.of(own.getVendorId(), axes != null && !axes.isEmpty());
        Pad p = new Pad(deviceId, d.getName(), sm, acc, gyro, turn);
        p.from = own.getId();
        pads.put(deviceId, p);
        Native.note("padmotion: " + p.name + ": gyroscope " + (gyro == null ? "none" : gyro.getName()) + ", accelerometer " + acc.getName() + PadFrame.name(turn));
        if (on) register(p);
    }

    /** 3DECKER-NX: the device "<name> Motion Sensors" beside a controller without sensors, unless another controller has it; null: none, one that is not clear, or Android 11 and older */
    private InputDevice sibling(InputDevice pad) {
        if (android.os.Build.VERSION.SDK_INT < 31) return null;
        List<InputDevice> all = new java.util.ArrayList<>();
        List<String> names = new java.util.ArrayList<>();
        Set<Integer> taken = new HashSet<>();
        for (Pad p : pads.values()) if (p != null && p.id != pad.getId()) taken.add(p.from);
        for (int id : InputDevice.getDeviceIds()) {
            if (taken.contains(id)) continue;   // two controllers of one name: never one's motion for both
            InputDevice d = InputDevice.getDevice(id);
            if (d != null && d.getId() != pad.getId()) { all.add(d); names.add(d.getName()); }
        }
        int at = PadSibling.of(pad.getName(), names);
        return at < 0 ? null : all.get(at);
    }

    /** 3DECKER-NX: a device came (GameActivity.onInputDeviceAdded): perhaps the sensors of a controller that had none; they can come after it */
    void added(int deviceId) {
        InputDevice d = InputDevice.getDevice(deviceId);
        if (d == null || !PadSibling.sensors(d.getName())) return;
        for (Integer id : new java.util.ArrayList<>(pads.keySet())) if (pads.get(id) == null) main.postDelayed(() -> again(id), 300);
    }

    /** A gamepad is gone (GameActivity.onInputDeviceRemoved) */
    void detach(int deviceId) {
        for (Map.Entry<Integer, Pad> e : pads.entrySet()) {   // 3DECKER-NX: only its sensors' device went: the controller stays, without them
            Pad had = e.getValue();
            if (had != null && had.from == deviceId && had.id != deviceId) { unregister(had); e.setValue(null); }
        }
        said.remove(deviceId); said.remove(-1 - deviceId);
        Pad p = pads.remove(deviceId);
        if (p != null) unregister(p);
    }

    /** The screen is resumed and the game runs: the sensors on */
    void resume() {
        if (on) return;
        on = true;
        for (Pad p : pads.values()) if (p != null) register(p);
    }

    /** The screen pauses or the game is paused: the sensors off */
    void pause() {
        if (!on) return;
        on = false;
        for (Pad p : pads.values()) if (p != null) unregister(p);
    }

    /** The screen goes */
    void release() {
        pause(); pads.clear(); main.removeCallbacksAndMessages(null);
        if (thread != null) { thread.quitSafely(); thread = null; handler = null; }
    }

    private void register(Pad p) {
        if (p.registered) return;
        if (thread == null) { thread = new HandlerThread("pad motion"); thread.start(); handler = new Handler(thread.getLooper()); }
        boolean a = p.sm.registerListener(p, p.acc, PERIOD_US, 0, handler), g = p.gyro == null || p.sm.registerListener(p, p.gyro, PERIOD_US, 0, handler);
        p.registered = a || g;
        if (!a || !g) Native.note("padmotion: " + p.name + ": the sensors did not register (accelerometer " + a + ", gyroscope " + g + ")");
    }

    private void unregister(Pad p) {
        p.sm.unregisterListener(p);
        p.registered = false;
    }
}
