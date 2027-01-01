// The launcher's side of t_web_session.c, for a page the game waits for (ShowOfflineHtmlPage)
enum { P_NONE, P_URL, P_BACK, P_APPLET, P_NO_VIEW, P_BREAKS, P_CLOSED };
extern int g_page;                       // how the page ends; P_NONE: no pages, as the host's own default
extern int g_shown, g_closed;            // the game's presents were paced while it was up; FRONT_WEB_CLOSE calls
extern char g_doc[0xc01], g_how[0x440];     // what FRONT_WEB_PAGE was given
