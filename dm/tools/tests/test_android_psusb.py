"""3DECKER-NX: the motion of a PlayStation controller on a USB cable, read by the app when Android gives none (PsReport, PsUsb, UsbPad; the launcher's PsCable, PsProbe).
The reports are checked on the JVM with made-up ones (PsReportJvmTest); the rules that keep a controller from ending up without buttons, by reading the sources"""
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import javarun

REPO = Path(__file__).resolve().parents[3]
J = 'android/app/src/main/java/dev/nxnative/android'
APP, S2 = REPO / J, REPO / 's2' / J
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/PsReportJvmTest.java'
PAGE = REPO / 'android/app/src/main/java/dev/peanuts/controllers/ControllersActivity.java'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def read(p): return p.read_text(encoding='utf-8')


def method(t, start, end='\n    }\n'):
    i = t.index(start)
    return t[i:t.index(end, i)]


class Report(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'JDK required')
    def test_reports_on_the_jvm(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', t] + [str(APP / f) for f in ('PsReport.java', 'Xbox360Report.java', 'PadFrame.java')] + [str(TEST)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', t, 'dev.nxnative.android.PsReportJvmTest'], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr)


class NeverWithoutButtons(unittest.TestCase):
    def setUp(self): self.t = read(APP / 'UsbPad.java')

    def steps(self, t, *what):
        at = [t.index(w) for w in what]
        self.assertEqual(at, sorted(at), what)

    def test_both_launchers_have_the_same_files(self):
        for f in ('PsReport.java', 'PsUsb.java', 'UsbPad.java', 'PadMotion.java', 'PadFrame.java'):
            self.assertEqual((APP / f).read_bytes(), (S2 / f).read_bytes(), f)

    def test_only_when_turned_on_allowed_clear_and_without_motion(self):
        ps = method(self.t, 'private void ps(UsbDevice d)')
        self.steps(ps, 'left.contains(name)', 'PsUsb.on(a).contains(model(d))', '!usb.hasPermission(d)', 'own.size() > 1', 'gives > 0 && !PsUsb.testApp(a)', 'take(d, was)')
        self.assertNotIn('requestPermission', ps)   # no question comes up in a game for it
        self.assertIn('endsWith(".test")', read(APP / 'PsUsb.java'))

    def test_what_is_not_clear_goes_back(self):
        take = method(self.t, 'private void take(')
        self.steps(take, 'PsUsb.Hold.take(a)', 'h.mark()', 'usb.openDevice(d)', 'c.claimInterface(f, true)')   # marked before it is taken
        self.steps(take, '"no reports"', 'l.close();', 'host.gone(was.getId())', 'host.connected(p)', 'l.reader.start()')   # a first report and Android's copy gone, or back
        self.assertIn('Android still has it', take)
        reads = method(self.t, 'private void readPs()', '\n        }\n')
        self.assertIn('t - good > PS_SILENT_MS', reads)
        silent = method(self.t, 'private void silent(')
        self.steps(silent, 'left.add(', 'drop(l)')   # not taken again until it is unplugged

    def test_given_back_away_from_the_game_and_before_the_process_ends(self):
        for app in (APP, S2):
            g = read(app / 'GameActivity.java')
            self.assertIn('usbPads.away(true)', method(g, 'protected void onStop()'))
            self.assertIn('usbPads.away(false)', method(g, 'protected void onStart()'))
            ask = method(read(app / 'ExitRequest.java'), 'private static void ask()')
            self.steps(ask, 'UsbPad.letGo();', 'Native.requestExit(')
        back = method(self.t, 'synchronized void back(long ms)', '\n        }\n')
        self.steps(back, 'reader.join(1000)', 'c.releaseInterface(f)', 'c.close()', 'PsUsb.back(', 'hold.end(back)')

    def test_one_just_taken_is_not_lost_with_the_screen(self):
        """GameActivity drops its handler's messages as it ends, take's last step among them: stop and letGo find the controller in held"""
        take = method(self.t, 'private void take(')
        self.steps(take, 'c.claimInterface(f, true)', 'held.add(l);', 'ui.post(() -> {\n            taking.remove')
        self.assertIn('for (Link l : held) l.close();', method(self.t, '    void stop() {'))
        self.steps(method(self.t, 'static void letGo()'), 'l.close(700)', 'l.teller.awaitTermination(2,')
        close = method(self.t, 'private void close(long ms)', '\n        }\n')
        self.steps(close, 'back(ms)', 'RejectedExecutionException')   # twice does no harm

    def test_android_gets_time_to_bring_it_back_first(self):
        self.steps(method(self.t, 'private void ps(UsbDevice d)'), 'own.isEmpty() && late.add(name)', 'PadMotion.gives(was)', 'take(d, was)')

    def test_one_left_behind_is_repaired_and_a_held_one_is_not_touched(self):
        repair = method(read(APP / 'PsUsb.java'), 'static boolean repair(')
        self.steps(repair, '.length() == 0) return true', 'Hold.take(c)', 'if (h == null) return false', 'came(d, 0)', 'handOver(m, d)', 'h.end(all)')
        hold = method(read(APP / 'PsUsb.java'), 'static Hold take(', '\n        }\n')
        self.steps(hold, 'mine.compareAndSet(false, true)', 'new RandomAccessFile(', 'tryLock()')   # a second open and close in one process would drop its own lock
        self.assertIn('PsCable.repair(this);', method(read(APP / 'MainActivity.java'), 'protected void onResume()'))
        self.assertIn('ControllersBridge.repair(this);', method(read(PAGE), 'protected void onStart()'))


