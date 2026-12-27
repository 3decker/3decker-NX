"""FIFA 23: the rewriter's rule this profile names (dm/tools/patch_nso.py). No cut and no build ID"""
# 3DECKER-NX: the small block allocator's lock (EAThread::Futex) takes its word with a plain ldxr and no barrier after it, so a thread can read the free list before it holds the lock and
# hand out a block another thread has just taken. README.md "two threads get the same block"
RULES = {'acquire_exclusives': "EAThread::Futex, inlined all over main, takes its lock with no acquire ordering (free list of the block allocator overwritten by text, players' reports)"}

BINDING = [
    {'what': "acquire ordering for the engine's lock", 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'why': 'the lock is found by its shape in any main; named by game so that only the packs of games seen to crash by it are written again'},
]
