"""The controller calls (nn::hid) both hosts answer beside the common ones, and the hid service itself for a call neither takes over (hid_service.h). Super Mario Party 1.1.0 stopped as it started in
EndForcedVibrationSession, which the Switch 2 host had and the Switch 1 host did not (reports #4415, #4416). The host's own C over stand-ins, on this computer: no game ran."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm' / 'tools'))
from a32 import hostsigs  # noqa: E402

HOSTS = [ROOT / 'dm/host', ROOT / 's2/dm/host']
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)

# As the SDK declares them; clang gives each its linker name, which the take-overs must have to the letter
DECLS = r'''
namespace nn { namespace util { template <int N, typename T> struct BitFlagSet { unsigned long v[(N + 63) / 64]; }; }
namespace hidbus { struct BusHandle; enum BusType : int {}; bool GetBusHandle(BusHandle *, const unsigned &, BusType); }
namespace hid { struct NpadStyleTag; struct NpadButton; struct KeyboardLockKeyEvent; struct ConsoleSixAxisSensorHandle; struct VibrationDeviceHandle; struct VibrationGcErmCommand;
struct NpadGcState; struct NpadPalmaState; struct NpadLarkState; struct NpadHandheldLarkState; struct NpadLuciaState; struct NpadLagerState;
void BeginForcedVibrationSession(); void EndForcedVibrationSession();
void InitializeConsoleSixAxisSensor(); void GetSixAxisSensorHandle(ConsoleSixAxisSensorHandle *); void StartSixAxisSensor(const ConsoleSixAxisSensorHandle &); void StopSixAxisSensor(const ConsoleSixAxisSensorHandle &);
void SetSevenSixAxisSensorFusionStrength(float);
void EnableNpadAnalogStickCenterClamp(); void DisableNpadAnalogStickCenterClamp();
void SetNpadCaptureButtonAssignment(util::BitFlagSet<32, NpadStyleTag>, util::BitFlagSet<64, NpadButton>); void ClearNpadCaptureButtonAssignment();
void EnableUsbFullKeyController(bool); bool IsUsbFullKeyControllerEnabled(); bool IsUsbFullKeyControllerConnected(const unsigned &);
void SendKeyboardLockKeyEvent(util::BitFlagSet<32, KeyboardLockKeyEvent>); void SendVibrationGcErmCommand(const VibrationDeviceHandle &, const VibrationGcErmCommand &);
#define PAD(n) void GetNpadState(n *, const unsigned &); int GetNpadStates(n *, int, const unsigned &);
PAD(NpadGcState) PAD(NpadPalmaState) PAD(NpadLarkState) PAD(NpadHandheldLarkState) PAD(NpadLuciaState) PAD(NpadLagerState)
} }
using namespace nn;
void all(hidbus::BusHandle *b, unsigned &u, hid::ConsoleSixAxisSensorHandle *c, hid::VibrationDeviceHandle &v, hid::VibrationGcErmCommand &g) {
    hidbus::GetBusHandle(b, u, {}); hid::BeginForcedVibrationSession(); hid::EndForcedVibrationSession();
    hid::InitializeConsoleSixAxisSensor(); hid::GetSixAxisSensorHandle(c); hid::StartSixAxisSensor(*c); hid::StopSixAxisSensor(*c); hid::SetSevenSixAxisSensorFusionStrength(1);
    hid::EnableNpadAnalogStickCenterClamp(); hid::DisableNpadAnalogStickCenterClamp(); hid::SetNpadCaptureButtonAssignment({}, {}); hid::ClearNpadCaptureButtonAssignment();
    hid::EnableUsbFullKeyController(true); hid::IsUsbFullKeyControllerEnabled(); hid::IsUsbFullKeyControllerConnected(u); hid::SendKeyboardLockKeyEvent({}); hid::SendVibrationGcErmCommand(v, g);
#undef PAD
#define PAD(n) hid::GetNpadState((hid::n *)0, u); hid::GetNpadStates((hid::n *)0, 1, u);
    PAD(NpadGcState) PAD(NpadPalmaState) PAD(NpadLarkState) PAD(NpadHandheldLarkState) PAD(NpadLuciaState) PAD(NpadLagerState)
}
'''

# What a game for up to four players with one Joy-Con each, held sideways, calls (nn::hid names, any overload)
PARTY = '''InitializeNpad SetSupportedNpadStyleSet GetSupportedNpadStyleSet SetSupportedNpadIdType GetNpadStyleSet GetNpadState GetNpadStates BindNpadStyleSetUpdateEvent SetNpadJoyHoldType GetNpadJoyHoldType
SetNpadJoyAssignmentModeSingle SetNpadJoyAssignmentModeDual GetNpadJoyAssignment MergeSingleJoyAsDualJoy SwapNpadAssignment StartLrAssignmentMode StopLrAssignmentMode DisconnectNpad
SetNpadHandheldActivationMode GetNpadHandheldActivationMode SetNpadCommunicationMode GetNpadCommunicationMode GetPlayerLedPattern GetNpadControllerColor ShowControllerSupport ShowControllerStrapGuide
ShowControllerFirmwareUpdate GetVibrationDeviceHandles GetVibrationDeviceInfo InitializeVibrationDevice SendVibrationValue GetActualVibrationValue IsVibrationPermitted IsVibrationDeviceMounted
BeginForcedVibrationSession EndForcedVibrationSession GetSixAxisSensorHandles GetSixAxisSensorHandle StartSixAxisSensor StopSixAxisSensor GetSixAxisSensorState GetSixAxisSensorStates IsSixAxisSensorAtRest
EnableSixAxisSensorFusion IsSixAxisSensorFusionEnabled SetSixAxisSensorFusionParameters GetSixAxisSensorFusionParameters ResetSixAxisSensorFusionParameters SetGyroscopeZeroDriftMode GetGyroscopeZeroDriftMode
InitializeConsoleSixAxisSensor InitializeSevenSixAxisSensor StartSevenSixAxisSensor StopSevenSixAxisSensor GetSevenSixAxisSensorStates EnableUnintendedHomeButtonInputProtection'''.split()

# the console's own motion sensor, one take-over a line
CONSOLE = re.compile(r'HLE_FORCE\("_ZN2nn3hid\d+(?:InitializeConsoleSix|\w+SixAxisSensor(?:Handle)?E\w*ConsoleSixAxisSensorHandle|SetSevenSix)')

HEAD = r'''
#undef NDEBUG
#include <assert.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint32_t Result;
#define RES_OK 0u
#define HLE_FORCE(mangled, why, ret, cname, ...) static __attribute__((unused)) ret cname(__VA_ARGS__)
static __attribute__((unused)) char said[1 << 15]; static __attribute__((unused)) int lines;
static __attribute__((unused)) void say(const char *f, ...) { va_list a; va_start(a, f); size_t n = strlen(said); vsnprintf(said + n, sizeof said - n, f, a); va_end(a); strcat(said, "\n"); lines++; }
#define LOG(...) say(__VA_ARGS__)
typedef struct { int64_t sampling; uint64_t buttons; int32_t lx, ly, rx, ry; uint32_t attributes, _pad; } NpadState;
static __attribute__((unused)) uint32_t asked;
static __attribute__((unused)) void fill(NpadState *s, uint32_t id, uint32_t style) { (void)id; asked = style; memset(s, 0, sizeof *s); s->sampling = 7; }
'''

CALLS = r'''
int main(void) {
    uint32_t id = 0, h = 0xa5a5a5a5; uint8_t s[0x40];
    assert(h_hid_VibForceBegin() RET && h_hid_VibForceEnd() RET);
    assert(h_hid_ConsoleSixInit() == RES_OK); h_hid_ConsoleSixHandle(&h); assert(h == 0x13); h_hid_ConsoleSixHandle(NULL);
    assert(h_hid_ConsoleSixStart(&h) == RES_OK && h_hid_ConsoleSixStop(&h) == RES_OK && h_hid_SevenStrength(1) == RES_OK);
    h = 0xa5a5a5a5; assert(!h_hidbus_Handle(&h, &id, 0) && h == 0xa5a5a5a5);
    memset(s, 0xa5, sizeof s); h_hid_StateGc((NpadState *)s, &id); assert(asked == 1u << 5 && s[0] == 7 && !s[0x28] && !s[0x2f] && s[0x30] == 0xa5);   /* the triggers too, and no further */
    memset(s, 0xa5, sizeof s); assert(h_hid_StatesLucia((NpadState *)s, 16, &id) == 1 && asked == 1u << 9 && !s[0x20] && !s[0x27] && s[0x28] == 0xa5);
    memset(s, 0xa5, sizeof s); assert(h_hid_StatesLager((NpadState *)s, 0, &id) == 0 && s[0] == 0xa5);
    h_hid_StateHandheldLark((NpadState *)s, &id); assert(asked == 1u << 8 && !s[0x2f] && s[0x30] == 0xa5);
    assert(h_hid_ClampOn() == RES_OK && h_hid_CaptureBtn() == RES_OK && !h_hid_UsbPadQ() && !h_hid_UsbPadConn(&id) && !lines);
    return 0;
}
'''

SERVICE = r'''
int main(void) {
    uint32_t copy = 0;
    assert(hid_service_answer(210, &copy) == RES_OK && lines == 1 && strstr(said, "hid service: command 210 (EndPermitVibrationSession) accepted") && !strstr(said, "RED"));
    assert(hid_service_answer(210, &copy) == RES_OK && lines == 1);
    assert(hid_service_answer(103, &copy) == 0x1ba0au && lines == 3 && strstr(said, "command 103 (ActivateNpad) is not served: refused"));
    assert(strstr(said, "[RED] sf: the game connects to service hid itself, which the host does not serve"));   /* the words reports have had: Feedback.java sends that line as before */
    assert(hid_service_answer(103, &copy) == 0x1ba0au && hid_service_answer(999, &copy) == 0x1ba0au && hid_service_answer(998, &copy) == 0x1ba0au);
    assert(lines == 4 && strstr(said, "command 999 (no name known)") && !strstr(said, "998") && !copy);
    for (size_t i = 0; i < sizeof g_hid_cmds / sizeof *g_hid_cmds; i++) assert(!i || g_hid_cmds[i].cmd > g_hid_cmds[i - 1].cmd);
    for (unsigned c = 0; c < 4000; c++) hid_service_answer(c, &copy);
    assert(strlen(said) < sizeof said);
    return 0;
}
'''


def taken_over(host):
    """the SDK names this host takes over, those its macros make included"""
    out = []
    for p in sorted(host.glob('*.c')):
        src = hostsigs.COMMENT.sub(' ', p.read_text(encoding='utf-8'))
        for x in [src] + hostsigs._macros(src):
            out += [''.join(re.findall(r'"([^"]*)"', m.group(1))) for m in hostsigs.HEAD.finditer(x)]
    return [n for n in out if n.startswith('_ZN2nn')]


def part(text, start, end=None):
    i = text.index(start)
    return text[i:text.index(end, i)] if end else text[i:]


@unittest.skipUnless(CC, 'no C compiler')
class HidService(unittest.TestCase):
    def run_c(self, src):
        with tempfile.TemporaryDirectory() as t:
            c, exe = Path(t) / 't.c', Path(t) / 't.exe'
            c.write_text(src, encoding='utf-8')
            r = subprocess.run([CC, '-std=gnu11', '-O1', '-Wall', '-Werror', '-Wno-deprecated-declarations', '-Wno-unknown-warning-option', '-Wno-unused-but-set-global', '-o', str(exe), str(c)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True, encoding='utf-8', timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_answers(self):
        for host in HOSTS:
            s = (host / 'hle_hid.c').read_text(encoding='utf-8')
            src = part(s, 'HLE_FORCE("_ZN2nn3hid27BeginForcedVibrationSessionEv"', 'HLE_FORCE("_ZN2nn3hid23GetActualVibrationValueE')
            src += ''.join(line + '\n' for line in s.splitlines() if CONSOLE.match(line))
            src += part(s, 'HLE_FORCE("_ZN2nn6hidbus12GetBusHandle')
            void = 'void, h_hid_VibForceBegin' in s   # the Switch 2 host's return nothing
            with self.subTest(host=host.parts[-3]):
                self.run_c(HEAD + src + CALLS.replace('h_hid_VibForceBegin() RET && h_hid_VibForceEnd() RET', '(h_hid_VibForceBegin(), h_hid_VibForceEnd(), 1)' if void else 'h_hid_VibForceBegin() == RES_OK && h_hid_VibForceEnd() == RES_OK'))

    def test_service(self):
        texts = [(h / 'hid_service.h').read_text(encoding='utf-8') for h in HOSTS]
        self.assertEqual(*texts)
        self.run_c(HEAD + texts[0].replace('#pragma once', '') + SERVICE)

    @unittest.skipUnless(shutil.which('clang'), 'no clang')
    def test_names(self):
        r = subprocess.run(['clang', '--target=aarch64-linux-gnu', '-x', 'c++', '-std=c++14', '-w', '-S', '-emit-llvm', '-o', '-', '-'], input=DECLS, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)
        want = set(re.findall(r'^declare .*?@(_ZN2nn\w+)\(', r.stdout, re.M))
        self.assertEqual(len(want), 29)
        for host in HOSTS: self.assertEqual(want - set(taken_over(host)), set(), host)

    def test_a_party_game_finds_all_it_calls(self):
        for host in HOSTS:
            names = taken_over(host)
            self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [], host)
            self.assertEqual([p for p in PARTY if not any(re.match(rf'_ZN2nn3hid(?:6detail)?{len(p)}{p}E', n) for n in names)], [], host)


# What of the platform dm/host/tests/t_hid.c needs, so it runs on this computer too: its own plat.h is for Android arm64, and so is the big-stack form of a take-over
PLAT = r'''#pragma once
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <ucontext.h>
#define PLAT_TABLE(n) __attribute__((used, section("." #n)))
static inline void plat_sort_stable(void *b, size_t n, size_t z, int (*c)(const void *, const void *)) {
    char *p = b, t[1024];
    for (size_t i = 1; i < n; i++) for (size_t j = i; j && c(p + (j - 1) * z, p + j * z) > 0; j--) { memcpy(t, p + j * z, z); memcpy(p + j * z, p + (j - 1) * z, z); memcpy(p + (j - 1) * z, t, z); }
}
'''


@unittest.skipUnless(sys.platform == 'linux' and shutil.which('clang'), 'needs clang on Linux')
class Players(unittest.TestCase):
    def test_t_hid(self):   # the players' controllers, a single Joy-Con held sideways among them
        host = ROOT / 'dm/host'
        with tempfile.TemporaryDirectory() as t:
            h = Path(t) / 'host'; (h / 'tests').mkdir(parents=True); (h / 'plat').mkdir()
            for f in [*host.glob('*.h'), host / 'hle_hid.c', host / 'hle_haptics.c', host / 'tests/t_hid.c']: shutil.copy(f, h / f.relative_to(host))
            (h / 'plat/plat.h').write_text(PLAT, encoding='utf-8')
            with open(h / 'hle.h', 'a', encoding='utf-8') as f: f.write('\n#undef HLE_FORCE_BIG\n#define HLE_FORCE_BIG HLE_FORCE\n')
            subprocess.run([sys.executable, str(ROOT / 'dm/games/game.py'), 'header', '010036B0034E4000', str(h / 'game_profile.h')], check=True, capture_output=True)
            r = subprocess.run(['clang', '-O1', '-w', '-D_GNU_SOURCE', '-I..', '-o', 't', 't_hid.c', '../hle_haptics.c', '-lm', '-lpthread'], cwd=h / 'tests', capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(h / 'tests/t')], cwd=t, env={'TMPDIR': t, 'PATH': '/usr/bin:/bin'}, capture_output=True, text=True, errors='replace', timeout=120)
            self.assertEqual(r.returncode, 0, '\n'.join(x for x in (r.stdout + r.stderr).splitlines() if 'FAIL' in x or 'checks' in x))


if __name__ == '__main__': unittest.main()
