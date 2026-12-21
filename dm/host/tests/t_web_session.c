// nn::web::OfflineWebSession taken over (hle_web_session.c): Super Mario 3D All-Stars' Super Mario Sunshine loads its pause menu as an offline page at boot and the SDK's
// Start crashed on the null applet proxy. Checked here: the argument list's document path is found, the page says once that it is ready, the exit event is handed out,
// WaitForExit ends on CallbackUrlReached with the start query (so every menu setting stays), RequestExit ends on ExitRequested with no URL, a damaged list gives no query.
#include "../hle_web_session.c"
#include <assert.h>
#include <stdio.h>

static int g_bound;
void hle_bind_system_event(void *g, int autoclear) { (void)g; assert(autoclear == 0); g_bound++; }

static int checks;
#define CHECK(c) do { assert(c); checks++; } while (0)

static void put_entry(uint8_t *arg, size_t *o, uint16_t kind, const void *data, uint16_t size) {
    memcpy(arg + *o, &kind, 2); memcpy(arg + *o + 2, &size, 2); memset(arg + *o + 4, 0, 4);
    memset(arg + *o + 8, 0, size); memcpy(arg + *o + 8, data, strlen(data) + 1 < size ? strlen(data) + 1 : size);
    *o += 8 + size; uint16_t n; memcpy(&n, arg, 2); n++; memcpy(arg, &n, 2);
}

int main(void) {
    static uint8_t arg[WEB_ARG_SIZE], rv[0x1010];
    const char *path = "launcher_pause_menu.htdocs/html/en-US/index.html?game=sunshine&camera_h=normal&camera_v=reverse&fpcamera_h=normal&fpcamera_v=normal&pump_v=normal";
    size_t o = 8;
    uint32_t kind1 = 1; put_entry(arg, &o, 1, &kind1, 4);   // document kind, as ShowOfflineHtmlPageArg's constructor writes it first
    uint64_t app = 0; put_entry(arg, &o, 7, &app, 8);
    put_entry(arg, &o, WEB_ARG_DOCUMENT_PATH, path, 0xc00);

    size_t len = 0; const uint8_t *p = web_arg_find(arg, WEB_ARG_DOCUMENT_PATH, &len);
    CHECK(p && len == 0xc00 && !strcmp((const char *)p, path));
    char url[WEB_RV_URL_MAX];
    web_return_url(arg, url, sizeof url);
    CHECK(!strcmp(url, "http://localhost/?game=sunshine&camera_h=normal&camera_v=reverse&fpcamera_h=normal&fpcamera_v=normal&pump_v=normal"));
    CHECK(web_return_url(arg, url, 10) == 9 && !strcmp(url, "http://lo"));   // cut to the buffer

    // the session as ShowMenu drives it
    _Alignas(16) uint8_t work[0xd0]; void *session = (void *)0x1;   // the constructor's null pointer comes first
    h_webs_Init(&session, work, sizeof work);
    CHECK(session == work);
    CHECK(!h_webs_Recv(&session, NULL, NULL, 0));   // nothing before Start
    void *ev = NULL;
    CHECK(h_webs_Start(&session, &ev, arg) == RES_OK);
    CHECK(ev == g_web_event && g_bound == 1);
    char msg[0x40]; uint64_t n = 99;
    CHECK(h_webs_Recv(&session, &n, msg, sizeof msg) && n == 5 && !strcmp(msg, "ready"));
    CHECK(!h_webs_Recv(&session, &n, msg, sizeof msg));   // once
    h_webs_Appear(&session);
    CHECK(!hle_web_page_shows());   // no page of the launcher's: the game's presents are not held to the page's pace
    CHECK(h_webs_Send(&session, "appear", 6));
    CHECK(h_webs_Needs(&session));
    memset(rv, 0xee, sizeof rv);
    CHECK(h_webs_Wait(&session, rv) == RES_OK);
    uint64_t reason, size; memcpy(&reason, rv, 8); memcpy(&size, rv + WEB_RV_URL_SIZE, 8);
    CHECK(reason == WEB_EXIT_CALLBACK_URL);
    CHECK(!strcmp((const char *)rv + WEB_RV_URL, "http://localhost/?game=sunshine&camera_h=normal&camera_v=reverse&fpcamera_h=normal&fpcamera_v=normal&pump_v=normal"));
    CHECK(size == strlen((const char *)rv + WEB_RV_URL) + 1);
    CHECK(!h_webs_Needs(&session));

    // reloaded, then torn down the way StardustMenu does (RequestExit, WaitForExit, Finalize)
    CHECK(h_webs_Start(&session, &ev, arg) == RES_OK && g_bound == 1);   // the event is bound once
    CHECK(h_webs_Needs(&session));
    h_webs_ReqExit(&session);
    CHECK(h_webs_Wait(&session, rv) == RES_OK);
    memcpy(&reason, rv, 8); memcpy(&size, rv + WEB_RV_URL_SIZE, 8);
    CHECK(reason == WEB_EXIT_REQUESTED && size == 0 && rv[WEB_RV_URL] == 0);
    h_webs_Fini(&session);
    CHECK(session == NULL);
    CHECK(h_webs_Start(&session, &ev, arg) == RES_FAIL);   // not initialized
    CHECK(!h_webs_Send(&session, "x", 1) && !h_webs_Needs(&session));

    // damaged lists: an entry running past the buffer, a count past the entries; no path, no query
    static uint8_t bad[WEB_ARG_SIZE];
    uint16_t c = 1, k = WEB_ARG_DOCUMENT_PATH, sz = 0xffff;
    memcpy(bad, &c, 2); memcpy(bad + 8, &k, 2); memcpy(bad + 10, &sz, 2);
    CHECK(!web_arg_find(bad, WEB_ARG_DOCUMENT_PATH, &len));
    web_return_url(bad, url, sizeof url); CHECK(!strcmp(url, "http://localhost/"));
    c = 0x7fff; memset(bad, 0, sizeof bad); memcpy(bad, &c, 2);
    CHECK(!web_arg_find(bad, WEB_ARG_DOCUMENT_PATH, &len));
    web_return_url(NULL, url, sizeof url); CHECK(!strcmp(url, "http://localhost/"));

    printf("t_web_session: %d checks passed\n", checks);
    return 0;
}
