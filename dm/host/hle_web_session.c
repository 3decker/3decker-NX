// nn::web::OfflineWebSession: an offline HTML page shown by the web applet while the game keeps running (SDK 9 and later), talking to the game with content messages.
// On Horizon Start launches the web applet through nn::applet::CreateLibraryApplet, which reads the applet proxy (am::GetSelfController()); the host has no proxy
// (oe initialization is a no-op), and the SDK read through the null pointer: SIGSEGV at nn::applet's GetLibraryAppletLaunchableEvent helper (sdk+0x140784 in Super
// Mario 3D All-Stars' Super Mario Sunshine, called by CreateLibraryApplet+0x30 from OfflineWebSession::Start+0x8c). So the whole session is taken over here.
//
// Super Mario 3D All-Stars (Super Mario Sunshine, program 2; Hagi's StardustMenu) loads its pause menu this way in the background at boot
// ("launcher_pause_menu.htdocs/html/<language>/index.html?game=sunshine&camera_h=normal&camera_v=normal&fpcamera_h=…&fpcamera_v=…&pump_v=…", boot mode hidden). On the
// pause button ShowMenu polls TryReceiveContentMessage until the page answers, calls Appear, sends "appear" and waits for the exit: OfflineExitReason 2 is a
// "hard exit", the last URL http://localhost/return_to_launcher goes back to the All-Stars menu, any other URL goes back to the game, its query read as the
// menu's settings (key=value&…, "reverse" or anything else). While the page is loaded the game polls Start's exit event (TryWaitSystemEvent): a fired one makes
// the game tear the page down and load it again, so the event fires only when the page has ended, and is cleared at each Start.
//
// PEANUTS: the page itself. The title's HtmlDocument content (html-document/<name>.htdocs/...) is kept by the importer as the package's html/ folder of the
// .nup (nximport.c add_html), which nup_image.h opens as "<file>.nup:<selector>/html". When the page is there and the launcher shows pages (front_web: on Android
// a WebView over the game, dev.nxnative.android.WebApplet, through nxlaunch.c), Start hands it the page, hidden; the page's nx.sendMessage calls come back as
// content messages (nxhost_web_event), Appear shows it, the game's messages go to the page's "message" listeners, and the page ends on a URL of
// http://localhost/ (CallbackUrlReached with that URL, so the menu's choices apply), on nx.endApplet or Back (answered as below), or on RequestExit.
// Without the page (a .nup made before the importer kept it, an NSP read in place, a title whose pages are elsewhere), without a launcher that shows pages,
// when the WebView fails, or when the page sends nothing within WEB_READY_NS of the game waiting for it, the session is the host's own, as before: the page
// "counts as loaded", says once that it is ready, and ends at once on CallbackUrlReached with the query the game started it with (every setting as it was).
//
// The session's state lives in the work buffer the game gives Initialize (GetWorkBufferSize, kept in the SDK, asks for 0xd0 bytes); the page's query, its
// messages and its exit in host state (a game shows one offline page at a time; the last Start's is the one answered).
#include "hle.h"
#include "front.h"
#include "nup_image.h"
#include "web_pages.h"
#include <pthread.h>
#include <stdatomic.h>
#include <string.h>

