"""What this tree carries, for the tests written where it carried more. The Switch 2 module (s2/) is Asterwake's source without its wiki, its GitHub workflows, most of its docs
and every Switch 1 profile (13585b3a0): a test of one of those is skipped here, with the reason, and runs again if the file ever comes.

- ``ANY``: the title ID of a profile this tree has, for a test that only needs one to exist (shader_split.py loads a profile as it is imported);
- ``needs('wiki/Settings-Advanced.md', ...)``: skipUnless these files or folders of the tree exist;
- ``profile('01007EF00011E000', ...)``: skipUnless these games' profiles are here;
- ``need(...)`` / ``need_profile(...)``: the same from inside a test or as the file loads (raises SkipTest)."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ANY = '0400000000010000'


def _missing(paths):
    return [str(p) for p in paths if not (REPO / p).exists()]


def _profiles(titles):
    return [t for t in titles if not (REPO / 'dm/games' / t / 'game.tsv').is_file()]


def needs(*paths):
    gone = _missing(paths)
    return unittest.skipIf(gone, f"the Switch 2 module does not carry {', '.join(gone)}")


def profile(*titles):
    gone = _profiles(titles)
    return unittest.skipIf(gone, f"the Switch 2 module has no profile of {', '.join(gone)}")


def need(*paths):
    if gone := _missing(paths): raise unittest.SkipTest(f"the Switch 2 module does not carry {', '.join(gone)}")


def need_profile(*titles):
    if gone := _profiles(titles): raise unittest.SkipTest(f"the Switch 2 module has no profile of {', '.join(gone)}")
