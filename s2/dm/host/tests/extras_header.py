"""The shared host's game_profile.h with every game's build-keyed rows compiled in (game.py with_extras), for t_version_extras.c. 3DECKER-NX: our shared host reads one game's own
profile at run time (game_rt.h), so generic-header no longer makes it; the loader's code for those rows is still there.  Usage: extras_header.py <generic folder> <out>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'games'))
import game
OFF = {'DM_GAME_EXTRAS': '0', 'DM_GAME_VARIANT_CUTS': '{{"", "", 0, 0}}', 'DM_GAME_NVARIANT_CUTS': '0', 'DM_GAME_VARIANT_WORDS': '{{0, 0, 0}}'}   # dm.h's, for with_extras to fill
text = game.header(game.Game(sys.argv[1]), runtime=True).rstrip('\n') + '\n' + ''.join(f'#define {k} {v}\n' for k, v in OFF.items())
game.write_if_changed(sys.argv[2], game.with_extras(text))
