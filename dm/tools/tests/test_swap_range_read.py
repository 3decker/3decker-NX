"""A game thread that writes to a pool while its memory is being exchanged waits in the fault hook (vka_mem.c in_swap). The two ends of the range are two reads: here one swap ends and another
begins between them, and the address, which is inside the new one, must still be found."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENGINES = ("dm/gfx/vk_android", "dm/gfx/vk_android_mali", "s2/dm/gfx/vk_android")
HEAD = r"""
#include <stdint.h>
#include <stdio.h>
static uintptr_t g_sw_lo, g_sw_hi; static int reads, at = -1;
static void swap(uintptr_t lo, uintptr_t hi) { g_sw_hi = 0; g_sw_lo = lo; g_sw_hi = hi; }
static uintptr_t look(uintptr_t *p) { if (reads++ == at) swap(0x1000, 0x5000); return *p; }
#define atomic_load(p) look(p)
"""
MAIN = r"""
int main(void) {
    for (at = 0; at < 4; at++) { swap(0x8000, 0x9000); reads = 0; printf("%d", in_swap(0x2000, 0x2001)); }   // the other swap ends before read number at
    at = -1; swap(0x8000, 0x9000); printf(" %d%d%d", in_swap(0x2000, 0x2001), in_swap(0x8000, 0x8001), in_swap(0x8fff, 0x9001));
    swap(0, 0); printf("%d\n", in_swap(0x2000, 0x2001)); return 0;
}
"""


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class SwapRange(unittest.TestCase):
    def test_a_swap_that_begins_between_the_two_reads(self):
        for engine in ENGINES:
            text = (ROOT / engine / "vka_mem.c").read_text(encoding="utf-8")
            fn = re.search(r"^static int in_swap\([^\n]*(?:\}$|\{$.*?^\})", text, re.S | re.M).group(0)
            with self.subTest(engine), tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / "t.c"; src.write_text(HEAD + fn + MAIN, encoding="utf-8")
                subprocess.run(["cc", "-std=gnu11", "-Wall", "-Werror", str(src), "-o", str(src.with_suffix(""))], check=True)
                out = subprocess.run([str(src.with_suffix(""))], check=True, capture_output=True, text=True, timeout=20).stdout
                self.assertEqual(out.strip(), "1111 0110")


if __name__ == "__main__":
    unittest.main()
