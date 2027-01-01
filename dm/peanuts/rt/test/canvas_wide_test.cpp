// A package with a wide page ("canvas_wide", runtime 26) on the panels this host gives it: the second screen of a Thor (1240x1080), an open fold's area
// beside the game (wide and low), a phone held upright, and a panel that changes while the game runs (a fold opened and closed). The page must come out in
// the size of the chosen canvas, with its widgets at that canvas' rects, and a touch must land on what is drawn under it.
//
//   canvas_wide_test <scratch folder>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <thread>
#include <vector>

#include <nlohmann/json.hpp>

#include "core/mods/mod_runtime.h"
#include "core/mods/mod_ui.h"
#include "peanuts_rt.h"

using namespace Core::Mods;

namespace {
int failures = 0;

void Check(bool ok, const std::string& what) {
    std::printf("%s: %s\n", ok ? "ok" : "FAIL", what.c_str());
    failures += ok ? 0 : 1;
}

constexpr const char* BuildId = "909E904AF78AC1B8DEEFE97AB2CCDB51968F0EC7";
constexpr uint32_t Green = 0xFF00FF00u, Blue = 0xFF0000FFu, Red = 0xFFFF0000u;

int MemRead(void*, uint64_t, void* buf, size_t len) {
    std::memset(buf, 0, len);
    return 1;
}
int MemWrite(void*, uint64_t, const void*, size_t) {
    return 1;
}
uint8_t* MemPointer(void*, uint64_t, size_t) {
    return nullptr;
}

/// Page "main": one green button that opens page "second" (blue). On the wide canvas the button sits at the far right, outside the normal canvas.
/// `big` pads the manifest past 4 MiB, which only a package for runtime 27 may be: it says so in package.json, beside dualscreen/.
std::string WritePackage(const std::filesystem::path& root, const char* name = "wide_package", int min_runtime = 26, bool big = false) {
    const auto pkg = root / name;
    std::filesystem::create_directories(pkg / "dualscreen");
    std::ofstream(pkg / "package.json") << R"({"format":1,"type":"dual-screen-mod",
        "title_id":"01006BB00C6F0000","name":"wide test","version":"0.0.1","min_runtime":)" << min_runtime << "}";
    std::ofstream(pkg / "dualscreen" / "manifest.json") << R"({
      "padding": ")" << std::string(big ? 5u << 20 : 0u, 'x') << R"(", "format": 1, "title_id": "01006BB00C6F0000", "name": "wide test",
      "canvas_w": 620, "canvas_h": 540, "canvas_wide": {"w": 960, "h": 540}, "background": "#FFFF0000",
      "actions": {"open": {"kind": "page", "page": "second"}},
      "pages": [
        {"id": "main", "title": "main", "widgets": [
          {"type": "button", "rect": [20, 20, 200, 100], "rect_alt": [740, 420, 200, 100], "text": "",
           "color": "#FF00FF00", "bg": "#FF00FF00", "on_tap": "open"}]},
        {"id": "second", "title": "second", "widgets": [
          {"type": "rect", "rect": [0, 0, 620, 540], "rect_alt": [0, 0, 960, 540], "bg": "#FF0000FF", "color": "#FF0000FF"}]}
      ]})";
    std::ofstream(pkg / "dualscreen" / "909E904AF78AC1B8.json") << R"({"points": {}})";
    return pkg.string();
}

struct Page {
    uint32_t w{}, h{};
    std::vector<uint32_t> px;
    uint32_t At(uint32_t x, uint32_t y) const {
        return x < w && y < h ? px[static_cast<size_t>(y) * w + x] : 0;
    }
};

PnRt* Start(const std::string& package, uint32_t w, uint32_t h) {
    PnRtConfig c{};
    c.package_dir = package.c_str();
    c.title_id = 0x01006BB00C6F0000ull;
    c.build_id_hex = BuildId;
    c.main_base = 0x80000000ull;
    c.main_size = 0x2000000ull;
    c.panel_w = w;
    c.panel_h = h;
    c.memory = {nullptr, &MemRead, &MemWrite, &MemPointer, nullptr};
    c.log_level = 3;
    return pn_rt_create(&c);
}

