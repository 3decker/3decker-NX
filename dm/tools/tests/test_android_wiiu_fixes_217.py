"""The fixes of android/wiiulib/fixes-217: each patch does what it says and no more. NX_CEMU_SRC (Cemu 0.5 with our main patch applied, as
test_android_wiiu_backports.py takes it) makes it a dry run of git apply too, and compiles and runs the fixed functions on the computer, next to the ones of before where the fault can be shown."""
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

WIIU = Path(__file__).resolve().parents[3] / 'android/wiiulib'
SET = sorted((WIIU / 'fixes-217').glob('*.patch'))
EARLIER = WIIU / 'cemu-0.5-fixes.patch'
TRIALS = sorted((WIIU / 'trials').glob('*.patch'))
SRC = os.environ.get('NX_CEMU_SRC')
CXX = shutil.which('clang++') or shutil.which('g++')


NDK, LOADER = os.environ.get('NX_NDK'), os.environ.get('NX_LINKERNSBYPASS')
LIBDL = ['android_create_namespace', 'android_create_namespace_escape', 'android_get_exported_namespace', 'android_link_namespaces', 'android_link_namespaces_all_libs']


def exported(elf):
    """The names a 64-bit library gives to others: the defined ones of its .dynsym"""
    at, = struct.unpack_from('<Q', elf, 40)
    size, count = struct.unpack_from('<HH', elf, 58)
    heads = [struct.unpack_from('<IIQQQQIIQQ', elf, at + i * size) for i in range(count)]
    out = set()
    for s in heads:
        if s[1] != 11: continue   # SHT_DYNSYM
        for o in range(s[4], s[4] + s[5], 24):
            name, _, _, where = struct.unpack_from('<IBBH', elf, o)
            a = heads[s[6]][4] + name
            if where: out.add(elf[a:elf.index(b'\0', a)].decode())
    return out


def read(p):
    return Path(p).read_bytes().decode('utf-8').replace('\r\n', '\n')


def patch(name):
    return read(next(p for p in SET if p.stem[3:] == name))


def lines(text, sign):
    return [l[1:].strip() for l in text.split('\n') if l.startswith(sign) and not l.startswith(sign * 3)]


def touched(text):
    return re.findall(r'^diff --git a/(\S+)', text, flags=re.M)