// ShowOfflineHtmlPageArg: a 0x2000-byte list of entries. u16 count at +0; from +8 each entry is {u16 kind, u16 size, u32 0} and size bytes of data
// (ShowOfflinePageArgDetail::SetDocumentPath writes kind 6, size 0xc00: the path with its query, NUL-terminated)
#define WEB_ARG_SIZE 0x2000
#define WEB_ARG_DOCUMENT_PATH 6
#define WEB_ARG_CALLBACK_URL 3    // the URL that ends the page, when it is not http://localhost/
#define WEB_ARG_FOOTER 0x19       // u8: 0 no footer under the page
#define WEB_ARG_BACKGROUND 0x18   // u32: 0 the page's own, else the game shows through it
// OfflineHtmlPageReturnValue: u64 exit reason at +0, the last URL at +8 (0x1000 bytes), its size at +0x1008 (the SDK's accessors read these)
#define WEB_RV_URL 8
#define WEB_RV_URL_MAX 0x1000
#define WEB_RV_URL_SIZE 0x1008
enum { WEB_EXIT_BACK = 2, WEB_EXIT_REQUESTED = 3, WEB_EXIT_CALLBACK_URL = 4 };
// What ShowOfflineHtmlPage returns for the same ends (Ni no Kuni: Wrath of the White Witch, SDK 9.3.1: main+0x7fd904 and main+0xbed50c read the URL on 3)
enum { WEB_PAGE_APPLET = 0, WEB_PAGE_BACK = 1, WEB_PAGE_LAST_URL = 3, WEB_PAGE_CLOSED = 4 };   // CLOSED: the page's window.close(), no URL
#define WEB_EXIT_CLOSED 5   // the launcher's word for it (WebNx.EXIT_WINDOW_CLOSED), a page's of ShowOfflineHtmlPage only
#define WEB_RETURN_URL "http://localhost/"
#define WEB_DOC_ROOT "html-document/"   // the HtmlDocument RomFS's folder of offline pages (a document path is relative to it)
#define WEB_MSG_MAX 0x2000              // one content message (the SDK's own limit is about this; longer ones are cut)
#define WEB_MSG_QUEUE 32
#define WEB_READY_NS (8ull * 1000000000ull)   // the page's first message, from the game's first empty poll for it: else the host's own session

typedef struct { uint32_t magic, started, ready, exit_requested; } web_session;   // in the work buffer
#define WEB_MAGIC 0x57454253u   // "SBEW"

// The launcher's page (front.h front_web): weak default, no page shown (Mac, iOS, the unit tests)
__attribute__((weak)) int front_web(int op, const char *a, const char *b) { (void)op; (void)a; (void)b; return -2; }

// The data of the first entry of `kind` in an argument list, NULL if there is none or the list is damaged; its size in *len
static const uint8_t *web_arg_find(const uint8_t *arg, unsigned kind, size_t *len) {
    if (!arg) return NULL;
    uint16_t n; memcpy(&n, arg, 2);
    size_t o = 8;
    for (unsigned i = 0; i < n; i++) {
        if (o + 8 > WEB_ARG_SIZE) return NULL;
        uint16_t k, sz; memcpy(&k, arg + o, 2); memcpy(&sz, arg + o + 2, 2);
        if (o + 8 + sz > WEB_ARG_SIZE) return NULL;
        if (k == kind) { if (len) *len = sz; return arg + o + 8; }
        o += 8 + sz;
    }
    return NULL;
}

// The kinds in an argument list, for the log: " <kind>:<size>" each, as many as fit
static void web_arg_kinds(const uint8_t *arg, char *out, size_t cap) {
    uint16_t n; memcpy(&n, arg, 2);
    size_t o = 8, w = 0;
    for (unsigned i = 0; i < n && o + 8 <= WEB_ARG_SIZE && w + 16 < cap; i++) {
        uint16_t k, sz; memcpy(&k, arg + o, 2); memcpy(&sz, arg + o + 2, 2);
        w += (size_t)snprintf(out + w, cap - w, " %x:%x", k, sz);
        o += 8 + (size_t)sz;
    }
}

