"""The command buffer slots (DM_VK_SUBMIT_SLOTS): every table by slot has room for the most slots the switch allows."""
import re
import unittest
from pathlib import Path

GFX = Path(__file__).resolve().parents[2]
ENGINES = ("dm/gfx/vk_android", "dm/gfx/vk_android_mali")
S2 = "s2/dm/gfx/vk_android"  # its engine has as many slots as it needs from the start (VKA_NSLOT), without a switch


class SubmitSlots(unittest.TestCase):
    def test_tables_by_slot(self):
        for engine in ENGINES:
            text = (GFX / engine / "vka_exec.c").read_text(encoding="utf-8")
            with self.subTest(engine=engine):
                sizes = re.findall(r"\bstatic [^;=(){}]*\bg_(?:slot_\w+|step_open|part_info|part_draws|cal_\w+|sh|sh_use)\[(\w+)\]", text)
                sizes += re.findall(r"^static struct \{.*\} g_slot\[(\w+)\];", text, re.M)
                self.assertGreaterEqual(len(sizes), 6)
                self.assertEqual({"NSLOT"}, set(sizes))
                self.assertNotRegex(text, r"% NSLOT|< NSLOT;|% 8\][^/\n]*now_ns")

    def test_the_most_slots_agree(self):
        for engine in ENGINES:
            with self.subTest(engine=engine):
                most = [re.search(p, (GFX / engine / f).read_text(encoding="utf-8")).group(1)
                        for f, p in (("vka_exec.c", r"\bNSLOT = (\d+)"), ("vka_draw.c", r"\bNSLOT = (\d+)"), ("vka.h", r"VKA_RCG_SLOTS = (\d+)"))]
                self.assertEqual(1, len(set(most)), most)
                self.assertLess(int(most[0]), 64)  # rc_sub_done: 64 submissions back is done

    def test_the_switch_2_engine_has_more(self):
        vka, rec, draw = ((GFX / S2 / f).read_text(encoding="utf-8") for f in ("vka.h", "vka_exec.c", "vka_draw.c"))
        n = int(re.search(r"\bVKA_NSLOT = (\d+)", vka).group(1))
        self.assertTrue(24 <= n < 64, n)
        for text in (rec, draw):
            self.assertIn("NSLOT = VKA_NSLOT", text)


if __name__ == "__main__":
    unittest.main()
