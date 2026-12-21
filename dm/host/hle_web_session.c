// nn::web::OfflineWebSession: an offline HTML page shown by the web applet while the game keeps running (SDK 9 and later), talking to the game with content messages.
// On Horizon Start launches the web applet through nn::applet::CreateLibraryApplet, which reads the applet proxy (am::GetSelfController()); the host has no proxy
// (oe initialization is a no-op), and the SDK read through the null pointer: SIGSEGV at nn::applet's GetLibraryAppletLaunchableEvent helper (sdk+0x140784 in Super
// Mario 3D All-Stars' Super Mario Sunshine, called by CreateLibraryApplet+0x30 from OfflineWebSession::Start+0x8c). The host has no browser either, so the whole
// session is taken over: it starts, says once that the page is ready, and when the game waits for it to end it ends at once, as if the player had closed the page
// without changing anything.
//
// Super Mario 3D All-Stars (Super Mario Sunshine, program 2; Hagi's StardustMenu) loads its pause menu this way in the background at boot
// ("launcher_pause_menu.htdocs/html/<language>/index.html?game=sunshine&camera_h=normal&camera_v=normal&fpcamera_h=…&fpcamera_v=…&pump_v=…", boot mode hidden). On the
// pause button ShowMenu polls TryReceiveContentMessage until the page answers, calls Appear, sends "appear" and waits for the exit: OfflineExitReason 2 is a
// "hard exit", the last URL http://localhost/return_to_launcher goes back to the All-Stars menu, any other URL goes back to the game, its query read as the
// menu's settings (key=value&…, "reverse" or anything else). The page's own last URL is not known here: the host answers CallbackUrlReached (4) with the
// query the game started the page with, so every setting stays as it was and the game carries on. While the page is loaded the game polls Start's exit event
// (TryWaitSystemEvent): it is a bound SystemEvent that never fires (a fired one makes the game tear the page down and load it again).
//
// The session's state lives in the work buffer the game gives Initialize (GetWorkBufferSize, kept in the SDK, asks for 0xd0 bytes); the page's query in one host
// buffer (a game shows one offline page at a time; the last Start's query is the one answered).
#include "hle.h"
#include <pthread.h>
#include <string.h>

// ShowOfflineHtmlPageArg: a 0x2000-byte list of entries. u16 count at +0; from +8 each entry is {u16 kind, u16 size, u32 0} and size bytes of data
// (ShowOfflinePageArgDetail::SetDocumentPath writes kind 6, size 0xc00: the path with its query, NUL-terminated)
#define WEB_ARG_SIZE 0x2000
#define WEB_ARG_DOCUMENT_PATH 6
// OfflineHtmlPageReturnValue: u64 exit reason at +0, the last URL at +8 (0x1000 bytes), its size at +0x1008 (the SDK's accessors read these)
#define WEB_RV_URL 8
#define WEB_RV_URL_MAX 0x1000
#define WEB_RV_URL_SIZE 0x1008
enum { WEB_EXIT_BACK = 2, WEB_EXIT_REQUESTED = 3, WEB_EXIT_CALLBACK_URL = 4 };
#define WEB_RETURN_URL "http://localhost/"

