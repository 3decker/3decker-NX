"""A small evaluator of SPIR-V for the tests of passes that rewrite address arithmetic and control flow (test_vk_pool_windows.py): integers, booleans, composites, control flow,
calls, variables and physical memory are computed as SPIR-V defines them; every other instruction (floating point, images, derivatives, ...) gives a value made from the hash of
its opcode and operands. Two modules that hold the same such instructions on the same operands then run alike, and any difference in what they compute from is seen."""
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import vk_android_spv as spv  # noqa: E402

M32, M64 = 0xffffffff, 0xffffffffffffffff


class Steps(Exception): pass
class Killed(Exception): pass


def mix(*a): return int.from_bytes(hashlib.blake2b(repr(a).encode(), digest_size=8).digest(), 'little')


class Machine:
    """One invocation. table: the pool table's 32-bit words, its variable table_var; seed: what constant buffers, inputs and memory hold. calls: {result id: ...} every value a
    traced id got, in order (trace: the ids)"""

    def __init__(self, m, table_var, table, seed, trace=(), steps=3000000, watch=()):
        self.m, self.table_var, self.table, self.seed, self.trace, self.left, self.watch = m, table_var, table, seed, set(trace), steps, set(watch)
        self.fns = {}
        cur = None
        for x in m.ins[m.first_function():]:
            op = x[0] & 0xffff
            if op == spv.OP_FUNCTION: cur = self.fns[x[2]] = {'params': [], 'blocks': {}, 'first': None}; b = None
            elif op == spv.OP_FUNCTION_PARAMETER: cur['params'].append(x[2])
            elif op == spv.OP_LABEL:
                b = cur['blocks'][x[1]] = []; cur['first'] = cur['first'] or x[1]
            elif op != spv.OP_FUNCTION_END: b.append((op, x))
        self.const = {}
        for x in m.ins[:m.first_function()]:
            op = x[0] & 0xffff
            if op in (41, 48): self.const[x[2]] = 1
            elif op in (42, 49): self.const[x[2]] = 0
            elif op in (43, 50): self.const[x[2]] = sum(w << 32 * k for k, w in enumerate(x[3:]))
            elif op in (44, 51): self.const[x[2]] = [self.const[i] for i in x[3:]]
            elif op in (46, 1): self.const[x[2]] = self.zero(x[1])
        self.store, self.log, self.got, self.addresses, self.wrapped = {}, [], [], [], 0

    def zero(self, t):
        x = self.m.types.get(t, [20]); op = x[0] & 0xffff
        if op == spv.OP_TYPE_VECTOR: return [self.zero(x[2])] * x[3]
        if op == spv.OP_TYPE_ARRAY: return [self.zero(x[2])] * self.m.consts[x[3]][1][0]
        if op == spv.OP_TYPE_STRUCT: return [self.zero(i) for i in x[2:]]
        return 0

    def made(self, t, *a):
        """A value of type t from a hash"""
        x = self.m.types.get(t, [20]); op = x[0] & 0xffff
        if op == spv.OP_TYPE_VECTOR: return [self.made(x[2], *a, k) for k in range(x[3])]
        if op == spv.OP_TYPE_ARRAY: return [self.made(x[2], *a, k) for k in range(self.m.consts[x[3]][1][0])]
        if op == spv.OP_TYPE_STRUCT: return [self.made(i, *a, k) for k, i in enumerate(x[2:])]
        h = mix(self.seed, *a)
        if op == spv.OP_TYPE_BOOL: return h & 1
        if op in (spv.OP_TYPE_INT, spv.OP_TYPE_FLOAT):
            w = x[2]
            if op == spv.OP_TYPE_INT and w == 32:   # often small, or just under 2^32: offsets that wrap
                k = h >> 60; h &= M32
                return h & 63 if k < 3 else M32 - (h & 4095) if k < 6 else h
            return h & (1 << w) - 1
        return ('object', h)

    def phys(self, t, a, write=None):
        """The value of type t at physical address a (4-byte words)"""
        x = self.m.types[t]; op = x[0] & 0xffff
        if op == spv.OP_TYPE_VECTOR: return [self.phys(x[2], a + 4 * k, None if write is None else write[k]) for k in range(x[3])]
        if op == spv.OP_TYPE_STRUCT: return [self.phys(x[2], a, None if write is None else write[0])]
        assert x[2] == 32, 'a word of physical memory'
        if write is not None: self.store['phys', a] = write
        return self.store.get(('phys', a), self.made(t, 'phys', a))

    def pointee(self, t): return self.m.pointee(t)[1]

    def load(self, t, p):
        if p[0] == 'phys': return self.phys(t, p[1])
        _, frame, v, idx = p
        if v == self.table_var:
            assert idx[0] == 0 and len(idx) == 2 and 0 <= idx[1] < len(self.table), f'table read out of range: {idx}'
            return self.table[idx[1]]
        key = (frame, v)
        if frame is None and self.m.vars[v][1] not in (spv.SC_PRIVATE, 4):
            return self.whole(t, v, idx)
        x = self.store[key]
        for i in idx: x = x[i % len(x)]   # (an index out of range is undefined: wrapped, in both modules alike)
        return x

    def whole(self, t, v, idx):   # a value of external memory, element by element
        x = self.m.types.get(t, [20]); op = x[0] & 0xffff
        if op == spv.OP_TYPE_VECTOR: return [self.whole(x[2], v, (*idx, k)) for k in range(x[3])]
        if op == spv.OP_TYPE_STRUCT: return [self.whole(i, v, (*idx, k)) for k, i in enumerate(x[2:])]
        if op == spv.OP_TYPE_ARRAY: return [self.whole(x[2], v, (*idx, k)) for k in range(self.m.consts[x[3]][1][0])]
        return self.store[v, idx] if (v, idx) in self.store else self.made(t, 'var', v, idx)

    def save(self, p, val, t):
        if p[0] == 'phys': self.phys(t, p[1], val); self.log.append(('phys', p[1], repr(val))); return
        _, frame, v, idx = p; key = (frame, v)
        if frame is None and self.m.vars[v][1] not in (spv.SC_PRIVATE, 4):
            self.log.append((v, idx, repr(val)))
            def put(idx, val):
                if isinstance(val, list):
                    for k, y in enumerate(val): put((*idx, k), y)
                else: self.store[v, idx] = val
            put(idx, val); return
        def new(x, idx): return val if not idx else [new(y, idx[1:]) if k == idx[0] % len(x) else y for k, y in enumerate(x)]
        self.store[key] = new(self.store[key], idx)

    def run(self):
        for v, (ptr, sc) in self.m.vars.items():
            if sc in (spv.SC_PRIVATE, 4):
                x = next(x for x in self.m.ins if x[0] & 0xffff == spv.OP_VARIABLE and x[2] == v)
                self.store[None, v] = self.const[x[4]] if len(x) > 4 else self.zero(self.pointee(ptr))
        try: self.call(self.m.entry_function(), [], 0)
        except Killed: self.log.append('killed')
        return self

    def call(self, f, args, depth):
        f = self.fns[f]; R = dict(self.const); R.update(zip(f['params'], args)); m = self.m
        frame = mix(depth, id(R)) if depth else 0
        for v in m.vars: R[v] = ('ptr', None, v, ())
        prev, b = None, f['first']
        T = m.types; width = lambda t: T[t][2]
        def each(fn, t, *a):
            if isinstance(a[0], list) or isinstance(a[-1], list): return [fn(*(x[k] if isinstance(x, list) else x for x in a)) for k in range(T[t][3])]
            return fn(*a)
        while True:
            code = f['blocks'][b]; phis = {}
            for op, x in code:
                if op != spv.OP_PHI: break
                phis[x[2]] = next(R[x[k]] for k in range(3, len(x), 2) if x[k + 1] == prev)
            R.update(phis)
            for op, x in code:
                self.left -= 1
                if self.left < 0: raise Steps
                if op == spv.OP_PHI: r = R[x[2]]
                elif op in (246, 247, 8, 317, 0): continue
                elif op == 249: prev, b = b, x[1]; break
                elif op == 250: prev, b = b, x[2] if R[x[1]] else x[3]; break
                elif op == 251:
                    s = R[x[1]]; t = x[2]
                    for k in range(3, len(x), 2):
                        if x[k] == s: t = x[k + 1]
                    prev, b = b, t; break
                elif op == 253: return None
                elif op == 254: return R[x[1]]
                elif op in (252, 255, 4416): raise Killed
                elif op == spv.OP_VARIABLE:
                    self.store[frame, x[2]] = R[x[4]] if len(x) > 4 else self.zero(self.pointee(x[1])); r = ('ptr', frame, x[2], ())
                elif op == spv.OP_LOAD: r = self.load(x[1], R[x[3]])
                elif op == spv.OP_STORE: self.save(R[x[1]], R[x[2]], None if R[x[1]][0] == 'ptr' else self.u32()); continue
                elif op in (65, 66):
                    p = R[x[3]]; i = tuple(R[k] for k in x[4:])
                    r = ('phys', p[1]) if p[0] == 'phys' else ('ptr', p[1], p[2], (*p[3], *i))
                    assert p[0] != 'phys' or i == (0,)
                elif op == spv.OP_FUNCTION_CALL:
                    a = [R[k] for k in x[4:]]
                    if x[3] in self.watch: self.addresses.append((a[1] << 32 | a[0]))
                    r = self.call(x[3], a, depth + 1)
                elif op == spv.OP_CONVERT_U_TO_PTR: r = ('phys', R[x[3]])
                elif op == spv.OP_COPY_OBJECT: r = R[x[3]]
                elif op == spv.OP_BITCAST:
                    v = R[x[3]]; t = T[x[1]]; wide = lambda i: i[0] & 0xffff != spv.OP_TYPE_VECTOR and i[2] == 64
                    if isinstance(v, list) and wide(t): r = v[0] | v[1] << 32
                    elif not isinstance(v, list) and t[0] & 0xffff == spv.OP_TYPE_VECTOR: r = [v & M32, v >> 32]
                    else: r = v
                elif op == spv.OP_COMPOSITE_CONSTRUCT:
                    r = []
                    for k in x[3:]:
                        if T[x[1]][0] & 0xffff == spv.OP_TYPE_VECTOR and isinstance(R[k], list): r += R[k]
                        else: r.append(R[k])
                elif op == 81:
                    r = R[x[3]]
                    for k in x[4:]: r = r[k]
                elif op == 82:
                    def ins(o, idx): return R[x[3]] if not idx else [ins(y, idx[1:]) if k == idx[0] else y for k, y in enumerate(o)]
                    r = ins(R[x[4]], x[5:])
                elif op == 79: v = R[x[3]] + R[x[4]]; r = [0 if k == M32 else v[k] for k in x[5:]]
                elif op == 77: r = R[x[3]][R[x[4]] % len(R[x[3]])]
                elif op == 78: r = list(R[x[3]]); r[R[x[5]] % len(r)] = R[x[4]]
                elif op == spv.OP_SELECT:
                    c = R[x[3]]; r = [p if k else q for k, p, q in zip(c, R[x[4]], R[x[5]])] if isinstance(c, list) else R[x[4]] if c else R[x[5]]
                elif op in BIN:
                    t = T[x[1]]; t = T[t[2]] if t[0] & 0xffff == spv.OP_TYPE_VECTOR else t
                    n = t[2] if t[0] & 0xffff == spv.OP_TYPE_INT else 32   # (a comparison's type is a boolean)
                    r = each(lambda p, q: BIN[op](p, q, n), x[1], R[x[3]], R[x[4]])
                elif op in (154, 155): r = int((any if op == 154 else all)(R[x[3]]))
                elif op == 168: r = each(lambda p: 1 - p, x[1], R[x[3]])
                elif op == 200: r = each(lambda p: ~p & M32, x[1], R[x[3]])
                elif op == 126: r = each(lambda p: -p & M32, x[1], R[x[3]])
                elif 227 <= op <= 242 and op != 228:   # atomics: the old value; what is written, from a hash
                    p = R[x[3]] if p_result(op) else None
                    if p is None: self.log.append((op, repr([R[i] for i in x[1:]]))); continue
                    r = self.load(x[1], p); self.save(p, self.made(x[1], op, r, [repr(R[i]) for i in x[6:]]), x[1])
                elif len(x) > 2 and op not in spv.NO_RESULT_OPS:
                    r = self.made(x[1], op, [repr(R[i]) if i in R and i > 64 else i for i in x[3:]]) if x[1] in T and T[x[1]][0] & 0xffff != spv.OP_TYPE_VOID else None
                    if op in (86, 100): r = ('object', mix(op, [repr(R[i]) for i in x[3:]]))
                else: self.log.append((op, repr([R.get(i, i) for i in x[1:]]))); continue
                R[x[2]] = r
                if x[2] in self.trace: self.got.append((x[2], r))
            else: raise AssertionError('a block without an end')

    def u32(self): return next(i for i, x in self.m.types.items() if x[0] & 0xffff == spv.OP_TYPE_INT and x[2] == 32 and x[3] == 0)


