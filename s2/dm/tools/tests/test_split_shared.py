"""Prepare publication and resume using synthetic mounted shader libraries."""
import contextlib
import gc
import io
import os
import shutil
import socket
import threading
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import gc
import zlib

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / d) for d in ('scripts', 'dm/gfx/tools', 'dm/tools', 'dm/games', 'dm/tools/tests')]
from test_nup import npdm
from test_uepak_iostore import LIB, GROUP, OTHER, chunk_id, container, library
import oscaps
oscaps.phone_calls()   # (the split runs on the phone)
import split_android
import android_oodle
with patch.dict(os.environ, DM_GAME='0400245021D2C000'):
    import shader_split as split
import uepak


def pixel(seed):
    ctl = bytearray(0x880)
    ctl[:4] = split.CTL_MAGIC
    code = split.GFX_MAGIC + bytes([seed]) * 256
    struct.pack_into('<I', ctl, 0x704, len(code))
    return b'LSLGSP' + struct.pack('<I', len(code)) + code + struct.pack('<I', len(ctl)) + ctl


def sage(stage, code=bytes(256)):
    ctl = bytearray(0xd8)
    ctl[:8] = uepak.CTL_NVN2
    struct.pack_into('<I', ctl, 0x44, len(code))
    ctl[0x56] = stage
    if stage == 5: struct.pack_into('<3I', ctl, 0x58, 32, 1, 1)
    return b'Global/Test\0' + inline(code) + inline(ctl)


def archive(raw):
    return (struct.pack('<III', 2, 0, 1) + bytes(20) + struct.pack('<II', 0, 1) +
            struct.pack('<QIIBII', 0, len(raw), len(raw), 3, 0, 0) + raw)


def shared(root, name, lib, raw, compressed=False):
    stored = zlib.compress(raw) if compressed else raw
    return container(root, name, [(lib, library([(GROUP, raw, stored)])), (GROUP, stored)], compressed=compressed)


def pak_file(path, entries, *, mount=b'../../../', listed=None, key=None, compressed=()):
    # Stored version-11 members, a full directory and the encoded index.
    def u32(*v): return struct.pack(f'<{len(v)}I', *v)
    def string(v): return u32(len(v) + 1) + v + b'\0'
    def block(v):
        if key is None: return v
        from test_uepak_key import aes_encrypt
        return aes_encrypt(key, v + bytes(-len(v) % 16))
    data, encoded = bytearray(), bytearray()
    directory = u32(1) + string(b'') + u32(len(entries) if listed is None else listed)
    for name, body in entries:
        directory += string(name.encode()) + u32(len(encoded))
        enc = int(key is not None) << 22
        if name in compressed:
            packed = zlib.compress(body)
            encoded += u32(7 << 29 | 1 << 23 | enc | 1 << 6, len(data), len(body), len(packed))
            if enc: encoded += u32(len(packed))
            data += bytes(73) + block(packed)
        else:
            encoded += u32(3 << 30 | enc, len(data), len(body))
            data += bytes(53) + block(body)
    doff = len(data)
    data += block(directory)
    index = (string(mount) + u32(len(entries)) + bytes(8) + u32(0, 1) + struct.pack('<QQ', doff, len(directory))
             + bytes(20) + u32(len(encoded)) + encoded + u32(0))
    footer = bytes(16) + bytes([int(key is not None)]) + u32(uepak.PAK_MAGIC, 11) + struct.pack('<QQ', len(data), len(index))
    path.write_bytes(data + block(index) + footer + bytes(20) + b'Oodle' + bytes(155))


def inline(raw): return struct.pack('<I', len(raw)) + raw


def shader_table(rows):
    count = struct.pack('<I', len(rows))
    return count + bytes(20 * len(rows)) + count + b''.join(
        inline(code) + struct.pack('<IB', len(raw), 3) for code, raw in rows)


OODLE = split.oodle   # setUp puts another in its place
def packed(raw): body = zlib.compress(raw); return b'\x8c\x06' + (len(body) - 1).to_bytes(3, 'big') + body   # the header of a real stream: its one block's size less 1
def checked(body): return b'\x8c\x86' + (len(body) - 1).to_bytes(3, 'big') + bytes(3) + body   # the header of a stream with checksums: its one block's size less 1, a checksum


def zen(cls, payload, declared=None):
    head = bytearray(144)
    struct.pack_into('<II', head, 0, 0, len(head))
    struct.pack_into('<5I', head, 24, 48, 48, 48, 120, 136)
    class_id = 1 << 62 | uepak.city64(('/script/engine/' + cls).encode('utf-16-le')) & ((1 << 62) - 1)
    struct.pack_into('<Q', head, 56, len(payload) if declared is None else declared)
    struct.pack_into('<Q', head, 80, class_id)
    struct.pack_into('<4I', head, 120, 0, 0, 0, 1)
    return head + payload


