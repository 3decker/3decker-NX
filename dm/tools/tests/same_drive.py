"""Imported by the tests that run dm/tools/patch_nso.py on a patch file of their own. The rewriter names every patch file by its path from dm/tools (build_src.sha256), and Windows has no such
path between two drives: with this tree on one drive and the temporary folder on another, those tests failed ("path is on mount 'C:', start on mount 'D:'") without a fault in what they test.
There the temporary files of the test go in a folder beside this tree, deleted at the end; anywhere else this does nothing."""
import atexit
import os
from pathlib import Path
import shutil
import tempfile

REPO = Path(__file__).resolve().parents[3]


def folder(temp, tree):
    """Where the temporary folder has to be made for a tree: None where temp is on the tree's drive"""
    drive = lambda p: os.path.splitdrive(os.path.abspath(p))[0].lower()
    return None if drive(temp) == drive(tree) else Path(tree).parent


_beside = folder(tempfile.gettempdir(), REPO)
if _beside:
    tempfile.tempdir = tempfile.mkdtemp(prefix='tests-', dir=_beside)
    atexit.register(shutil.rmtree, tempfile.tempdir, True)