def p_result(op): return op != 228


def _s(v, n): return v - (1 << n) if v >> n - 1 else v


BIN = {128: lambda a, b, n: a + b & (1 << n) - 1, 130: lambda a, b, n: a - b & (1 << n) - 1, 132: lambda a, b, n: a * b & (1 << n) - 1,
       194: lambda a, b, n: a >> (b & 31), 195: lambda a, b, n: _s(a, 32) >> (b & 31) & M32, 196: lambda a, b, n: a << (b & 31) & M32,
       197: lambda a, b, n: a | b, 198: lambda a, b, n: a ^ b, 199: lambda a, b, n: a & b,
       164: lambda a, b, n: int(a == b), 165: lambda a, b, n: int(a != b), 166: lambda a, b, n: a | b, 167: lambda a, b, n: a & b,
       170: lambda a, b, n: int(a == b), 171: lambda a, b, n: int(a != b), 172: lambda a, b, n: int(a > b), 174: lambda a, b, n: int(a >= b), 176: lambda a, b, n: int(a < b),
       178: lambda a, b, n: int(a <= b), 173: lambda a, b, n: int(_s(a, 32) > _s(b, 32)), 175: lambda a, b, n: int(_s(a, 32) >= _s(b, 32)),
       177: lambda a, b, n: int(_s(a, 32) < _s(b, 32)), 179: lambda a, b, n: int(_s(a, 32) <= _s(b, 32))}


def pool_table(entries, sink):
    """The table vka_draw.c gmem_map writes: entries [(start, end, device address)] sorted, with vka_gmem.h's hints"""
    t = [M32] * (8192 * 8); t[:8] = [0] * 8
    for e in range(1, 8192): t[e * 8 + 6] = 0
    for i, (lo, hi, bda) in enumerate(entries):
        d = bda - lo & M64; t[(i + 1) * 8:(i + 1) * 8 + 6] = [lo & M32, lo >> 32, hi & M32, hi >> 32, d & M32, d >> 32]
    t[6], t[7] = sink & M32, sink >> 32
    for i, (lo, hi, _) in enumerate(entries):
        for c in range(lo + (1 << 21) - 1 >> 21, hi >> 21):
            if c < 1 << 19 and c & 8191: t[(c & 8191) * 8 + 6] = c << 13 | i + 1
    return t