// The URL the page "ends" on: WEB_RETURN_URL and the query of the document path (from '?', or none), at most cap - 1 characters; returns its length
static size_t web_return_url(const uint8_t *arg, char *out, size_t cap) {
    if (!cap) return 0;
    size_t len = 0; const uint8_t *p = web_arg_find(arg, WEB_ARG_DOCUMENT_PATH, &len);
    const char *q = NULL; size_t qn = 0;
    if (p) {
        size_t n = strnlen((const char *)p, len);
        const char *s = memchr(p, '?', n);
        if (s) { q = s; qn = n - (size_t)(s - (const char *)p); }
    }
    size_t base = strlen(WEB_RETURN_URL); if (base > cap - 1) base = cap - 1;
    memcpy(out, WEB_RETURN_URL, base);
    if (qn > cap - 1 - base) qn = cap - 1 - base;
    if (qn) memcpy(out + base, q, qn);
    out[base + qn] = 0;
    return base + qn;
}

static pthread_mutex_t g_web_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_web_cv = PTHREAD_COND_INITIALIZER;
static char g_web_url[WEB_RV_URL_MAX];
static _Alignas(16) uint8_t g_web_event[0x80];   // Start's exit event: bound once (on the guest thread of the first Start), signalled when a shown page ends
static pthread_once_t g_web_event_once = PTHREAD_ONCE_INIT;
static void web_bind_event(void) { hle_bind_system_event(g_web_event, 0); }
static romfs_img *g_web_img;   // the pages (the title's html/ folder), opened at the first Start that finds them; under g_web_lock
static int g_web_img_tried;
static char g_web_img_spec[1200];
// The launcher's page, under g_web_lock: live while it shows this session's page; failed once it said it cannot (the rest of the session is the host's own)
static struct {
    int live, failed, got, faked;   // faked: the host's own "ready" given after the page failed
    int page;                       // a page of ShowOfflineHtmlPage: its end is told as the launcher gives it
    char q[WEB_MSG_QUEUE][WEB_MSG_MAX]; int qh, qn;
    int exited; uint64_t reason; char url[WEB_RV_URL_MAX];
    uint64_t first_poll;
} g_web;
// A page shows over the game (Appear until it ends): hle_fpslock.c paces the game's presents meanwhile (web_page_shows)
static _Atomic int g_web_shows;
int hle_web_page_shows(void);
int hle_web_page_shows(void) { return atomic_load_explicit(&g_web_shows, memory_order_relaxed); }

// The pages for this game, under g_web_lock: DM_WEB_HTML (a .nup html spec, for a test), else the html/ folder of DM_ROMFS's package, else of program 0's
// (a multi-program application whose pages are the launcher's)
static romfs_img *web_pages(void) {
    if (g_web_img || g_web_img_tried) return g_web_img;
    g_web_img_tried = 1;
    char spec[1200], why[256], key[40]; const char *e = getenv("DM_WEB_HTML");
    snprintf(key, sizeof key, "DM_ROMFS_PROGRAM_%d", 0);   // as hle_fs.c names them
    const char *from[3] = { e && *e ? e : NULL, getenv("DM_ROMFS"), getenv(key) };
    for (int i = 0; i < 3; i++) {
        if (!from[i] || !*from[i]) continue;
        if (i == 0) snprintf(spec, sizeof spec, "%s", from[i]); else if (!web_html_spec(from[i], spec, sizeof spec)) continue;
        why[0] = 0; romfs_img *m = nup_image_open(spec, why, sizeof why);
        if (m) { g_web_img = m; snprintf(g_web_img_spec, sizeof g_web_img_spec, "%s", spec); LOG("web: offline pages from %s", spec); return m; }
        LOG("web: no offline pages in %s (%s)", spec, why);
    }
    // a game that needs them (offline_pages): the newest package that has pages, for an update without pages of its own beside its base
    char file[1100], sel[128];
    if (DM_GAME_OFFLINE_PAGES && from[1] && *from[1] && nup_split(from[1], file, sizeof file, sel, sizeof sel) && snprintf(spec, sizeof spec, "%s:html", file) < (int)sizeof spec) {
        why[0] = 0; romfs_img *m = nup_image_open(spec, why, sizeof why);
        if (m) { g_web_img = m; snprintf(g_web_img_spec, sizeof g_web_img_spec, "%s", spec); LOG("web: offline pages from %s", spec); return m; }
    }
    return NULL;
}
// The page's file of a document path (its query cut), under g_web_lock; -1 when the pages or the file are not there
static int64_t web_doc_entry(const char *doc, size_t n) {
    romfs_img *m = web_pages(); if (!m) return -1;
    char p[0xd00]; size_t L = strcspn(doc, "?#"); if (L > n) L = n;
    if (L + sizeof WEB_DOC_ROOT >= sizeof p) return -1;
    memcpy(p, WEB_DOC_ROOT, sizeof WEB_DOC_ROOT - 1); memcpy(p + sizeof WEB_DOC_ROOT - 1, doc, L); p[sizeof WEB_DOC_ROOT - 1 + L] = 0;
    if (!web_path_ok(p)) return -1;
    int64_t k = web_img_lookup(m, p);
    return k >= 0 && m->e[k].type ? k : -1;
}

