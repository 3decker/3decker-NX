// Two separate Joy-Con as one player in the Android host (android/input_android.c), on the Mac: what the launcher's calls (GameActivity, JoyCons.java) become for the host.
// The NDK headers are stand-ins (android_stub), the host's side is recorded here; how the game sees a pair is t_hid.c's t_joy_pair
#define CLOCK_BOOTTIME CLOCK_MONOTONIC
#include "android/input_android.c"
#include "android/input_map.c"

static int checks, fails;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, msg); } } while (0)

static uint64_t pad_b[DM_PLAYERS]; static uint32_t players, pairs; static int left_n[DM_PLAYERS], right_n[DM_PLAYERS], cleared[DM_PLAYERS]; static uint64_t t_now = 1000000000ull;
uint64_t now_ns(void) { return t_now += 5000000; }
void dm_pad_set_player(int p, uint64_t b, int32_t lx, int32_t ly, int32_t rx, int32_t ry) { (void)lx; (void)ly; (void)rx; (void)ry; pad_b[p] = b; }
void dm_pad_players(uint32_t m) { players = m; }
void dm_pad_pairs(uint32_t m) { pairs = m; }
uint32_t dm_pad_usable(void) { return 0xff; }
void dm_pad_usable_callback(void (*f)(void)) { (void)f; }
void dm_pad_assign_callback(void (*f)(int, int, int)) { (void)f; }
void dm_motion_clear(int p) { cleared[p]++; }
void dm_motion_set(int p, const float a[3], const float w[3]) { (void)a; (void)w; left_n[p]++; }
void dm_motion_set_right(int p, const float a[3], const float w[3]) { (void)a; (void)w; right_n[p]++; }

// The phone's own sensors, the mouse, the keyboard and the picture's taps: no case here uses them
void dm_motion_set_accel(int p, const float a[3], const float w[3]) { (void)p; (void)a; (void)w; abort(); }
void dm_motion_set_switch_at(int p, const float a[3], const float w[3], uint64_t t) { (void)p; (void)a; (void)w; (void)t; abort(); }
void dm_motion_tilt(int p, float amount) { (void)p; if (amount) abort(); }   // back to level only
void dm_motion_sens(float f) { (void)f; abort(); }
void dm_mouse(float dx, float dy, unsigned b) { (void)dx; (void)dy; (void)b; abort(); }
int dm_mouse_wanted(void) { return 0; }
int dm_key(int code, int down, unsigned locks) { (void)code; (void)down; (void)locks; abort(); }
int dm_keyboard_wanted(void) { return 0; }
void dm_touch_tapped(void) { abort(); }
int g_swkbd_kind;
ALooper *ALooper_prepare(int o) { (void)o; abort(); } int ALooper_pollOnce(int ms, int *fd, int *ev, void **d) { (void)ms; (void)fd; (void)ev; (void)d; abort(); } void ALooper_wake(ALooper *l) { (void)l; abort(); }
ASensorManager *ASensorManager_getInstanceForPackage(const char *n) { (void)n; abort(); } const ASensor *ASensorManager_getDefaultSensor(ASensorManager *m, int t) { (void)m; (void)t; abort(); }
ASensorEventQueue *ASensorManager_createEventQueue(ASensorManager *m, ALooper *l, int i, void *c, void *d) { (void)m; (void)l; (void)i; (void)c; (void)d; abort(); }
int ASensorManager_destroyEventQueue(ASensorManager *m, ASensorEventQueue *q) { (void)m; (void)q; abort(); }
int ASensorEventQueue_registerSensor(ASensorEventQueue *q, const ASensor *s, int us, long long b) { (void)q; (void)s; (void)us; (void)b; abort(); }
int ASensorEventQueue_disableSensor(ASensorEventQueue *q, const ASensor *s) { (void)q; (void)s; abort(); }
ssize_t ASensorEventQueue_getEvents(ASensorEventQueue *q, ASensorEvent *e, size_t n) { (void)q; (void)e; (void)n; abort(); }

static _Atomic float shown[2 * DM_PLAYERS];
static void vibrate(void *ctx, int player, float intensity, float sharpness) { (void)ctx; (void)sharpness; atomic_store(&shown[player], intensity); }
static int settles(int i, int on) { for (int k = 0; k < 400; k++) { if ((atomic_load(&shown[i]) > 0) == on) return 1; usleep(5000); } return 0; }
static void motors(int p, float left, float right) {
    dm_haptic_state s = {.player = p, .motor = {{left, 160, left, 320}, {right, 160, right, 320}}}; rumble_sink(s);
}

// The host's side of nxhost_lifecycle: what is suspended, and a game that answers the exit request
static _Atomic int guest_susp, audio_susp, ran_in_exit, silent_in_exit; static int exit_section, exit_asked, exit_leaves;
void dm_guest_suspend(int on) { guest_susp = on; }
void dm_audio_suspend(int on) { audio_susp = on; }
void dm_gfx_suspend(int on) { (void)on; }
void crash_watch_hold(int on) { (void)on; }
void dm_focus_set(int f) { (void)f; }
void guest_clock_freeze_for(int why, int on) { (void)why; (void)on; }
void vka_pso_clean_exit(void) {} int vka_pso_save_wait(int ms) { (void)ms; return 1; } void vka_sup_report(void) {} void vka_atlas_report(void) {}
void dm_input_set(uint64_t b, int32_t lx, int32_t ly, int32_t rx, int32_t ry) { (void)b; (void)lx; (void)ly; (void)rx; (void)ry; }
void dm_touch_set(const dm_touch *t, int n) { (void)t; (void)n; }
// The game's side of message 4 (hle_oe.c, whose own test is t_oe): on a thread of its own it sees whether it runs and has sound, and leaves the section or stays in it
static void (*exit_done)(void); static pthread_t exit_thread;
static void *exit_game(void *p) {
    for (int k = 0; k < 400 && (guest_susp || !audio_susp); k++) usleep(5000);
    ran_in_exit = !guest_susp; silent_in_exit = audio_susp;
    if (exit_leaves) exit_done();
    return p;
}
int pn_oe_request_exit(void (*done)(void)) {
    if (!exit_section) return 0;
    exit_asked++; ran_in_exit = silent_in_exit = 0; exit_done = done;
    if (pthread_create(&exit_thread, NULL, exit_game, NULL)) abort();
    return 1;
}
static int exit_over; void crash_exit_over(void) { exit_over++; }

