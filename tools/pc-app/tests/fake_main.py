#!/usr/bin/env python3
"""fake_main.py <file>: a 64-bit NSO made here (a few instructions, no game's code) that the packer's rewriter accepts, for the PC program's test with the real tools"""
import struct, sys

RO, DATA = 0x2000, 0x3000


def nso():
    text = bytearray(struct.pack('<I', 0xD503201F) * (0x1000 // 4))   # nop
    text[0:4] = struct.pack('<I', 0x14000010); text[4:8] = struct.pack('<I', 0x48)                              # b +0x40; the offset of MOD0
    text[0x40:0x4C] = struct.pack('<III', 0xD4000001 | 0xB << 5, 0x52800000, 0xD65F03C0)                       # svc 0xb; mov w0, #0; ret
    text[0x100:0x10C] = struct.pack('<III', 0xD53BD060, 0xF9400000, 0xD65F03C0)                                # mrs x0, tpidrro_el0; ldr x0, [x0]; ret
    ro = bytearray(0x1000)
    struct.pack_into('<4I', ro, 0, 1, 1, 0, 0)                                                                # DT_HASH: one bucket, one symbol
    tags = [(4, RO), (5, RO + 0x40), (6, RO + 0x20), (10, 1), (11, 24), (7, RO + 0x60), (8, 0), (9, 24), (0, 0)]   # HASH STRTAB SYMTAB STRSZ SYMENT RELA RELASZ RELAENT NULL
    data = bytearray(0x1000); data[0:16 * len(tags)] = b''.join(struct.pack('<QQ', *t) for t in tags)
    end = DATA + len(data)
    struct.pack_into('<4s6i', text, 0x48, b'MOD0', DATA - 0x48, end - 0x48, end - 0x48, RO + 0x80 - 0x48, RO + 0x80 - 0x48, end - 0x48)
    hdr = bytearray(0x100); hdr[0:4] = b'NSO0'; at = 0x100
    for i, (seg, mem) in enumerate(((text, 0), (ro, RO), (data, DATA))):
        struct.pack_into('<III', hdr, 0x10 + 0x10 * i, at, mem, len(seg)); struct.pack_into('<I', hdr, 0x60 + 4 * i, len(seg)); at += len(seg)
    hdr[0x40:0x60] = bytes(range(1, 33))
    return bytes(hdr) + bytes(text) + bytes(ro) + bytes(data)


if __name__ == '__main__': open(sys.argv[1], 'wb').write(nso())
