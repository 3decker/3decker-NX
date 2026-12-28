// Tilt with buttons (DM_MOTION_TILT, the launcher's Game settings > Controls): L2 / R2 or the right stick of a controller roll its player's six-axis sensor, for a game that
// asks to tilt the console and a controller without a gyroscope. Pure C, no host state (tests/t_motion_tilt.c checks it on any machine); hle_hid.c steps it as the game reads.
// The samples are synthetic and go through motion_update as a real sensor's do, so acceleration, angular velocity, angle and direction agree with each other.
// The roll is about the level line that points away from the player, whatever way the sensor lay when it began (flat for a controller without motion, the phone's own pose for the
// phone's): a controller on a table rolls about its y axis, a picture held upright turns like a steering wheel. To the right is positive: the right side goes down, gravity then points to +x
#pragma once
#include "motion_fusion.h"

#define TILT_MAX_DEG 40.f     // fully pressed
#define TILT_RATE_DEG 150.f   // the fastest it turns, degrees a second: level to full in about 0.4 s
#define TILT_WN 16.f          // rad/s of the critically damped follower: no overshoot, back to level in about 0.5 s
#define TILT_DEAD 0.05f       // of a trigger's or the stick's travel
#define TILT_STEP_NS 5000000ull   // one sample, the console's own rate

typedef struct { motion_state st; float axis[3], g0[3], th, w; } motion_tilt;   // axis, g0: the roll's axis and gravity in the controller's frame at the start; th, w: the roll, rad and rad/s

// What a pair of triggers (0..1 each) or a stick (-1..1) asks for, -1 left .. 1 right
static inline float tilt_amount(float left, float right) {
    float v = right - left, a = fabsf(v);
    if (!(a > TILT_DEAD)) return 0;   // NaN too
    a = (a - TILT_DEAD) / (1 - TILT_DEAD); if (a > 1) a = 1;
    return v < 0 ? -a : a;
}
// Begins from the pose of the source in use (NULL: level)
static inline void tilt_begin(motion_tilt *t, const motion_state *from) {
    memset(t, 0, sizeof *t);
    if (from && from->primed) t->st = *from; else { motion_reset(&t->st); t->st.primed = 1; }
    // the line away from the player: the world's up x the controller's x axis, both seen in the controller's frame (up is R's third row, x is (1, 0, 0) there)
    const float *up = t->st.R[2]; float f[3] = {0, up[2], -up[1]}, n = sqrtf(f[1] * f[1] + f[2] * f[2]);
    if (n < 0.2f) {   // the x axis points nearly straight up or down: there is no left or right to roll to, start level instead
        motion_reset(&t->st); t->st.primed = 1; f[1] = 1; f[2] = 0; n = 1;
    }
    for (int i = 0; i < 3; i++) { t->axis[i] = f[i] / n; t->g0[i] = -t->st.R[2][i]; }
}
// One sample of TILT_STEP_NS toward amount (-1..1). Returns 0 once it is level again and nothing is asked for: the source goes back to what it was
static inline int tilt_step(motion_tilt *t, float amount) {
    static const motion_map id = {{0, 1, 2}, {1, 1, 1}, 1, 1};
    const float dt = TILT_STEP_NS / 1e9f, rad = (float)M_PI / 180, want = amount * TILT_MAX_DEG * rad, top = TILT_RATE_DEG * rad;
    if (amount == 0 && fabsf(t->th) < 0.05f * rad && fabsf(t->w) < 0.5f * rad) return 0;
    // critically damped, implicit in the damping, so it is stable at any step
    t->w = (t->w + TILT_WN * TILT_WN * (want - t->th) * dt) / (1 + 2 * TILT_WN * dt);
    if (t->w > top) t->w = top; else if (t->w < -top) t->w = -top;
    t->th += t->w * dt;
    // gravity in the controller's frame: the start's turned back by the roll (Rodrigues); the rate is about the same axis
    const float *u = t->axis, *g = t->g0; float c = cosf(t->th), s = sinf(t->th), d = (u[0] * g[0] + u[1] * g[1] + u[2] * g[2]) * (1 - c);
    float acc[3] = {g[0] * c - (u[1] * g[2] - u[2] * g[1]) * s + u[0] * d,
                    g[1] * c - (u[2] * g[0] - u[0] * g[2]) * s + u[1] * d,
                    g[2] * c - (u[0] * g[1] - u[1] * g[0]) * s + u[2] * d};
    float rot[3] = {u[0] * t->w, u[1] * t->w, u[2] * t->w};
    motion_update(&t->st, &id, acc, rot, dt, 0.5f);
    return 1;
}