/// Ticks at the host's rate and keeps the newest page.
void Run(PnRt* rt, Page& page, int ticks) {
    for (int i = 0; i < ticks; ++i) {
        pn_rt_tick(rt);
        uint32_t w{}, h{};
        if (pn_rt_frame(rt, &w, &h, nullptr, 0)) {
            std::vector<uint32_t> px(static_cast<size_t>(w) * h);
            if (pn_rt_frame(rt, &w, &h, px.data(), px.size()) && static_cast<size_t>(w) * h == px.size()) {
                page = {w, h, std::move(px)};
            }
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(16));
    }
}

void Tap(PnRt* rt, Page& page, uint32_t x, uint32_t y) {
    pn_rt_touch(rt, 1, x, y, 1);
    Run(rt, page, 2);
    pn_rt_touch(rt, 1, x, y, 0);
    Run(rt, page, 40);
    char status[256];
    pn_rt_status(rt, status, sizeof(status));
    std::printf("   touch at %u,%u: %s, the middle of the page is %08X\n", x, y, status, page.At(page.w / 2, page.h / 2));
}

bool IsNormal(const Page& p) {
    return p.w == 620 && p.h == 540 && p.At(40, 40) == Green && p.At(600, 500) == Red;
}
bool IsWide(const Page& p) {
    return p.w == 960 && p.h == 540 && p.At(760, 440) == Green && p.At(40, 40) == Red;
}
std::string Size(const Page& p) {
    return " (got " + std::to_string(p.w) + "x" + std::to_string(p.h) + ")";
}

void TestPanels(const std::string& package) {
    const struct {
        uint32_t w, h;
        bool wide;
        const char* what;
    } cases[] = {
        {1240, 1080, false, "a Thor's second screen keeps the normal page"},
        {2160, 641, true, "the area under the game on an open fold gets the wide page"},
        {1920, 1080, true, "a 16:9 second screen gets the wide page"},
        {1080, 2160, false, "a phone held upright keeps the normal page"},
        {1000, 1000, false, "a square panel keeps the normal page"},
    };
    for (const auto& c : cases) {
        PnRt* rt = Start(package, c.w, c.h);
        Page page;
        Run(rt, page, 30);
        Check(c.wide ? IsWide(page) : IsNormal(page), c.what + Size(page));
        pn_rt_destroy(rt);
    }
}

void TestFold(const std::string& package) {
    PnRt* rt = Start(package, 1240, 1080);
    Page page;
    Run(rt, page, 30);
    Check(IsNormal(page), "before the fold opens: the normal page" + Size(page));
    pn_rt_set_panel(rt, 1920, 1080);
    Run(rt, page, 30);
    Check(IsWide(page), "the fold opens with the game running: the wide page" + Size(page));
    pn_rt_set_panel(rt, 1240, 1080);
    Run(rt, page, 30);
    Check(IsNormal(page), "the fold closes: the normal page again" + Size(page));
    // A resize in progress: the page may not go back and forth with it
    for (int i = 0; i < 6; ++i) {
        pn_rt_set_panel(rt, (i & 1) != 0 ? 1240 : 1920, 1080);
        Run(rt, page, 2);
        Check(page.w == 620, "a size that lasts two ticks changes nothing");
    }
    pn_rt_destroy(rt);
}

void TestTouch(const std::string& package) {
    {
        // 1920x1080 over 960x540: twice the page, no bars. The button is at 740..940, 420..520
        PnRt* rt = Start(package, 1920, 1080);
        Page page;
        Run(rt, page, 30);
        Tap(rt, page, 80, 80);   // where the button is on the normal page
        Check(IsWide(page), "a touch where the normal page has its button does nothing on the wide one");
        Tap(rt, page, 1860, 1020);
        Check(page.w == 960 && page.At(5, 5) == Blue && page.At(955, 535) == Blue, "a touch on the wide page's button opens the next page, drawn wide to the edges");
        pn_rt_destroy(rt);
    }
    {
        // 2160x641 over 960x540: the page is 1140x641 in the middle, with bars of 510 at the sides
        PnRt* rt = Start(package, 2160, 641);
        Page page;
        Run(rt, page, 30);
        Tap(rt, page, 2100, 560);
        Check(IsWide(page), "a touch on the bar beside the page does nothing");
        Tap(rt, page, 510 + 840 * 1140 / 960, 470 * 641 / 540);
        Check(page.At(480, 270) == Blue, "a touch on the button counts from the page's edge, not the panel's");
        pn_rt_destroy(rt);
    }
    {
        // The fold opens, then the touch: in the new panel's pixels
        PnRt* rt = Start(package, 1240, 1080);
        Page page;
        Run(rt, page, 30);
        pn_rt_set_panel(rt, 1920, 1080);
        Run(rt, page, 30);
        Tap(rt, page, 1860, 1020);
        Check(page.At(480, 270) == Blue, "a touch after the fold opens lands on the wide page's button");
        pn_rt_destroy(rt);
    }
}