class Patches(unittest.TestCase):
    def test_the_set(self):
        self.assertEqual([p.stem for p in SET], ['01-pipeline-state', '02-register-edge', '03-filecache', '04-memory-4gb', '05-truncate', '06-atomics64', '07-fiber-tls',
                                                 '08-fetch-mask', '09-phone-language', '10-loader-names'])
        self.assertEqual([p.stem for p in TRIALS], ['compile-threads', 'flush-to-zero'])

    def test_source_and_licence(self):
        notice, readme = read(WIIU.parents[1] / 'NOTICE'), read(WIIU / 'README.md')
        for p in SET + TRIALS:
            head = read(p).split('diff --git', 1)[0]
            self.assertIn('MPL-2.0', head)
            name = p.stem[3:] if p in SET else p.stem
            self.assertTrue(f'`{name}`' in readme, name)
            sha = re.search(r'commit ([0-9a-f]{40})', head)
            if p in SET and p.stem not in ('09-phone-language', '10-loader-names'):   # ours
                self.assertTrue(sha[1][:8] in notice, sha[1])
        for p in TRIALS:
            self.assertTrue(read(p).startswith('NOT APPLIED'))

    def test_each_file_is_changed_by_one_patch(self):
        names = [n for p in SET for n in touched(read(p))]
        self.assertEqual(len(names), len(set(names)))

    def test_the_fetch_count_is_out_of_the_mask(self):
        """A control word with each clause length from 1 to 16 (LatteCFInstruction's getField_COUNT: bits 10 to 12 and 19, minus one)"""
        text = patch('fetch-mask')
        sides = []
        for sign in '-+':
            m = re.search(r'fsProgramCode\[1\]&~\(\((\d) << 10\)\| \(1 << 19\)\)', next(l for l in lines(text, sign) if l.startswith('if')))
            mask = ~((int(m[1]) << 10) | (1 << 19)) & 0xFFFFFFFF
            sides.append([n for n in range(1, 17) if (0x01800000 | ((n - 1) & 7) << 10 | ((n - 1) >> 3) << 19) & mask != 0x01800000])
        self.assertEqual(sides, [[5, 6, 7, 8, 13, 14, 15, 16], []])

    def test_the_loader_keeps_libdl_names_to_itself(self):
        """The same five as the Switch engine's copy of the header, and nothing of the code"""
        text = patch('loader-names')
        self.assertEqual(touched(text), ['dependencies/libadrenotools/lib/linkernsbypass/android_linker_ns.h'])
        added = [l for l in lines(text, '+') if l.startswith(('LINKERNSBYPASS_HIDDEN', 'extern'))]
        self.assertEqual(sorted(l.replace('LINKERNSBYPASS_HIDDEN ', '') for l in added), sorted(lines(text, '-')))
        self.assertEqual(sorted(re.search(r'(android_\w+)[(;]', l)[1] for l in added), LIBDL)
        switch = read(WIIU.parents[1] / 'dm/third_party/libadrenotools/lib/linkernsbypass/android_linker_ns.h')
        for l in added:
            self.assertIn(l, switch)

    @unittest.skipUnless(NDK and LOADER, 'NX_NDK (the NDK) and NX_LINKERNSBYPASS (the folder of liblinkernsbypass in Cemu, with or without the patch)')
    def test_the_loader_built_for_a_phone_exports_none(self):
        """liblinkernsbypass inside a shared library, as libhook_impl_wiiu.so has it: the five names before the patch, none after, and what Cemu calls still there"""
        tools = next((Path(NDK) / 'toolchains/llvm/prebuilt').iterdir()) / 'bin'
        exe = '.exe' if os.name == 'nt' else ''
        with tempfile.TemporaryDirectory() as t:
            got = []
            for side in '-+':
                d = Path(t, 'old' if side == '-' else 'new')
                shutil.copytree(LOADER, d, ignore=shutil.ignore_patterns('.git'))
                h = d / 'android_linker_ns.h'
                text, want = read(h), 'LINKERNSBYPASS_HIDDEN' in read(h)
                if want != (side == '+'):
                    p = Path(t, 'p.patch')
                    p.write_bytes(patch('loader-names').encode('utf-8'))
                    h.write_bytes(text.encode('utf-8'))
                    subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '-p5', *(['-R'] if want else []), str(p)], cwd=d, check=True, env=dict(os.environ, GIT_CEILING_DIRECTORIES=t))
                self.assertEqual('LINKERNSBYPASS_HIDDEN' in read(h), side == '+')
                so = d / 'x.so'
                subprocess.run([str(tools / f'clang++{exe}'), '--target=aarch64-linux-android30', '-std=c++20', '-O2', '-fPIC', '-shared', '-static-libstdc++', *map(str, d.glob('*.cpp')), '-I', str(d),
                                '-llog', '-landroid', '-ldl', '-o', str(so)], check=True, capture_output=True)
                got.append(exported(so.read_bytes()))
        self.assertEqual(sorted(set(LIBDL) & got[0]), LIBDL)
        self.assertEqual(got[0] - got[1], set(LIBDL))
        self.assertIn('linkernsbypass_namespace_dlopen', got[1])

    @unittest.skipUnless(os.environ.get('NX_WIIU_AAR'), 'NX_WIIU_AAR: a cemu-wiiu.aar built with the patches')
    def test_the_library_exports_none(self):
        with zipfile.ZipFile(os.environ['NX_WIIU_AAR']) as z:
            libs = [n for n in z.namelist() if n.endswith('.so')]
            self.assertGreaterEqual(len(libs), 5)
            for n in libs:
                self.assertEqual(sorted(set(LIBDL) & exported(z.read(n))), [], n)

    def test_flush_to_zero_leaves_the_thread_entry_alone(self):
        text = read(WIIU / 'trials/flush-to-zero.patch')
        self.assertEqual(len(lines(text, '+')), 2)
        self.assertNotIn('__OSFiberThreadEntry', ''.join(lines(text, '+') + lines(text, '-')))


