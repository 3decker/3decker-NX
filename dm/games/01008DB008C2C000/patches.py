# Pokémon Shield (01008DB008C2C000): a file path that is being freed is no longer taken from the table of paths.
# From nxnative (https://github.com/seedds/nxnative, MIT; Hanzhong Qi, LaniakeaS, pull request #4661, commit c4a7586f): engine_patches.py's rule, as a located rule
# (dm/tools/nso_match.py, `locate`), with the helpers it uses. 3DECKER-NX: the code between the two marks is the same, byte for byte, in Pokémon Sword (0100ABF008968000): a file of
# dm/tools both could import is in no game's rewrite key. Every function must be proven or nothing is written.
# The author checked it on Sword 1.3.2 on a Mac. Not run here, and not checked on Shield by anyone.

import struct

from loader_census import adrp, got_values, ldr64
from nso_asm import ADDI, B, BLR, BR, CBNZW, CMPR, LDRX, STP, STRX, SUBI
from nso_match import BRK, TRAP_WORD as _TRAP_WORD, MatchError, _relative, _signed, locator_searches


# ---- shared with the other game ----
def _MOVX(rd, rm): return 0xAA0003E0 | (rm << 16) | rd   # mov xd, xm


class Function:
    """One unwind function: its bounds, words and branch targets"""
    def __init__(self, module, start, calls):
        self.module, self.start, self.end, self.calls = module, start, module.functions[start], calls
        self.words = list(struct.unpack_from('<' + 'I' * ((self.end - start) // 4), module.image, start))

    def _decoded(self):
        code = struct.pack('<' + 'I' * len(self.words), *(BRK if w == _TRAP_WORD else w for w in self.words))
        ins = list(self.module.md.disasm(code, self.start))
        if len(ins) != len(self.words): raise MatchError(f'undecodable function at {self.start:#x}')
        return ins

    def branch_targets(self):
        """The module offsets inside the function that a direct branch in it goes to"""
        out = set()
        for i, w in enumerate(self.words):
            branch = _relative(w)
            if branch and self.start <= self.start + 4 * i + branch[1] < self.end: out.add(self.start + 4 * i + branch[1])
        return out


def _reg_num(name):
    if name in ('fp', 'x29', 'w29'): return 29
    if name in ('lr', 'x30', 'w30'): return 30
    if len(name) >= 2 and name[0] in ('x', 'w') and name[1:].isdigit():
        n = int(name[1:])
        if 0 <= n <= 30: return n
    return None


def _fn_written_regs(module, start, end):
    """Return (words, written_sets) for [start:end], treating bl/blr as clobbering x0..x18 and x30."""
    code = bytes(module.image[start:end])
    words = list(struct.unpack('<' + 'I' * (len(code) // 4), code))
    insns = list(module.md.disasm(code, start))
    if len(insns) * 4 != len(code):
        raise MatchError(f'undecodable instruction in function at {start:#x}')
    written = []
    for ins in insns:
        out = set()
        if ins.mnemonic in ('bl', 'blr'):
            out.update(range(19))
            out.add(30)
        _, ws = ins.regs_access()
        for r in ws:
            n = _reg_num(ins.reg_name(r))
            if n is not None: out.add(n)
        written.append(out)
    return words, written


def _dec_ldr_x_pre(w):
    if w & 0xffe00c00 == 0xf8400c00: return w & 31, (w >> 5) & 31, _signed((w >> 12) & 0x1ff, 9)
    return None


def _dec_add_x_imm(w):
    if w & 0xff800000 == 0x91000000:
        imm = (w >> 10) & 0xfff
        if w & (1 << 22): imm <<= 12
        return w & 31, (w >> 5) & 31, imm
    return None


def _dec_mov_x(w):
    if w & 0xffe0ffe0 == 0xaa0003e0 and (w & 31) != 31: return w & 31, (w >> 16) & 31
    return None


def _entry_x0_regs(words, written):
    """Return per-instruction sets of GP registers guaranteed to hold entry x0 before each instruction executes."""
    n = len(words)
    if n == 0: return []
    in_sets: list[frozenset[int] | None] = [None] * n
    in_sets[0] = frozenset((0,))
    work = [0]
    has_ind_br = False

    def run():
        nonlocal has_ind_br
        while work:
            k = work.pop()
            cur = in_sets[k]
            assert cur is not None
            w = words[k]
            mv = _dec_mov_x(w)
            if mv is not None and mv[0] != 31 and mv[1] in cur:
                out = cur | {mv[0]}
            else:
                out = cur - written[k]
            if w & 0xfc000000 == 0x14000000:                         # b target
                tgt = k + _signed(w & 0x3ffffff, 26)
                succs = (tgt,) if 0 <= tgt < n else ()
            elif w & 0xfffffc1f == 0xd61f0000:                       # br xN (jump table or tail call)
                has_ind_br = True
                succs = ()
            elif w & 0xfffffc1f == 0xd65f0000 or w & 0xffe0001f == 0xd4200000:   # ret / brk
                succs = ()
            elif w & 0xff000010 == 0x54000000 or w & 0x7e000000 == 0x34000000:   # b.cond / cbz / cbnz
                tgt = k + _signed((w >> 5) & 0x7ffff, 19)
                succs = tuple(s for s in (k + 1, tgt) if 0 <= s < n)
            elif w & 0x7e000000 == 0x36000000:                       # tbz / tbnz
                tgt = k + _signed((w >> 5) & 0x3fff, 14)
                succs = tuple(s for s in (k + 1, tgt) if 0 <= s < n)
            else:
                succs = (k + 1,) if k + 1 < n else ()
            for s in succs:
                prev = in_sets[s]
                nxt = out if prev is None else (prev & out)
                if nxt != prev:
                    in_sets[s] = nxt
                    work.append(s)

    run()
    if has_ind_br:
        # Any otherwise-unreachable block could be a jump-table target; propagate empty entry state from it.
        for k in range(n):
            if in_sets[k] is None:
                in_sets[k] = frozenset()
                work.append(k)
        run()
    return [s if s is not None else frozenset() for s in in_sets]


def _bl_target(w, pc):
    if (w & 0xfc000000) != 0x94000000:
        return None
    imm = w & 0x3ffffff
    if imm & (1 << 25):
        imm -= 1 << 26
    return pc + imm * 4


def _is_branch_or_ret(w):
    if (w & 0x7c000000) == 0x14000000:  # b / bl
        return True
    if (w & 0xff000010) == 0x54000000:  # b.cond
        return True
    if (w & 0x7e000000) in (0x34000000, 0x36000000):  # cbz/cbnz/tbz/tbnz
        return True
    if w in (0xd65f03c0, 0xd65f0bff, 0xd65f0fff):  # ret / retaa / retab
        return True
    return (w & 0xfffffc1f) in (0xd61f0000, 0xd63f0000)


def _swsh_branch_target(words, off):
    w = words[off // 4]
    if (w & 0x7c000000) == 0x14000000:
        return off + _signed(w & 0x3ffffff, 26) * 4
    return None


def _swsh_path_counter(module, pointers, primary, secondary, subobject, retain_slot, release_slot):
    """Follow both virtual calls on the constructed path, including Release's final dispatch."""
    def body(address, size):
        if not address or module.functions.get(address) != address + size:
            raise MatchError('unexpected path reference method')
        return list(module.text[address // 4:(address + size) // 4])

    retain = pointers.get(secondary + retain_slot)
    release = pointers.get(secondary + release_slot)
    inc, dec = body(retain, 24), body(release, 48)
    counter = _dec_add_x_imm(inc[0])
    if not counter or counter[1] != 0:
        raise MatchError('path retain does not address a field of this')
    bias = counter[2]
    saved = dec[0] & 31
    if (bias < 8 or bias % 4 or subobject + bias >= 4096 or saved in (0, 31)
            or dec[:3] != [_MOVX(saved, 0), SUBI(0, 0, subobject), ADDI(saved, saved, bias)]):
        raise MatchError('path retain and release disagree on the object or count')
    for address, loop, operation in ((counter[0], inc[1:5], 0x11000400), (saved, dec[3:7], 0x71000400)):
        value, status = loop[0] & 31, (loop[2] >> 16) & 31
        registers = {address, value, status}
        if (len(registers) != 3 or min(registers) == 0 or max(registers) >= 18
                or loop != [0x885ffc00 | address << 5 | value, operation | value << 5 | value,
                            0x8800fc00 | status << 16 | address << 5 | value, CBNZW(status, 12, 0)]):
            raise MatchError('expected an exclusive path reference increment or decrement')
    table, target = dec[8] & 31, ldr64(dec[9])
    if (inc[-1] != 0xd65f03c0 or dec[-1] != 0xd65f03c0 or dec[7] != 0x54000081  # b.ne ret
            or table in (0, 31) or dec[8] != LDRX(table, 0) or not target or target[1] != table
            or target[0] in (0, 31) or dec[10] != BR(target[0])):
        raise MatchError('missing path final release dispatch')
    return subobject + bias, pointers.get(primary + target[2])


def _swsh_path_tables(module, pointers, ctor, subobject):
    """Pair the two vptrs written from one relocated table with the zeroed count."""
    words, writes = _fn_written_regs(module, ctor, module.functions[ctor])

    def definition(register, before):
        return next((pos for pos in range(before - 1, -1, -1) if register in writes[pos]), None)

    def vptr(register, before):
        pos = definition(register, before)
        add = _dec_add_x_imm(words[pos]) if pos is not None else None
        if add:
            source = definition(add[1], pos)
            if source:
                page, load = adrp(words[source - 1], ctor + 4 * (source - 1)), ldr64(words[source])
                if page and load and load[:2] == (add[1], page[0]):
                    return pointers.get(page[1] + load[2]), add[2]
        return None, None

    tables = []
    for index, store in enumerate(words):
        owner = (store >> 5) & 31
        if store != STRX(store & 31, owner, subobject // 8):
            continue
        saved = definition(owner, index)
        if saved is None or words[saved] != _MOVX(owner, 0):
            continue
        base, secondary = vptr(store & 31, index)
        if not base:
            continue
        for pos in range(saved + 1, index):
            zero, pair = words[pos], words[pos + 1]
            if (zero & 0xffc003ff != 0xb900001f | owner << 5
                    or pair != STP(pair & 31, (pair >> 10) & 31, owner, 0)):
                continue
            other, primary = vptr(pair & 31, pos + 1)
            if base == other and primary is not None:
                tables.append((base + primary, base + secondary, ((zero >> 10) & 0xfff) * 4))
    if len(tables) != 1:
        raise MatchError('expected a unique path constructor with two related vtables')
    primary, secondary, count = tables[0]
    if not (module.text_end <= primary < secondary - 16 < len(module.image) - 8) or struct.unpack_from('<q', module.image, secondary - 16)[0] != -subobject:
        raise MatchError('path secondary vtable has a different offset to top')
    return primary, secondary, count


def _swsh_path_lock(function, before, unlock):
    """Require the same manager lock around table lookup and erasure."""
    words, writes = _fn_written_regs(function.module, function.start, function.end)
    end = (unlock - function.start) // 4
    if not 0 < end <= len(words) - 3:
        raise MatchError('path unlock outside function')
    load, store, retry = words[end:end + 3]
    lock, status = (load >> 5) & 31, (store >> 16) & 31
    if (not 19 <= lock <= 28 or load != 0xc85f7c1f | lock << 5 or store != 0xc800fc1f | status << 16 | lock << 5
            or retry != CBNZW(status, 8, 0)):
        raise MatchError('missing path unlock loop')
    owners = _entry_x0_regs(words, writes)
    for index in range(before - 4):
        add = _dec_add_x_imm(words[index])
        if not add or add[0] != lock or add[1] not in owners[index]:
            continue
        test, busy, take, retry = words[index + 1:index + 5]
        if (test & ~31 == 0xc85ffc00 | lock << 5 and busy & 0xff00001f == 0xb5000000 | (test & 31)
                and take & 0xffe0ffe0 == 0xc8007c00 | lock << 5 and retry == CBNZW((take >> 16) & 31, 12, 0)
                and not any(lock in changed for changed in writes[index + 1:end])):
            return add[2], add[1], writes
    raise MatchError('missing path table lock')


def _swsh_path_lookup_flow(lookup, hit, miss, tail, output):
    """The miss must replace the same table entry and preserve the caller's result pointer."""
    words = lookup.words
    lock, manager, writes = _swsh_path_lock(lookup, hit - 4, lookup.start + tail * 4)

    def definition(register, before):
        for pos in range(before - 1, -1, -1):
            if register in writes[pos]:
                return pos
        raise MatchError('missing path argument')

    # Both find-or-insert calls pass the same manager member and stack key in x0/x1.
    first, second = hit - 4, tail - 2
    table = _dec_mov_x(words[definition(0, first)])
    key = _dec_add_x_imm(words[definition(1, first)])
    if (not table or not key or key[:2] != (1, 31) or not 19 <= table[1] <= 28
            or _dec_mov_x(words[definition(0, second)]) != table or _dec_add_x_imm(words[definition(1, second)]) != key):
        raise MatchError('path lookup and insertion do not use the same table and key')
    source = definition(table[1], first)
    member = _dec_add_x_imm(words[source])
    if not member or member[1] != manager or source != definition(table[1], second):
        raise MatchError('path table address changed before insertion')
    saved = definition(output, tail - 3)
    if words[saved] != _MOVX(output, 8) or any(8 in changed for changed in writes[:saved]):
        raise MatchError('path lookup lost the indirect result pointer')

    # The expired path rejoins a null miss with a stale x0 and the stub's x8-x10.
    # Require fresh arguments before the first call, which kills the scratch registers.
    live = {0, 8, 9, 10}
    for pos, ins in enumerate(lookup._decoded()[miss:tail], miss):
        if words[pos] & 0xfc000000 == 0x94000000 and not live.intersection((0, 8)):
            return lock
        if _is_branch_or_ret(words[pos]):
            break
        reads, _ = ins.regs_access()
        if any(_reg_num(ins.reg_name(reg)) in live for reg in reads):
            break
        live -= writes[pos]
        if not live:
            return lock
    raise MatchError('path miss may consume registers changed by the hit stub')


def _swsh_path_erase(module, destroy, lock, find):
    if destroy not in module.functions:
        raise MatchError('missing path destructor')
    destructor, written = _fn_written_regs(module, destroy, module.functions[destroy])
    calls = [(pos, _bl_target(word, destroy + 4 * pos)) for pos, word in enumerate(destructor) if word & 0xfc000000 == 0x94000000]
    if len(calls) != 1 or calls[0][0] < 2 or calls[0][1] not in module.functions:
        raise MatchError('expected a single call to remove the path')
    call, erase = calls[0]
    if 1 not in _entry_x0_regs(destructor, written)[call]:
        raise MatchError('path destructor does not pass this to removal')

    # The two copies of the identity test must rejoin at the same unlink
    # and unlock blocks. Only the second copy has a branch back to the first.
    removal = Function(module, erase, [])
    words = removal.words
    checks = []
    for pos in range(1, len(words) - 3):
        load = ldr64(words[pos])
        if not load or words[pos - 1] != _MOVX(load[1], 31):
            continue
        owner = (words[pos + 1] >> 16) & 31
        branch = _relative(words[pos + 2])
        if (words[pos + 1] == CMPR(load[0], owner) and _MOVX(owner, 1) in words[:pos]
                and branch and words[pos + 2] & 0xff00001f == 0x54000001):
            checks.append((4 * pos, 4 * (pos + 2) + branch[1], load, owner))
    if len(checks) != 2 or checks[0][1:] != checks[1][1:]:
        raise MatchError('expected matching path identity tests')
    compare, unlock, load, owner = checks[0]
    second = checks[1][0]
    # The identity check must read the exact value field returned by the table's find-or-insert.
    result = [add for word in Function(module, find, []).words if (add := _dec_add_x_imm(word)) and add[0] == 0]
    if (len(result) != 1 or result[0][2] != load[2] or load[1] in (owner, 31)
            or words[second // 4 + 3] != B(second + 12, compare + 12)
            or _swsh_path_lock(removal, compare // 4, erase + unlock)[0] != lock
            or removal.branch_targets() & {erase + compare + 4, erase + compare + 8}
            or not compare + 16 < second
            or not second + 12 < unlock < compare + (1 << 20)):
        raise MatchError('inconsistent path removal control flow')
    return erase, (compare, second - 4, unlock, load[1], words[compare // 4], words[compare // 4 + 1])


def _locate_sword_shield_path_lifetime(module):
    """Recognize the intern table by its callers and the path type constructed on a miss."""
    text, pointers = module.text, got_values(module.image)
    fn_of, scan = locator_searches(module)
    matches = []
    for address in scan([LDRX(0, 0)]):
        index = address // 4
        # Return the slot value through the saved indirect-result register.
        if index + 7 >= len(text) or text[index + 1] & 0xfffffc1f != STRX(0, 0):
            continue
        output = (text[index + 1] >> 5) & 31
        bounds = fn_of(address)
        branch = _relative(text[index + 2])
        if not bounds or not 19 <= output <= 28 or not branch or text[index + 2] & 0xff00001f != 0xb4000000:  # cbz x0, miss
            continue
        start, end = bounds
        if address < start + 4 or address + 32 >= end:
            continue
        lookup = Function(module, start, [])
        words = lookup.words
        hit = (address - start) // 4 + 3
        find = _bl_target(words[hit - 4], address - 4)
        if (find not in module.functions or _MOVX(output, 8) not in words[:hit - 4]
                or words[hit + 3] & 0xfc000000 != 0x14000000):
            continue
        # The path hash starts at 0xcbf29ce484222645, loaded into one register.
        if not any(words[pos:pos + 4] == [part | (word & 31) for part in (0xd284c8a0, 0xf2b08440, 0xf2d39c80, 0xf2f97e40)]
                   for pos, word in enumerate(words[:hit - 4]) if word & ~31 == 0xd284c8a0):
            continue
        miss = hit - 1 + branch[1] // 4
        unlock = _swsh_branch_target(text, address + 24)
        if unlock is None or not address + 28 <= start + miss * 4 < unlock < end:
            continue
        tail = (unlock - start) // 4
        path = words[tail - 1] & 31
        if (not 19 <= path <= 28 or path == output or words[tail - 1] != STRX(path, 0)
                or words[tail - 3] != STRX(path, output)
                or _bl_target(words[tail - 2], unlock - 8) != find):
            continue
        lock = _swsh_path_lookup_flow(lookup, hit, miss, tail, output)
        # The live hit and the newly constructed object use the same retain slot.
        # The original miss path releases the old result through that same vptr.
        calls = []
        for pos in range(hit, tail - 2):
            base = _dec_ldr_x_pre(words[pos])
            slot = ldr64(words[pos + 1])
            if (base and base[1] == 0 and slot and slot[1] == base[0] and words[pos + 2] == BLR(slot[0])):
                calls.append((pos, base[2], slot[2]))
        if len(calls) != 3:
            raise MatchError('incomplete path reference calls')
        (_, subobject, retain), (create, new_base, new_slot), (drop, old_base, release) = calls
        if (calls[0][0] != hit or not 0 < subobject < 256 or subobject % 8 or create <= miss
                or (new_base, new_slot) != (subobject, retain) or old_base != subobject or retain == release
                or words[create - 1] != _MOVX(0, path) or words[drop - 2] != LDRX(0, output)
                or words[drop - 1] != 0xb40000a0  # cbz x0, skip the release and result clear
                or words[drop + 3] != STRX(31, output)
                or lookup.branch_targets() & {start + hit * 4 + 4, start + hit * 4 + 8}):
            raise MatchError('inconsistent path retain and release calls')
        ctors = [_bl_target(words[pos], start + pos * 4) for pos in range(miss + 2, create)
                 if words[pos - 2] == _MOVX(0, path) and words[pos] & 0xfc000000 == 0x94000000]
        if len(ctors) != 1 or ctors[0] not in module.functions:
            raise MatchError('missing or ambiguous path constructor')
        primary, secondary, initialized = _swsh_path_tables(module, pointers, ctors[0], subobject)
        count, destroy = _swsh_path_counter(module, pointers, primary, secondary, subobject, retain, release)
        if count != initialized:
            raise MatchError('path reference count differs from its initializer')
        erase, removal = _swsh_path_erase(module, destroy, lock, find)
        found = {'hit': hit * 4, 'miss': miss * 4, 'load': words[hit], 'output': output, 'count': count, 'removal': removal}
        matches.append((start, found, {'erase': erase}))
    if len(matches) != 1:
        raise MatchError(f'expected one Sword/Shield intern table, got {len(matches)}')
    return matches[0]


def _sword_shield_path_lifetime_stub(ctx):
    # The last owner drops the count before taking the intern table lock.
    # A hit under that lock still points to allocated memory, but zero means
    # the destructor has committed to freeing it. Only retain a live entry.
    found = ctx.found
    hit = ctx.base + found['hit']
    compare, absent, unlock, node, load, check = found['removal']
    erase = ctx.others['erase']
    compare, absent, unlock = erase + compare, erase + absent, erase + unlock
    # 3DECKER-NX: a site the rewriter itself has to change leaves the whole rule out, before anything is written, instead of stopping Prepare
    try:
        ctx.site(hit, struct.pack('<I', found['load']).hex())
        ctx.site(compare, struct.pack('<II', load, check).hex())
        ctx.site(absent, struct.pack('<I', _MOVX(node, 31)).hex())
    except AssertionError as e:
        print(f'[RED] stub {_NAME!r} skipped: {e}')
        return

    entry = ctx.here()
    ctx.emit(ADDI(8, 0, found['count']))           # path reference count
    ctx.emit(0x885ffd09)                                    # ldaxr w9, [x8]
    ctx.emit(0x340000a9)                                    # cbz w9, expired
    ctx.emit(0x11000529)                                    # add w9, w9, #1
    ctx.emit(0x880afd09)                                    # stlxr w10, w9, [x8]
    ctx.emit(CBNZW(10, ctx.here(), entry + 4))
    ctx.emit(B(ctx.here(), hit + 12))              # original unlock branch
    ctx.emit(0xd5033f5f)                                    # expired: clrex
    ctx.emit(STRX(31, found['output']))            # clear the borrowed result before the miss path
    ctx.emit(B(ctx.here(), ctx.base + found['miss']))
    ctx.put(hit, [B(hit, entry)], 'retain an interned path only while its count is positive')

    # The old destructor checks pointer identity before erasing a replacement.
    # The replacement may itself have gone away. Both not-found paths must
    # unlock without dereferencing an end iterator. Reuse the second compare.
    ctx.put(compare, [0xb4000000 | node | ((unlock - compare) << 3), B(compare + 4, absent + 4)],
            'skip path removal for an empty chain and keep the identity check')
    ctx.put(absent, [B(absent, unlock)], 'unlock if the replacement path was already removed')


# The last owner of a path drops its count to zero before it takes the table's lock to remove it. A lookup under that lock could still count it up from zero, and the
# owner then freed a path in use: FileManager jumped into other data, or read a file from the wrong folder. The lookup now counts a path only while its count is above zero;
# at zero it makes a new one, as for a path that is not there, and the old owner finds the new one, or none, and leaves it.
_NAME = 'Pokémon Sword and Shield interned path lifetime'
MATCH_STUBS = {'main': [
    {'name': _NAME, 'locate': _locate_sword_shield_path_lifetime, 'others': ('erase',), 'stub': _sword_shield_path_lifetime_stub,
     'reviewed': [{'hit': 0xc8, 'miss': 0xd8, 'load': 0xf8448c08, 'output': 20, 'count': 0x50, 'removal': (0x120, 0x160, 0x26c, 1, 0xf9400c29, 0xeb14013f)}]},   # Sword 1.3.2, by its author
]}
# ---- end of the shared code ----

BINDING = [
    {'what': 'interned file paths: a path whose last owner has begun to free it is not taken again', 'now': 'game', 'goal': 'engine', 'purpose': 'race',
     'checked': 'Sword 1.3.2 on a Mac, by its author', 'blocked': 'Shield and Sword 1.0.0 are not checked, and nobody has run it on a phone',
     'why': 'the file loader can take a path whose last owner is already freeing it, and then reads freed memory or the wrong folder'},
]