// The launcher reads the page's files (rel: from html-document/, its query cut by the caller): a malloc'd copy and its size, NULL when it is not there. Any thread
__attribute__((visibility("default"))) uint8_t *nxhost_web_read(const char *rel, size_t *len);
uint8_t *nxhost_web_read(const char *rel, size_t *len) {
    char p[0x1000];
    if (!rel || strlen(rel) + sizeof WEB_DOC_ROOT > sizeof p) return NULL;
    snprintf(p, sizeof p, "%s%s", WEB_DOC_ROOT, rel);
    if (!web_path_ok(p)) return NULL;
    pthread_mutex_lock(&g_web_lock);
    romfs_img *m = web_pages(); uint8_t *out = m ? web_img_read(m, web_img_lookup(m, p), len) : NULL;
    pthread_mutex_unlock(&g_web_lock);
    return out;
}
// What the launcher's page did (any thread): kind 0 the page sent a message (data), 1 the page ended (reason: an OfflineExitReason, or 0 for "closed without a
// choice", answered as the host's own session would; data: its last URL), 2 the page cannot be shown (data: why)
__attribute__((visibility("default"))) void nxhost_web_event(int kind, int reason, const char *data);
void nxhost_web_event(int kind, int reason, const char *data) {
    pthread_mutex_lock(&g_web_lock);
    if (!g_web.live) { pthread_mutex_unlock(&g_web_lock); return; }   // a page of an earlier session
    if (kind == 0) {
        int at = (g_web.qh + g_web.qn) % WEB_MSG_QUEUE;
        if (g_web.qn == WEB_MSG_QUEUE) { g_web.qh = (g_web.qh + 1) % WEB_MSG_QUEUE; g_web.qn--; LOG("[RED] web: the game reads the page's messages too slowly: the oldest is dropped"); }
        snprintf(g_web.q[at], WEB_MSG_MAX, "%s", data ? data : ""); g_web.qn++; g_web.got++;
    } else if (kind == 1 && !g_web.exited) {
        g_web.exited = 1; atomic_store(&g_web_shows, 0);
        if (reason <= 0 && !g_web.page) { g_web.reason = WEB_EXIT_CALLBACK_URL; snprintf(g_web.url, sizeof g_web.url, "%s", g_web_url); }
        else { g_web.reason = (uint64_t)reason; snprintf(g_web.url, sizeof g_web.url, "%s", data ? data : ""); }
        LOG("web: the page ended (reason %llu) on '%s'", (unsigned long long)g_web.reason, g_web.url);
        hle_signal_bound_system_event(g_web_event);
    } else if (kind == 2 && !g_web.failed) {
        g_web.failed = 1; atomic_store(&g_web_shows, 0);
        LOG("[RED] web: the page cannot be shown (%s): the game carries on with its settings as they were", data ? data : "no reason given");
    }
    pthread_cond_broadcast(&g_web_cv);
    pthread_mutex_unlock(&g_web_lock);
}
// Ends this session's page, under g_web_lock: 1 when the launcher had one, which the caller then closes (front_web outside the lock: the launcher's page reads
// its files through nxhost_web_read, which takes it)
static int web_close_locked(void) {
    int was = g_web.live;
    memset(&g_web, 0, sizeof g_web); atomic_store(&g_web_shows, 0);
    return was;
}