PRE = r"""
#pragma once
#include <algorithm>
#include <atomic>
#include <cassert>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <vector>
namespace fs = std::filesystem;
typedef uint8_t uint8; typedef uint32_t uint32; typedef uint64_t uint64; typedef int32_t sint32; typedef int64_t sint64;
#define cemu_assert(x) do { if (!(x)) abort(); } while (0)
#define cemu_assert_debug(x) cemu_assert(x)
#define assert_dbg() do { puts("STOPPED"); fflush(stdout); _Exit(3); } while (0)
enum class LogType { Force };
template<typename... T> void cemuLog_log(T&&...) {}
template<typename... T> void cemuLog_logDebug(T&&...) {}
inline std::string _pathToUtf8(const fs::path& p) { return p.string(); }
inline void SetThreadName(const char*) {}
inline uint32 GetTickCount() { return 0; }
template<typename... T> void debug_printf(T&&...) {}
namespace boost { inline bool iequals(const std::string& a, const std::string& b) { return a == b; } }
"""
ZLIB = r"""
#pragma once
#include <cstring>
typedef unsigned char Bytef; typedef unsigned long uLongf; typedef unsigned long uLong;
#define Z_OK 0
inline uLong compressBound(uLong n) { return n; }
inline int compress2(Bytef* d, uLongf* dn, const Bytef* s, uLong n, int) { memcpy(d, s, n); *dn = n; return Z_OK; }
inline int uncompress2(Bytef* d, uLongf* dn, const Bytef* s, uLong* n) { if (*n > *dn) return -5; memcpy(d, s, *n); *dn = *n; return Z_OK; }
"""
STREAM = '#pragma once\n#include "Common/unix/FileStream_unix.h"\nusing FileStream = FileStreamUnix;\n'

CACHE = r"""
#include "Common/precompiled.h"
#include "Cemu/FileCache/FileCache.h"
static std::vector<uint8> data(uint32 i) { std::vector<uint8> v(40 + (i * 37) % 400); for (size_t k = 0; k < v.size(); k++) v[k] = (uint8)(i * 7 + k); return v; }
int main(int argc, char** argv)
{
    const std::string what = argv[1]; const uint32 n = atoi(argv[3]);
    if (what == "churn" || what == "check")          /* n: the seed. Files of many sizes written and deleted, as a game's cache lives; then all read again */
    {
        uint32 x = n * 7919 + 1; auto rnd = [&](uint32 m) { x = x * 1103515245 + 12345; return (x >> 8) % m; };
        std::vector<std::vector<uint8>> have(400);
        FileCache* c = what == "churn" ? FileCache::Create(argv[2], 5) : nullptr;
        for (int i = 0; i < 1500; i++)
        {
            const uint32 k = rnd(400), size = 40 + rnd(rnd(4) ? 300 : 9000), fill = rnd(256); const bool remove = rnd(3) == 0 && !have[k].empty();
            have[k].assign(remove ? 0 : size, (uint8)fill);
            if (c && remove) c->DeleteFile({ k + 1, k + 100 }); else if (c) c->AddFile({ k + 1, k + 100 }, have[k].data(), (sint32)size);
        }
        delete c; c = FileCache::Open(argv[2], false, 5); if (!c) { puts("refused"); fflush(stdout); _Exit(0); }
        int good = 0, bad = 0, want = 0;
        for (uint32 k = 0; k < 400; k++) { std::vector<uint8> v; if (have[k].empty()) continue; want++; (c->GetFile({ k + 1, k + 100 }, v) && v == have[k] ? good : bad)++; }
        printf("bad %d extra %d\n", bad, c->GetFileCount() - want); fflush(stdout); _Exit(0);
    }
    FileCache* c = what == "make" ? FileCache::Create(argv[2], 5) : FileCache::Open(argv[2], false, 5);
    if (!c) { puts("refused"); return 0; }
    if (what == "make" || what == "add")
        for (uint32 i = what == "add" ? n / 2 : 0; i < n; i++) { auto v = data(i); c->AddFile({ i + 1, i + 100 }, v.data(), (sint32)v.size()); }
    uint32 good = 0, bad = 0;
    for (uint32 i = 0; i < n; i++) { std::vector<uint8> v; (c->GetFile({ i + 1, i + 100 }, v) && v == data(i) ? good : bad)++; }
    printf("good %u bad %u count %d\n", good, bad, c->GetFileCount());
    delete c; fflush(stdout); _Exit(0);
}
"""

