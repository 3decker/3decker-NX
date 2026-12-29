"""A wired Xbox 360 kind of controller Android makes no gamepad of (UsbPad, Xbox360Report, UsbAttach), in both launchers: the app reads its reports over USB while a game
runs, as an Android controller's events, and sends the game's rumble to its motors. The report and what the game is given of it are checked on the JVM
(Xbox360ReportJvmTest); the wiring by reading the sources. 3DECKER-NX: after Peanuts Native #3658 (skirnefta, davdxpx; GPL-3.0)"""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = 'android/app/src/main/java/dev/nxnative/android'
APP, S2 = REPO / J, REPO / 's2' / J
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/Xbox360ReportJvmTest.java'
MANIFEST = REPO / 'android/app/src/main/AndroidManifest.xml'


def read(p): return p.read_text(encoding='utf-8')


def method(t, start):
    i = t.index(start)
    return t[i:t.index('\n    }\n', i)]


class Report(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
    def test_reports_and_releases(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-d', t, str(APP / 'Xbox360Report.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.Xbox360ReportJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class Wiring(unittest.TestCase):
    def test_both_launchers_have_the_same_files(self):
        for f in ('UsbPad.java', 'Xbox360Report.java'):
            self.assertEqual((APP / f).read_bytes(), (S2 / f).read_bytes(), f)

    def test_constants_match_android(self):
        t = read(APP / 'Xbox360Report.java')
        self.assertIn('KEY_A = 96, KEY_B = 97, KEY_X = 99, KEY_Y = 100, KEY_L1 = 102, KEY_R1 = 103, KEY_THUMBL = 106, KEY_THUMBR = 107, KEY_START = 108', t)
        self.assertIn('KEY_SELECT = 109, KEY_MODE = 110', t)
        self.assertIn('AXIS_X = 0, AXIS_Y = 1, AXIS_Z = 11, AXIS_RZ = 14, AXIS_HAT_X = 15, AXIS_HAT_Y = 16, AXIS_LTRIGGER = 17, AXIS_RTRIGGER = 18', t)

    def test_only_an_xbox_360_interface_android_does_not_drive(self):
        t = read(APP / 'UsbPad.java')
        self.assertIn('USB_CLASS_VENDOR_SPEC && f.getInterfaceSubclass() == 0x5d && f.getInterfaceProtocol() == 1', t)
        self.assertIn('i.supportsSource(InputDevice.SOURCE_GAMEPAD)', t)
        offer = method(t, 'private void offer(')
        self.assertLess(offer.index('if (android(d))'), offer.index('usb.hasPermission(d)'))
        self.assertIn('|| android(d)) return;', method(t, 'private void open('))   # looked at again after the question: claiming would take it from Android's driver
        self.assertIn('SETTLE_MS); }', t)   # a plug-in: Android has its time to make a gamepad of it first

    def test_a_no_is_kept(self):
        t = read(APP / 'UsbPad.java')
        offer = method(t, 'private void offer(')
        self.assertLess(offer.index('if (waitUntil == 0 && refused().contains(model(d)))'), offer.index('usb.requestPermission('))   # no start asks again
        self.assertLess(offer.index('ui.postDelayed('), offer.index('usb.requestPermission('))   # Android's own grant after the attach broadcast
        self.assertIn('if (!asked.add(d.getDeviceName())) return;', offer)   # once a connection
        self.assertIn('refused(d, !yes);', t)
        self.assertEqual(t.count('usb.requestPermission('), 1)

    def test_every_press_is_let_go(self):
        t = read(APP / 'UsbPad.java')
        gone = t[t.index('ACTION_USB_DEVICE_DETACHED.equals(act)'):]
        self.assertLess(gone.index('l.leave();'), gone.index('links.remove('))   # while it still has its player
        self.assertLess(gone.index('links.remove('), gone.index('host.gone('))
        close = method(t, 'private void open(') and t[t.index('void close() {'):]
        self.assertLess(close.index('reader.join()'), close.index('c.close()'))   # never closed under a read
        for app in (APP, S2):
            g = read(app / 'GameActivity.java')
            self.assertIn('if (usbPads != null) usbPads.focus(hasFocus);', method(g, 'public void onWindowFocusChanged('))
            self.assertIn('deviceAxes.computeIfAbsent(usb.id, x -> Xbox360Report.AXES)', g)   # releaseGameInput centres its sticks

    def test_manifest(self):
        m = read(MANIFEST)
        a = re.search(r'<activity android:name="\.UsbAttach"[^>]*>(.*?)</activity>', m, re.S)
        self.assertIn('android:enabled="false"', a.group(0))   # until the first yes: no other phone is asked anything at a plug-in
        self.assertIn('Theme.NoDisplay', a.group(0))
        self.assertIn('android.hardware.usb.action.USB_DEVICE_ATTACHED', a.group(1))
        self.assertRegex(m, r'<uses-feature android:name="android\.hardware\.usb\.host" android:required="false" />')
        self.assertNotRegex(m, r'uses-permission[^>]*usb')
        f = read(REPO / 'android/app/src/main/res/xml/usb_pads.xml')
        self.assertIn('<usb-device vendor-id="13623" class="255" subclass="93" protocol="1" />', f)
        self.assertIn('finish();', read(APP / 'UsbAttach.java'))

    def test_game_activity(self):
        for app in (APP, S2):
            t = read(app / 'GameActivity.java')
            with self.subTest(app=app):
                self.assertLess(t.index('order.start(now);'), t.index('usbStart();   // after the order'))
                self.assertIn('if (usbPads != null) { usbPads.stop(); usbPads = null; }', method(t, 'protected void onDestroy()'))
                self.assertIn('@Override public void key(KeyEvent e) { dispatchKeyEvent(e); }', t)   # the way of Android's own controllers
                self.assertIn('@Override public void motion(MotionEvent e) { dispatchGenericMotionEvent(e); }', t)
                self.assertEqual(t.count('new Rumble('), 1)   # one place makes the Rumble, and gives it the motors before the first route
                make = method(t, 'private void startRumble()')
                steps = [make.index(s) for s in ('new Rumble(', 'r.own(d -> usbPads == null ? null : usbPads.motor(d));', 'r.start()', 'r.route(p)')]
                self.assertEqual(steps, sorted(steps))

    def test_the_text_is_in_every_language(self):
        text = re.search(r'REFUSED = "([^"]+)"', read(APP / 'UsbPad.java')).group(1)
        for f in (REPO / 'android/app/src/main/assets/3decker-nx/i18n').glob('*.tsv'):
            self.assertIn('\n' + text + '\t', read(f), f.name)


if __name__ == '__main__':
    unittest.main()