static web_session *web_state(void *self) {
    web_session *s = self ? *(web_session **)self : NULL;
    return s && s->magic == WEB_MAGIC ? s : NULL;
}

HLE_FORCE("_ZN2nn3web17OfflineWebSession10InitializeEPvm", "offline web session: no web applet; the host keeps the session's state in the work buffer",
          void, h_webs_Init, void *self, void *buf, uint64_t size) {
    if (!self) return;
    *(void **)self = NULL;
    if (!buf || size < sizeof(web_session)) { LOG("web::OfflineWebSession::Initialize: work buffer %p of %llu bytes is too small", buf, (unsigned long long)size); return; }
    web_session *s = buf; memset(s, 0, sizeof *s); s->magic = WEB_MAGIC;
    *(void **)self = s;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession8FinalizeEv", "offline web session: the launcher's page closes", void, h_webs_Fini, void *self) {
    web_session *s = web_state(self); if (s) memset(s, 0, sizeof *s);
    if (self) *(void **)self = NULL;
    pthread_mutex_lock(&g_web_lock); int was = web_close_locked(); pthread_mutex_unlock(&g_web_lock);
    if (was) front_web(FRONT_WEB_CLOSE, NULL, NULL);
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession5StartEPPNS_2os15SystemEventTypeERKNS0_22ShowOfflineHtmlPageArgE",
          "offline web session: no web applet (the SDK reads the null applet proxy); the page goes to the launcher's WebView, hidden, when the title's pages are there, else it counts as loaded",
          Result, h_webs_Start, void *self, void **event, const uint8_t *arg) {
    web_session *s = web_state(self);
    if (!s) { LOG("web::OfflineWebSession::Start without Initialize"); return RES_FAIL; }
    pthread_once(&g_web_event_once, web_bind_event);
    hle_clear_system_event(g_web_event);   // the last page's end is not this one's
    if (event) *event = g_web_event;
    size_t len = 0; const uint8_t *path = web_arg_find(arg, WEB_ARG_DOCUMENT_PATH, &len);
    char doc[0xc01]; size_t dn = path ? strnlen((const char *)path, len) : 0; if (dn >= sizeof doc) dn = sizeof doc - 1;
    memcpy(doc, path ? (const char *)path : "", dn); doc[dn] = 0;
    pthread_mutex_lock(&g_web_lock);
    int was = web_close_locked();
    web_return_url(arg, g_web_url, sizeof g_web_url);
    int found = web_doc_entry(doc, dn) >= 0, pages = g_web_img != NULL, shown = 0;
    if (found) g_web.live = 1;   // before the launcher has it: its first events are this session's
    pthread_mutex_unlock(&g_web_lock);
    if (was) front_web(FRONT_WEB_CLOSE, NULL, NULL);
    if (found) {
        int r = front_web(FRONT_WEB_LOAD, doc, g_web_url);
        if (r == 1) shown = 1;
        else {
            pthread_mutex_lock(&g_web_lock); web_close_locked(); pthread_mutex_unlock(&g_web_lock);
            LOG("web::OfflineWebSession::Start '%s': the page is there, but %s", doc, r == -2 ? "this launcher shows no pages" : "the launcher refused it");
        }
    } else LOG("web::OfflineWebSession::Start '%s': the page is not among the game's files%s", doc, pages ? "" : " (a .nup made before the importer kept the pages has none: import the game again)");
    if (shown) LOG("web::OfflineWebSession::Start '%s': the launcher loads it, hidden", doc);
    else LOG("web::OfflineWebSession::Start '%s': no page shown here, it closes as soon as it is shown", doc);
    s->started = 1; s->ready = 1; s->exit_requested = 0;
    return RES_OK;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession6AppearEv", "offline web session: the launcher's page shows over the game (none: nothing to show)", void, h_webs_Appear, void *self) {
    (void)self;
    pthread_mutex_lock(&g_web_lock); int live = g_web.live && !g_web.failed; pthread_mutex_unlock(&g_web_lock);
    if (live && front_web(FRONT_WEB_APPEAR, NULL, NULL) == 1) {
        pthread_mutex_lock(&g_web_lock); if (g_web.live && !g_web.failed && !g_web.exited) atomic_store(&g_web_shows, 1); pthread_mutex_unlock(&g_web_lock);
        LOG("web::OfflineWebSession::Appear: the page shows");
        return;
    }
    LOG("web::OfflineWebSession::Appear: no page, it ends at once");
}
// The page's messages: the launcher's page's (nx.sendMessage), else one "ready" (Super Mario 3D All-Stars' ShowMenu waits for any message and does not read it)
HLE_FORCE("_ZN2nn3web17OfflineWebSession24TryReceiveContentMessageEPmPcm", "offline web session: the page's messages (the host's own page says once that it is ready)",
          unsigned, h_webs_Recv, void *self, uint64_t *size, char *buf, uint64_t cap) {
    web_session *s = web_state(self);
    if (!s || !s->started) return 0;
    char msg[WEB_MSG_MAX]; int have = 0;
    pthread_mutex_lock(&g_web_lock);
    if (g_web.live && !g_web.failed) {
        if (g_web.qn) { snprintf(msg, sizeof msg, "%s", g_web.q[g_web.qh]); g_web.qh = (g_web.qh + 1) % WEB_MSG_QUEUE; g_web.qn--; have = 1; s->ready = 0; }
        else if (!g_web.got) {   // the page has said nothing yet: it gets WEB_READY_NS from the game's first wait for it
            uint64_t t = now_ns();
            if (!g_web.first_poll) g_web.first_poll = t;
            else if (t - g_web.first_poll > WEB_READY_NS) { g_web.failed = 1; LOG("[RED] web: the page sent nothing in %llu s: the game carries on with its settings as they were", (unsigned long long)(WEB_READY_NS / 1000000000ull)); }
        }
    }
    if (!have) {   // the host's own page: one "ready" a session, or one after the launcher's page failed
        if (g_web.live && g_web.failed) { if (!g_web.faked) { g_web.faked = 1; have = 1; } }
        else if (!g_web.live && s->ready) have = 1;
        if (have) { s->ready = 0; snprintf(msg, sizeof msg, "ready"); }
    }
    pthread_mutex_unlock(&g_web_lock);
    if (!have) return 0;
    size_t n = strlen(msg); if (cap && n > cap - 1) n = cap - 1;
    if (buf && cap) { memcpy(buf, msg, n); buf[n] = 0; } else n = 0;
    if (size) *size = n;
    return 1;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession21TrySendContentMessageEPKcm", "offline web session: messages to the launcher's page (none: taken and dropped)",
          unsigned, h_webs_Send, void *self, const char *msg, uint64_t n) {
    if (!web_state(self)) return 0;
    pthread_mutex_lock(&g_web_lock); int live = g_web.live && !g_web.failed; pthread_mutex_unlock(&g_web_lock);
    if (live && msg) {
        char m[WEB_MSG_MAX]; size_t k = n < sizeof m - 1 ? (size_t)n : sizeof m - 1; k = strnlen(msg, k);
        memcpy(m, msg, k); m[k] = 0;
        front_web(FRONT_WEB_SEND, m, NULL);
    }
    return 1;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession11RequestExitEv", "offline web session: the page ends when waited for", void, h_webs_ReqExit, void *self) {
    web_session *s = web_state(self); if (s) s->exit_requested = 1;
    pthread_mutex_lock(&g_web_lock); int live = g_web.live && !g_web.failed; pthread_mutex_unlock(&g_web_lock);
    if (live) front_web(FRONT_WEB_EXIT, NULL, NULL);
}
HLE_FORCE("_ZNK2nn3web17OfflineWebSession16NeedsWaitForExitEv", "offline web session: a started page is waited for", unsigned, h_webs_Needs, const void *self) {
    web_session *s = web_state((void *)self); return s && s->started;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession11WaitForExitEPNS0_26OfflineHtmlPageReturnValueE",
          "offline web session: the launcher's page's end (its last URL as CallbackUrlReached), else at once on the query it was started with, or ExitRequested after RequestExit",
          Result, h_webs_Wait, void *self, uint8_t *rv) {
    web_session *s = web_state(self);
    int requested = s && s->exit_requested;
    if (s) { s->started = 0; s->ready = 0; s->exit_requested = 0; }
    uint64_t reason = requested ? WEB_EXIT_REQUESTED : WEB_EXIT_CALLBACK_URL; char url[WEB_RV_URL_MAX]; url[0] = 0;
    pthread_mutex_lock(&g_web_lock);
    if (g_web.live && !g_web.failed && !g_web.exited) {   // the player is in the page: the game waits, as on the console (a native wait: a stop of all threads does not wait it out)
        uint64_t t0 = now_ns();
        dm_thread_native_wait(1);
        while (g_web.live && !g_web.failed && !g_web.exited) {
            if (requested && now_ns() - t0 > 3000000000ull) break;   // RequestExit and the page never answered: ended here
            struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts); ts.tv_nsec += 100000000; if (ts.tv_nsec >= 1000000000) { ts.tv_sec++; ts.tv_nsec -= 1000000000; }
            pthread_cond_timedwait(&g_web_cv, &g_web_lock, &ts);
        }
        dm_thread_native_wait(0);
    }
    if (g_web.live && g_web.exited) { reason = g_web.reason; snprintf(url, sizeof url, "%s", g_web.url); }
    else if (!requested) snprintf(url, sizeof url, "%s", g_web_url);
    int was = web_close_locked();
    pthread_mutex_unlock(&g_web_lock);
    if (was) front_web(FRONT_WEB_CLOSE, NULL, NULL);
    if (!rv) return RES_OK;
    memcpy(rv, &reason, 8);
    uint64_t n = 0;
    if (url[0]) { n = strlen(url); memcpy(rv + WEB_RV_URL, url, n + 1); n++; } else rv[WEB_RV_URL] = 0;
    memcpy(rv + WEB_RV_URL_SIZE, &n, 8);
    LOG("web::OfflineWebSession::WaitForExit: ended (reason %llu) on '%s'", (unsigned long long)reason, url);
    return RES_OK;
}

