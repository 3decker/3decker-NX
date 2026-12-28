// 3DECKER-NX: tilt with buttons (motion_tilt.h, input_map.h nxin_tilt_*): the samples against what the phone path gives for the same tilt done by hand, whether acceleration, angular
// velocity, angle and direction agree with each other, the way there and back, and what the game still gets of the controller. No host, no controller
#include "../android/input_map.c"
#include <stdio.h>

static int checks, fails;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s (line %d)\n", msg, __LINE__); } } while (0)
static int near(float a, float b, float eps) { return fabsf(a - b) <= eps; }
#define RAD ((float)M_PI / 180)

// A phone in landscape, its top to the left (ROTATION_90), tilted to the right by hand: upright, as a steering wheel, or lying flat. What its sensors say, in the phone's own axes
// (x to the right of the portrait screen: up in the picture; y to its top: left in the picture; z out of the screen), written from the physics and not from the code under test:
// the accelerometer shows where up is, the gyroscope the turn by the right-hand rule
static void phone_sample(int upright, float th, float rate, float acc[3], float gyro[3]) {
    float s = sinf(th) * 9.80665f, c = cosf(th) * 9.80665f;
    if (upright) { acc[0] = c; acc[1] = s; acc[2] = 0; gyro[0] = 0; gyro[1] = 0; gyro[2] = -rate; }   // clockwise as the player sees it: about the axis into the screen
    else { acc[0] = 0; acc[1] = s; acc[2] = c; gyro[0] = rate; gyro[1] = 0; gyro[2] = 0; }            // the right edge down: about the picture's up
}
static void like_the_phone(int upright, float amount) {
    motion_map id; motion_map_parse(&id, NULL);
    motion_state ph; motion_reset(&ph); motion_tilt t; float a[3], g[3], as[3], gs[3], was = 0;
    phone_sample(upright, 0, 0, a, g); nxin_motion_to_switch(1, a, g, as, gs); motion_update(&ph, &id, as, gs, 0, 0.5f);
    tilt_begin(&t, &ph);
    float worst = 0;
    for (int i = 0; i < 400; i++) {
        float want = i < 200 ? amount : 0;
        if (!tilt_step(&t, want)) break;
        phone_sample(upright, t.th, (t.th - was) / 0.005f, a, g); was = t.th;
        nxin_motion_to_switch(1, a, g, as, gs); motion_update(&ph, &id, as, gs, 0.005f, 0.5f);
        float A[3], G[3], N[3], D[9], a2[3], g2[3], n2[3], d2[9]; motion_fill(&t.st, A, G, N, D); motion_fill(&ph, a2, g2, n2, d2);
        for (int k = 0; k < 3; k++) { worst = fmaxf(worst, fabsf(A[k] - a2[k])); worst = fmaxf(worst, fabsf(G[k] - g2[k])); worst = fmaxf(worst, fabsf(N[k] - n2[k])); }
        for (int k = 0; k < 9; k++) worst = fmaxf(worst, fabsf(D[k] - d2[k]));
        if (i == 199) CHECK((amount > 0) == (A[0] > 0) && near(fabsf(A[0]), sinf(TILT_MAX_DEG * RAD), 2e-3f), "right: gravity to +x, left: to -x, as the phone's");
    }
    CHECK(worst < 2e-3f, upright ? "upright: every field as the phone's for the same tilt" : "flat: every field as the phone's for the same tilt");
}
static void consistent(void) {
    motion_tilt t; tilt_begin(&t, NULL);
    CHECK(!tilt_step(&t, 0), "nothing asked for: nothing runs");
    float top = 0, over = 0, turned = 0, worst = 0; int up = 0;
    for (int i = 0; i < 240; i++) {
        CHECK(tilt_step(&t, 1), "held");
        float a[3], g[3], n[3], d[9]; motion_fill(&t.st, a, g, n, d);
        turned += g[1] * 0.005f;
        // gravity is the world's down seen in the controller's frame: -(the z of each of its axes)
        for (int k = 0; k < 3; k++) worst = fmaxf(worst, fabsf(a[k] + d[3 * k + 2]));
        worst = fmaxf(worst, fabsf(n[1] - turned)); worst = fmaxf(worst, fabsf(a[0] - sinf(n[1] * 2 * (float)M_PI)));
        CHECK(near(g[0], 0, 1e-6f) && near(g[2], 0, 1e-6f), "one axis turns");
        top = fmaxf(top, g[1] * 360); over = fmaxf(over, n[1] * 360); if (!up && n[1] * 360 > 0.95f * TILT_MAX_DEG) up = i;
    }
    CHECK(worst < 2e-3f, "acceleration, angular velocity, angle and direction agree");
    CHECK(top <= TILT_RATE_DEG + 0.1f && over <= TILT_MAX_DEG + 0.1f, "not faster than the limit, not past the angle");
    CHECK(up > 40 && up < 100, "full tilt in 0.2 to 0.5 s");
    int n = 0; while (tilt_step(&t, 0) && n < 1000) n++;
    CHECK(n > 40 && n < 240 && near(t.st.acc[0], 0, 2e-3f) && near(t.st.acc[2], -1, 1e-4f) && near(t.st.angle[1], 0, 1e-3f), "let go: level again, the angle where it was");
    for (int i = 0; i < 300; i++) tilt_step(&t, 0.5f);
    CHECK(near(t.th, 0.5f * TILT_MAX_DEG * RAD, 1e-3f), "half pressed: half the angle");
    for (int i = 0; i < 300; i++) tilt_step(&t, -1);
    CHECK(near(t.st.acc[0], -sinf(TILT_MAX_DEG * RAD), 2e-3f), "straight to the other side");
    // a start on its side, the x axis up: no left or right there
    motion_state side; motion_reset(&side); motion_map id; motion_map_parse(&id, NULL);
    motion_update(&side, &id, (float[]){-1, 0, 0}, (float[]){0, 0, 0}, 0, 0.5f); tilt_begin(&t, &side);
    CHECK(tilt_step(&t, 1) && near(t.st.acc[2], -1, 1e-2f), "on its side: from level");
}
static void controls(void) {
    CHECK(tilt_amount(0, 0.04f) == 0 && tilt_amount(NAN, 0) == 0 && near(tilt_amount(0, 1), 1, 1e-6f) && near(tilt_amount(1, 0), -1, 1e-6f) && tilt_amount(1, 1) == 0, "amounts");
    nxin_pad p = {0}, rest; uint64_t b; int32_t lx, ly, rx, ry;
    // analog triggers: proportional, whatever key comes beside them; the game gets neither, the other buttons it does
    nxin_pad_axes(&p, (int[]){AA_GAS, AA_X}, (float[]){0.6f, 1}, 2); nxin_pad_key(&p, AK_BUTTON_A, 1, 0);
    CHECK(nxin_tilt_key(&p, AK_BUTTON_R2, 1) && !nxin_tilt_key(&p, AK_BUTTON_R1, 1), "the tilt takes L2 and R2 only");
    float v = nxin_tilt_triggers(&p, &rest); nxin_pad_out(&rest, 0.1f, &b, &lx, &ly, &rx, &ry);
    CHECK(near(v, (0.6f - TILT_DEAD) / (1 - TILT_DEAD), 1e-5f) && b == nxin_key_button(AK_BUTTON_A, 0) && lx == DM_STICK_MAX, "analog R2: right in proportion, no ZR, the rest as before");
    nxin_pad_axes(&p, (int[]){AA_GAS}, (float[]){0}, 1);
    CHECK(nxin_tilt_triggers(&p, &rest) == 0, "released axis, key still down: level");
    nxin_pad q = {0}; nxin_tilt_key(&q, AK_BUTTON_L2, 1);
    CHECK(nxin_tilt_triggers(&q, &rest) == -1, "a pad with keys alone: whole");
    rx = -DM_STICK_MAX; ry = 5000;
    CHECK(nxin_tilt_stick(&rx, &ry) == -1 && !rx && !ry, "the right stick: left, and at rest for the game");
}
int main(void) {
    for (int up = 0; up < 2; up++) { like_the_phone(up, 1); like_the_phone(up, -1); }
    consistent(); controls();
    printf("t_motion_tilt: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