TRUNCATE = r"""
#include "Common/precompiled.h"
#include "Common/unix/FileStream_unix.h"
static std::string all(const fs::path& p) { std::ifstream f(p, std::ios::binary); return { std::istreambuf_iterator<char>(f), {} }; }
int main(int, char** argv)
{
    fs::path p = fs::path(argv[1]) / "save.bin", q = fs::path(argv[1]) / "other.bin"; char b[8] = {};
    { auto* f = FileStreamUnix::createFile2(p); f->writeData("0123456789", 10); delete f; }
    auto* f = FileStreamUnix::openFile2(p, true);
    f->SetPosition(6); bool r = f->SetEndOfFile(); printf("cut %d %s\n", r, all(p).c_str());
    f->writeData("AB", 2); f->SetPosition(0); uint32 n = f->readData(b, 4); printf("after %u %s\n", n, b);   /* goes on where it was cut */
    r = f->SetEndOfFile(); printf("cut after a read %d %s\n", r, all(p).c_str());
    f->SetPosition(0); f->writeData("xy", 2); r = f->SetEndOfFile(); printf("cut after a write %d %s\n", r, all(p).c_str());
    delete f; printf("closed %s\n", all(p).c_str());
#ifndef _WIN32
    f = FileStreamUnix::openFile2(p, true); fs::rename(p, q); { std::ofstream(p, std::ios::binary) << "another file"; }
    f->SetPosition(1); r = f->SetEndOfFile(); printf("renamed %d %s %s\n", r, all(p).c_str(), all(q).c_str()); delete f;
#endif
}
"""

ATOMICS = r"""
#include "Common/precompiled.h"
struct uint64be { uint64 v; uint64be() = default; uint64be(uint64 x) : v(__builtin_bswap64(x)) {} operator uint64() const { return __builtin_bswap64(v); } };
namespace coreinit {
@BODY@
}
using namespace coreinit;
int main()
{
    alignas(16) uint8 m[32]; int wrong = 0;
    for (int at : { 0, 4, 8, 12 })
    {
        auto* p = (std::atomic<uint64be>*)(m + at); uint64be was; memset(m, 0xEE, sizeof m);
        auto raw = [&] { uint64be x; memcpy(&x, m + at, 8); return (uint64)x; };
        OSSetAtomic64(p, 0x1122334455667788); wrong += raw() != 0x1122334455667788 || m[at] != 0x11;
        wrong += OSSwapAtomic64(p, 0xFFFFFFFF) != 0x1122334455667788;
        wrong += OSAddAtomic64(p, 1) != 0xFFFFFFFF || raw() != 0x100000000;
        wrong += OSOrAtomic64(p, 0xF0) != 0x100000000 || OSAndAtomic64(p, 0x100000030) != 0x1000000F0 || OSGetAtomic64(p) != 0x100000030;
        wrong += OSCompareAndSwapAtomic64(p, 5, 6) || raw() != 0x100000030;
        wrong += !OSCompareAndSwapAtomic64(p, 0x100000030, 6) || raw() != 6;
        wrong += OSCompareAndSwapAtomicEx64(p, 5, 7, &was) || (uint64)was != 6 || raw() != 6;
        wrong += !OSCompareAndSwapAtomicEx64(p, 6, 7, &was) || (uint64)was != 6 || raw() != 7;
        for (int i = 0; i < 32; i++) wrong += (i < at || i >= at + 8) && m[i] != 0xEE;
    }
    auto* p = (std::atomic<uint64be>*)(m + 4); OSSetAtomic64(p, 0);
    std::vector<std::thread> t; for (int k = 0; k < 4; k++) t.emplace_back([&] { for (int i = 0; i < 20000; i++) OSAddAtomic64(p, 1); });
    for (auto& x : t) x.join();
    printf("wrong %d sum %llu", wrong, (unsigned long long)OSGetAtomic64(p));
}
"""

MEMORY = r"""
#include "Common/precompiled.h"
#define BOOST_OS_WINDOWS 0
#define debugBreakpoint()
#define _tr(x) x
static uint8* memory_base; static uint64 kept[2]; static int failures; static std::string freed;
namespace MemMapper {
    enum class PAGE_PERMISSION { P_RW };
    void* ReserveMemory(void*, size_t n, PAGE_PERMISSION) { if (failures-- > 0) return (void*)-1; kept[0] = 0x7123454000ull; kept[1] = kept[0] + n; return (void*)kept[0]; }
    void FreeReservation(void* at, size_t n) { uint64 a = (uint64)at; if (a == kept[0]) kept[0] += n; else if (a + n == kept[1]) kept[1] = a; else freed = "hole"; }
}
namespace WindowSystem { void ShowErrorDialog(const char*, const char*) { printf("message"); fflush(stdout); } }
struct Range { bool isMappedEarly() { return false; } void mapMem() {} }; static std::vector<Range*> g_mmuRanges;
@BODY@
int main(int, char** argv)
{
    failures = atoi(argv[1]); memory_init(); uint64 b = (uint64)memory_base;
    printf("%d %d %d%s", (b & 0xFFFFFFFF) == 0, b == kept[0], kept[1] - kept[0] == 0x100000000ull, freed.c_str());
}
"""