class Launcher(unittest.TestCase):
    def test_android_is_told_of_the_same_controllers(self):
        x = ET.parse(REPO / 'android/app/src/main/res/xml/usb_pads_ps.xml')
        ids = {(int(d.get('vendor-id')), int(d.get('product-id'))) for d in x.iter('usb-device')}
        kind = method(read(APP / 'PsReport.java'), 'static int kind(')
        self.assertEqual(ids, {(0x054c, int(p, 16)) for p in re.findall(r'product == 0x([0-9a-f]{4})', kind)})
        m = read(REPO / 'android/app/src/main/AndroidManifest.xml')
        a = re.search(r'<activity android:name="\.UsbAttachPs"[^>]*>(.*?)</activity>', m, re.S)
        self.assertIn('android:enabled="false"', a.group(0))   # off until the player turns it on
        self.assertIn('@xml/usb_pads_ps', a.group(1))

    def test_bluetooth_is_the_first_hint(self):
        t = read(PAGE)
        line = method(t, 'private String motionLine(')
        self.assertLess(line.index('First try it by Bluetooth'), line.index('turn on Motion over the cable, below'))
        self.assertLess(line.index('c.motion > 1'), line.index('ControllersBridge.CABLE'))   # a controller with motion is never told any of this
        self.assertIn('if (ControllersBridge.testApp(this)) list.addView(item("USB motion test"', t)

    def test_the_texts_are_in_every_language(self):
        page, pad = read(PAGE), read(APP / 'UsbPad.java')
        texts = ['Motion over the cable', 'In games, over the USB cable. Being tested.', 'USB motion test', 'Test app only. Lay the controller flat and still']
        for start in ('The app reads this controller over', 'This controller gives no motion over the cable.', 'This controller gives no motion here.', 'Android does not let apps read', 'Not turned on: the app needs'):
            texts.append(re.search(r'"(' + re.escape(start) + r'[^"]*)"', page).group(1))
        texts += [re.search(n + r' = "([^"]+)"', pad).group(1) for n in ('GIVEN_BACK', 'ALLOW_AGAIN')]
        files = sorted(I18N.glob('*.tsv'))
        self.assertGreaterEqual(len(files), 7)
        for f in files:
            t = read(f)
            for s in texts: self.assertRegex(t, r'(?m)^' + re.escape(s) + r'\t.', f.name)


if __name__ == '__main__':
    unittest.main()
