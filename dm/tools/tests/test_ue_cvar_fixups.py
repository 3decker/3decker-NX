"""The loader leaves out a console variable name it has no room for in main's fixups (UE_CVAR:<name>) and goes on: MotoGP 24 stopped at start on
r.DynamicRes.MinScreenPercentage. The field of dm/host/dm.h and the loader's branch of dm/host/loader.c are built for this computer as they are."""
import re
import tempfile
import unittest
from pathlib import Path

import hostcc

HOST = Path(__file__).resolve().parents[2] / 'host'


class UeCvarFixups(unittest.TestCase):
    def test_long_name_does_not_stop_the_game(self):
        field = re.search(r'^\s*struct \{ char name\[\d+\]; uint64_t off; \} ue_cvar\[\d+\];', (HOST / 'dm.h').read_text(encoding='utf-8'), re.M).group(0)
        branch = re.search(r'else if \(!strncmp\(key, "UE_CVAR:", 8\)\) \{\n(.*?)\n        \}\n', (HOST / 'loader.c').read_text(encoding='utf-8'), re.S).group(1)
        source = f"""#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOG(...) do {{ fprintf(stderr, __VA_ARGS__); }} while (0)
#define die(...) do {{ fprintf(stderr, __VA_ARGS__); exit(1); }} while (0)
typedef struct {{
{field}
    int n_ue_cvar;
}} module_t;
int main(void) {{
    static module_t mod; module_t *m = &mod;
    const char *path = "main.fixups.tsv", *key = "UE_CVAR:r.DynamicRes.MinScreenPercentage";
    unsigned long v = 0x1234;
{branch}
    key = "UE_CVAR:t.MaxFPS"; v = 0x5678;                  // the names after it are still read
{branch}
    return !(m->n_ue_cvar == 1 && !strcmp(m->ue_cvar[0].name, "t.MaxFPS") && m->ue_cvar[0].off == v);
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
