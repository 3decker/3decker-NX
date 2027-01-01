// Host service sessions (hle_sf.c) without a guest: a CMIF request on a served service (olsc:u; mnpp:app with its PID / Uid and input buffer) succeeds with zeroed output and no special header; the camera context of the Switch 2
// (nn::camera::sdk::CreateCameraContext) is a host session with no camera: Initialize's command 3 and Finalize's 4 succeed, 21 copies an event's read end to the client in the special header,
// and the device commands (QueryDeviceConnection's 29, any other) fail with 0x7c4, "no camera device" (Star Fox's camera module and its game code read it so; the earlier 0xdc4 read as "no camera support")
#include "../hle.h"
#undef HLE_FORCE
#define HLE_FORCE(mangled, why, ret, cname, ...) static ret cname(__VA_ARGS__)
#undef HLE_FORCE_BIG   // PEANUTS: the asm take-over does not link in the test
#define HLE_FORCE_BIG HLE_FORCE   // PEANUTS
#include "../hle_sf.c"
#include "../hle_irs.c"

static int checks, fails, events;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s (line %d)\n", msg, __LINE__); } } while (0)
Result dm_audren_serve(sf_req *r) { (void)r; return 0; } int dm_audren_served(void) { return 0; }   // PEANUTS: hle_sf.c's audio renderer service (hle_audren_svc.c), not served here
uint32_t hle_new_event(uint32_t *write_end) { events++; if (write_end) *write_end = 0x2000 + events; return 0x1000 + events; }

// 3DECKER-NX: an SDK 0 game's 36-bit buffers (sf_whole): what the host's memory has for each low address
static int sdk_major = 20, low36; int dm_guest_ptr4;
int dm_sdk_major(void) { return sdk_major; }
int dm_guest_low36(uint64_t a, uint64_t size, uint64_t *out) { low36++; if (a == 0xb8f45000 && size == 0x40) { *out = a | (uint64_t)1 << 38; return 1; } return a == 0xb0000000 ? 2 : 0; }
static sf_req seen_rq; static int seen_n;
static Result seen_serve(sf_req *r) { if (r->cmd == SF_CLOSE) return 0; seen_rq = *r; seen_n++; return 0; }

static const hle_shmem *shared;
uint32_t hle_new_shmem(const hle_shmem *m) { shared = m; return 0x3001; }

