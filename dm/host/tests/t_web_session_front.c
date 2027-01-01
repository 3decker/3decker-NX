#include "../front.h"
#include "t_web_session_front.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

int g_page, g_shown, g_closed; char g_doc[0xc01], g_how[0x440];
void nxhost_web_event(int kind, int reason, const char *data);
int hle_web_page_shows(void);

static void *launcher(void *x) {   // from a thread of its own, as the WebView's
    (void)x; usleep(20000);
    if (g_page == P_NO_VIEW) { nxhost_web_event(2, 0, "no WebView"); return NULL; }
    nxhost_web_event(0, 0, "shown"); g_shown = hle_web_page_shows();
    if (g_page == P_URL) nxhost_web_event(1, 4, "http://localhost/?id=2");
    if (g_page == P_BACK) nxhost_web_event(1, 2, "");
    if (g_page == P_APPLET) nxhost_web_event(1, 0, "");
    if (g_page == P_CLOSED) nxhost_web_event(1, 5, "");
    if (g_page == P_BREAKS) nxhost_web_event(2, 0, "the renderer ended");
    return NULL;
}
int front_web(int op, const char *a, const char *b) {
    if (g_page == P_NONE) return -2;
    if (op == FRONT_WEB_CLOSE) { g_closed++; return 1; }
    assert(op == FRONT_WEB_PAGE);
    snprintf(g_doc, sizeof g_doc, "%s", a); snprintf(g_how, sizeof g_how, "%s", b);
    pthread_t t; assert(!pthread_create(&t, NULL, launcher, NULL)); pthread_detach(t);
    return 1;
}
