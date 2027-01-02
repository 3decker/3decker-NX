"""A movie::Decoder that plays a second movie after Stop takes that movie's size and announces its format again, and an input sent after the Stop is given back without
being decoded. The functions of both hosts' hle_movie.c are compiled as they are, with the decoding itself and the SDK's containers played by the program below.
3DECKER-NX: for the fix ported from nxnative b57cc4edc4 (MIT)."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
HOSTS = {'dm': ROOT / 'dm/host/hle_movie.c', 's2': ROOT / 's2/dm/host/hle_movie.c'}
FUNCS = ['h_movie_Configure', 'h_movie_Start', 'h_movie_Stop', 'h_movie_Reset', 'h_movie_Flush', 'h_movie_AcqIn', 'h_movie_SendIn']

PRE = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#undef assert
#define assert(x) do { if (!(x)) { printf("FAIL line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define PLAT_APPLE 0
#define DM_GAME_MOVIE_FRAME_RATE 0   // (the Switch 1 host's profile key)
typedef struct mavc mavc; typedef struct maac maac; typedef struct stb_vorbis stb_vorbis; typedef struct { int x; } vpx_codec_ctx_t;
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#define LOG(...) do { } while (0)
#define LOGQ(...) do { } while (0)
#define ag_hit(k) ((void)0)   // (the Switch 2 host's counts for DM_AUDIO_GAPS)
static uint64_t t_now = 1; static uint64_t now_ns(void) { return t_now; }
static void dm_host_lock(pthread_mutex_t *m) { pthread_mutex_lock(m); }
static void dm_host_mutex_lock(pthread_mutex_t *m) { pthread_mutex_lock(m); }
'''
MID = r'''
static struct { int (*find_i32)(const void *, const char *, int *); int (*find_buf)(const void *, const char *, void **); void *(*data)(const void *); size_t (*size)(const void *); } G;
static _Atomic uint64_t g_movie_pic_ns; static pthread_mutex_t g_dfmu = PTHREAD_MUTEX_INITIALIZER;
#define MD_TRACE(...) do { } while (0)
enum { MDJ_NONE, MDJ_DECODE, MDJ_CLOSE, MDJ_QUIT, MDJ_TAKE };
static int events[4], decoded;
static mdec_t *md_of(void *self) { return self; }
static void md_event(mdec_t *d, int i) { (void)d; events[i]++; }
static void md_defer(void *d, int ev) { (void)d; events[ev]++; }
static void md_defer_at(void *d, int ev, uint64_t due) { (void)d; (void)ev; (void)due; }
static void md_defer_drop(void *d) { (void)d; }
static void md_job(mdec_t *d, int job) { (void)d; (void)job; }
static void mavc_drop(mavc *a) { (void)a; }
static void mavc_param_sets(mavc *a, const uint8_t *p, size_t n) { (void)a; (void)p; (void)n; }
static void mavc_avcc(mavc *a, const uint8_t *p, size_t n) { (void)a; (void)p; (void)n; }
static void md_avc_open(mdec_t *d) { (void)d; }
static void md_aac_flush(mdec_t *d) { (void)d; }
static void md_aac_config(mdec_t *d, void *md) { (void)d; (void)md; }   // (the Switch 2 host's)
static void stb_vorbis_close(stb_vorbis *v) { (void)v; }
static void md_pump_async(mdec_t *d) {   // every packet sent is decoded, its input given back
    while (d->npend) { int i = d->pend[0].in; memmove(d->pend, d->pend + 1, (size_t)--d->npend * sizeof *d->pend); d->infree[d->ninfree++] = i; decoded++; }
}
'''
POST = r'''
typedef struct { int w, h, ch, rate; } conf;
static int find_i32(const void *md, const char *k, int *v) { const conf *c = md; int x = !strcmp(k, "width") ? c->w : !strcmp(k, "height") ? c->h : !strcmp(k, "channel-count") ? c->ch : !strcmp(k, "sample-rate") ? c->rate : 0;
    if (x) *v = x; return x != 0; }
static int find_buf(const void *md, const char *k, void **b) { (void)md; (void)k; (void)b; return 0; }
static const uint8_t vp9_16[] = {0x82,0x49,0x83,0x42,0x00,0x00,0xf0,0x00,0xf6,0x00}, vp9_32x24[] = {0x82,0x49,0x83,0x42,0x00,0x01,0xf0,0x01,0x76,0x00};
static uint8_t inbuf[MD_NIN][64];
static mdec_t *make(int type) {
    mdec_t *d = calloc(1, sizeof *d); pthread_mutex_init(&d->mu, NULL); pthread_mutex_init(&d->dmu, NULL);
    d->type = type; SETCAP SETNIN for (int i = 0; i < MD_NIN; i++) { d->in[i] = inbuf[i]; d->infree[i] = i; } d->ninfree = MD_NIN; memset(events, 0, sizeof events); decoded = 0; return d;
}
static int get(mdec_t *d, const uint8_t *p, int n) { int i = -1, left; assert(!h_movie_AcqIn((void *)d, &i, &left) && i >= 0); memcpy(inbuf[i], p, (size_t)n); return i; }
static int put(mdec_t *d, const uint8_t *p, int n) { return h_movie_SendIn((void *)d, get(d, p, n), 0, n, 0, 0); }
int main(void) {
    G.find_i32 = find_i32; G.find_buf = find_buf;
    conf a = {16, 16, 0, 0}, b = {32, 24, 0, 0}, none = {0};
    for (int end = 0; end < 2; end++) for (int sized = 0; sized < 2; sized++) {
        mdec_t *d = make(MD_TYPE_VP9);
        assert(!h_movie_Configure((void *)d, sized ? (void *)&a : (void *)&none)); h_movie_Start((void *)d);
        assert(!put(d, vp9_16, 10) && d->w == 16 && d->h == 16 && events[2] == 1);
        h_movie_Configure((void *)d, (void *)&b); assert(d->w == 16 && d->h == 16);   // the size is fixed while the movie runs
        h_movie_Flush((void *)d); h_movie_Start((void *)d); assert(!put(d, vp9_16, 10) && events[2] == 1);   // a loop is the same movie
        end ? h_movie_Reset((void *)d) : h_movie_Stop((void *)d);
        assert(!h_movie_Configure((void *)d, sized ? (void *)&b : (void *)&none)); h_movie_Start((void *)d);
        assert(!put(d, vp9_32x24, 10)); assert(d->w == 32 && d->h == 24 && events[2] == 2);
        h_movie_Stop((void *)d); h_movie_Start((void *)d); assert(!put(d, vp9_32x24, 10) && d->w == 32 && d->h == 24);   // the same movie again without a Configure
        free(d);
    }
    // a player's worker sends, after another thread's Stop, the input it had acquired
    mdec_t *d = make(MD_TYPE_VP9); h_movie_Configure((void *)d, (void *)&a); h_movie_Start((void *)d); assert(!put(d, vp9_16, 10));
    int held = get(d, vp9_16, 10); h_movie_Stop((void *)d); int n = decoded, f = events[2];
    assert(!h_movie_SendIn((void *)d, held, 0, 10, 0, 0) && decoded == n && events[2] == f && !d->fmt_sent && d->ninfree == MD_NIN);
    for (int i = 0; i < MD_NIN; i++) for (int k = 0; k < i; k++) assert(d->infree[i] != d->infree[k]);
    h_movie_Configure((void *)d, (void *)&b); h_movie_Start((void *)d); assert(!put(d, vp9_32x24, 10) && d->w == 32 && d->h == 24);
    free(d);
    // sound: what the second track's Configure does not say comes from its own headers
    conf s1 = {0, 0, 2, 48000}, s2 = {0, 0, 1, 0};
    d = make(MD_TYPE_AAC); h_movie_Configure((void *)d, (void *)&s1); h_movie_Start((void *)d); assert(d->ch == 2 && d->rate == 48000 && !put(d, vp9_16, 10));
    h_movie_Configure((void *)d, (void *)&s2); assert(d->ch == 1 && d->rate == 48000);
    h_movie_Stop((void *)d); h_movie_Configure((void *)d, (void *)&s2); assert(d->ch == 1 && d->rate == 0);
    puts("ok"); return 0;
}
'''


def parts(path):
    s = path.read_text(encoding='utf-8')
    out = [PRE, *re.findall(r'^#define MD_(?!TRACE)\w+(?:\(d\))? .*$', s, re.M)]
    end = s.index('} mdec_t;')
    out.append(s[s.rindex('typedef struct {', 0, s.index('fmt_sent')):end + 9])
    out.append(MID)
    for f in ('static int vp9_size(', 'static int vp8_size(', 'static void md_reset('):
        i = s.index(f); out.append(s[i:s.index('\n}\n', i) + 3])
    for f in FUNCS:
        i = s.rindex('HLE_FORCE', 0, s.index(f' int, {f},')); out.append(s[i:s.index('\n}\n', i) + 3])
    out.append(POST.replace('SETCAP', 'd->incap = 64;' if 'd->incap' in s else '').replace('SETNIN', 'd->nin = MD_NIN;' if 'd->nin =' in s else ''))
    return '\n'.join(out)


@unittest.skipUnless(shutil.which('cc'), 'needs a C compiler')
class SecondMovie(unittest.TestCase):
    def test_both_hosts(self):
        for name, path in HOSTS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                src, exe = Path(d) / 'm.c', Path(d) / 'm.exe'
                src.write_text(parts(path), encoding='utf-8')
                r = subprocess.run(['cc', '-std=gnu11', '-O1', '-w', '-o', str(exe), str(src), '-lpthread'], capture_output=True, text=True, encoding='utf-8', errors='replace')
                self.assertEqual(r.returncode, 0, r.stderr[:3000])
                r = subprocess.run([str(exe)], capture_output=True, text=True)
                self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout)


if __name__ == '__main__':
    unittest.main()