void TestBigManifest(const std::filesystem::path& root) {
    for (const int min_runtime : {26, 27}) {
        PnRt* rt = Start(WritePackage(root, min_runtime == 27 ? "big_27" : "big_26", min_runtime, true), 1240, 1080);
        Page page;
        if (rt != nullptr) {
            Run(rt, page, 30);
            pn_rt_destroy(rt);
        }
        Check(IsNormal(page) == (min_runtime == 27), min_runtime == 27 ? "a 5 MiB manifest loads when package.json asks for runtime 27" : "a 5 MiB manifest for runtime 26 is refused");
    }
}

Manifest Parse(const std::string& canvases) {
    Manifest m;
    const auto json = nlohmann::json::parse(R"({"format": 1, "title_id": "0100000000010000", "name": "wide", )" + canvases +
        R"(, "pages": [{"id": "main", "widgets": [{"type": "rect", "rect": [0, 0, 10, 10], "color": "#FF000000",
            "anim": {"bind": "b", "group": "g", "box": [-2147483648, 0, 99999999999, 5], "box_alt": [0, -99999999999, 7, 2000000000]}}]}]})");
    Check(ParseDualScreenManifest(json, m), "parses: " + canvases);
    return m;
}

void TestManifest() {
    auto m = Parse(R"("canvas_w": 1240, "canvas_h": 1080, "canvas_wide": {"w": 4000000000, "h": 1080})");
    Check(m.canvas_alt_w == 8192 && m.canvas_alt_h == 1080 && m.canvas_alt_when == CanvasAltWhen::Wide, "a huge wide page is held at 8192");
    const auto& anim = m.pages.at(0).widgets.at(0).anim;
    Check(anim && anim->box[0] == -(1 << 20) && anim->box[2] == (1 << 20), "an animation's box is held at +-(1 << 20)");
    m = Parse(R"("canvas_w": 1240, "canvas_h": 1080, "canvas_wide": {"w": 4000000000, "h": 4000000000})");
    Check(m.canvas_alt_w == 0 || m.canvas_alt_w <= 8192, "both sides huge: never over the cap");
    m = Parse(R"("canvas_w": 1240, "canvas_h": 1080, "canvas_wide": {"w": 1000, "h": 1080})");
    Check(!m.HasCanvasAlt(), "a wide page narrower than the normal one is ignored");
    m = Parse(R"("canvas_w": 1240, "canvas_h": 1080, "canvas_wide": {"w": 0, "h": 1080})");
    Check(!m.HasCanvasAlt(), "a wide page without a width is ignored");
    m = Parse(R"("canvas_w": 1240, "canvas_h": 1080, "canvas_wide": 7)");
    Check(!m.HasCanvasAlt(), "a wide page that is no object is ignored");
    m = Parse(R"("canvas_w": 1240, "canvas_h": 1080, "canvas_alt": {"w": 1080, "h": 1620}, "canvas_wide": {"w": 1920, "h": 1080})");
    Check(m.canvas_alt_h == 1620 && m.canvas_alt_when == CanvasAltWhen::Portrait, "a package with a tall page too keeps the tall one");
}
} // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::fprintf(stderr, "usage: canvas_wide_test <scratch folder>\n");
        return 2;
    }
    const std::string package = WritePackage(argv[1]);
    TestManifest();
    TestPanels(package);
    TestFold(package);
    TestTouch(package);
    TestBigManifest(argv[1]);
    std::printf("canvas_wide_test: %d failure(s)\n", failures);
    return failures ? 1 : 0;
}
