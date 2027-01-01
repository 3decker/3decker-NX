"""Three answers of the host that every game gets stay the ones the games were checked with; a game that needs another asks for it in its profile: the NVN API version of SDK 10 and older
(hle_nvn.c nvn_api, key nvn_own_minor), the optimal row alignment of copies in Vulkan (vka_guest.c guest_limits, key vk_row_align_one), and, for all alike, a select under 1 ms
(hle_net.c) and a movie decoder's Configure, which waits for no decoding (hle_movie.c). The host's own lines with stand-ins, on this computer."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CC = next((c for c in ('clang', 'cc', 'gcc') if shutil.which(c)), None)


def text(p): return (REPO / p).read_text(encoding='utf-8')


def body(p, start):
    """A function of the host from its first line to the brace that ends it at the line's start"""
    s = text(p); i = s.index(start)
    return s[i:s.index('\n}\n', i) + 3]


def run(code, *flags):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / 't.c').write_text(code, encoding='utf-8')
        subprocess.run([CC, '-std=gnu11', *flags, str(d / 't.c'), '-o', str(d / 't.exe')], check=True)
        return subprocess.run([str(d / 't.exe')], capture_output=True, text=True, check=True).stdout


def games_with(key):
    return sorted(p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(rf'^{key}\ton', p.read_text(encoding='utf-8'), re.M))