// A CMIF request for command cmd on a non-domain session (HIPC type 4, no special header, no descriptors): the data words from +8, "SFCI" at +0x10
static Result request(uint32_t h, uint32_t *m, unsigned cmd) {
    memset(m, 0xcc, 0x100);
    m[0] = 4; m[1] = 8;
    m[4] = 0x49434653; m[5] = 0; m[6] = cmd; m[7] = 0;
    return h_sf_Send(h, m, 0x100);
}
// The same on a domain session as the SDK's notif:a client sends it: the process ID in a special header when pid, one B descriptor (the buffer buf) when buf, the domain header for
// object 1 at the first 16-byte boundary after them, then "SFCI"
static Result domain_request(uint32_t h, uint32_t *m, unsigned cmd, int pid, void *buf, uint32_t size) {
    memset(m, 0xcc, 0x100);
    m[0] = 4 | (buf ? 1u << 24 : 0); m[1] = 16 | (pid ? 1u << 31 : 0);
    uint32_t *p = m + 2;
    if (pid) { *p++ = 1; *p++ = 0; *p++ = 0; }
    if (buf) { uint64_t a = (uint64_t)(uintptr_t)buf; *p++ = size; *p++ = (uint32_t)a; *p++ = (uint32_t)(a >> 32 & 0xf) << 28 | (uint32_t)(a >> 36 & 7) << 2; }
    size_t cm = ((size_t)((uint8_t *)p - (uint8_t *)m) + 15) & ~(size_t)15;
    uint32_t *d = (uint32_t *)((uint8_t *)m + cm);
    d[0] = 1 | 16u << 16; d[1] = 1; d[2] = d[3] = 0;   // domain header: send a message to object 1, 16 bytes of data
    d[4] = 0x49434653; d[5] = 0; d[6] = cmd; d[7] = 0;
    return h_sf_Send(h, m, 0x100);
}
// A service whose session is closed while it answers, as another thread of the game could
static uint32_t closing; static int closes, closed_late;
static Result closing_serve(sf_req *r) {
    if (r->cmd == SF_CLOSE) { closes++; return RES_OK; }
    uint32_t other = 0; h_sf_Close(closing);
    closed_late = !closes && sf_slot(closing) < 0 && h_sf_Connect(&other, "olsc:u") == RES_OK && SF_I(other) != SF_I(closing);
    h_sf_Close(other); return RES_OK;
}
int main(int argc, char **argv) {
    (void)argv; if (argc > 1) setenv("DM_HANDLE_GENERATIONS", "1", 1); else unsetenv("DM_HANDLE_GENERATIONS");
    uint32_t m[0x40], h = 0;
    CHECK(h_sf_Connect(&h, "olsc:u") == RES_OK && h, "olsc:u is served");
    CHECK(request(h, m, 0) == RES_OK, "olsc:u request");
    CHECK(!(m[1] >> 31) && m[4] == 0x4f434653 && m[6] == RES_OK, "olsc:u: success, no special header, SFCO at +0x10");
    CHECK(h_sf_Connect(&h, "chat:u") == 0xe15u, "a service the host does not serve is not registered");

    // mnpp:app (SNES – Nintendo Switch Online 6.0.0 aborted on 0xe15 when a game started): Initialize with a PID and a reserved u64, SubmitEvent with a Uid and an input buffer; no output
    uint32_t mn = 0, unserved = 0;
    CHECK(h_sf_Connect(&mn, "mnpp:app") == RES_OK && mn && mn != h, "mnpp:app is served");
    CHECK(h_sf_Connect(&unserved, "mnpp:sys") == 0xe15u && h_sf_Connect(&unserved, "mnpp:web") == 0xe15u, "other mnpp service names remain unserved");
    if (mn) {
        uint8_t empty[sizeof m - 0x20] = {0};
        memset(m, 0xcc, sizeof m);
        m[0] = 4; m[1] = 9 | 1u << 31;
        m[2] = 1; m[3] = 0x1234; m[4] = 0;   // special header: PID, no handles
        m[8] = 0x49434653; m[9] = 0; m[10] = 0; m[11] = 0;
        m[12] = m[13] = 0;
        CHECK(h_sf_Send(mn, m, sizeof m) == RES_OK, "mnpp:app Initialize with a PID and reserved u64");
        CHECK(m[0] == 0 && !(m[1] >> 31) && m[4] == 0x4f434653 && m[6] == RES_OK, "Initialize: success, no descriptors or handles");
        CHECK(!memcmp(m + 8, empty, sizeof empty), "Initialize returns no output data");
        uint8_t event[32], before[sizeof event];
        memset(event, 0xa5, sizeof event); memcpy(before, event, sizeof event);
        memset(m, 0xcc, sizeof m);
        uint64_t address = (uint64_t)(uintptr_t)event;
        m[0] = 4 | 1u << 20; m[1] = 11;   // one A descriptor; 3 alignment words + 4 CMIF words + 4 Uid words
        m[2] = sizeof event; m[3] = (uint32_t)address;
        m[4] = (uint32_t)(address >> 32 & 0xf) << 28 | (uint32_t)(address >> 36 & 0x7) << 2;
        m[8] = 0x49434653; m[9] = 0; m[10] = 1; m[11] = 0;
        m[12] = 1; m[13] = 2; m[14] = 3; m[15] = 4;
        CHECK(h_sf_Send(mn, m, sizeof m) == RES_OK, "mnpp:app SubmitEvent with a Uid and input buffer");
        CHECK(m[0] == 0 && !(m[1] >> 31) && m[4] == 0x4f434653 && m[6] == RES_OK, "SubmitEvent: success, no descriptors or handles");
        CHECK(!memcmp(m + 8, empty, sizeof empty), "SubmitEvent returns no output data");
        CHECK(!memcmp(event, before, sizeof event), "SubmitEvent leaves the input buffer untouched");
        h_sf_Close(mn);
    }

    // notif:a as nn::notification::ListAlarmSettings reaches it: connect, a domain, Initialize with the process ID, then List into the caller's array, which stays untouched
    uint32_t notif = 0, obj = 0; uint8_t alarms[8 * 0x40], before[sizeof alarms];
    memset(alarms, 0xa5, sizeof alarms); memcpy(before, alarms, sizeof alarms);
    CHECK(h_sf_Connect(&notif, "notif:a") == RES_OK && notif, "notif:a is served");
    CHECK(h_sf_ToDomain(&obj, notif) == RES_OK && obj == 1, "notif:a converts to a domain");
    CHECK(domain_request(notif, m, 1000, 1, NULL, 0) == RES_OK && m[8] == 0x4f434653 && m[10] == RES_OK, "notif:a Initialize with the process ID: success");
    CHECK(domain_request(notif, m, 520, 0, alarms, sizeof alarms) == RES_OK && m[8] == 0x4f434653 && m[10] == RES_OK, "notif:a ListAlarmSettings: success");
    CHECK(m[12] == 0, "no alarms listed");
    CHECK(!memcmp(alarms, before, sizeof alarms), "the caller's alarm array is not written");
    CHECK(domain_request(notif, m, 500, 0, alarms, 0x40) == RES_OK && m[10] == RES_OK && m[12] == 0, "notif:a RegisterAlarmSetting: success, ID 0");
    h_sf_Close(notif);
    // irs (L.A. Noire 1.2 links its own nn::irsensor client): the handheld camera's handle, and the status memory's handle copied to the client
    uint32_t irs = 0;
    CHECK(h_sf_Connect(&irs, "irs") == RES_OK && irs, "irs is served");
    CHECK(request(irs, m, 302) == RES_OK && m[4] == 0x4f434653 && m[6] == RES_OK && !(m[1] >> 31), "irs: activated");
    memset(m, 0, sizeof m);
    m[0] = 4; m[1] = 9; m[4] = 0x49434653; m[6] = 311; m[8] = 0x20;   // 3 alignment words + 4 CMIF words + the player's number, within 9 data words from +8
    CHECK(h_sf_Send(irs, m, sizeof m) == RES_OK && m[6] == RES_OK && m[8] == 8, "irs: the handheld camera's handle");
    CHECK(request(irs, m, 304) == RES_OK && m[6] == RES_OK && m[1] >> 31 && m[2] == 2 && m[3] == 0x3001 && shared && shared->size == 0x8000,
          "irs: the status memory's handle is copied to the client");
    CHECK(request(irs, m, 999) == RES_OK && m[6] == 0x1ba0au, "irs: an unknown command fails");
    h_sf_Close(irs);

    uint32_t cam = 0;
    CHECK(h_cam_Context(&cam) == RES_OK && cam, "the camera context is a host session");
    CHECK(request(cam, m, 3) == RES_OK && m[4] == 0x4f434653 && m[6] == RES_OK && !(m[1] >> 31), "initializing the camera library: success");
    CHECK(request(cam, m, 29) == RES_OK && m[6] == 0x7c4u && !(m[1] >> 31), "querying the device: 0x7c4, no camera device");
    CHECK(events == 0, "no event made for a failing command");
    CHECK(request(cam, m, 21) == RES_OK, "the camera's event");
    CHECK(m[1] >> 31 && (m[2] >> 1 & 15) == 1 && (m[2] & 1) == 0 && (m[2] >> 5 & 15) == 0, "special header: one copy handle, no process ID, no move handle");
    CHECK(m[3] == 0x1001 && events == 1, "the copied handle is the new event's read end");
    CHECK(m[4] == 0x4f434653 && m[6] == RES_OK, "SFCO stays at +0x10 after the special header and handle");
    CHECK((m[1] & 0x3ff) == (0x100 - 0x10) / 4, "the data words start after the handle");
    uint32_t dup = 0;
    CHECK(h_sf_Dup(&dup, cam) == RES_OK && dup && dup != cam, "a duplicate of the camera session");
    CHECK(request(dup, m, 5) == RES_OK && m[6] == 0x7c4u, "the duplicate answers as the camera");
    CHECK(request(dup, m, 4) == RES_OK && m[6] == RES_OK, "finalizing the camera library: success");
    h_sf_Close(dup); h_sf_Close(cam); h_sf_Close(h);
    // hid, for a call hle_hid.c does not take over: what sets something the host has no such thing for succeeds, anything else is an unknown command; "hidbus" is another service
    uint32_t hd = 0;
    CHECK(h_sf_Connect(&hd, "hidbus") == 0xe15u && h_sf_Connect(&hd, "hid") == RES_OK && hd, "hid is served, hidbus is not");
    CHECK(request(hd, m, 210) == RES_OK && m[4] == 0x4f434653 && m[6] == RES_OK && !(m[1] >> 31), "hid: EndPermitVibrationSession succeeds");
    CHECK(request(hd, m, 402) == RES_OK && m[6] == RES_OK && !m[8], "hid: no Pro Controller by cable");
    CHECK(request(hd, m, 0) == RES_OK && m[6] == 0x1ba0au && !(m[1] >> 31), "hid: no applet resource, and no handle with it");
    CHECK(request(hd, m, 999) == RES_OK && m[6] == 0x1ba0au, "hid: an unknown command fails");
    h_sf_Close(hd);
    // 3DECKER-NX: an SDK 0 game's request: an X, an A and a B buffer without the address bits from 36 up
    for (int k = 0; k < 6; k++) {   // 0 SDK 0; 1 a newer SDK; 2 a 32-bit game; 3 an unknown SDK; 4 a buffer in two places; 5 one in none
        uint32_t s = sf_new_session("audren:r", seen_serve), lo = k == 4 ? 0xb0000000 : k == 5 ? 0x1000 : 0xb8f45000;
        sdk_major = k == 1 ? 20 : k == 3 ? -1 : 0; dm_guest_ptr4 = k == 2; low36 = seen_n = 0;
        memset(m, 0, sizeof m);
        m[0] = 4 | 1u << 16 | 1u << 20 | 1u << 24; m[1] = 8;
        m[2] = 0x40u << 16; m[3] = 0xb8f45000;            // X
        m[4] = 0x40; m[5] = lo; m[6] = 0;                 // A
        m[7] = 0; m[8] = 0xb8f45000; m[9] = 0;            // B, empty: its address says nothing
        m[12] = 0x49434653; m[14] = 7;
        Result r = h_sf_Send(s, m, 0x100);
        uint64_t want = k ? lo : 0x40b8f45000ull;
        if (k < 4) CHECK(r == RES_OK && seen_n == 1 && seen_rq.cmd == 7 && seen_rq.a[0].addr == want && seen_rq.x[0].addr == want && seen_rq.b[0].addr == 0xb8f45000 && low36 == (k ? 0 : 2), "the buffers of an SDK 0 game are whole, any other's as they came");
        else CHECK(r == 0xe401u && !seen_n, "a buffer that is in two places or in none: refused, nothing read");
        h_sf_Close(s);
    }
    // DM_HANDLE_GENERATIONS: a closed session's number never reaches the next one, CloseHandle ends a session, and one closed during a request ends after it
    uint32_t g1 = 0, g2 = 0, g3 = 0;
    CHECK(h_sf_Connect(&g1, "olsc:u") == RES_OK && (g1 & 0x7fff) < SF_MAX, "a session"); h_sf_Close(g1);
    CHECK(h_sf_Connect(&g2, "caps:u") == RES_OK && (g2 == g1) == !handle_generations() && (g2 & 0x7fff) == (g1 & 0x7fff), "the next one in its slot");
    if (handle_generations()) {
        CHECK(request(g1, m, 0) == 0xe401u && h_sf_Dup(&g3, g1) == RES_FAIL, "a closed session takes no request and no duplicate");
        h_sf_Close(g1); CHECK(dm_sf_close_handle(g1) == -1 && request(g2, m, 0) == RES_OK, "a second close leaves the next session alone");
        CHECK(dm_sf_close_handle(g2) == 1 && request(g2, m, 0) == 0xe401u && dm_sf_close_handle(g2) == -1, "CloseHandle ends a session, once");
        CHECK(!dm_sf_close_handle(0x12340000) && !dm_sf_close_handle(0x1001) && !dm_sf_close_handle(SF_H0 + SF_MAX), "other numbers are not sessions");
        uint32_t s = sf_new_session("audren:r", closing_serve), t = 0; closing = s; closes = 0;
        CHECK(request(s, m, 7) == RES_OK && closes == 1, "closed by its own request: the service's objects go once, after the answer");
        CHECK(closed_late && sf_slot(s) < 0, "and not while the request is under way");
        CHECK(h_sf_Connect(&t, "olsc:u") == RES_OK && (t & 0x7fff) == (s & 0x7fff) && t != s, "then its slot is free"); h_sf_Close(t);
    } else { CHECK(request(g1, m, 0) == RES_OK && !dm_sf_close_handle(g1), "off: as before"); h_sf_Close(g2); }
    printf("t_sf: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
