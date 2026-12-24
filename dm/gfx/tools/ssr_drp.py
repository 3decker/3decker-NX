# A DRPF archive (New Pokémon Snap, drp.py): each entry decrypted and decoded, then scanned as a file of its own (the shaders are GLSLC outputs in its SSBH shader databases).
# A reader of shader_split.py: shader_readers.py has the contract and the order

MAGICS = ((0, bytes.fromhex('59530e7f')),)
JOB = None


def scan(ss, path, rel, head, args, found, trees):
    import drp
    with ss.open(path, 'rb') as f, ss.shader_readers.ssr_rfrm.whole(f) as d:   # 3DECKER-NX: slices of a direct NSP's file, no copy of it for a map
        for nm, m in drp.entries(d, '/' + rel, ss.oodle):
            n = len(found)
            ss.scan_blob(m, f'/{rel}#{nm}', found)
            if len(found) == n and b'\x91\x68\x86\x19' in m: found += ss.glslc_shaders(m, f'/{rel}#{nm}', need=False)   # a nushdb holds GLSLC outputs, as Smash's data.arc's do
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