TRIM = r"""
#include "Common/precompiled.h"
#include <climits>
#define RA_INTER_RANGE_START (INT_MIN)
#define RA_INTER_RANGE_END (INT_MAX)
struct raInstructionEdge {
    sint32 index = 0;
    void Set(sint32 i, bool in) { index = i * 2 + (in ? 0 : 1); }
    bool IsInstructionIndex() const { return index != RA_INTER_RANGE_START && index != RA_INTER_RANGE_END; }
    bool ConnectsToNextSegment() const { return index == RA_INTER_RANGE_END; }
    bool operator<(const raInstructionEdge& o) const { return index < o.index; }
    bool operator<=(const raInstructionEdge& o) const { return index <= o.index; }
};
struct Loc { raInstructionEdge pos; };
struct raInterval { raInstructionEdge start, end; bool ContainsEdge(raInstructionEdge e) const { return start <= e && e <= end; } bool ContainsWholeInterval(raInterval o) const { return start <= o.start && o.end <= end; } };
struct IMLSegment { int n; bool suffix; bool HasSuffixInstruction() const { return suffix; } sint32 GetSuffixInstructionIndex() const { return n - 1; } };
struct raLivenessRange { raInterval interval; std::vector<Loc> list_accessLocations; IMLSegment* imlSegment; };
@BODY@
static void t(bool suffix, sint32 a, sint32 b, std::vector<Loc> used = {})
{
    IMLSegment s{ 10, suffix }; raLivenessRange r{ { { a }, { b } }, used, &s }; IMLRA_TrimRangeToUse(&r);
    auto p = [](sint32 i) { if (i == RA_INTER_RANGE_END) printf("end "); else if (i == RA_INTER_RANGE_START) printf("start "); else printf("%d ", i); };
    p(r.interval.start.index); p(r.interval.end.index); printf("| ");
}
int main()
{
    t(true, 6, RA_INTER_RANGE_END); t(true, 18, RA_INTER_RANGE_END); t(true, 19, RA_INTER_RANGE_END); t(false, 6, RA_INTER_RANGE_END);
    t(true, RA_INTER_RANGE_START, 6); t(true, 6, RA_INTER_RANGE_END, { { { 8 } } });
}
"""

KOTLIN = r"""
package androidx.datastore.core
interface Serializer<T> { val defaultValue: T; suspend fun readFrom(input: java.io.InputStream): T; suspend fun writeTo(t: T, output: java.io.OutputStream) }
"""
KOTLIN_MAIN = r"""
import info.cemu.cemu.common.settings.*
import info.cemu.cemu.common.ui.localization.*
import kotlin.coroutines.*
fun <T> now(f: suspend () -> T): T { var r: Result<T>? = null; f.startCoroutine(Continuation(EmptyCoroutineContext) { r = it }); return r!!.getOrThrow() }
fun save(s: AppSettings): ByteArray = java.io.ByteArrayOutputStream().also { o -> now { AppSettingsSerializer.writeTo(s, o) } }.toByteArray()
fun load(b: ByteArray): AppSettings = now { AppSettingsSerializer.readFrom(b.inputStream()) }
fun main() {
    val have = listOf("en", "es", "pt")
    fun shown(s: AppSettings, phone: String) = resolveLanguage(s.guiSettings.language, phone, have)
    fun pick(s: AppSettings, l: String) = load(save(s.copy(guiSettings = s.guiSettings.copy(language = l))))
    val new = AppSettingsSerializer.defaultValue
    println("new " + listOf("es", "pt", "fr", "en").map { shown(new, it) })
    println("another setting saved " + shown(load(save(new.copy(emulationSettings = EmulationSettings(1)))), "es"))
    println("chose " + listOf("en", "es", "pt").map { shown(pick(new, it), "es") } + shown(pick(pick(new, "pt"), "en"), "es"))
    println("files of before " + listOf("{}", "{\"emulationSettings\":{\"gamePadPosition\":1}}", "{\"guiSettings\":{\"language\":\"pt\"}}").map { shown(load(it.toByteArray()), "es") })
    println("kept " + load("{\"emulationSettings\":{\"gamePadPosition\":7}}".toByteArray()).emulationSettings.gamePadPosition)
}
"""