int main(void) {
    enum { LEAD = 7, OTHER = 9 };
    // The first Joy-Con is player 1, another controller player 2; the second Joy-Con joins the first
    CHECK(nxhost_input_device_added(LEAD, "Joy-Con (L/R)", 0) == 0 && nxhost_input_device_added(OTHER, "Pad", 0) == 1, "two players");
    CHECK(players == 3 && pairs == 0, "no pair yet");
    nxhost_input_key(LEAD, AK_BUTTON_L1, true); CHECK(pad_b[0] == DM_BTN_L, "one Joy-Con's button");
    nxhost_input_device_pair(LEAD, true);
    CHECK(players == 3 && pairs == 1, "player 1 is a pair, player 2 stays one controller"); CHECK(pad_b[0] == 0, "held buttons are let go when the second half joins");
    // Buttons of both halves arrive under one id
    nxhost_input_key(LEAD, AK_DPAD_LEFT, true); nxhost_input_key(LEAD, AK_BUTTON_R2, true); CHECK(pad_b[0] == (DM_BTN_LEFT | DM_BTN_ZR), "both halves' buttons together");
    CHECK(pad_b[1] == 0, "and none for player 2");
    // Motion: each half's sensor to its own hand
    const float acc[3] = {0, 0, 1}, gyro[3] = {0.5f, 0, 0};
    nxhost_input_motion_side(LEAD, 0, acc, gyro); CHECK(left_n[0] == 1 && right_n[0] == 0, "left half's motion");
    nxhost_input_motion_side(LEAD, 1, acc, gyro); CHECK(left_n[0] == 1 && right_n[0] == 1, "right half's motion");
    nxhost_input_motion(OTHER, acc, gyro); CHECK(left_n[1] == 1 && right_n[1] == 0, "another controller's motion is unchanged");
    // The pair follows its player number
    CHECK(nxhost_input_device_first(OTHER, "Pad") == 0 && pairs == 2, "the pair moves to player 2 with its device");
    CHECK(nxhost_input_device_first(LEAD, "Joy-Con (L/R)") == 0 && pairs == 1, "and back");
    // Rumble: one vibrator plays both motors, two play one each
    nxhost_rumble_callback(vibrate, NULL);
    motors(0, 0, 1); CHECK(settles(0, 1), "one vibrator: the right motor is felt on it"); CHECK(!settles(DM_PLAYERS, 1), "and nothing goes to the right half");
    nxhost_rumble_route(DM_PLAYERS, true);
    motors(0, 0, 1); CHECK(settles(DM_PLAYERS, 1) && settles(0, 0), "two vibrators: the right motor on the right one alone");
    motors(0, 1, 0); CHECK(settles(0, 1) && settles(DM_PLAYERS, 0), "the left motor on the left one alone");
    motors(1, 0, 1); CHECK(settles(1, 1) && !settles(DM_PLAYERS + 1, 1), "player 2's controller plays both motors as before");
    // One half leaves, then the other
    int before = cleared[0];
    nxhost_input_device_pair(LEAD, false); CHECK(players == 3 && pairs == 0 && pad_b[0] == 0 && cleared[0] > before, "one half left: still player 1, nothing held, motion starts again");
    nxhost_input_device_removed(LEAD); CHECK(players == 2 && pairs == 0, "the last half left");
    // Stop (nxhost_request_exit, then the background step): a game in an exit request section runs until it has left it or the time is over, without sound, and the step suspends it again;
    // any other stays as it is
    nxhost_lifecycle(1); CHECK(guest_susp && audio_susp, "in the background");
    CHECK(nxhost_request_exit(2000) == 0 && !exit_asked && guest_susp && audio_susp, "outside a section: not run again");
    nxhost_lifecycle(2); CHECK(!guest_susp && !audio_susp, "on the screen again, with sound");
    CHECK(nxhost_request_exit(2000) == 0 && !guest_susp && !audio_susp, "outside a section with the screen there: nothing changes");
    exit_section = 1;
    CHECK(nxhost_request_exit(300) == 2 && exit_asked == 1 && !exit_over, "with the screen there, a game that stays in its section: the wait ends with the time");
    pthread_join(exit_thread, NULL); CHECK(ran_in_exit && silent_in_exit, "it ran, silent");
    nxhost_lifecycle(1); nxhost_lifecycle(7); CHECK(guest_susp && audio_susp, "and the background step suspends it");
    exit_leaves = 1;
    CHECK(nxhost_request_exit(5000) == 1 && exit_asked == 2 && exit_over == 1, "from the background, a game that leaves its section: the wait ends with it");
    pthread_join(exit_thread, NULL); CHECK(ran_in_exit && silent_in_exit, "it ran, silent, while it was asked");
    nxhost_lifecycle(1); nxhost_lifecycle(7); CHECK(guest_susp && audio_susp, "and is suspended afterwards");
    printf("t_android_joypair: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