@unittest.skipUnless(CC, 'no C compiler')
class CommonAnswers(unittest.TestCase):
    def test_nvn_version(self):
        old = re.search(r'^#define DM_SDK_OLD.*$', text('dm/host/dm.h'), re.M)[0]
        code = f'''#include <stdio.h>
#define LOG(...) ((void)0)
{old}
static int major, ounce, minor; static const int g_devinfo[] = {{55, 15}}, g_devinfo2[] = {{231, 39}};
static int dm_sdk_major(void) {{ return major; }}
static int dm_sdk_ounce(void) {{ return ounce; }}
static int dm_sdk_nvn1_minor(void) {{ return minor; }}
static int dm_sdk_nvn2_item(unsigned i, int *o) {{ (void)i; (void)o; return 0; }}
{body('dm/gfx/nvn/hle_nvn.c', 'static void nvn_api(int api[2]) {')}
int main(void) {{
    static const int c[][3] = {{{{0, 0, -1}}, {{-1, 0, -1}}, {{5, 0, 209}}, {{7, 0, 311}}, {{10, 0, 313}}, {{4, 0, -1}}, {{16, 0, 209}}, {{20, 1, -1}}}};
    for (int i = 0; i < 8; i++) {{ int a[2]; major = c[i][0]; ounce = c[i][1]; minor = c[i][2]; nvn_api(a); printf("%d.%d ", a[0], a[1]); }}
    return 0;
}}'''
        # SDK 0.12 (Minecraft: Story Mode takes 52.32 and gives up on 55.15 and 53.313: the key gives it; Cars 3 and Fate/EXTELLA, without it, keep their answer), no version, Bastion (5.4), Super Mario Odyssey (7.3), Super Mario 3D World (10.4), an sdk whose switch is not read, SDK 16, a Switch 2 game
        self.assertEqual(run(code, '-DDM_GAME_NVN_OWN_MINOR=0'), '53.313 55.15 53.313 53.313 53.313 53.313 55.15 231.39 ')
        self.assertEqual(run(code, '-DDM_GAME_NVN_OWN_MINOR=1'), '52.32 55.15 53.209 53.311 53.313 53.313 55.15 231.39 ')
        self.assertEqual(games_with('nvn_own_minor'), ['010059C002AC2000', '01007F600B134000'])

    def test_vulkan_row_alignment(self):
        for d in ('vk_android', 'vk_android_mali'):
            line = re.search(r'^static void guest_limits\(.*$', text(f'dm/gfx/{d}/vka_guest.c'), re.M)[0]
            code = f'''#include <stdio.h>
typedef struct {{ unsigned long long optimalBufferCopyRowPitchAlignment; }} VkPhysicalDeviceLimits;
{line}
int main(void) {{ VkPhysicalDeviceLimits l = {{128}}; guest_limits(&l); printf("%llu", l.optimalBufferCopyRowPitchAlignment); return 0; }}'''
            self.assertEqual((run(code, '-DDM_GAME_VK_ROW_ALIGN_ONE=0'), run(code, '-DDM_GAME_VK_ROW_ALIGN_ONE=1')), ('128', '1'), d)
            # without the key the two calls are not even replaced: the game gets the driver's own function, as before
            self.assertEqual(len(re.findall(r'if \(DM_GAME_VK_ROW_ALIGN_ONE && !strcmp\(name, "vkGetPhysicalDeviceProperties2?"\)', text(f'dm/gfx/{d}/vka_guest.c'))), 2, d)
        self.assertEqual(games_with('vk_row_align_one'), ['010040701B948000'])

    def test_a_select_under_a_millisecond_does_not_sleep(self):
        for p in ('dm/host/hle_net.c', 's2/dm/host/hle_net.c'):
            line = re.search(r'^    int64_t ms = tv \?.*$', text(p), re.M)[0]
            code = f'''#include <stdint.h>
#include <stdio.h>
static long long wait(const int64_t *tv) {{ {line}
 return ms; }}
int main(void) {{ int64_t t[][2] = {{{{0, 0}}, {{0, 1}}, {{0, 500}}, {{0, 1500}}, {{2, 0}}}}; printf("%lld", wait(0)); for (int i = 0; i < 5; i++) printf(" %lld", wait(t[i])); return 0; }}'''
            self.assertEqual(run(code), '-1 0 0 0 1 2000', p)

    def test_configure_waits_for_no_decoding(self):
        # a player's event calls Configure while the decoder's lock is held by the thread that delivers it (audio), or by the one that waits to queue the next event (video)
        code = '''#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { pthread_mutex_t mu, dmu; int type, ch, rate, fmt_sent, cs_known, w, h, fps, vhdr_n[2]; void *vhdr[2], *avc; } mdec_t;
enum { MD_TYPE_AVC = 1, MD_TYPE_AAC = 5 };
#define MD_AUDIO(d) ((d)->type >= 4)
#define MD_TRACE(...) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
static mdec_t D; static mdec_t *md_of(void *s) { (void)s; return &D; }
static void dm_host_lock(pthread_mutex_t *m) { if (pthread_mutex_trylock(m)) { printf("waits for itself"); exit(0); } }
#define dm_host_mutex_lock pthread_mutex_lock
static int find_buf(void *m, const char *k, void **b) { (void)m; (void)k; (void)b; return 0; }
static int find_i32(void *m, const char *k, int *v) { (void)m; *v = !strcmp(k, "width") ? 1280 : !strcmp(k, "height") ? 720 : !strcmp(k, "sample-rate") ? 48000 : 2; return 1; }
static void *data(void *b) { return b; } static size_t size(void *b) { (void)b; return 0; }
static struct { int (*find_buf)(void *, const char *, void **); int (*find_i32)(void *, const char *, int *); void *(*data)(void *); size_t (*size)(void *); } G = {find_buf, find_i32, data, size};
static void md_avc_open(mdec_t *d) { (void)d; }
static void mavc_param_sets(void *a, void *b, size_t n) { (void)a; (void)b; (void)n; }
static void mavc_avcc(void *a, void *b, size_t n) { (void)a; (void)b; (void)n; }
''' + body('dm/host/hle_movie.c', 'HLE_FORCE("_ZN5movie7Decoder9ConfigureE') + '''
int main(void) {
    int md; pthread_mutex_init(&D.mu, 0); pthread_mutex_init(&D.dmu, 0); pthread_mutex_lock(&D.dmu);
    D.type = MD_TYPE_AAC; h_movie_Configure(&D, &md); printf("%d %d ", D.ch, D.rate);
    D.type = MD_TYPE_AVC; h_movie_Configure(&D, &md); printf("%dx%d", D.w, D.h); return 0;
}'''
        self.assertEqual(run(code, '-pthread', '-DDM_GAME_MOVIE_FRAME_RATE=0'), '2 48000 1280x720')

    def test_movie_inputs(self):
        # an H.264 decoder that fills the game's own buffers has the inputs its profile asks for, every other decoder and every other game 4
        s = text('dm/host/hle_movie.c'); line = re.search(r'^    d->nin = type == .*$', s, re.M)[0]; struct = s[s.rindex('typedef struct {', 0, s.index('fmt_sent')):s.index('} mdec_t;') + 9]
        code = '''#include <pthread.h>
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct mavc mavc; typedef struct maac maac; typedef struct stb_vorbis stb_vorbis; typedef struct { int x; } vpx_codec_ctx_t;
#define PLAT_APPLE 0
#define MD_TRACE(...) ((void)0)
#define LOG(...) ((void)0)
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#define dm_host_mutex_lock pthread_mutex_lock
''' + '\n'.join(re.findall(r'^#define MD_(?!TRACE)\w+(?:\(d\))? .*$', s, re.M)) + '\n' + struct + '''
static int dm_guest_ptr4; static mdec_t D; static mdec_t *md_of(void *s) { (void)s; return &D; }
static uint64_t now_ns(void) { return 1; } static void md_defer_at(void *d, int e, uint64_t t) { (void)d; (void)e; (void)t; }
static void set_data(void *b, void *p, size_t n) { (void)b; (void)p; (void)n; } static void set_range(void *b, int o, int n) { (void)b; (void)o; (void)n; }
static struct { void (*set_data)(void *, void *, size_t); void (*set_range)(void *, int, int); } G = {set_data, set_range};
static int inputs(int type, int mode) { mdec_t *d = &D;
''' + line + '''
 return d->nin; }
''' + body('dm/host/hle_movie.c', 'HLE_FORCE("_ZN5movie7Decoder23AcquireInputBufferIndexE') + body('dm/host/hle_movie.c', 'HLE_FORCE("_ZN5movie7Decoder14GetInputBufferE') + '''
int main(void) {
    pthread_mutex_init(&D.mu, 0);
    printf("%d %d %d %d ", inputs(MD_TYPE_AVC, MD_MODE_TEX), inputs(MD_TYPE_VP9, 1), inputs(MD_TYPE_AAC, 1), (dm_guest_ptr4 = 1, inputs(MD_TYPE_AVC, 1)));
    dm_guest_ptr4 = 0; D.ninfree = inputs(MD_TYPE_AVC, 1); D.started = 1; for (int i = 0; i < D.nin; i++) D.infree[i] = i;
    int n = 0, i, left, got = 0; char b[8]; while (n < 99 && !h_movie_AcqIn(&D, &i, &left)) { assert(!h_movie_GetIn(&D, i, b)); got |= 1 << i; n++; }
    assert(h_movie_GetIn(&D, D.nin, b) == 0x100b);   // no buffer past the last one
    printf("%d %x", n, got); return 0;
}'''
        self.assertEqual(run(code, '-pthread', '-w', '-DDM_GAME_MOVIE_VIDEO_INPUTS=0'), '4 4 4 4 4 f')
        self.assertEqual(run(code, '-pthread', '-w', '-DDM_GAME_MOVIE_VIDEO_INPUTS=10'), '4 4 4 4 10 3ff')
        self.assertLessEqual(10, int(re.search(r'#define MD_NIN_MAX (\d+)', s)[1]))   # game.py's most
        self.assertEqual([p.parent.name for p in (REPO / 'dm/games').glob('*/game.tsv') if re.search(r'^movie_video_inputs\t', p.read_text(encoding='utf-8'), re.M)], ['0100ADA012370000'])

    def test_movie_frame_rate(self):
        # the output format names the stream's frame-rate (Luca System's player divides by it) only for a game whose profile asks; every other game gets the keys it had
        code = '''#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { pthread_mutex_t mu, dmu; int type, ch, rate, fmt_sent, cs_known, cs709, csfull, cs_said, w, h, fps, vhdr_n[2]; void *vhdr[2], *avc; } mdec_t;
enum { MD_TYPE_AVC = 1, MD_TYPE_AAC = 5 };
#define MD_AUDIO(d) ((d)->type >= 4)
#define MD_TRACE(...) ((void)0)
#define LOG(...) ((void)0)
#define DM_GAME_MOVIE_NV12_COLORSPACE 0
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
static mdec_t D; static mdec_t *md_of(void *s) { (void)s; return &D; }
#define dm_host_mutex_lock pthread_mutex_lock
static int said, keys;   // the frame-rate of the format, -1 without one
static int find_buf(const void *m, const char *k, void **b) { (void)m; (void)k; (void)b; return 0; }
static int find_i32(const void *m, const char *k, int *v) { if (strcmp(k, "frame-rate") || !*(const int *)m) return 0; *v = *(const int *)m; return 1; }
static void *data(void *b) { return b; } static size_t size(void *b) { (void)b; return 0; }
static void set_i32(void *m, const char *k, int v) { (void)m; keys++; if (!strcmp(k, "frame-rate")) said = v; }
static void set_rect(void *m, const char *k, int l, int t, int r, int b) { (void)m; (void)k; (void)l; (void)t; (void)r; (void)b; keys++; }
static struct { int (*find_buf)(const void *, const char *, void **); int (*find_i32)(const void *, const char *, int *); void *(*data)(void *); size_t (*size)(void *);
    void (*set_i32)(void *, const char *, int); void (*set_rect)(void *, const char *, int, int, int, int); } G = {find_buf, find_i32, data, size, set_i32, set_rect};
static void md_avc_open(mdec_t *d) { (void)d; }
static void mavc_param_sets(void *a, void *b, size_t n) { (void)a; (void)b; (void)n; }
static void mavc_avcc(void *a, void *b, size_t n) { (void)a; (void)b; (void)n; }
static int mavc_colour(void *a, int *b, int *c) { (void)a; (void)b; (void)c; return 0; }
static int md_colorspace(const mdec_t *d) { (void)d; return 1; }
static void md_dims(const mdec_t *d, int *w, int *h, int *s, int *l) { (void)d; *w = *s = 1280; *h = *l = 720; }
''' + body('dm/host/hle_movie.c', 'HLE_FORCE("_ZN5movie7Decoder9ConfigureE') + body('dm/host/hle_movie.c', 'static void md_format(mdec_t *d, void *md) {') + '''
static void format(int type, int fps) { D.type = type; h_movie_Configure(&D, &fps); said = -1; keys = 0; md_format(&D, &D); printf("%d/%d ", said, keys); }
int main(void) {
    pthread_mutex_init(&D.mu, 0);
    format(MD_TYPE_AVC, 60); format(MD_TYPE_AVC, 24); format(MD_TYPE_AVC, 0); format(MD_TYPE_AVC, -5); format(MD_TYPE_AAC, 60); return 0;
}'''
        self.assertEqual(run(code, '-pthread', '-DDM_GAME_MOVIE_FRAME_RATE=0'), '-1/12 -1/12 -1/12 -1/12 -1/2 ')
        self.assertEqual(run(code, '-pthread', '-DDM_GAME_MOVIE_FRAME_RATE=1'), '60/13 24/13 30/13 30/13 -1/2 ')   # 30 when Configure named none, also after a movie that did; none for sound
        self.assertEqual(games_with('movie_frame_rate'), ['0100273013ECA000', '01007200201C8000'])


if __name__ == '__main__': unittest.main()
