"""python3 -m a32t <module file> <out dir>: dm/tools/a32's `python3 -m a32` for a game with `a32_thumb on`: the same files and progress lines, the module's
Thumb code translated too (module.py) and three more lines in the log."""
import collections
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nso   # noqa: E402
from a32.__main__ import progress   # noqa: E402
from a32.decode import decode_any   # noqa: E402
from a32.module import A32_FORMAT, write, write_image   # noqa: E402
from a32.nso32 import read_module32   # noqa: E402
from a32t.module import translate   # noqa: E402
from a32t.thumb import dec16, dec32   # noqa: E402


def form(at, w):
    if at & 1: return ((dec32(w >> 16, w & 0xFFFF, at - 1) if w >> 16 else dec16(w, at - 1, False)) or ('(undecoded Thumb)',))[0]
    i = decode_any(w)
    return i.name if i else '(undecoded)'


def main(argv):
    if len(argv) != 3: sys.exit(__doc__)
    path, out = argv[1], argv[2]
    name = os.path.basename(path)
    t0 = time.monotonic()
    progress('load')
    m = nso.read(path)
    img = bytes(m.image)
    res = translate(img, m.segments, read_module32(img), progress)
    tr = res.tr
    progress('write')
    os.makedirs(out, exist_ok=True)
    write(tr, os.path.join(out, name + '.a32code'), os.path.join(out, name + '.a32table'))
    write_image(m, os.path.join(out, name + '.a32image'))
    rep, undefs = tr.report, tr.undefs + res.undefs
    with open(os.path.join(out, name + '.a32.log'), 'w') as f:
        print(f'format\t{A32_FORMAT}', file=f)
        print(f'module\t{name}\ttext\t{m.segments[0][0]:#x}+{m.segments[0][1]:#x}', file=f)
        print(f'coverage\t{tr.coverage:.4f}\treached\t{len(rep.reached)}\tseeds\t{rep.seeds}', file=f)
        print(f'code\t{len(tr.code)}\trelocs\t{len(tr.relocs)}\ttable\t{len(tr.table)}', file=f)
        print(f'undef\t{len(undefs)}', file=f)
        for k, n in collections.Counter(form(*u) for u in undefs).most_common(): print(f'undef_form\t{k}\t{n}', file=f)
        for a, w in res.undefs[:100]: print(f'thumb_undef_site\t{a:#x}\t{w:#x}', file=f)
        print(f'thumb\t{len(rep.thumb)}', file=f)
        for a in sorted(rep.thumb)[:100]: print(f'thumb_site\t{a:#x}', file=f)
        print(f'thumb_entries\t{len(res.entries)}\tunbounded\t{len(res.unbounded)}', file=f)
        print(f'unbounded_table_jumps\t{len(rep.unbounded)}', file=f)
        for a in rep.unbounded[:100]: print(f'unbounded_site\t{a:#x}', file=f)
        print(f'undecoded_stops\t{len(rep.undecoded)}', file=f)
        print(f'seconds\t{time.monotonic() - t0:.1f}', file=f)
    progress('write', 1)


if __name__ == '__main__':
    main(sys.argv)