def function(source, start):
    body = source[source.index(start):]
    return body.split('\n}\n', 1)[0] + '\n}\n'


@unittest.skipUnless(SRC, 'NX_CEMU_SRC not set')
class Run(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='cemu217_')
        cls.t = Path(cls.tmp.name)
        names = {n for p in [EARLIER] + SET + TRIALS for n in touched(read(p))} | {'src/Cemu/FileCache/FileCache.h'}
        for side in ('old', 'new'):
            for n in names:
                if (Path(SRC) / n).is_file():
                    (cls.t / side / n).parent.mkdir(parents=True, exist_ok=True)
                    (cls.t / side / n).write_bytes(read(Path(SRC) / n).encode('utf-8'))
            stub = cls.t / side / 'stub'
            (stub / 'Common').mkdir(parents=True)
            (stub / 'Common/precompiled.h').write_text(PRE)
            (stub / 'Common/FileStream.h').write_text(STREAM)
            (stub / 'zlib.h').write_text(ZLIB)
            (stub / 'util/helpers').mkdir(parents=True)
            (stub / 'util/helpers/helpers.h').write_text('#include "Common/precompiled.h"\n')
        for side in ('old', 'new'):
            cls.git(EARLIER, side=side)   # a tree that has it already stays as it is
        cls.applied = [cls.git(p) for p in SET]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def git(cls, p, *more, side='new'):
        return subprocess.run(['git', 'apply', '--whitespace=nowarn', *more, str(p)], cwd=cls.t / side, capture_output=True, text=True,
                              env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(cls.t)))

    def source(self, side, name):
        return read(self.t / side / name)

    def build(self, side, name, main, *sources):
        if not CXX:
            self.skipTest('no C++ compiler')
        at = self.t / side
        (at / f'{name}.cpp').write_text(main, encoding='utf-8')
        exe = at / f'{name}.exe'
        r = subprocess.run([CXX, '-std=c++20', '-O1', '-w', '-I', str(at / 'stub'), '-I', str(at / 'src'), '-include', 'Common/precompiled.h', '-o', str(exe), str(at / f'{name}.cpp'),
                            *[str(at / 'src' / s) for s in sources], '-pthread'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        return lambda *a: subprocess.run([str(exe), *map(str, a)], capture_output=True, text=True, timeout=120).stdout

    def test_applies(self):
        for p, r in zip(SET, self.applied):
            if p.stem == '10-loader-names' and not (Path(SRC) / touched(read(p))[0]).exists(): continue   # a source without its submodules: the loader's own test applies it
            self.assertEqual(r.returncode, 0, f'{p.name}: {r.stderr}')
        for p in TRIALS:
            r = self.git(p, '--check')
            self.assertEqual(r.returncode, 0, f'{p.name}: {r.stderr}')

    def test_pipeline_state_comes_from_the_given_registers(self):
        name = 'src/Cafe/HW/Latte/Renderer/Vulkan/VulkanPipelineCompiler.cpp'
        for side, uses in (('old', True), ('new', False)):
            s = self.source(side, name)
            for f in ('void PipelineCompiler::InitRasterizerState(', 'void PipelineCompiler::InitDepthStencilState('):
                self.assertEqual('LatteGPUState.contextNew' in function(s, f), uses, (side, f))
        text = patch('pipeline-state')   # nothing else differs: each new line is an old one with the name changed
        back = [l.replace('latteRegister.', 'LatteGPUState.contextNew.').replace('const LatteContextRegister& latteRegister', '').replace('(latteRegister)', '()') for l in lines(text, '+')]
        self.assertEqual(back, lines(text, '-'))

    def test_a_value_for_the_next_segment_is_loaded_before_the_jump(self):
        """Ten instructions, the last one a jump (edges 18 and 19). Without the fix the value is dropped: a range that is only 'end' has no place left for its load"""
        got = []
        for side in ('old', 'new'):
            body = function(self.source(side, 'src/Cafe/HW/Espresso/Recompiler/IML/IMLRegisterAllocatorRanges.cpp'), 'void IMLRA_TrimRangeToUse(')
            got.append(self.build(side, 'trim', TRIM.replace('@BODY@', body))().split('|')[:-1])
        got = [[x.strip() for x in g] for g in got]
        self.assertEqual(got[0], ['end end', 'end end', 'end end', 'end end', 'start start', '8 end'])
        self.assertEqual(got[1], ['18 end', '18 end', '19 end', 'end end', 'start start', '8 end'])

    def test_the_cache_of_shaders(self):
        code = ('Cemu/FileCache/FileCache.cpp', 'Common/unix/FileStream_unix.cpp')
        old, new = (self.build(side, 'cache', CACHE, *code) for side in ('old', 'new'))
        full = lambda n: f'good {n} bad 0 count {n}'
        for n in (20, 31, 32, 60, 95, 96, 200, 700):
            a, b = self.t / f'old{n}.bin', self.t / f'new{n}.bin'
            old('make', a, n)
            before = a.read_bytes()
            self.assertEqual(new('read', a, n).strip(), full(n), 'a cache of before is taken whole')
            self.assertEqual(a.read_bytes(), before, 'opening it writes nothing')
            self.assertEqual(new('make', b, n).strip(), full(n))
            self.assertEqual(b.read_bytes(), before, 'the same file, byte for byte')
            self.assertEqual(old('read', b, n).strip(), full(n), 'the version of before reads it too')

    def test_the_table_of_the_cache_keeps_its_entries_when_it_moves(self):
        code = ('Cemu/FileCache/FileCache.cpp', 'Common/unix/FileStream_unix.cpp')
        old, new = (self.build(side, 'cache', CACHE, *code) for side in ('old', 'new'))
        hurt = []
        for seed in range(12):
            p = self.t / 'churn.bin'
            self.assertEqual(new('churn', p, seed).strip(), 'bad 0 extra 0', seed)
            got = old('churn', p, seed).strip()
            if got != 'bad 0 extra 0':
                hurt.append(got)
                self.assertRegex(new('check', p, seed), r'^bad \d+ extra', 'a cache that the fault damaged still opens')
        self.assertTrue(hurt, 'the fault of before was not seen')

    def test_a_damaged_entry_is_dropped_and_its_place_used_again(self):
        code = ('Cemu/FileCache/FileCache.cpp', 'Common/unix/FileStream_unix.cpp')
        new = self.build('new', 'cache', CACHE, *code)
        p = self.t / 'damaged.bin'
        new('make', p, 20)
        b = bytearray(p.read_bytes())
        data, at = struct.unpack_from('<QQ', b, 8)
        struct.pack_into('<I', b, data + at + 5 * 32 + 24, 0xF0000000)   # about 4 GB, what the fault left
        p.write_bytes(b)
        self.assertEqual(new('read', p, 20).strip(), 'good 19 bad 1 count 19')
        self.assertEqual(new('add', p, 20).split()[:4], ['good', '19', 'bad', '1'])

    def test_a_file_is_cut_where_the_game_says(self):
        code = ('Common/unix/FileStream_unix.cpp',)
        for side in ('old', 'new'):
            (self.t / side / 'f').mkdir()
        self.assertEqual(self.build('old', 'cut', TRUNCATE, *code)(self.t / 'old/f').split('\n')[0].strip(), 'STOPPED')
        want = ['cut 1 012345', 'after 4 0123', 'cut after a read 1 0123', 'cut after a write 1 xy', 'closed xy'] + ([] if os.name == 'nt' else ['renamed 0 another file xy'])
        self.assertEqual(self.build('new', 'cut', TRUNCATE, *code)(self.t / 'new/f').strip().replace('\r', '').split('\n'), want)

    def test_atomics_of_64_bits(self):
        s = self.source('new', 'src/Cafe/OS/libs/coreinit/coreinit_Atomic.cpp')
        body = s[s.index('/* 64bit atomic operations */'):s.index('void InitializeAtomic()')]
        self.assertEqual(self.build('new', 'atomics', ATOMICS.replace('@BODY@', body))(), 'wrong 0 sum 80000')

    def test_memory_starts_at_a_multiple_of_4_gb(self):
        run = self.build('new', 'memory', MEMORY.replace('@BODY@', function(self.source('new', 'src/Cafe/HW/MMU/MMU.cpp'), 'void memory_init()')))
        self.assertEqual([run(0), run(1), run(2)], ['1 1 1', '0 1 1', 'message'])   # 8 GB given; only 4 GB given, as before; none: the message

    def test_thread_values_only_through_their_functions(self):
        s = self.source('new', 'src/Cafe/OS/libs/coreinit/coreinit_Thread.cpp')
        for name in ('t_assignedCoreIndexTLS', 't_schedulerFiberTLS'):
            used = [l for l in s.split('\n') if name in l]
            self.assertEqual(len(used), 3)
            self.assertEqual(sum('TLS_WORKAROUND_NOINLINE static' in l for l in used), 2)
        self.assertNotRegex(s, r't_assignedCoreIndex\b|t_schedulerFiber\b')
        for name, var in (('src/Cafe/OS/libs/coreinit/coreinit_Scheduler.cpp', 's_schedulerLockCount'), ('src/util/Fiber/FiberFContext.cpp', 'sCurrentFiber')):
            s = self.source('new', name)
            for f in re.split(r'^(?=\S.*\)\s*$)', s, flags=re.M)[1:]:
                if re.search(rf'\b{var}\b', f.split('\n}\n', 1)[0]):
                    self.assertTrue(f.startswith('TLS_WORKAROUND_NOINLINE'), f.split('\n', 1)[0])

    def test_the_language_at_the_start(self):
        """New install on a phone in Spanish, Portuguese and a language with no translation; a player who chose; settings files of before. With Cemu's own settings class"""
        repo = Path.home() / '.gradle/caches/modules-2/files-2.1'
        jar = lambda g, a, v: next(iter(repo.glob(f'{g}/{a}/{v}/*/{a}-{v}.jar')), None)
        kt = 'org.jetbrains.kotlin'
        v = '2.3.20'
        tool = [jar(kt, a, v) for a in ('kotlin-compiler-embeddable', 'kotlin-stdlib', 'kotlin-script-runtime', 'kotlin-daemon-embeddable')]
        tool += [next(iter(repo.glob(f'{g}/{a}/*/*/{a}-*[0-9].jar')), None) for g, a in ((kt, 'kotlin-reflect'), ('org.jetbrains.kotlinx', 'kotlinx-coroutines-core-jvm'), ('org.jetbrains', 'annotations'))]
        plugin = jar(kt, 'kotlin-serialization-compiler-plugin-embeddable', v)
        libs = [jar(kt, 'kotlin-stdlib', v)] + [jar('org.jetbrains.kotlinx', a, '1.11.0') for a in ('kotlinx-serialization-core-jvm', 'kotlinx-serialization-json-jvm')]
        if not shutil.which('java') or not all(tool + libs + [plugin]):
            self.skipTest('no Kotlin compiler in the Gradle cache')
        base = 'src/android/app/src/main/java/info/cemu/cemu/common/'
        s = self.source('new', base + 'settings/Settings.kt')
        s = s[:s.index('object AppSettingsStore')]
        s = re.sub(r'^import android\..*\n|^import androidx.datastore.(?!core.Serializer$).*\n', '', s, flags=re.M)
        s = re.sub(r'@Serializable\ndata class InputOverlay.*?\n\)\n', '', s, flags=re.S)   # the types of other files, not about the language
        s = re.sub(r'.*(inputOverlaySettings|hotkeySettings):.*\n', '', s).replace('GamePadPosition = GamePadPosition.RIGHT', 'Int = 0')
        d = self.t / 'kt'
        d.mkdir()
        (d / 'Settings.kt').write_text(s, encoding='utf-8')
        (d / 'Phone.kt').write_text(self.source('new', base + 'ui/localization/PhoneLanguage.kt') + '\nconst val DEFAULT_LANGUAGE = "en"\n', encoding='utf-8')
        (d / 'Store.kt').write_text(KOTLIN)
        (d / 'Main.kt').write_text(KOTLIN_MAIN, encoding='utf-8')
        cp = lambda js: os.pathsep.join(map(str, js))
        r = subprocess.run(['java', '-Xmx512m', '-cp', cp(tool), 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect', '-nowarn', f'-Xplugin={plugin}', '-cp', cp(libs),
                            '-d', str(d / 'out'), *map(str, d.glob('*.kt'))], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        r = subprocess.run(['java', '-cp', cp([d / 'out'] + libs), 'MainKt'], capture_output=True, text=True)
        self.assertEqual(r.stdout.replace('\r', '').strip().split('\n'), ['new [es, pt, en, en]', 'another setting saved es', 'chose [en, es, pt]en', 'files of before [en, en, pt]', 'kept 7'], r.stderr)


if __name__ == '__main__':
    unittest.main()
