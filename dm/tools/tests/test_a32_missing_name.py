"""A 32-bit game that calls a C function no module defines and the host does not replace gets 0 and goes on, as a 64-bit game does: Rune Factory 4
Special stopped at start on glslcSetAllocator. The call's branch of dm/host/a32/a32_host_app.c is built for this computer as it is."""
import re
import tempfile
import unittest
from pathlib import Path

import hostcc

APP = Path(__file__).resolve().parents[2] / 'host' / 'a32' / 'a32_host_app.c'


class MissingName(unittest.TestCase):
    def test_call_of_a_name_nobody_defines_goes_on(self):
        text = APP.read_text(encoding='utf-8')
        define = re.search(r'^#define A32_NO_MODULE .*$', text, re.M).group(0)
        branch = re.search(r'^    if \(!strcmp\(s->name64, A32_NO_MODULE\)[^\n]*\{\n.*?^    \}\n', text, re.M | re.S).group(0)
        source = f"""#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define LOG(...) do {{ logged++; fprintf(stderr, __VA_ARGS__); }} while (0)
{define}
typedef struct {{ const char *name32, *name64; int called; }} slot_t;
typedef struct {{ uint32_t r[16], next_pc; }} a32_ctx;
static int logged;
static int first_call(int *called) {{ int first = !*called; *called = 1; return first; }}
static int call(slot_t *s, a32_ctx *c) {{
{branch}    return 0;                                   /* any other name: the refusals below, as before */
}}
int main(void) {{
    slot_t missing = {{"glslcSetAllocator", A32_NO_MODULE, 0}}, host = {{"nvnBootstrapLoader", "nvnBootstrapLoader", 0}},
           cxx = {{"_ZN5movie9ExtractorC1Ev", A32_NO_MODULE, 0}};
    a32_ctx c = {{{{0}}, 0}};
    for (int i = 0; i < 2; i++) {{
        c.r[0] = 7; c.r[1] = 8; c.r[4] = 9; c.r[14] = 0x1af4a4; c.next_pc = 0;
        if (call(&missing, &c) != 1 || c.r[0] || c.r[1] || c.r[4] != 9 || c.next_pc != 0x1af4a4) return 1;
    }}
    if (logged != 1) return 2;                  /* said once */
    c.r[0] = 7;
    if (call(&cxx, &c) != 0 || c.r[0] != 7) return 4;
    return call(&host, &c) != 0 || c.r[0] != 7 ? 3 : 0;
}}
"""
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d) / 't.c', Path(d) / 't.exe'
            c.write_text(source, encoding='utf-8')
            built = hostcc.run(['cc', '-o', str(exe), str(c)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = hostcc.subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(ran.returncode, 0, ran.stderr)


if __name__ == '__main__':
    unittest.main()