typedef struct { uint32_t magic, started, ready, exit_requested; } web_session;   // in the work buffer
#define WEB_MAGIC 0x57454253u   // "SBEW"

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
static char g_web_url[WEB_RV_URL_MAX];
static _Alignas(16) uint8_t g_web_event[0x80];   // Start's exit event: bound once (on the guest thread of the first Start), never signalled
static pthread_once_t g_web_event_once = PTHREAD_ONCE_INIT;
static void web_bind_event(void) { hle_bind_system_event(g_web_event, 0); }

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
HLE_FORCE("_ZN2nn3web17OfflineWebSession8FinalizeEv", "offline web session: nothing to close", void, h_webs_Fini, void *self) {
    web_session *s = web_state(self); if (s) memset(s, 0, sizeof *s);
    if (self) *(void **)self = NULL;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession5StartEPPNS_2os15SystemEventTypeERKNS0_22ShowOfflineHtmlPageArgE",
          "offline web session: no web applet (the SDK reads the null applet proxy); the page counts as loaded, its exit event never fires",
          Result, h_webs_Start, void *self, void **event, const uint8_t *arg) {
    web_session *s = web_state(self);
    if (!s) { LOG("web::OfflineWebSession::Start without Initialize"); return RES_FAIL; }
    pthread_once(&g_web_event_once, web_bind_event);
    if (event) *event = g_web_event;
    pthread_mutex_lock(&g_web_lock);
    web_return_url(arg, g_web_url, sizeof g_web_url);
    pthread_mutex_unlock(&g_web_lock);
    size_t len = 0; const uint8_t *path = web_arg_find(arg, WEB_ARG_DOCUMENT_PATH, &len);
    LOG("web::OfflineWebSession::Start '%.*s': no browser here, the page closes as soon as it is shown", path ? (int)strnlen((const char *)path, len) : 0, path ? (const char *)path : "");
    s->started = 1; s->ready = 1; s->exit_requested = 0;
    return RES_OK;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession6AppearEv", "offline web session: nothing to show", void, h_webs_Appear, void *self) {
    (void)self; LOG("web::OfflineWebSession::Appear: no browser, the page ends at once");
}
// The page's first message: on hardware the page sends one when it has loaded (Super Mario 3D All-Stars' ShowMenu waits for any message and does not read it)
HLE_FORCE("_ZN2nn3web17OfflineWebSession24TryReceiveContentMessageEPmPcm", "offline web session: the page says once that it is ready, then nothing",
          unsigned, h_webs_Recv, void *self, uint64_t *size, char *buf, uint64_t cap) {
    web_session *s = web_state(self);
    if (!s || !s->started || !s->ready) return 0;
    s->ready = 0;
    static const char msg[] = "ready";
    size_t n = sizeof msg - 1; if (cap && n > cap - 1) n = cap - 1;
    if (buf && cap) { memcpy(buf, msg, n); buf[n] = 0; } else n = 0;
    if (size) *size = n;
    return 1;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession21TrySendContentMessageEPKcm", "offline web session: messages to the page are taken and dropped",
          unsigned, h_webs_Send, void *self, const char *msg, uint64_t n) { (void)msg; (void)n; return web_state(self) != NULL; }
HLE_FORCE("_ZN2nn3web17OfflineWebSession11RequestExitEv", "offline web session: the page ends when waited for", void, h_webs_ReqExit, void *self) {
    web_session *s = web_state(self); if (s) s->exit_requested = 1;
}
HLE_FORCE("_ZNK2nn3web17OfflineWebSession16NeedsWaitForExitEv", "offline web session: a started page is waited for", unsigned, h_webs_Needs, const void *self) {
    web_session *s = web_state((void *)self); return s && s->started;
}
HLE_FORCE("_ZN2nn3web17OfflineWebSession11WaitForExitEPNS0_26OfflineHtmlPageReturnValueE",
          "offline web session: the page ends at once, on the query it was started with (CallbackUrlReached), or ExitRequested after RequestExit",
          Result, h_webs_Wait, void *self, uint8_t *rv) {
    web_session *s = web_state(self);
    int requested = s && s->exit_requested;
    if (s) { s->started = 0; s->ready = 0; s->exit_requested = 0; }
    if (!rv) return RES_OK;
    uint64_t reason = requested ? WEB_EXIT_REQUESTED : WEB_EXIT_CALLBACK_URL;
    memcpy(rv, &reason, 8);
    char *url = (char *)rv + WEB_RV_URL; uint64_t n = 0;
    if (requested) url[0] = 0;
    else {
        pthread_mutex_lock(&g_web_lock);
        n = strlen(g_web_url); memcpy(url, g_web_url, n + 1); n++;
        pthread_mutex_unlock(&g_web_lock);
        LOG("web::OfflineWebSession::WaitForExit: ended on '%s'", url);
    }
    memcpy(rv + WEB_RV_URL_SIZE, &n, 8);
    return RES_OK;
}
