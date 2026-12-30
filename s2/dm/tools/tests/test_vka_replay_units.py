"""The renderer's whole texture and draw files on a device made by the test: transitions the text-section tests of test_vka_texture_replay.py cannot reach.
The harness (vka_replay/) and its scenarios are Asterwake's (Link-248, 71c0beeec, GPL-3.0). 3DECKER-NX: the services only our engine calls, our rule for a colour view
bound at two slots (vka_rpdup.h), and Linux only (it needs clang with ASan and POSIX calls)."""
import shutil
import sys
import unittest

if __package__:
    from .vka_replay import run_texture
else:
    from vka_replay import run_texture

# What each run checks is said at the function of the same name in vka_replay/*.inc
SCENARIOS = {
    "colour view bound at two slots": [("repeated_colour",)],
    "edge hashes beside other writes": [("dirty_edges",), ("late_skip_matrix",)],
    "which storage is followed": [("storage", "0"), ("storage", "1"), ("flush",)],
    "sparse textures": [("sparse_usage",), ("sparse_floor",), ("sparse_read",)] + [("sparse_retry", str(i)) for i in range(1, 25)],
    "copies and reads": [("soft_copy",), ("region_writes",), ("linear_read",), ("paired",)],
    "published mip chains": [("mip_bitmap",), ("mip_exclusive",), ("mip_copy",), ("restore_current",), ("reject_published",), ("park_contents",), ("publish_draw",),
                             ("takeover", "0"), ("takeover", "1"), ("refresh_views", "0"), ("refresh_views", "1")],
    "image cache": [("image_room", s) for s in ("", "dry", "oom", "start", "shared")] + [("saver_returns",), ("placed_update",), ("gpu_regret",), ("atlas_load",)],
    "slots": [("destroyed_slots",), ("pending_ids",), ("bound_alias",), ("parked_slot",)],
    "upload helpers": [("batch_claims",)],
}


@unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("clang"), "needs clang on Linux")
class ReplayUnits(unittest.TestCase):
    def test_scenarios(self):
        for title, runs in SCENARIOS.items():
            for args in runs:
                with self.subTest(title, args=args):
                    run_texture(*args)


if __name__ == "__main__":
    unittest.main()