class PrepareShared(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(contextlib.ExitStack())
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.callback(gc.collect)   # an error's traceback can still hold a file open, which Windows does not delete
        self.rom = self.root / 'romfs'
        self.rom.mkdir()
        exe = self.root / 'exefs'
        exe.mkdir()
        self.main = exe / 'main'
        self.main.write_bytes(b'NSO0' + bytes(252))
        title = '0100ACED00001000'
        (exe / 'main.npdm').write_bytes(npdm(int(title, 16)))
        self.profile = self.root / 'games' / title
        self.profile.mkdir(parents=True)
        bid = '00' * 16
        (self.profile / 'game.tsv').write_text(
            f'title_id\t{title}\nprovisional\t1\nsource_build\tmain={bid}\nbuild\tv0\t1.0.0\tmain={bid}\n'
            'modules\tmain\ngraphics\tunknown\nshader_groups\t\nshader_note\tsynthetic\n', encoding='utf-8', newline='')
        stack.enter_context(patch.dict(os.environ, J='1', DM_GAME=title, DM_GAMES_FIRST='1',
                                      DM_GAMES_DIR=str(self.profile.parent), DM_SPLIT_RESUME=str(self.root / 'resume'),
                                      DM_UE_SHADERS=str(self.root / 'ue_shaders'), NX_PACK_VERSION='0', DM_SPLIT_DUMP=''))
        stack.enter_context(patch.object(split, 'GAME', split_android.game.load()))
        stack.enter_context(patch.object(sys, 'platform', 'android'))
        stack.enter_context(patch.object(split, '_PROBE_DECODER', True, create=True))
        self.strict_decode = split.oodle
        self.decode = stack.enter_context(patch.object(split, 'oodle', side_effect=lambda data, n: zlib.decompress(data)))
        self.pkg = self.root / 'pkg'
        self.argv = ['split_android.py', str(self.rom), str(self.main), str(self.pkg),
                     *[str(self.root / n) for n in split_android.TABLES]]
        self.marker = self.profile / 'split.tsv'

    def publish(self, dlc=None):
        self.said = io.StringIO()
        with patch.object(sys, 'argv', self.argv + ([str(dlc)] if dlc else [])), contextlib.redirect_stdout(self.said):
            split_android.main()
        return list(split_android.records(self.profile / 'shader_map.tsv'))[1:]

    def test_recognized_broken_patch_blocks_base_publication(self):
        shared(self.rom, 'Game.utoc', LIB, pixel(1))
        bad = shared(self.rom, 'Game_0_P.utoc', LIB, pixel(2))
        header = bytearray(bad.read_bytes())
        struct.pack_into('<I', header, 32, 13)
        bad.write_bytes(header)
        with self.assertRaisesRegex(ValueError, r'Game_0_P.utoc.*13 bytes'): self.publish()
        self.assertFalse(self.marker.exists())
        bad.unlink()
        pak = self.rom / 'Game_0_P.pak'
        pak.write_bytes(b'\0' + struct.pack('<IIQQ', uepak.PAK_MAGIC, 4, 12345, 1) + bytes(20))
        with self.assertRaisesRegex(ValueError, r'Game_0_P.pak.*past the end'): self.publish()
        self.assertFalse(self.marker.exists())
        pak.write_bytes(b'unrelated format')
        self.assertEqual(len(self.publish()), 1)

    def test_scan_without_shaders_names_what_it_read(self):   # an unknown container: the player's log is all there is to learn its format from
        (self.rom / 'data').mkdir()
        (self.rom / 'data/a.xyz').write_bytes(b'XYZ1' + bytes(996)); (self.rom / 'data/b.xyz').write_bytes(b'XYZ1' + bytes(996)); (self.rom / 'list').write_bytes(b'')
        log = io.StringIO()
        with patch.object(sys, 'argv', self.argv), contextlib.redirect_stdout(log): split_android.main()
        self.assertIn("no shaders: 2 .xyz files from 58595a31 b'XYZ1', 0.0 MB\nno shaders: 1 (no extension) files from  b'', 0.0 MB\n", log.getvalue())
        # the game is not lost: it starts with no library and the shader layer builds what it asks for
        stamp = dict(ln.split('\t', 1) for ln in self.marker.read_text().splitlines())
        self.assertEqual((stamp['count'], stamp['unreadable']), ('0', '1'))
        g = split_android.game.load()
        self.assertEqual(stamp['inputs'], split_android.dmsh_chain.inputs(g)); self.assertEqual(g.get('graphics'), 'nvn')   # the host refuses 'unknown'
        import pack_android
        self.assertTrue(pack_android.asks_all(g)); pack_android.require_shaders(g)
        shared(self.rom, 'Game.utoc', LIB, pixel(1))   # (a reader that knows them, later)
        self.assertEqual(len(self.publish()), 1); self.assertNotIn('unreadable', self.marker.read_text())
        self.assertFalse(pack_android.asks_all(split_android.game.load()))

    def none_found(self, why, **env):
        with patch.dict(os.environ, env), patch.object(sys, 'argv', self.argv), contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, why): split_android.main()

    def test_no_shader_in_a_file_that_did_not_read_stops(self):   # its shaders may all lie in it (an SD card's EIO, a cut copy)
        (self.rom / 'big.pak').write_bytes(b'XYZ1' + bytes(996))
        real = split.scan_file
        def broken(args, *rest, **kw):
            if args[1] == 'big.pak': return args[1], {}, set(), ('unreadable', split.unreadable_why(OSError(5, 'Input/output error'), args[1]))
            return real(args, *rest, **kw)
        with patch.object(split, 'scan_file', broken): self.none_found(r'1 file\(s\) could not be read, first: .*big.pak.*Errno 5', DM_SPLIT_INCOMPLETE='1')
        self.assertFalse(self.marker.exists())

    def test_no_shader_in_a_damaged_nup_stops(self):
        (self.rom / 'big.pak').write_bytes(b'XYZ1' + bytes(996))
        with patch.object(split_android, 'damaged_file', lambda paths: 'game.nup:romfs/big.pak'): self.none_found('The .nup is damaged: game.nup:romfs/big.pak')
        self.assertFalse(self.marker.exists())

    def test_a_search_that_finds_nothing_leaves_an_earlier_result(self):
        toc = shared(self.rom, 'Game.utoc', LIB, pixel(1))
        rows = self.publish(); before = self.marker.read_bytes()
        toc.unlink(); toc.with_suffix('.ucas').unlink(missing_ok=True); (self.rom / 'a.xyz').write_bytes(b'XYZ1' + bytes(996))
        self.none_found('an earlier search')
        self.assertEqual(self.marker.read_bytes(), before)
        self.assertEqual(list(split_android.records(self.profile / 'shader_map.tsv'))[1:], rows)
        (self.profile / 'shader_map.tsv').write_text('package\tindex\tstage\tdm_ctl_sha16\tsource\n'); self.marker.unlink()   # a new survey emptied the list (android_profile.discover)
        self.none_found('an earlier search')
        (self.profile / split_android.FOUND).unlink()   # prepared by an app without the note: the pack's library tells (PackService)
        self.none_found('an earlier search', DM_SPLIT_HAD='1')
        self.assertFalse(self.marker.exists())

    def predecode(self, root, out):
        work = self.root / 'desktop'
        entries, n = uepak.job(str(root), str(self.main), str(work), decode=lambda data, n: zlib.decompress(data))
        self.assertEqual(n, 0)
        uepak.finish(str(work), str(out))
        return entries

    def test_partial_and_complete_predecoded_set(self):
        second = chunk_id(4, uepak.IO_SHADER_LIBRARY)
        raw1, raw2 = pixel(1), pixel(2)
        container(self.rom, 'Game.utoc', [(LIB, library([(GROUP, raw1, raw1)])), (GROUP, raw1),
                                         (second, library([(OTHER, raw2, raw2)])), (OTHER, raw2)], compressed=True)
        copies = self.root / 'ue_shaders'
        self.predecode(self.rom, copies)
        name = lambda identity: 'ShaderArchive-IoStore-' + identity[:8].hex() + '.ushaderbytecode'
        second_copy = (copies / name(second)).read_bytes()
        (copies / name(second)).unlink()
        self.assertEqual({r[4] for r in self.publish()}, {f'/ue_shaders/{name(k)}#UE0' for k in (LIB, second)})
        self.assertIn('count\t2\n', self.marker.read_text(encoding='utf-8'))
        self.assertEqual(self.decode.call_count, 2)
        (copies / name(second)).write_bytes(second_copy)
        self.decode.reset_mock()
        self.assertEqual(len(self.publish()), 2)
        self.decode.assert_not_called()

    def test_paired_program_reads_both_mounts(self):
        base = self.root / 'base' / 'romfs'
        shared(base, 'Game.utoc', LIB, pixel(1))
        shared(self.rom, 'Game.utoc', LIB, pixel(2))
        self.argv[1] = str(base)
        self.assertEqual(len(self.publish()), 1)   # program zero does not pick up siblings
        title = '0100ACED00001001'
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace(self.profile.name, title), encoding='utf-8', newline='')
        self.profile = self.profile.rename(self.profile.with_name(title))
        self.marker = self.profile / 'split.tsv'
        self.main.with_name('main.npdm').write_bytes(npdm(int(title, 16)))
        os.environ['DM_GAME'] = title
        split.GAME = split_android.game.load()
        # A flattened program with a data-only update uses its base executable, but only the update's data.
        self.assertEqual(len(self.publish()), 1)
        # Paired program, selected by the same folder lookup as the packer.
        paired = self.root / 'base/program/1'
        paired.mkdir(parents=True)
        self.rom = self.rom.rename(paired / 'romfs')
        self.main = self.main.parent.rename(paired / 'exefs') / 'main'
        self.argv[2] = str(self.main)
        (base.parent / 'exefs').mkdir()
        (base.parent / 'exefs/main.npdm').write_bytes(npdm(int(title, 16) - 1))
        (base.parent / 'exefs/main').write_bytes(self.main.read_bytes())
        os.environ['DM_SPLIT_DUMP'] = str(self.root)
        self.assertEqual({r[4].split('ShaderArchive')[0] for r in self.publish()},
                         {'/ue_shaders/', '/program/1/ue_shaders/'})
        self.assertEqual({r[3] for r in self.publish()}, {'39bded2c92589b48', 'e90e3cb8c17e5da5'})
        self.argv[1] = str(self.rom)
        self.assertEqual(len(self.publish()), 1)   # flattened dump

    def test_paired_program_nup(self):
        from test_nup import two_bases, EDITION, VER
        archive = two_bases(self.root / 'pair', reverse=True)
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace(self.profile.name, f'{EDITION:016X}'), encoding='utf-8', newline='')
        split.GAME = split_android.game.load()
        stand = self.root / 'picked/game.nup'
        stand.parent.mkdir()
        with archive.open('rb') as backing, patch.dict(os.environ, DM_SPLIT_DUMP=str(stand), DM_NUP_FD=f'{backing.fileno()}:{stand}'):
            base = f'{stand}:update/{VER}/romfs'
            own = f'{stand}:program/1/romfs'
            main = f'{stand}:program/1/exefs/main'
            self.assertEqual({k.replace(os.sep, '/'): v for k, v in split.program_romfs([base], [main]).items()}, {own.replace(os.sep, '/'): 'program/1'})
            self.assertEqual(split.program_romfs([base, own], [main]), {})
            self.assertEqual(split.program_romfs([base], [f'{stand}:base/exefs/main']), {})

    def test_addon_has_its_own_mount_and_source_prefix(self):
        addon = self.root / 'dlc' / 'addon1'
        shared(self.rom, 'Game.utoc', LIB, pixel(1))
        shared(addon, 'Game_10_P.utoc', LIB, pixel(2), compressed=True)
        self.assertEqual({r[4].split('ShaderArchive')[0] for r in self.publish(addon)},
                         {'/ue_shaders/', '/aoc/addon1/ue_shaders/'})
        self.assertIn('count\t2\n', self.marker.read_text(encoding='utf-8'))
        self.assertEqual(self.decode.call_count, 3)
        copies = addon.parent / 'ue_shaders'
        self.predecode(addon, copies)
        self.decode.reset_mock()
        self.assertEqual(len(self.publish(addon)), 2)
        self.decode.assert_not_called()

    def test_missing_decoder_summary_blocks_publication(self):
        shared(self.rom, 'Game.utoc', LIB, pixel(1), compressed=True)
        for verified in (False, True):
            client, host = socket.socketpair()
            calls = []
            # Start the peer only when the retry actually opens a new decoder.
            thread = None
            def start_client(p, game, main, log, stage, library=''):
                nonlocal thread
                p.sock, p.log, p.stage = client, log, stage   # noqa: B023  # called within this iteration
                p.requests, p.refused, p.shown, p.gone, p.last_log = 0, 0, 0, False, None
                def serve():
                    with host, host.makefile('rb') as src:   # noqa: B023  # called within this iteration
                        while head := src.read(16):
                            size, raw = struct.unpack('<QQ', head)
                            host.sendall(struct.pack('<Q', raw) + zlib.decompress(src.read(size)))   # noqa: B023  # called within this iteration
                            calls.append(raw)   # noqa: B023  # called within this iteration
                        if verified:   # noqa: B023  # called within this iteration
                            log.write(f'[dm] DM_OODLE_SERVE: {len(calls)} requests, 0 failed\n'.encode())   # noqa: B023  # called within this iteration
                            log.flush()
                thread = threading.Thread(target=serve)
                thread.start()
            with client, host, patch.object(split, 'oodle', self.strict_decode), patch.object(android_oodle.Decoder, '__init__', start_client):
                if verified:
                    self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
                else:
                    with self.assertRaisesRegex(split.DecoderServiceError, 'summary for 3 requests, 0 refused'): self.publish()
                    self.assertFalse(self.marker.exists())
                    self.assertFalse(self.pkg.exists())
            if thread: thread.join(2)
            self.assertEqual(len(calls), 3, 'Retry must reissue the unverified requests')

    def test_kill_after_last_checkpoint_requires_fresh_session(self):
        shared(self.rom, 'Game.utoc', LIB, pixel(1), compressed=True)
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace('graphics\tunknown', 'graphics\tnvn'), encoding='utf-8', newline='')
        self.publish()
        # On disk at the kill point: every part persisted, session started, no final handshake.
        (self.root / 'resume/decoder.active').touch()
        self.decode.reset_mock()
        self.publish()
        self.assertEqual(self.decode.call_count, 3)

    def decoder_replies(self, replies):
        """One socket pair and host log per service. None cuts the stream in the middle of its reply."""
        services = []
        def connect(proc, game, main, log, stage, library=""):
            responses = replies[len(services)]
            proc.sock, host = socket.socketpair()
            self.addCleanup(host.close)
            self.addCleanup(proc.sock.close)
            proc.log, proc.stage, proc.gone, proc.last_log = log, stage, False, None
            proc.requests, proc.refused, proc.shown = 0, 0, 0
            services.append(proc)
            for reply in responses:
                if reply is None:
                    host.sendall(b'\x01')
                    log.write(b'host started\n' + b'loading modules\n' * 150 + f'game called nn::diag abort (service {len(services)})\n'.encode()
                              + b'thread dump\n' * 400 + b'end of dump\n')
                    break
                host.sendall(struct.pack('<Q', len(reply)) + reply)
            else:
                log.write(f'[dm] DM_OODLE_SERVE: {len(responses)} requests, 0 failed\n'.encode())
            log.flush()
            host.shutdown(socket.SHUT_WR)
        self.enterContext(patch.object(android_oodle.Decoder, '__init__', connect))
        self.enterContext(patch.object(split, 'oodle', self.strict_decode))
        return services

    def test_decoder_exit_then_a_fresh_service(self):
        raw = inline(pixel(2))
        container(self.rom, 'PJ045-Sage.utoc', [(chunk_id(1, 1), inline(pixel(1))), (chunk_id(2, 1), raw)], compressed=True, names=['A.uexp', 'B.uexp'])
        services = self.decoder_replies([[None], [None], [raw]])
        with self.assertRaisesRegex(split.DecoderServiceError, 'exited or sent an incomplete reply') as failure:
            self.publish()
        self.assertFalse(self.marker.exists())
        self.assertTrue(split_android.reading)
        self.assertIn('host started', str(failure.exception))
        self.assertIn('game called nn::diag abort (service 1)', str(failure.exception))
        self.assertIn('\n...\n', str(failure.exception))
        self.assertIn('end of dump', str(failure.exception))
        resume = self.root / 'resume'
        self.assertTrue((resume / 'decoder.pending').exists())

        with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='1'), patch.object(sys, 'argv', self.argv), contextlib.redirect_stdout(io.StringIO()) as out:
            split_android.main()
        self.assertFalse(split_android.reading)
        self.assertEqual([row[3] for row in list(split_android.records(self.profile / 'shader_map.tsv'))[1:]], ['e90e3cb8c17e5da5'])
        self.assertIn('unreadable\t1\n', self.marker.read_text(encoding='utf-8'))
        log = out.getvalue()
        self.assertRegex(log, r'unreadable: /PJ045-Sage\.utoc#[.\\]*A\.uexp:')   # (Windows' normpath keeps the mount's leading ..\)
        self.assertIn('game called nn::diag abort (service 2)', log)
        summary = '[RED] The split left out 1 unreadable file or part.'
        self.assertEqual(log.count(summary), 1)
        self.assertLess(log.index(summary), log.index('shaders: published'))
        self.assertEqual([p.gone for p in services], [True, True, False])
        self.assertTrue(all(p.log.closed and p.sock.fileno() == -1 for p in services))
        self.assertIsNone(services[-1].last_log)
        self.assertIsNone(split._OODLE)
        self.assertEqual(list(resume.iterdir()), [])

    def test_retry_rescans_checkpoints_from_the_exited_decoder(self):
        a, b, replacement = [inline(pixel(i)) for i in (1, 2, 3)]
        entries = [('A.uexp', a), ('B.uexp', b)]
        pak_file(self.rom / 'Game.pak', entries, compressed=dict(entries))
        services = self.decoder_replies([[a, None], [replacement, b]])
        with self.assertRaises(split.DecoderServiceError): self.publish()
        self.assertTrue(list((self.root / 'resume/full').glob('*.pkl')))
        self.assertEqual([r[3] for r in self.publish()], ['4fe2c422709c7437', 'e90e3cb8c17e5da5'])
        self.assertEqual([proc.requests for proc in services], [1, 2])

    def test_last_decoder_stream_can_be_left_out(self):
        pak_file(self.rom / 'Game.pak', [('A.uexp', inline(pixel(1)))])
        # A loose Unreal 3 package with one compressed block reaches scan_file after the pak job.
        (self.rom / 'Cache.xxx').write_bytes(split.UE3_TAG + struct.pack('<I', 1) + split.UE3_TAG + struct.pack('<5I', 16, 3, 8, 3, 8) + b'zip')
        services = self.decoder_replies([[None]])
        with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='1'), patch.object(split, 'GENERIC', True):
            self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        self.assertEqual(len(services), 1)
        self.assertIn('unreadable\t1\n', self.marker.read_text(encoding='utf-8'))
        self.assertEqual(list((self.root / 'resume').iterdir()), [])

    def test_decoder_restart_limit(self):
        limit = split.DECODER_RESTART_LIMIT
        entries = [(f'{i}.uexp', inline(pixel(i))) for i in range(limit + 2)]
        pak_file(self.rom / 'Game.pak', entries, compressed=dict(entries))
        services = self.decoder_replies([[None]] * (limit + 1))
        with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='1'), self.assertRaises(split.DecoderServiceError) as failure:
            self.publish()
        self.assertIn(f'game called nn::diag abort (service {limit + 1})', str(failure.exception))
        self.assertEqual(len(services), limit + 1)
        self.assertIsNone(split._OODLE)
        self.assertFalse(self.marker.exists())
        self.assertTrue((self.root / 'resume/decoder.pending').exists())

    def test_damaged_shared_group_keeps_the_next_group(self):
        raw = pixel(2)
        groups = [(GROUP, pixel(1), b'bad'), (OTHER, raw, b'good')]
        container(self.rom, 'Game.utoc', [(LIB, library(groups)), (GROUP, b'bad'), (OTHER, b'good')])
        self.decoder_replies([[None], [raw]])
        with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='1'):
            self.assertEqual([r[3] for r in self.publish()], ['e90e3cb8c17e5da5'])
        self.assertIn('unreadable\t1\n', self.marker.read_text(encoding='utf-8'))

    def test_sage_ray_modules_keep_archive_indices_and_required_siblings(self):
        vertex = sage(0, struct.pack('<I', 0x461) + bytes(252))
        rows = [(0, vertex)] + [(f, sage(8)) for f in range(6, 10)] + [(5, sage(5))]
        n = len(rows)
        data = struct.pack('<III', 2, 0, n) + bytes(20 * n) + struct.pack('<II', 0, n)
        payload = bytearray()
        for fr, raw in rows:
            data += struct.pack('<QIIB', len(payload), len(raw), len(raw), fr)
            payload += raw
        data += bytes(8) + payload
        with contextlib.redirect_stdout(io.StringIO()) as log:
            kept = split.ue_shaders(data, 'Global')
        self.assertEqual([r[:2] for r in kept], [('Global#UE0', 'vs'), ('Global#UE5', 'cs')])
        self.assertEqual(log.getvalue().count('[RED]'), 4)
        self.assertRegex(log.getvalue(), r'Global: shader 3.*ray.*frequency 8.*left out')
        pak_file(self.rom / 'Game.pak', [('Global.ushaderbytecode', data)])
        self.assertEqual({r[4].split('#')[-1] for r in self.publish()}, {'UE0', 'UE5'})

    def test_sage_ray_module_in_iostore_and_inline_shader_map(self):
        ray, compute = sage(8), sage(5)
        raw = ray + compute
        data = struct.pack('<III', 1, 0, 2) + bytes(40) + struct.pack('<I', 1) + GROUP
        data += struct.pack('<II2Q', 0, 2, 8, 5 | len(ray) << 34)
        data += struct.pack('<8I', 1, 0, 2, len(raw), len(raw), 2, 0, 1)
        container(self.rom, 'Game.utoc', [(LIB, data), (GROUP, raw)])
        self.assertEqual([r[4].split('#')[-1] for r in self.publish()], ['UE1'])
        table = struct.pack('<I', 2) + bytes(40) + struct.pack('<I', 2)
        table += inline(ray) + struct.pack('<IB', len(ray), 8) + inline(compute) + struct.pack('<IB', len(compute), 5)
        kept = []
        with contextlib.redirect_stdout(io.StringIO()) as log:
            split.ue_inline_shaders(table, 'Global', kept, 'global')
        self.assertEqual([r[1] for r in kept], ['cs'])
        self.assertRegex(log.getvalue(), r'Global: shader at 0x34.*frequency 8.*left out')

    def test_sage_ray_module_requires_consistent_frequency_and_control(self):
        # UE frequencies 1 and 2 use NVN2 stage bytes 7 and 6. Both remain required.
        self.assertEqual(split.ue_record('Global', 1, 1, sage(7))[1], 'ms')
        self.assertEqual(split.ue_record('Global', 2, 2, sage(6))[1], 'ts')
        # Even a plausible pixel SPH cannot override the ray control byte.
        ray = sage(8, struct.pack('<I', 0x1462) + bytes(252))
        for fr, raw in [(8, pixel(1)), (8, sage(5)), (8, sage(9)), (8, sage(8, b'')),
                        (3, ray), (10, ray), (5, sage(7)), (3, sage(1))]:
            with self.subTest(fr=fr, size=len(raw)), self.assertRaises(SystemExit):
                split.ue_record('Global', 3, fr, raw)
        with contextlib.redirect_stdout(io.StringIO()):   # no record any more: the table's frequency alone names it (ue_unknown_ray)
            self.assertIsNone(split.ue_record('Global', 3, 8, ray[:-1]))

    def test_ue4_lslg_ray_shaders_are_left_out(self):
        # Unreal Engine 4.26's SF_GLSL_SAGE global archive (Stellar Blade): ray shaders keep the LSLG wrapper, tag S3/S2/S1, one or two NVN2 ray modules each
        def ray_ctl(ncode):
            ctl = bytearray(0x68 + 8 + 16)
            ctl[:8] = uepak.CTL_NVN2
            ctl[0x56] = 8
            struct.pack_into('<III', ctl, 0x5c, 8, 0x68, ncode)
            return bytes(ctl)
        def rt(tag, *codes):
            ctls = b''.join(ray_ctl(len(c)) for c in codes)
            return b'LSLG' + tag + b'\0\0' + inline(b''.join(codes)) + inline(ctls) + bytes(12)
        hit = rt(b'S1', b'\1' * 64, b'\2' * 32)
        self.assertEqual([len(c) for _, c in uepak.lslg_rt_records(hit)], [64, 32])
        with contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertIsNone(split.ue_record('/ue_shaders/Global', 1084, 8, hit))
            self.assertIsNone(split.ue_record('/ue_shaders/Global', 1085, 6, rt(b'S3', b'\3' * 16)))
        self.assertRegex(log.getvalue(), r'shader 1084: unsupported LSLG ray hit group shader \(frequency 8, 2 module\(s\)\), left out')
        self.assertIn('shader 1085: unsupported LSLG ray generation shader', log.getvalue())
        # The frequency and the module ranges must hold
        for fr, raw in [(7, hit), (8, hit[:-40]), (8, hit.replace(uepak.CTL_NVN2, b'\0' * 8, 1))]:
            with self.subTest(fr=fr, size=len(raw)), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                split.ue_record('/ue_shaders/Global', 1084, fr, raw)

    def test_ue4_tagged_nvn2_records_use_ue4_frequencies(self):
        hull = b'LSLGSH' + sage(0, struct.pack('<I', 0x861) + bytes(252))
        self.assertEqual(split.ue_record('Global', 1, 1, hull)[1], 'hs')
        pixel_rec = b'LSLGSP' + sage(1, struct.pack('<I', 0x1462) + bytes(252))
        self.assertEqual(split.ue_record('Global', 2, 3, pixel_rec)[1], 'ps')
        for fr, raw in [(2, hull), (1, b'LSLGSD' + hull[6:]), (0, pixel_rec)]:
            with self.subTest(fr=fr, tag=raw[4:6]), self.assertRaises(SystemExit):
                split.ue_record('Global', 3, fr, raw)

    def test_unknown_record_stops_prepare_but_try_anyway_leaves_it_out(self):
        junk = b'LSLGSP' + bytes(200)
        with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='0'), self.assertRaisesRegex(SystemExit, 'shader 1084 is neither an LSLG record nor an NVN2 one'):
            split.ue_record('/ue_shaders/Global', 1084, 3, junk)
        with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='1'), contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertIsNone(split.ue_record('/ue_shaders/Global', 1084, 3, junk))
        self.assertIn('shader 1084 is neither an LSLG record nor an NVN2 one, left out (Try anyway) (frequency 3, 206 bytes from 4c534c475350', log.getvalue())

    def test_unknown_ray_tracing_record_is_left_out_in_every_split(self):
        with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='0'), contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertIsNone(split.ue_record('Global', 7, 8, b'LSLGXX' + bytes(200)))
        self.assertIn('Global: shader 7: unsupported ray hit group shader of an unknown layout, left out (frequency 8, 206 bytes', log.getvalue())

    def test_interleaved_groups_reduce_before_reading_next_group(self):
        raw = pixel(1)
        # Group zero owns indices 0 and 2. Group one owns index 1, another copy of the same shader.
        n = 3
        data = struct.pack('<III', 1, 0, n) + bytes(20 * n) + struct.pack('<I', 2) + GROUP + OTHER
        data += struct.pack('<II3Q', 0, n, 3, 3 | 1 << 4, 3 | len(raw) << 34)
        data += struct.pack('<I8I', 2, 0, 2, 2 * len(raw), 2 * len(raw), 2, 1, len(raw), len(raw))
        data += struct.pack('<4I', 3, 0, 2, 1)
        container(self.rom, 'Game.utoc', [(LIB, data), (GROUP, raw * 2), (OTHER, raw)])
        read = uepak.Toc.read
        with patch.object(split, 'KEEP', set()), patch.object(split, 'entry', wraps=split.entry) as reduce:
            def inspect(toc, index, decode):
                if toc.ids[index] == OTHER:
                    self.assertGreater(reduce.call_count, 0, 'previous group still held as unreduced records')
                return read(toc, index, decode)
            with patch.object(uepak.Toc, 'read', inspect):
                rows = self.publish()
            self.assertEqual([r[4].split('#')[-1] for r in rows], ['UE2'])
            self.assertEqual((self.pkg / rows[0][0]).read_bytes(), split.EMPTY_RECORD)

    def test_resume_skips_completed_groups_and_invalidates_changed_supplier(self):
        # Hold the profile input fixed across publication (an unknown profile is promoted to NVN).
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace('graphics\tunknown', 'graphics\tnvn'), encoding='utf-8', newline='')
        first, second = pixel(1), pixel(2)
        patch_toc = container(self.rom, 'Patch_10_P.utoc', [(LIB, library([(GROUP, first, first), (OTHER, second, second)]))])
        base = container(self.rom, 'Base.utoc', [(GROUP, first), (OTHER, second)], compressed=True)
        read = uepak.Toc.read
        def pause(toc, i, decode):
            if toc.ids[i] == OTHER: raise KeyboardInterrupt
            return read(toc, i, decode)
        with patch.object(uepak.Toc, 'read', pause), self.assertRaises(KeyboardInterrupt): self.publish()
        self.assertFalse(self.marker.exists())
        self.decode.reset_mock()
        with patch.object(uepak.Toc, 'read', autospec=True, side_effect=read) as fetch:
            rows = self.publish()
            self.assertEqual([(Path(t.path), t.ids[i]) for t, i, _ in (c.args for c in fetch.call_args_list)], [(base, OTHER)])
            fetch.reset_mock()
            self.assertEqual(self.publish(), rows)
            fetch.assert_not_called()
        self.assertEqual(self.decode.call_count, 1)
        # The winning library TOC stays byte-identical. Only its base group's data supplier changes.
        old = patch_toc.read_bytes()
        container(self.rom, 'Base.utoc', [(GROUP, pixel(3)), (OTHER, second)], compressed=True)
        self.assertNotEqual(self.publish(), rows)
        self.assertEqual(patch_toc.read_bytes(), old)
        self.assertEqual(self.decode.call_count, 3)

    def test_same_mounted_pak_member_uses_patch_ten_on_both_paths(self):
        paths = [str(self.rom / f'Game_{n}_P.pak') for n in (10, 2)]
        pak_file(Path(paths[0]), [('Content/Global.ushaderbytecode', archive(pixel(10)))])
        pak_file(Path(paths[1]), [('Global.ushaderbytecode', archive(pixel(2)))], mount=b'../../../Content/')
        entries, requests = uepak.job(str(self.rom), str(self.main), str(self.root / 'job'))
        self.assertEqual(([e['pak'] for e in entries], requests), (['Game_10_P.pak'], 0))
        data = (self.root / 'job/archives/Global.ushaderbytecode').read_bytes()
        self.assertEqual(data, archive(pixel(10)))
        self.assertEqual([r[3] for r in self.publish()], [split.skey(*split.ue_shaders(data, 'desktop')[0][2:])])
        # Give the independent inline reader the same overridden mounted path.
        pak_file(Path(paths[0]), [('Content/M.uexp', inline(pixel(10)))])
        pak_file(Path(paths[1]), [('M.uexp', inline(pixel(2)))], mount=b'../../../Content/')
        jobs, _ = split.ue_legacy_jobs([(p, Path(p).name) for p in paths])
        self.assertEqual([p for p, _, _ in jobs], paths[:1])

    def test_mixed_shared_pak_preserves_bnsh_offsets_and_pair(self):
        from test_split_targeted import bnsh, vs, ps
        code = archive(pixel(1))
        name = 'ShaderArchive-Global.ushaderbytecode'
        pak_file(self.rom / 'Game.pak', [('Game/' + name, code), ('FX/PluginShaders.bnsh', bnsh(vs(1), ps(2)))])
        self.predecode(self.rom, self.root / 'ue_shaders')
        rows = self.publish()
        self.assertEqual(len(rows), 3)
        pair = {r[2]: r[3] for r in rows if r[4] == '/Game.pak#BNSH@0xa3d#var0'}
        pairs = list(split_android.records(self.profile / 'shader_pairs.tsv'))
        self.assertIn([pair['vertex'], pair['pixel']], pairs)
        self.decode.assert_not_called()

    def test_mixed_shared_ucas_keeps_other_chunks(self):
        from test_split_targeted import bnsh, vs, ps
        raw = pixel(1)
        shader = bnsh(vs(1), ps(2))
        lib = library([(GROUP, raw, raw)])
        offset = (1 << 16) - 3   # BNSH magic straddles a page boundary
        pad = bytes(offset - len(lib) - len(raw))
        container(self.rom, 'Game.utoc', [(LIB, lib), (GROUP, raw), (chunk_id(7, 2), pad + shader)])
        original = split.open
        def bounded(path, *args, **kwargs):
            f = original(path, *args, **kwargs)
            if str(path).endswith('.ucas'):
                read = f.read
                def limited(n=-1):
                    self.assertTrue(0 <= n <= 65536, f'partition read({n})')
                    return read(n)
                f.read = limited
            return f
        with patch.object(split, 'open', bounded), patch.object(uepak, 'open', bounded):
            rows = self.publish()
        gc.collect()   # (each bounded file refers to itself: closed before the folder goes)
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(r[4] == f'/Game.ucas#BNSH@{offset:#x}#var0' for r in rows), 2)
        self.decode.assert_not_called()

    def test_incomplete_directory_blocks_base(self):
        name = 'Game/ShaderArchive-Global.ushaderbytecode'
        pak_file(self.rom / 'Game.pak', [(name, archive(pixel(1)))])
        pak_file(self.rom / 'Game_10_P.pak', [(name, archive(pixel(2)))], listed=0)
        with self.assertRaisesRegex(ValueError, r'Game_10_P.pak.*directory'): self.publish()
        self.assertFalse(self.marker.exists())

    def global_and_inline(self):
        pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', inline(pixel(1)))])
        return container(self.rom, 'Game.utoc', [(chunk_id(7, 1), inline(pixel(2)))])

    def test_short_inline_export_blocks_global(self):
        self.global_and_inline().with_suffix('.ucas').write_bytes(b'')
        with self.assertRaisesRegex(SystemExit, r'unreadable.*Game.utoc'): self.publish()
        self.assertFalse(self.marker.exists())

    def test_missing_inline_key_blocks_global(self):
        self.global_and_inline()
        container(self.rom, 'Game.utoc', [(chunk_id(7, 1), inline(pixel(2)))], encrypted=True)
        with self.assertRaisesRegex(ValueError, r'Game.utoc.*encrypted'): self.publish()
        self.assertFalse(self.marker.exists())

    def test_stale_base_predecode_loses_to_winning_patch(self):
        shared(self.rom, 'Game.utoc', LIB, pixel(1))
        copies = self.root / 'ue_shaders'
        self.predecode(self.rom, copies)
        self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        shared(self.rom, 'Game_10_P.utoc', LIB, pixel(2))
        self.assertEqual([r[3] for r in self.publish()], ['e90e3cb8c17e5da5'])
        (copies / 'sources.json').unlink()
        self.assertEqual([r[3] for r in self.publish()], ['e90e3cb8c17e5da5'])

    def test_predecode_verifies_copy_and_cross_container_group(self):
        raw = pixel(1)
        container(self.rom, 'Library.utoc', [(LIB, library([(GROUP, raw, raw)]))])
        base = container(self.rom, 'Groups.utoc', [(GROUP, raw)])
        copies = self.root / 'ue_shaders'
        [entry] = self.predecode(self.rom, copies)
        path = copies / entry['name']
        good = path.read_bytes()
        path.write_bytes(archive(pixel(2)))
        self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        path.write_bytes(good)
        self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        supplier = base.with_suffix('.ucas')
        stamp = supplier.stat()
        supplier.write_bytes(pixel(3))
        os.utime(supplier, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertEqual([r[3] for r in self.publish()], ['4fe2c422709c7437'])

    def test_inline_partition_invalidates_resume(self):
        data = self.global_and_inline().with_suffix('.ucas')
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace('graphics\tunknown', 'graphics\tnvn'), encoding='utf-8', newline='')
        self.assertIn('e90e3cb8c17e5da5', {r[3] for r in self.publish()})
        jobs, todo = split.scan_jobs([(str(p), p.name) for p in self.rom.iterdir()], {'Game.utoc'}, [str(self.main)])
        before = split.scan_digest([], jobs + todo, sources=[])
        st = data.stat()
        data.write_bytes(inline(pixel(3)))
        os.utime(data, ns=(st.st_atime_ns, st.st_mtime_ns))
        self.assertNotEqual(split.scan_digest([], jobs + todo, sources=[]), before)
        warm = self.publish()
        self.assertEqual({r[3] for r in warm}, {'39bded2c92589b48', '4fe2c422709c7437'})
        shutil.rmtree(self.root / 'resume')
        self.assertEqual(self.publish(), warm)

    def test_lz4_shared_group(self):
        import lz4.block
        raw = pixel(1)
        stored = lz4.block.compress(raw, store_size=False)
        self.assertEqual((len(stored), len(raw)), (52, 2450))
        container(self.rom, 'Game.utoc', [(LIB, library([(GROUP, raw, stored)])), (GROUP, stored)])
        self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        self.decode.assert_not_called()

    def mark_decoder(self):
        from test_nup import module
        main = module(b'OodleLZ_Decompress\0')
        self.main.write_bytes(main)
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace('00' * 16, main[0x40:0x50].hex()), encoding='utf-8', newline='')

    def test_metadata_in_stored_pak_never_probes_decoder(self):
        self.mark_decoder()
        metadata = struct.pack('<I', 1) + bytes(20) + struct.pack('<IIQQ', 1, 8, 0xb8c, 30650)
        pak_file(self.rom / 'Game.pak', [('Content/Material.uexp', inline(pixel(1))), ('Data/Table.bin', metadata)])
        with patch.object(split, 'oodle_ask', return_value=(None, False)) as asks:
            self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
            asks.assert_not_called()

    def test_addon_dump_id_in_shared_sources(self):
        ids = ('0100ACED00002001', '0100ACED00002002')
        for folder in ('dlc', 'addons'):
            roots = [self.root / folder / tid / '0/romfs' for tid in ids]
            for j, root in enumerate(roots): shared(root, 'Game.utoc', LIB, pixel(j + 1))
            rows = self.publish(split.LIST_SEP.join(r.as_posix() for r in roots))
            self.assertEqual({r[4].split('/')[2] for r in rows}, set(ids))

    def test_distinct_mounted_plugin_libraries(self):
        members = [(f'{plugin}/Shaders/Global.ushaderbytecode', archive(pixel(i)))
                   for i, plugin in enumerate(('PluginA', 'PluginB'), 1)]
        pak_file(self.rom / 'Game.pak', members)
        copies = self.root / 'ue_shaders'
        entries = self.predecode(self.rom, copies)
        names = {e['name'] for e in entries}
        self.assertEqual(len(names), 2)
        self.assertEqual({(copies / n).read_bytes() for n in names}, {b for _, b in members})
        self.assertEqual({r[4] for r in self.publish()}, {f'/ue_shaders/{n}#UE0' for n in names})

    def test_extensible_and_incompletely_accounted_exports(self):
        self.global_and_inline()
        for cls, extra, declared in [('datatable', 0, None), ('texture2d', 16, 16)]:
            with self.subTest(cls=cls):
                chunk = zen(cls, bytes(extra) + inline(pixel(2)), declared)
                container(self.rom, 'Game.utoc', [(chunk_id(7, 1), chunk)])
                rows = self.publish()
                self.assertEqual([r[4].split('#')[-1] for r in rows if r[3] == 'e90e3cb8c17e5da5'],
                                 [f'UE{0x94 + extra:x}'])
        chunk = zen('texture2d', inline(pixel(2)))
        struct.pack_into('<I', chunk, 124, 2)   # invalid command in place of Create
        container(self.rom, 'Game.utoc', [(chunk_id(7, 1), chunk)])
        self.assertIn('e90e3cb8c17e5da5', {r[3] for r in self.publish()})
        self.decode.assert_not_called()

    def test_stored_first_row_then_compressed(self):
        self.mark_decoder()
        a, b = pixel(1), pixel(2)
        for rows in ([(a, a), (packed(b), b)], [(packed(b), b), (a, a)]):
            pak_file(self.rom / 'Game.pak', [('Content/M.uexp', shader_table(rows))])
            with patch.object(split, 'oodle_ask', return_value=(b, False)) as ask:
                self.assertEqual({r[3] for r in self.publish()}, {'39bded2c92589b48', 'e90e3cb8c17e5da5'})
                ask.assert_called_once_with(packed(b), len(b))

    def test_small_global_cache_probe_never_reaches_the_guest(self):
        self.mark_decoder()
        raw = pixel(1)
        bogus = bytes(range(256))
        real = packed(raw)
        cache = shader_table([(bogus, bytes(259))]) + shader_table([(real, raw)])
        pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', cache)])
        def decode(code, size):
            return (None, True) if code == bogus else (raw, False)
        with patch.object(split, 'oodle_ask', side_effect=decode) as ask:
            self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
            ask.assert_called_once_with(real, len(raw))

    def aborting_decoder(self):
        """A served decoder that answers every zlib test stream and, as Elliot's did in #547, ends without a reply on anything else."""
        asked = []
        def serve(sock, log):
            def take(n):
                b = b''
                while len(b) < n:
                    part = sock.recv(n - len(b))
                    if not part: return None
                    b += part
                return b
            with sock:
                done = 0
                while head := take(16):
                    code = take(struct.unpack('<QQ', head)[0])
                    asked.append(code)
                    if not code.startswith(b'\x8c\x06'):
                        log.write(b'[dm] game called nn::diag abort: Result 0\n'); log.flush()
                        return
                    raw = zlib.decompress(code[5:])
                    sock.sendall(struct.pack('<Q', len(raw)) + raw)
                    done += 1
                log.write(f'[dm] DM_OODLE_SERVE: {done} requests, 0 failed\n'.encode()); log.flush()
        def connect(proc, game, main, log, stage, library=""):
            proc.sock, host = socket.socketpair()
            proc.log, proc.stage, proc.gone, proc.last_log = log, stage, False, None
            proc.requests, proc.refused, proc.shown = 0, 0, 0
            t = threading.Thread(target=serve, args=(host, log)); t.start()
            self.addCleanup(t.join)
            self.addCleanup(proc.sock.close)
        def pread(fd, n, at):   # Windows has none
            os.lseek(fd, at, os.SEEK_SET)
            return os.read(fd, n)
        if not hasattr(os, 'pread'): self.enterContext(patch.object(os, 'pread', pread, create=True))
        self.enterContext(patch.object(android_oodle.Decoder, '__init__', connect))
        self.enterContext(patch.object(split, 'oodle', self.strict_decode))
        return asked

    def lookalike_after_good_blocks(self, good=40, bogus=struct.pack('<64I', *range(64)), raw=512):
        raws = [pixel(i) for i in range(1, good + 1)]
        cache = b'metadata' + shader_table([(bogus, bytes(raw))]) + b'more metadata'
        pak_file(self.rom / 'Game.pak', [(f'Content/{i:03}.uexp', shader_table([(packed(r), r)])) for i, r in enumerate(raws)]
                 + [('Engine/GlobalShaderCache-X.bin', cache)])
        return bogus

    def test_lookalike_no_oodle_can_read_never_ends_the_decoder(self):
        self.mark_decoder()
        bogus = self.lookalike_after_good_blocks()
        asked = self.aborting_decoder()
        self.assertEqual(len(self.publish()), 40)
        self.assertEqual(len(asked), 40)
        self.assertNotIn(bogus, asked)
        self.assertNotIn('unreadable\t1\n', self.marker.read_text(encoding='utf-8'))

    def test_lookalike_with_an_oodle_header_by_chance_never_ends_the_decoder(self):
        self.mark_decoder()
        bogus = b'\x0c\x8c\xff\xff' + bytes(252)   # 256 -> 768 bytes: the row that ended The Adventures of Elliot's decoder in its second report
        self.assertTrue(split.oodle_stream(bogus))
        self.lookalike_after_good_blocks(bogus=bogus, raw=768)
        asked = self.aborting_decoder()
        self.assertEqual(len(self.publish()), 40)
        self.assertEqual(len(asked), 40)
        self.assertNotIn(bogus, asked)
        self.assertNotIn('unreadable\t1\n', self.marker.read_text(encoding='utf-8'))
        self.assertRegex(self.said.getvalue(), r'shader scan: 1 possible shader rows .*GlobalShaderCache-X.bin at 0x28, 256 -> 768 bytes, starts 0c 8c ff ff')

    def test_row_whose_block_cannot_fit_in_a_proven_table_is_still_an_error(self):
        self.mark_decoder()
        raw = pixel(1)
        bad = (b'\x0c\x8c\xff\xff' + bytes(252), bytes(768))
        for rows in ([bad, (raw, raw)], [(raw, raw), bad]):
            pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', shader_table(rows))])
            with patch.object(split, 'oodle_ask') as ask:
                with self.assertRaisesRegex(SystemExit, 'unreadable'): self.publish()
                ask.assert_not_called()
                self.assertFalse(self.marker.exists())

    def test_decoder_that_ends_on_a_stream_that_could_be_a_shader_is_still_an_error(self):
        self.mark_decoder()
        bogus = checked(b'x' * 248)
        self.lookalike_after_good_blocks(bogus=bogus, raw=768)
        asked = self.aborting_decoder()
        with self.assertRaisesRegex(split.DecoderServiceError, r'256 → 768 byte stream \(.*starts 8c 86 00 00 f7 00 00 00 78 .*, unproven global table\)\n'): self.publish()
        self.assertEqual(asked[-1], bogus)
        self.assertFalse(self.marker.exists())

    def test_first_block_fits(self):
        fits = split.oodle_first_block_fits
        for head, n, raw, ok in ((b'\x0c\x8c\xff\xff\0', 256, 768, False), (b'\x0c\x8c\xff\xff\xff', 256, 768, False),   # Elliot's four bytes, whatever the fifth is
                                 (b'\x8c\x06\0\0\xfa', 256, 768, True), (b'\x8c\x06\0\0\xfb', 256, 768, False),   # to the last byte, and one past it
                                 (b'\x8c\x8c\0\0\xf7', 256, 768, True), (b'\x8c\x8c\0\0\xf8', 256, 768, False),   # with a checksum
                                 (b'\x8c\x06\x07\xff\xff\0', 6, 0x40000, True),   # a fill
                                 (b'\x8c\x06\0\0\xfa', 256, 250, False),   # more than it decodes to
                                 (b'\x8c\x06\x03\0\0', 0x40000, 0x50000, True),   # the first of two blocks
                                 (b'\xcc\x06', 770, 768, True), (b'\xcc\x06', 256, 768, False),   # stored
                                 (b'\xcc\x0b\0\0', 59, 15104, False), (b'\x4c\x05\0\0', 1355, 433920, False),   # Elliot's two rows in 1.8.0: stored, of the types whose blocks are 16 KiB
                                 (b'\xcc\x0b', 770, 768, True), (b'\xcc\x05', 0x4002, 0x5000, True), (b'\xcc\x05', 0x4001, 0x5000, False),
                                 (b'\x8c\x05\xff\xff', 256, 768, True), (b'\x8c\x0b\xff\xff', 256, 768, True)):   # LZNA and Bitknit: another block header
            self.assertEqual(fits(head + bytes(n - len(head)), raw), ok, (head, n, raw))

    def test_stored_lookalikes_of_elliot_never_end_the_decoder(self):
        self.mark_decoder()
        rows = [(b'\xcc\x0b\0\0' + bytes(55), 15104), (b'\x4c\x05\0\0' + bytes(1351), 433920)]   # #782 and #792
        for bogus, raw in rows:
            with self.subTest(raw=raw):
                self.assertTrue(split.oodle_stream(bogus))
                self.lookalike_after_good_blocks(bogus=bogus, raw=raw)
                asked = self.aborting_decoder()
                self.assertEqual(len(self.publish()), 40)
                self.assertNotIn(bogus, asked)
                self.assertIn('shader scan: 1 possible shader rows are no Oodle stream', self.said.getvalue())

    BOGUS = b'\x0c\x06\0\0\x7a' + bytes(123)   # a Kraken header by chance, whose two blocks fit to the last byte: nothing in it rules the row out, and it is not the one Unreal writes
    BOGUS_RAW = 0x40000 + 768

    @classmethod
    def bogus(cls, i): return cls.BOGUS + cls.BOGUS[:5] + bytes([i]) * 123

    def test_rows_no_unreal_stream_can_be_never_reach_the_decoder(self):
        self.mark_decoder()
        rows = [(bytes.fromhex('8c0a00003a210000392100008b0a0000') + bytes(8491), 2374912),   # #3237, Persona 3 Reload: Unreal's own header, no second block
                (bytes.fromhex('8c0a0000770000008d0a000077000000') + bytes(103), 695040),   # #1091, The Adventures of Elliot: Unreal's own header, a block of 125 bytes in 119
                (bytes.fromhex('0c050000e6190000050c0000807f0000') + bytes(6614), 1900544),   # #1010, Persona 3 Reload: LZNA
                (bytes.fromhex('0c0b0000ac5300000c0b0000') + bytes(21918), 16711680),   # the same, Bitknit
                (bytes.fromhex('0c0a0000e61900000c0a0000e6190000') + bytes(239), 3072),   # #3085, the same game: a block of 236 bytes in 255
                (bytes.fromhex('0c060000827d0000090c0000cc330000') + bytes(239), 1536),   # the same
                (bytes.fromhex('0c060000e6190000') + bytes(6622), 1900544)]   # a Kraken block that fits, and none behind it for the other 1.6 MB
        raws = [pixel(i) for i in range(1, 4)]
        for bogus, raw in rows:
            with self.subTest(starts=bogus[:5].hex()):
                pak_file(self.rom / 'Game.pak', [(f'Content/{i}.uexp', shader_table([(packed(r), r)])) for i, r in enumerate(raws)] +
                         [('Content/9.uexp', b'metadata' + shader_table([(bogus, bytes(raw))]) + b'more')])
                asked = self.aborting_decoder()
                self.assertEqual(len(self.publish()), len(raws))
                self.assertNotIn(bogus, asked)
                self.assertRegex(self.said.getvalue(), rf'shader scan: \d+ possible shader rows are no Oodle stream')

    def test_blocks_of_a_long_stream(self):
        no = split.oodle_no_unreal
        block = b'\x0c\x06\0\0\x0f' + bytes(16)   # 256 KiB of output each
        self.assertFalse(no(block * 3, 0xA0000))
        self.assertTrue(no(block * 2, 0xA0000)); self.assertTrue(no(block * 3 + b'\0', 0xA0000))   # a block missing, a byte left
        self.assertFalse(no(b'\x8c\x8c\0\0\x0f' + bytes(19) + b'\x0c\x06\x07\xff\xff\0' + block, 0xA0000))   # with a checksum, then a fill
        self.assertFalse(no(b'\x4c\x06' + bytes(0x40000) + block, 0x40100))   # stored
        self.assertTrue(no(b'\x8c\x05' + bytes(90), 700)); self.assertTrue(no(b'\x8c\x8b' + bytes(90), 700))

    def second(self, answer):
        """The game's decoder does not answer (oodle_ask), and what the app's own then says to each stream (second_decoder)"""
        asked = []
        class App:
            def __init__(self, game, main, log, stage, library=''): asked.append(library)
            def request(self, comp, n): asked.append((comp, n)); return answer(comp, n)
            def close(self, interrupted): asked.append(interrupted)
        stuck = split.DecoderServiceError('[RED] archive decoder service: decoder request 7 timed out')
        self.enterContext(patch.object(split, 'oodle_ask', side_effect=stuck))
        self.enterContext(patch.object(split, '_OODLE', (None, None)))
        self.enterContext(patch.object(split, '_second', 0))
        self.enterContext(patch.object(split, 'drop_decoder', lambda: asked.append('dropped')))
        self.enterContext(patch.object(sys, 'argv', self.argv))
        self.enterContext(patch.object(android_oodle, 'Decoder', App))
        self.enterContext(patch.dict(os.environ, DM_OODLE_OOZ_LIB='libunoodle.so'))
        return asked, stuck

    def test_stream_the_game_does_not_answer_is_read_by_the_app(self):   # Stellar Blade, #1660 and #2948: the same request timed out twice
        raw = pixel(1); asked, stuck = self.second(lambda comp, n: raw)
        with contextlib.redirect_stdout(io.StringIO()) as said: self.assertEqual(OODLE(packed(raw), len(raw)), raw)
        self.assertEqual(asked, ['dropped', 'libunoodle.so', (packed(raw), len(raw)), False])
        self.assertIn("the app's own read it", said.getvalue())
        with self.assertRaises(split.DecoderServiceError): OODLE(b'\x8c\x05' + bytes(20), 90)   # LZNA: ooz has none
        self.assertEqual(len(asked), 4)

    def test_stream_neither_decoder_reads_stays_an_error(self):
        def fault(comp, n): raise EOFError('short decoder reply')
        for answer in (lambda comp, n: None, fault):
            asked, stuck = self.second(answer)
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(split.DecoderServiceError) as e: OODLE(packed(b'x' * 99), 99)
            self.assertIs(e.exception, stuck)
            with patch.object(split, '_OODLE', None), patch.object(split, '_decoder_restarts', 0), patch.dict(os.environ, DM_SPLIT_INCOMPLETE='1'):
                split.restart_decoder(stuck)   # Try anyway goes on: its decoder is dropped already
                self.assertEqual(split._decoder_restarts, 1)

    def test_second_decoder_has_a_limit(self):
        asked, stuck = self.second(lambda comp, n: b'x' * n)
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(split.SECOND_LIMIT): OODLE(packed(b'x' * 99), 99)
            with self.assertRaises(split.DecoderServiceError): OODLE(packed(b'x' * 99), 99)

    def ending_rows(self, n):
        """n files that each hold one shader table by chance, between files of real shaders."""
        self.mark_decoder()
        raws = [pixel(i) for i in range(1, n + 3)]
        files = []
        for i, raw in enumerate(raws):
            files.append((f'Content/{i:03}a.uexp', shader_table([(packed(raw), raw)])))
            if i < n: files.append((f'Content/{i:03}b.uexp', b'metadata' + shader_table([(self.bogus(i), bytes(self.BOGUS_RAW))]) + b'more'))
        pak_file(self.rom / 'Game.pak', files)
        return len(raws)

    def test_unproven_row_that_ends_the_decoder_costs_only_itself(self):
        real = self.ending_rows(5)   # more than Try anyway's own restarts
        asked = self.aborting_decoder()
        self.assertEqual(len(self.publish()), real)
        said = self.said.getvalue()
        self.assertEqual(sum(c.startswith(self.BOGUS) for c in asked), 5)
        self.assertEqual(said.count('ended on a possible shader row, left out'), 5)
        self.assertRegex(said, r'left out; a new decoder reads the rest: .*000b.uexp at 0x28, 256 -> 262912 bytes, starts 0c 06 00 00 .* \(game called nn::diag abort')
        self.assertRegex(said, r'shader scan: 5 possible shader rows ended the game.s decoder and were left out .*the first: .*000b.uexp')
        self.assertIsNone(split._OODLE)
        self.assertEqual(list((self.root / 'resume').iterdir()), [])   # the ended decoders verified nothing: no kept results

    def test_too_many_rows_that_end_the_decoder_stop_prepare(self):
        self.ending_rows(split.ROW_EXIT_LIMIT + 1)
        asked = self.aborting_decoder()
        with self.assertRaisesRegex(split.DecoderServiceError, f'archive decoder service exited.*unproven .*after {split.ROW_EXIT_LIMIT} other rows'): self.publish()
        self.assertEqual(sum(c.startswith(self.BOGUS) for c in asked), split.ROW_EXIT_LIMIT + 1)
        self.assertFalse(self.marker.exists())
        self.assertTrue((self.root / 'resume/decoder.pending').exists())

    def test_row_that_ends_the_decoder_in_a_table_with_a_shader_is_an_error(self):
        self.mark_decoder()
        raw = pixel(1)
        bad, good = (self.bogus(0), bytes(self.BOGUS_RAW)), (packed(raw), raw)
        for rows, why in (([bad, good], 'unreadable shader row'), ([good, bad], 'archive decoder service exited.*proven global table')):
            with self.subTest(why=why):
                pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', shader_table(rows))])
                self.aborting_decoder()
                with self.assertRaisesRegex(SystemExit, why): self.publish()
                self.assertFalse(self.marker.exists())

    def test_decoder_that_cannot_start_or_times_out_is_no_row_to_leave_out(self):
        self.ending_rows(1)
        self.aborting_decoder()
        ask = split.oodle_ask
        def late(code, n):
            if code.startswith(self.BOGUS): raise split.DecoderServiceError('[RED] archive decoder service: timed out')
            return ask(code, n)
        with patch.object(split, 'oodle_ask', side_effect=late), self.assertRaisesRegex(split.DecoderServiceError, 'timed out'): self.publish()
        self.assertFalse(self.marker.exists())

    def test_decoder_that_ends_on_a_probe_says_what_the_row_was(self):
        from test_nup import module
        main = module(b'OodleLZ_Decompress\0LZ5_decompress_safe\0')   # an LZ5 stream has no header to check: the row is still asked
        self.main.write_bytes(main)
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace('00' * 16, main[0x40:0x50].hex()), encoding='utf-8', newline='')
        bogus = self.lookalike_after_good_blocks()
        asked = self.aborting_decoder()
        self.assertEqual(len(self.publish()), 40)
        self.assertEqual(asked.count(bogus), 1)
        self.assertRegex(self.said.getvalue(), r'left out; .*GlobalShaderCache-X.bin at 0x28, 256 -> 512 bytes, starts 00 00 00 00 01 00 00 00 02 00 00 00 03 00 00 00')

    def test_row_no_oodle_can_read_in_a_proven_table_is_still_an_error(self):
        self.mark_decoder()
        raw = pixel(1)
        bad = (struct.pack('<64I', *range(64)), bytes(512))
        for rows in ([bad, (raw, raw)], [(raw, raw), bad]):
            pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', shader_table(rows))])
            with patch.object(split, 'oodle_ask') as ask:
                with self.assertRaisesRegex(SystemExit, 'unreadable'): self.publish()
                ask.assert_not_called()
                self.assertFalse(self.marker.exists())

    def test_oodle_stream_header(self):
        for head in (b'\x8c\x06', b'\x8c\x0a', b'\x8c\x0b', b'\x8c\x0c', b'\x8c\x86', b'\xcc\x06', b'\x0c\x05'):
            self.assertTrue(split.oodle_stream(head + bytes(8)), head)
        for head in (b'', b'\x8c', b'\0\0', b'\x9c\x06', b'\x8b\x06', b'\x8c\x07', b'\x2d\0'):
            self.assertFalse(split.oodle_stream(head), head)

    def test_short_marked_stream_is_not_discarded(self):
        self.mark_decoder()
        tiny = (b'\x8c\x06' + bytes(254), bytes(259))
        raw = pixel(1)
        cache = b'cache' + shader_table([tiny]) + shader_table([(raw, raw)])
        pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', cache)])
        with patch.object(split, 'oodle_ask', return_value=(None, False)):
            with self.assertRaisesRegex(SystemExit, 'decoder refused'):
                self.publish()
            self.assertFalse(self.marker.exists())

    def test_shader_decoder_error_keeps_location_on_first_line(self):
        self.mark_decoder()
        raw = pixel(1)
        cache = shader_table([(packed(raw), raw)])
        pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', cache)])
        err = split.DecoderServiceError('[RED] decoder stopped\ntrace')
        with patch.object(split, 'oodle_supposed', side_effect=err):
            with self.assertRaisesRegex(split.DecoderServiceError, r'decoder stopped.*GlobalShaderCache-X.bin.*0x[0-9a-f]+, starts 8c 06 .*, unproven global table\)\ntrace'):
                self.publish()
            self.assertFalse(self.marker.exists())

    def test_small_row_in_proven_table_is_still_an_error(self):
        self.mark_decoder()
        raw = pixel(1)
        tiny = (bytes(range(256)), bytes(259))
        for rows in ([tiny, (raw, raw)], [(raw, raw), tiny]):
            pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', shader_table(rows))])
            with patch.object(split, 'oodle_ask', return_value=(None, False)):
                with self.assertRaisesRegex(SystemExit, 'unreadable'):
                    self.publish()
                self.assertFalse(self.marker.exists())

    def test_inline_table_lookalikes_do_not_hide_shaders(self):
        self.mark_decoder()
        a, b = pixel(1), pixel(2)
        cache_code = checked(zlib.compress(a))
        table = shader_table([(cache_code, a)])
        metadata_row = shader_table([(b'field', bytes(1024))])
        cache = metadata_row + shader_table([(table, table)])   # a byte array around the real table
        pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', cache)])
        metadata = b'export' + struct.pack('<I', 2) + bytes(40) + struct.pack('<II', 2, 0xffff) + b'\x8c\x06'
        package = zen('levelsequence', metadata + shader_table([(packed(b), b)]))
        container(self.rom, 'Game.utoc', [(chunk_id(7, 1), package)], names=['Content/Sequence.uasset'])
        def decode(code, n):
            return (None if code == b'field' else zlib.decompress(code[8 if code[1] & 0x80 else 5:])), False
        with patch.object(split, 'oodle_ask', side_effect=decode) as ask:
            rows = self.publish()
        self.assertEqual({r[3]: r[4].split('#')[-1] for r in rows},
                         {'39bded2c92589b48': f'UE{cache.index(cache_code):x}', 'e90e3cb8c17e5da5': f'UE{package.index(packed(b)):x}'})
        self.assertEqual(ask.call_count, 2)   # b'field' is no Oodle stream: never asked

    def test_global_table_decodes_each_proven_row(self):
        self.mark_decoder()
        a, b = pixel(1), pixel(2)
        first, second = packed(a), checked(zlib.compress(b))
        table = shader_table([(first, a), (second, b)])
        cache = 'Engine/GlobalShaderCache-X.bin'
        pak_file(self.rom / 'Game.pak', [(cache, b'cache' + table)])
        with patch.object(split, 'oodle_ask', side_effect=[(a, False), (b, False)]) as ask:
            self.assertEqual({r[3] for r in self.publish()}, {'39bded2c92589b48', 'e90e3cb8c17e5da5'})
            self.assertEqual([call.args for call in ask.call_args_list], [(first, len(a)), (second, len(b))])
        pak_file(self.rom / 'Game.pak', [(cache, b'cache' + table[:-1])])
        with patch.object(split, 'oodle_ask', return_value=(a, False)):
            with self.assertRaisesRegex(SystemExit, 'incomplete shader table.*1 of 2'): self.publish()
        self.assertFalse(self.marker.exists())

    def test_only_try_anyway_publishes_with_a_refused_declared_shader(self):
        self.mark_decoder()
        raw = pixel(2)
        table = shader_table([(packed(raw), raw)])
        for name in ('Engine/GlobalShaderCache-X.bin', 'Plugin/Shaders/Library.bin'):
            with self.subTest(name=name):
                pak_file(self.rom / 'Game.pak', [('Content/M.uexp', inline(pixel(1))), (name, table)])
                with patch.object(split, 'oodle_ask', return_value=(None, False)):
                    with self.assertRaisesRegex(SystemExit, 'unreadable.*' + name): self.publish()
                    self.assertFalse(self.marker.exists())
                    with patch.dict(os.environ, DM_SPLIT_INCOMPLETE='1'):
                        self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
                    self.assertIn('unreadable\t1\n', self.marker.read_text(encoding='utf-8'))

    def test_refused_export_candidate_leaves_its_payload_searchable(self):
        self.mark_decoder()
        raw = pixel(1)
        real = packed(raw)
        candidate = b'\x8c\x06\0\0\0' + shader_table([(real, raw)])
        other = b'other field'
        table = shader_table([(candidate, bytes(2048)), (other, bytes(1024))])
        package = zen('geometrycollection', table)
        container(self.rom, 'Game.utoc', [(chunk_id(7, 1), package)], names=['Content/Geometry.uasset'])
        for reply in (None, bytes(2048)):
            with self.subTest(refused=reply is None), patch.object(
                    split, 'oodle_ask', side_effect=[(reply, False), (raw, False)]) as ask:
                rows = self.publish()
                self.assertEqual([(r[3], r[4].split('#')[-1]) for r in rows],
                                 [('39bded2c92589b48', f'UE{package.index(real):x}')])
                self.assertEqual([c.args for c in ask.call_args_list], [(candidate, 2048), (real, len(raw))])   # other is no Oodle stream: never asked

    def test_export_with_one_unfamiliar_compressed_row(self):
        self.mark_decoder()
        raw = pixel(2)
        stored = checked(zlib.compress(raw))
        pak_file(self.rom / 'Game.pak', [('Content/M.uexp', shader_table([(stored, raw)]))])
        with patch.object(split, 'oodle_ask', return_value=(raw, False)) as ask:
            self.assertEqual([r[3] for r in self.publish()], ['e90e3cb8c17e5da5'])
            ask.assert_called_once_with(stored, len(raw))

    def test_later_export_row_proves_a_damaged_table(self):
        self.mark_decoder()
        raw = pixel(2)
        bad, good = packed(pixel(1)), packed(raw)
        table = shader_table([(bad, bytes(2048)), (good, raw)])
        pak_file(self.rom / 'Game.pak', [('Content/M.uexp', table), ('Content/N.uexp', inline(pixel(1)))])
        with patch.object(split, 'oodle_ask', side_effect=[(None, False), (raw, False)]) as ask:
            with self.assertRaisesRegex(SystemExit, f'Content/M.uexp: .*{table.index(bad):#x}'): self.publish()
            self.assertEqual([c.args for c in ask.call_args_list], [(bad, 2048), (good, len(raw))])
        self.assertFalse(self.marker.exists())

    def test_implausible_export_sizes_never_reach_decoder(self):
        self.mark_decoder()
        sizes = [(1682, 133496832), (2691, 335360), (1683, 731136), (1678, 121044992),
                 (3206, 235601920), (1678, 39845888)]
        counts = struct.pack('<I', 1) + bytes(20) + struct.pack('<I', 1)
        tables = bytearray()
        for n, raw in sizes:
            stored = b'\x8c\x06' + bytes(n - 2)
            tables += counts + inline(stored) + struct.pack('<IB', raw, 3)
        cache = counts + inline(b'x') + struct.pack('<IB', 13631488, 3) + inline(pixel(2))
        pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', cache), ('Content/M.uexp', tables)])
        with patch.object(split, 'oodle_ask', return_value=(None, False)) as ask:
            self.assertEqual([r[3] for r in self.publish()], ['e90e3cb8c17e5da5'])
            self.assertEqual([(len(code), raw) for code, raw in (c.args for c in ask.call_args_list)],
                             [])   # 3DECKER-NX: three had a possible size, and no second block after their first 256 KiB (#3237)

    def test_established_export_with_refused_row_blocks_publication(self):
        self.mark_decoder()
        raw = pixel(1)
        bad = checked(b'x' * 30)
        table = shader_table([(packed(raw), raw), (bad, bytes(1682))])
        pak_file(self.rom / 'Game.pak', [('Content/M.uexp', table)])
        with patch.object(split, 'oodle_ask', side_effect=[(raw, False), (None, False)]) as ask:
            with self.assertRaisesRegex(SystemExit, 'Content/M.uexp: decoder refused shader'): self.publish()
            self.assertEqual([c.args for c in ask.call_args_list], [(packed(raw), len(raw)), (bad, 1682)])
        self.assertFalse(self.marker.exists())

    def test_mixed_shared_and_inline_sources(self):
        pak_file(self.rom / 'Game.pak', [('Shaders/X.ushaderbytecode', archive(pixel(1))),
                                         ('Content/M.uexp', inline(pixel(2)))])
        self.assertEqual({r[3] for r in self.publish()}, {'39bded2c92589b48', 'e90e3cb8c17e5da5'})

    def test_shared_global_and_export_tocs(self):
        self.global_and_inline()
        shared(self.rom, 'Shared.utoc', LIB, pixel(3))
        self.assertEqual({r[3] for r in self.publish()}, {'39bded2c92589b48', 'e90e3cb8c17e5da5', '4fe2c422709c7437'})
        container(self.rom, 'Game.utoc', [(chunk_id(7, 1), inline(pixel(2)))], encrypted=True)
        with self.assertRaisesRegex(ValueError, 'Game.utoc.*encrypted'): self.publish()

    def test_plugin_and_opaque_shader_tables(self):
        self.mark_decoder()
        raw = pixel(2)
        for member in ('Plugin/Shaders/PixelLibrary.bin', 'Plugin/Objects/Unknown.bin'):
            with self.subTest(member=member):
                pak_file(self.rom / 'Game.pak', [('Content/M.uexp', inline(pixel(1))),
                                                 (member, shader_table([(packed(raw), raw)]))])
                with patch.object(split, 'oodle_ask', return_value=(raw, False)) as ask:
                    self.assertEqual({r[3] for r in self.publish()}, {'39bded2c92589b48', 'e90e3cb8c17e5da5'})
                    ask.assert_called_once_with(packed(raw), len(raw))
                self.decode.assert_not_called()

    def test_compressed_config_does_not_start_helper(self):
        from types import SimpleNamespace
        config = 'Config/Settings.json'
        pak_file(self.rom / 'Game.pak', [('Content/M.uexp', inline(pixel(1))), (config, b'{"enabled": true}')],
                 compressed=[config])
        bridge = Mock(side_effect=AssertionError('unexpected decoder service start'))
        with patch.object(split, 'oodle', self.strict_decode), patch.dict(sys.modules, _dm_pack=SimpleNamespace(start_oodle=bridge)), \
                patch.dict(os.environ, DM_OODLE_SOCKET='review', NX_OODLE_BUILD='v0'):
            self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        bridge.assert_not_called()

    def test_removed_last_supplier(self):
        toc = shared(self.rom, 'Shared.utoc', LIB, pixel(1))
        self.predecode(self.rom, self.root / 'ue_shaders')
        toc.unlink()
        toc.with_suffix('.ucas').unlink()
        pak_file(self.rom / 'Game.pak', [('Content/M.uexp', inline(pixel(2)))])
        self.assertEqual([r[3] for r in self.publish()], ['e90e3cb8c17e5da5'])

    def test_same_size_shared_partition_invalidates_resume(self):
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace('graphics\tunknown', 'graphics\tnvn'), encoding='utf-8', newline='')
        path = shared(self.rom, 'Game.utoc', LIB, pixel(1)).with_suffix('.ucas')
        self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        st = path.stat()
        path.write_bytes(path.read_bytes().replace(pixel(1), pixel(2)))
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
        warm = self.publish()
        self.assertEqual([r[3] for r in warm], ['e90e3cb8c17e5da5'])
        shutil.rmtree(self.root / 'resume')
        self.assertEqual(self.publish(), warm)

    def test_short_compressed_pak_blocks_publication(self):
        path, name = self.rom / 'Game.pak', 'Content/N.uexp'
        pak_file(path, [('Content/M.uexp', inline(pixel(1))), (name, bytes(2048))], compressed=[name])
        data = bytearray(path.read_bytes())
        pak = uepak.Pak(str(path))
        off = data.index(pak.enc) + pak.files[name]
        data[off] |= 1   # one 2048-byte block
        struct.pack_into('<I', data, off + 8, 4096)
        path.write_bytes(data)
        with self.assertRaisesRegex(SystemExit, 'unreadable.*Content/N.uexp'): self.publish()
        self.assertFalse(self.marker.exists())

    def test_desktop_migrates_predecode(self):
        import build_ipa_from_nsp as build
        shared(self.rom, 'Game.utoc', LIB, pixel(1), compressed=True)
        copies = self.root / 'ue_shaders'
        self.predecode(self.rom, copies)
        manifest = copies / 'sources.json'
        manifest.unlink()
        (copies / 'stamp').write_text(f'Game.utoc\t{(self.rom / "Game.utoc").stat().st_size}\n', encoding='utf-8', newline='')
        # Only the Mac host process is simulated. Exercise the producer's real reuse decision and output.
        decoder = Mock(side_effect=lambda data, raw: zlib.decompress(data))
        with patch.object(build, 'build_mac_host'), patch.object(uepak, 'OodleHost', return_value=decoder), \
                patch.object(build.rfs, 'source', return_value=build.rfs.Path(self.rom)):
            def produce(): build.decode_ue_shaders(REPO, {'v0': self.root}, 'v0', None, self.root, {}, self.root, None)
            produce()
            self.assertTrue(manifest.exists())
            self.assertEqual(decoder.call_count, 3)
            produce()
            self.assertEqual(decoder.call_count, 3)
            manifest.unlink()   # even a current stamp cannot qualify a missing manifest
            produce()
            self.assertEqual(decoder.call_count, 6)
        self.assertEqual([r[3] for r in self.publish()], ['39bded2c92589b48'])
        self.decode.assert_not_called()

    def test_mixed_zen_package_skips_only_non_shader_export_blocks(self):
        # Export-map order is material, texture. Their serialization order is reversed.
        header = bytearray(256)
        struct.pack_into('<II', header, 0, 0, len(header))
        struct.pack_into('<5I', header, 24, 48, 48, 48, 192, 224)
        raw = inline(pixel(1))
        texture = bytes(768)
        def script_id(name):
            return 1 << 62 | uepak.city64(('/script/engine/' + name).encode('utf-16-le')) & ((1 << 62) - 1)
        for at, data, cls in ((48, raw, 'materialinstanceconstant'), (120, texture, 'texture2d')):
            struct.pack_into('<Q', header, at + 8, len(data))
            struct.pack_into('<Q', header, at + 32, script_id(cls))
        struct.pack_into('<8I', header, 192, 1, 0, 0, 0, 1, 1, 0, 1)
        path = container(self.rom, 'Game.utoc', [(chunk_id(7, 1), header + texture + raw)], compressed=True, block_size=256)
        # The generic scanner must still find the shader at its original package offset.
        pak_file(self.rom / 'Game.pak', [('Engine/GlobalShaderCache-X.bin', inline(pixel(2)))])
        physical = uepak.Toc.stored_block
        with patch.object(uepak.Toc, 'stored_block', autospec=True, side_effect=physical) as fetch:
            rows = self.publish()
        self.assertTrue(any(r[4].endswith('#UE404') for r in rows))
        self.assertEqual([c.args[1] for c in fetch.call_args_list if c.args[0].path == str(path)],
                         [0, *range(4, 4 + (len(raw) + 255) // 256)])

    @unittest.skipUnless(sys.platform == 'darwin', 'synthetic CommonCrypto encryption')
    def test_picked_nup_global_and_encrypted_zen_exports(self):
        import hashlib
        import shutil
        from test_nup import module, write_nup
        key = bytes(range(64, 96))
        main = bytearray(module(b'OodleLZ_Decompress\0'))
        off, _, size = struct.unpack_from('<III', main, 0x20)
        main[off:off + 32] = key
        main[0xc0:0xe0] = hashlib.sha256(main[off:off + size]).digest()
        self.main.write_bytes(main)
        profile = self.profile / 'game.tsv'
        profile.write_text(profile.read_text(encoding='utf-8').replace('00' * 16, main[0x40:0x50].hex()), encoding='utf-8', newline='')
        def table(i):
            raw = pixel(i)
            code = packed(raw)
            return struct.pack('<I', 1) + bytes(20) + struct.pack('<II', 1, len(code)) + code + struct.pack('<IB', len(raw), 3)
        def package(cls, payload):
            # UE5.1 FZenPackageSummary and one 72-byte FExportMapEntry with a script class.
            head = bytearray(128)
            struct.pack_into('<II', head, 0, 0, len(head))
            struct.pack_into('<5I', head, 24, 48, 48, 48, 120, 128)
            class_id = uepak.city64(('/script/engine/' + cls).encode('utf-16-le')) & ((1 << 62) - 1)
            struct.pack_into('<QQ', head, 48, 0, len(payload))
            struct.pack_into('<Q', head, 80, (1 << 62) | class_id)
            return head + payload
        paks = self.rom / 'Game/Content/Paks'
        paks.mkdir(parents=True)
        cache = 'Engine/GlobalShaderCache-GLSL_SWITCH.bin'
        audio = 'Game/Content/Music.awb'
        pak_file(paks / 'pakchunk0-Switch.pak', [(cache, table(1)), (audio, bytes(2000))], key=key, compressed=[audio])
        shader_names = ('Game/Content/M_Base.uasset', 'Game/Content/MI_Permutation.uasset')
        for j in range(18):
            if j: pak_file(paks / f'pakchunk{j}-Switch.pak', [], mount=b'/', key=key)
            chunks = [(chunk_id(100 + j, 1), package('animsequence', bytes(1200)))]
            names = ['Game/Content/Animation/Walk.uasset']
            if j < 2:
                chunks += [(chunk_id(200 + j, 1), package(('material', 'materialinstanceconstant')[j], table(j + 2)))]
                names += [shader_names[j]]
            container(paks, f'pakchunk{j}-Switch.utoc', chunks, compressed=True, block_size=256, key=key, names=names)
        dump = self.root / 'dump/base'
        shutil.copytree(self.rom, dump / 'romfs')
        shutil.copytree(self.main.parent, dump / 'exefs')
        nup = write_nup(dump.parent, self.root / 'picked.nup', '--raw')
        stand = self.root / 'picker.nup'
        self.argv[1:3] = [f'{stand}:base/romfs', f'{stand}:base/exefs/main']
        with nup.open('rb') as fd, patch.dict(os.environ, DM_NUP_FD=f'{fd.fileno()}:{stand}'), \
                patch.object(split, 'oodle_ask', side_effect=lambda b, n: (zlib.decompress(b[5:]), False)) as inner:
            rows = self.publish()
        self.assertEqual({r[3] for r in rows}, {'39bded2c92589b48', 'e90e3cb8c17e5da5', '4fe2c422709c7437'})
        self.assertTrue(all(any(name in r[4] for r in rows) for name in (cache, *shader_names)))
        self.assertEqual(inner.call_count, 3)
        self.assertEqual(self.decode.call_count, 110)   # no complete command tables: 18 six-block animations + two materials


if __name__ == '__main__': unittest.main()