// PEANUTS: a page the game waits for (nn::web::ShowOfflineHtmlPage, hle_offline.c), for a profile with offline_pages on: after igawa6/peanuts-native#3848 (murizada1), whose
// front end is the launcher's WebView of the sessions above. 1 when it was shown, with how it ended in rv; 0 when it could not be (no such page in the package, no
// WebView): the caller answers as for any other game. A page that breaks once shown ends as Back does
int hle_web_show_page(uint8_t *rv, const uint8_t *arg);
int hle_web_show_page(uint8_t *rv, const uint8_t *arg) {
    size_t len = 0; const uint8_t *path = web_arg_find(arg, WEB_ARG_DOCUMENT_PATH, &len);
    char doc[0xc01]; size_t dn = path ? strnlen((const char *)path, len) : 0; if (dn >= sizeof doc) dn = sizeof doc - 1;
    if (!dn) { LOG("web::ShowOfflineHtmlPage: no page in the argument"); return 0; }
    memcpy(doc, path, dn); doc[dn] = 0;
    uint32_t bg = 0; const uint8_t *b = web_arg_find(arg, WEB_ARG_BACKGROUND, &len); if (b && len >= 4) memcpy(&bg, b, 4);
    pthread_mutex_lock(&g_web_lock);
    int was = web_close_locked(), found = web_doc_entry(doc, dn) >= 0, pages = g_web_img != NULL;
    if (found) { g_web.live = 1; g_web.page = 1; }
    pthread_mutex_unlock(&g_web_lock);
    if (was) front_web(FRONT_WEB_CLOSE, NULL, NULL);
    static _Atomic int said;   // a game that does not take the answer asks again every frame (Assassin's Creed III's launcher)
    if (!found) { if (atomic_fetch_add(&said, 1) < 4) LOG("web::ShowOfflineHtmlPage '%s': the page is not among the game's files%s", doc, pages ? "" : " (a .nup made before the importer kept the pages has none: import the game again)"); return 0; }
    // how the game wants it, a line each (WebNx.says); what else it asked for goes to the log
    char cb[0x400], how[0x440], kinds[200]; cb[0] = 0; kinds[0] = 0;
    const uint8_t *c = web_arg_find(arg, WEB_ARG_CALLBACK_URL, &len); if (c) snprintf(cb, sizeof cb, "%.*s", (int)strnlen((const char *)c, len), (const char *)c);
    const uint8_t *f = web_arg_find(arg, WEB_ARG_FOOTER, &len); int nofooter = f && len && !*f;
    snprintf(how, sizeof how, "%s%s%s%s", bg ? "clear" : "", nofooter ? "\nnofooter" : "", cb[0] ? "\ncallback " : "", cb);
    web_arg_kinds(arg, kinds, sizeof kinds);
    LOG("web::ShowOfflineHtmlPage '%s': asked with%s; callback URL '%s'", doc, kinds, cb);
    int r = front_web(FRONT_WEB_PAGE, doc, how);
    uint32_t reason = WEB_PAGE_BACK; char url[WEB_RV_URL_MAX]; url[0] = 0; int shown = r == 1;
    if (shown) LOG("web::ShowOfflineHtmlPage '%s' (background %u): the launcher shows it", doc, bg);
    else LOG("web::ShowOfflineHtmlPage '%s': the page is there, but %s", doc, r == -2 ? "this launcher shows no pages" : "the launcher refused it");
    pthread_mutex_lock(&g_web_lock);
    if (shown) {
        if (!g_web.failed && !g_web.exited) atomic_store(&g_web_shows, 1);
        dm_thread_native_wait(1);   // the player is in the page: the game waits, as on the console
        while (g_web.live && !g_web.failed && !g_web.exited) pthread_cond_wait(&g_web_cv, &g_web_lock);
        dm_thread_native_wait(0);
        if (g_web.failed && !g_web.got) shown = 0;   // the launcher never had it up (its first message says it is)
        else if (g_web.exited && g_web.reason == WEB_EXIT_CALLBACK_URL) { reason = WEB_PAGE_LAST_URL; snprintf(url, sizeof url, "%s", g_web.url); }
        else if (g_web.exited && g_web.reason == WEB_EXIT_CLOSED) reason = WEB_PAGE_CLOSED;
        else if (g_web.exited && g_web.reason == 0) reason = WEB_PAGE_APPLET;
    }
    was = web_close_locked();
    pthread_mutex_unlock(&g_web_lock);
    if (was) front_web(FRONT_WEB_CLOSE, NULL, NULL);
    if (!shown) return 0;
    uint64_t n = strlen(url);
    memcpy(rv, &reason, 4); memcpy(rv + WEB_RV_URL, url, n + 1); if (n) n++;
    memcpy(rv + WEB_RV_URL_SIZE, &n, 8);
    LOG("web::ShowOfflineHtmlPage '%s': exit reason %u%s%s", doc, reason, url[0] ? ", " : "", url);
    return 1;
}
