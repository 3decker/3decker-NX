"""GameCube and Wii texture packs in memory (android/gclib/dolphin-2609b-textures.patch). The limit's sums always run, when there is a C++ compiler. NX_CORES_SRC (a folder with a
dolphin checkout at 2609b, this patch not applied) also runs Dolphin's own cache with the patch and without it (t_gc_texture_memory.cpp), as well as a dry run of git apply."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
GC = HERE.parents[2] / 'android/gclib'
PATCH = GC / 'dolphin-2609b-textures.patch'
SRC = os.environ.get('NX_CORES_SRC')
CXX = shutil.which('clang++') or shutil.which('g++')
CORE = 'Source/Core/'

# What those files need of the rest of Dolphin
STUBS = {
    'std.h': ''.join(f'#include <{h}>\n' for h in ('algorithm', 'atomic', 'chrono', 'memory', 'mutex', 'optional', 'string', 'unordered_set', 'vector')),
    'Common/CommonTypes.h': '#pragma once\n#include <cstddef>\n#include <cstdint>\nusing u8 = uint8_t; using u16 = uint16_t; using u32 = uint32_t; using u64 = uint64_t; using s64 = int64_t; using s32 = int32_t;\n',
    'Common/Logging/Log.h': '#pragma once\n#include <memory>\n#define ERROR_LOG_FMT(...) (void)0\n#define INFO_LOG_FMT(...) (void)0\n#define DEBUG_LOG_FMT(...) (void)0\n',
    'Common/MemoryUtil.h': '#pragma once\n#include <algorithm>\n#include <cstddef>\nextern size_t g_physical;\nnamespace Common { inline size_t MemPhysical() { return g_physical; } }\n',
    'Common/Thread.h': '#pragma once\nnamespace Common { inline void SetCurrentThreadName(const char*) {} }\n',
    'Common/Flag.h': '#pragma once\n#include <atomic>\nnamespace Common { struct Flag { std::atomic<bool> f = false; void Set() { f = true; } void Clear() { f = false; } bool IsSet() const { return f; } }; }\n',
    'Common/Buffer.h': '''#pragma once
#include <atomic>
#include <cstddef>
#include <utility>
extern std::atomic<long long> g_live;
namespace Common {
template <typename T> struct UniqueBuffer {
  size_t n = 0;
  UniqueBuffer() = default;
  explicit UniqueBuffer(size_t s) : n(s) { g_live += s; }
  UniqueBuffer(UniqueBuffer&& o) noexcept : n(std::exchange(o.n, 0)) {}
  UniqueBuffer& operator=(UniqueBuffer&& o) noexcept { g_live -= n; n = std::exchange(o.n, 0); return *this; }
  ~UniqueBuffer() { g_live -= n; }
};
}
''',
    'Common/WorkQueueThread.h': '#pragma once\nnamespace Common { class AsyncWorkThreadSP; }\n',
    'Core/Config/GraphicsSettings.h': '#pragma once\nnamespace Config { inline constexpr bool GFX_MODS_ENABLE = false; inline bool Get(bool b) { return b; } }\n',
    'UICommon/UICommon.h': '#pragma once\n#include <atomic>\n#include <condition_variable>\n#include <string>\n',
    'fmt/format.h': '#pragma once\n#include <string>\nnamespace fmt { template <typename... A> std::string format(const char*, A&&...) { return {}; } }\n',
    'VideoCommon/TextureConfig.h': '#pragma once\nenum class AbstractTextureFormat { RGBA8 };\n',
    'VideoCommon/Assets/TextureAsset.h': '''#pragma once
#include "VideoCommon/Assets/CustomAsset.h"
#include "VideoCommon/Assets/CustomTextureData.h"
namespace VideoCommon {
struct TextureAndSamplerData {};
struct TextureAsset final : CustomLoadableAsset<CustomTextureData> {
  using CustomLoadableAsset::CustomLoadableAsset;
  CustomAssetLibrary::LoadInfo LoadImpl(const CustomAssetLibrary::AssetID& id) override {   // Dolphin's own, but for the lock on the library
    auto data = std::make_shared<CustomTextureData>();
    const auto info = m_owning_library->LoadTexture(id, data.get());
    if (info.bytes_loaded == 0) return {};
    std::lock_guard lk(m_data_lock);
    m_loaded = true;
    m_data = std::move(data);
    return info;
  }
};
}
''',
}


def read(p):
    return Path(p).read_bytes().decode('utf-8').replace('\r\n', '\n')


def parts():
    return {p.split('\n', 1)[0].split(' b/')[-1]: p for p in re.split(r'^diff --git ', read(PATCH), flags=re.M)[1:]}


def write(root, files):
    for name, text in files.items():
        p = Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode())


class Patch(unittest.TestCase):
    def test_what_it_touches(self):
        v = CORE + 'VideoCommon/'
        self.assertEqual(sorted(parts()), sorted(v + n for n in (
            'Assets/CustomAssetCache.cpp', 'Assets/CustomAssetMemoryLimit.h', 'Resources/Resource.cpp', 'Resources/Resource.h', 'Resources/TextureDataResource.cpp',
            'Resources/TextureDataResource.h', 'TextureCacheBase.cpp')))

    def test_documented(self):
        for doc in (GC / 'README.md', GC.parents[1] / 'NOTICE'):
            self.assertIn(PATCH.name, read(doc))
        self.assertIn('git apply <this folder>/' + PATCH.name, read(GC / 'README.md'))

    @unittest.skipUnless(CXX, 'no C++ compiler')
    def test_the_limit(self):
        head = parts()[CORE + 'VideoCommon/Assets/CustomAssetMemoryLimit.h']
        text = '\n'.join(l[1:] for l in head.split('\n') if l.startswith('+') and not l.startswith('+++')) + '\n'
        main = '''#include "VideoCommon/Assets/CustomAssetMemoryLimit.h"
using VideoCommon::CustomAssetMemoryLimit;
constexpr u64 M = 1024 * 1024, G = 1024 * M;
static_assert(CustomAssetMemoryLimit(0, true) == 128 * M);          // a phone that does not say
static_assert(CustomAssetMemoryLimit(1536 * M, true) == 128 * M);
static_assert(CustomAssetMemoryLimit(4 * G, true) / M == 341);
static_assert(CustomAssetMemoryLimit(6 * G, true) / M == 512);
static_assert(CustomAssetMemoryLimit(8 * G, true) / M == 682);
static_assert(CustomAssetMemoryLimit(12 * G, true) / M == 1024);
static_assert(CustomAssetMemoryLimit(24 * G, true) / M == 1024);
static_assert(CustomAssetMemoryLimit(0, false) == 0);               // Dolphin's own, elsewhere and with graphics mods
static_assert(CustomAssetMemoryLimit(1 * G, false) == 0);
static_assert(CustomAssetMemoryLimit(3 * G, false) == 1 * G);
static_assert(CustomAssetMemoryLimit(12 * G, false) == 6 * G);
'''
        with tempfile.TemporaryDirectory() as t:
            write(t, {'VideoCommon/Assets/CustomAssetMemoryLimit.h': text, 'Common/CommonTypes.h': STUBS['Common/CommonTypes.h'], 'm.cpp': main})
            r = subprocess.run([CXX, '-std=c++20', '-fsyntax-only', '-I', t, str(Path(t) / 'm.cpp')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


@unittest.skipUnless(SRC and CXX, 'NX_CORES_SRC not set, or no C++ compiler')
class Real(unittest.TestCase):
    """Dolphin's own files"""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.runs = {}
        names = ['Assets/' + n for n in ('AssetListener.h', 'CustomAsset.cpp', 'CustomAsset.h', 'CustomAssetCache.cpp', 'CustomAssetCache.h', 'CustomAssetLibrary.h', 'CustomAssetLoader.cpp',
                                         'CustomAssetLoader.h', 'CustomTextureData.h')] + ['Resources/' + n for n in ('Resource.cpp', 'Resource.h', 'TextureDataResource.cpp', 'TextureDataResource.h')] + ['TextureCacheBase.cpp']
        for kind in ('before', 'after'):
            root = Path(cls.tmp.name) / kind
            write(root, {CORE + 'VideoCommon/' + n: read(Path(SRC) / 'dolphin' / CORE / 'VideoCommon' / n) for n in names})
            if kind == 'after':
                subprocess.run(['git', 'init', '-q', str(root)], check=True)
                subprocess.run(['git', '-C', str(root), '-c', 'core.autocrlf=false', 'apply', str(PATCH)], check=True)
            write(root / 'stubs', STUBS)
            exe = root / 'run.exe'
            v = root / CORE / 'VideoCommon'
            subprocess.run([CXX, '-std=c++23', '-O1', '-DANDROID', *(['-DBEFORE'] if kind == 'before' else []), '-include', str(root / 'stubs/std.h'),
                            '-I', str(root / 'stubs'), '-I', str(root / CORE), str(HERE / 't_gc_texture_memory.cpp'),
                            *(str(v / n) for n in names if n.endswith('.cpp') and n != 'TextureCacheBase.cpp'), '-o', str(exe), '-pthread'], check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=300, check=True).stdout
            cls.runs[kind] = {l.split()[0]: {k: int(n) for k, n in (w.split('=') for w in l.split()[1:])} for l in out.splitlines()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_applies(self):
        r = subprocess.run(['git', '-C', str(Path(SRC) / 'dolphin'), 'apply', '--check', str(PATCH)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_long_walk_stays_in_the_limit(self):
        w = self.runs['after']['walk']
        self.assertEqual(w['all'], 1)           # each room shows the pack, also the first one again
        self.assertLessEqual(w['live'], 128)
        self.assertLessEqual(w['peak'], 128 * 2 + 10)   # a batch of loads may pass it for a frame
        self.assertGreaterEqual(self.runs['before']['walk']['live'], 1000)   # why the limit alone does nothing: with the same one, all 200 textures were kept

    def test_a_room_larger_than_the_limit_settles(self):
        for k in ('big1', 'big2'):
            b = self.runs['after'][k]
            self.assertEqual((b['all'], b['again'], b['made']), (1, 0, 0), k)   # everything seen, and then nothing loaded or made again
            self.assertLessEqual(b['live'], 128, k)

    def test_one_picture_larger_than_the_limit(self):
        h = self.runs['after']['huge']
        self.assertEqual((h['all'], h['loads']), (1, 1))

    def test_small_packs_and_none_are_as_before(self):
        for k in ('small', 'none'):
            self.assertEqual(self.runs['after'][k], self.runs['before'][k], k)


if __name__ == '__main__':
    unittest.main()
