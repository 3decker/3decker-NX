# The Kaiko / Keen PakFileDevice archive linked into main (Darksiders Warmastered Edition: the engine's own 77 shaders).
# A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
# 3DECKER-NX: after seedds/nxnative b69bc8a6, dm/gfx/tools/shader_split.py (seedds, MIT)
import ssr_keen

TAG = '#KPK@'


def scan_main(ss, img, label):
    return ssr_keen.keen_pak_shaders(ss, img, label) if b'KPKl' in img or b'bKPK' in img else []
