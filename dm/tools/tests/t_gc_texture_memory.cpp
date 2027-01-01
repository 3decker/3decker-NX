// The memory of GameCube and Wii texture packs (android/gclib/dolphin-2609b-textures.patch): Dolphin's own asset cache, loader and texture resource, driven as its texture
// cache does, with buffers that only count. test_gc_texture_memory.py writes the few headers they need and builds this; "before" runs Dolphin's files without the patch.
#include <chrono>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <thread>

#include "VideoCommon/Assets/CustomAssetCache.h"
#include "VideoCommon/Resources/TextureDataResource.h"

using namespace VideoCommon;

constexpr long long MiB = 1024 * 1024;
std::atomic<long long> g_live = 0;
size_t g_physical = 0;

struct Library final : CustomAssetLibrary
{
  std::atomic<int> loads = 0;
  LoadInfo LoadTexture(const AssetID&, TextureAndSamplerData*) override { return {}; }
  LoadInfo LoadTexture(const AssetID& id, CustomTextureData* data) override
  {
    const size_t bytes = std::stoul(id.substr(id.find('_') + 1)) * MiB;
    CustomTextureData::ArraySlice::Level level;
    level.data = Common::UniqueBuffer<u8>(bytes);
    data->m_slices.resize(1);
    data->m_slices[0].m_levels.push_back(std::move(level));
    ++loads;
    return {bytes};
  }
  LoadInfo LoadRasterSurfaceShader(const AssetID&, RasterSurfaceShaderData*) override { return {}; }
  LoadInfo LoadMaterial(const AssetID&, MaterialData*) override { return {}; }
  LoadInfo LoadMesh(const AssetID&, MeshData*) override { return {}; }
};

// TextureCacheBase: Load, DidLinkedAssetsChange, CreateTextureEntry and Cleanup (TEXTURE_KILL_THRESHOLD)
struct Game
{
  struct Entry
  {
    bool pack;
    CustomAsset::TimeType time;
    int frame;
  };
  std::shared_ptr<Library> library = std::make_shared<Library>();
  CustomAssetCache cache;
  std::map<std::string, std::unique_ptr<TextureDataResource>> resources;
  std::map<std::string, Entry> entries;
  int frame = 0, made = 0;
  long long peak = 0;

  Game() { cache.Initialize(); }
  ~Game() { cache.Shutdown(); }

  TextureDataResource* Find(const std::string& id)
  {
    auto& r = resources[id];
    if (!r)
      r = std::make_unique<TextureDataResource>(Resource::ResourceContext{id, library, &cache});
    r->Process();
    return r.get();
  }
  void Make(const std::string& id)
  {
    auto* const r = Find(id);
    const auto time = r->GetLoadTime();
    const auto data = r->GetData();
#ifndef BEFORE
    if (!data)
      r->ReloadIfUnloaded();
#endif
    entries[id] = {data != nullptr, time, frame};
    ++made;
  }
  void Draw(const std::string& id)
  {
    const auto it = entries.find(id);
    if (it == entries.end() || Find(id)->GetLoadTime() > it->second.time)
      Make(id);
    entries[id].frame = frame;
  }
  // A room's textures for some frames; true when every one ends with the pack's picture
  bool Room(int first, int count, int mib, int frames, int updates = 1)
  {
    const auto name = [&](int i) { return std::to_string(first + i) + "_" + std::to_string(mib); };
    for (int f = 0; f < frames; f++, frame++)
    {
      for (int i = 0; i < count; i++)
        Draw(name(i));
      for (int u = 0; u < updates; u++)
      {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        cache.Update();
      }
      peak = std::max(peak, g_live.load());
      std::erase_if(entries, [&](const auto& e) { return frame > 64 + e.second.frame; });
    }
    for (int i = 0; i < count; i++)
      if (!entries[name(i)].pack)
        return false;
    return true;
  }
};

int main()
{
#ifdef BEFORE
  g_physical = size_t(2176 * MiB);  // a limit of 128 MiB there too, so that what is left to see is what it does with it
#else
  g_physical = size_t(1536 * MiB);
#endif
  {
    Game g;
    bool all = true;
    for (int r = 0; r < 10; r++)
      all &= g.Room(r * 20, 20, 5, 70);  // 10 rooms of 100 MiB each
    all &= g.Room(0, 20, 5, 70);         // and back in the first
    printf("walk all=%d live=%lld peak=%lld\n", all, g_live / MiB, g.peak / MiB);
  }
  for (int updates = 1; updates <= 2; updates++)
  {
    Game g;
    const bool all = g.Room(0, 60, 5, 120, updates);  // one room of 300 MiB
    const int loads = g.library->loads, made = g.made;
    const bool still = g.Room(0, 60, 5, 70, updates);
    printf("big%d all=%d live=%lld loads=%d again=%d made=%d\n", updates, all && still, g_live / MiB, loads, g.library->loads - loads, g.made - made);
  }
  {
    Game g;
    const bool all = g.Room(0, 1, 341, 70);  // one picture larger than the limit
    printf("huge all=%d loads=%d\n", all, g.library->loads.load());
  }
  {
    Game g;
    const bool all = g.Room(0, 10, 5, 70);  // a small pack: nothing is unloaded
    printf("small all=%d loads=%d live=%lld\n", all, g.library->loads.load(), g_live / MiB);
  }
  {
    Game g;
    g.Room(0, 0, 5, 5);
    printf("none loads=%d live=%lld\n", g.library->loads.load(), g_live / MiB);
  }
}
