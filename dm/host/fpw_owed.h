// 3DECKER-NX: the whole 1/60 s steps a frame owes, for a game that runs a fixed step a frame (fpslocker_rows.h, the vsync_owed_u32 and rate_owed_f32 rows).
// Such a game keeps its speed only while the phone holds the frame rate cap: at a 60 cap and 45 fps it runs 45 steps a second, 75 % speed. Here the real time between presents is
// kept as a debt in 1/60 s, and the next frame gets the cap's steps plus the whole ones owed, never more than the row's most. Kept apart so a test can drive it with its own clock
// (tests/t_fpw_owed.c).
// The debt of whole steps, at least one a frame, with the time of an early frame held below zero (uneven frames would run the game fast otherwise), follows PokeZ-ARecomp
// (https://github.com/Hexveil404/PokeZ-ARecomp, runtime/hle/framepace.c), MIT, Copyright (c) 2026 Peiikai (NOTICE). Its finding too: a step longer than the game's own 30 fps one
// lets a hit pass through its target, so a row whose steps are one long step names 2 at most (30 fps), and only a game that runs several short ones may name 3
#ifndef DM_FPW_OWED_H
#define DM_FPW_OWED_H
#include <math.h>
#include <string.h>
#define FPW_OWED_GAP 0.25        // seconds: a longer frame is a pause or a load, its time is dropped (as fpw_step_filter_push)
#define FPW_OWED_LEAD 6.0        // steps: the most an early stretch is held back later (100 ms)
#define FPW_OWED_SLACK 0.01
#define FPW_OWED_LATE 2.5        // a waiting row: the leaking debt that says the cap is not held (over 3 % slow for good: under 58 fps at a 60 cap; 9 frames at 45 fps; no single hitch reaches it)
#define FPW_OWED_LEAK 80.0
#define FPW_OWED_SETTLE 3        // frames already on their way when the steps change
#define FPW_OWED_HOLD 240.0      // 4 s in 1/60 s: how long a waiting row stays at more steps before it tries fewer; doubled at each failed try
#define FPW_OWED_HOLD_MAX 1920.0
#define FPW_OWED_FULL 120        // frames at the most steps and still slow before the cost of the steps is measured
#define FPW_OWED_TRIAL 8
#define FPW_OWED_GAIN 1.10       // the speed the extra steps must bring
#define FPW_OWED_TRY 1800.0      // 30 s between two such measures; doubled
#define FPW_OWED_BACK 600.0      // 10 s without the extra steps when they bring nothing; doubled
#define FPW_OWED_MOST 7200.0
struct fpw_owed {
  int fps, n;                    // the cap and the steps of the frame now running; fps 0: nothing known yet
  double debt;
  // a waiting row (rate_owed_f32): the engine waits the step out itself
  int settle, probing;
  double since, hold, mean;
  // several short steps (vsync_owed_u32): what they cost
  int full, trial;
  double full_x, full_n, trial_x, next_try, try_gap, back, back_gap;
};
static inline int fpw_owed_reset(struct fpw_owed *s, int fps, int n) {
  memset(s, 0, sizeof *s);
  s->fps = fps; s->n = n;
  s->hold = FPW_OWED_HOLD; s->try_gap = FPW_OWED_TRY; s->back_gap = FPW_OWED_BACK;
  return n;
}
// waits 0: the count of 1/60 s steps the game runs one after the other. Extra ones cost CPU time but nothing waits for them, so the debt is really paid back.
// If the steps themselves are what makes the frame long, more of them only lower the frame rate: at the most steps and still slow, 8 frames at the cap's own steps are
// measured now and then, and the extra ones are left out for a while when they bring less than a tenth more speed
static inline int fpw_owed_count(struct fpw_owed *s, double x, int least, int most) {
  s->debt += x - s->n;
  if (s->debt < -FPW_OWED_LEAD) s->debt = -FPW_OWED_LEAD;
  double top = most - least + 0.999;
  int late = s->debt >= top;
  if (late) s->debt = top;       // what no frame can pay back is dropped: no burst of steps later
  if (s->next_try > 0) s->next_try -= x;
  if (s->back > 0) {
    s->back -= x; s->debt = 0;
    return s->n = least;
  }
  if (s->trial) {
    if (s->trial++ > FPW_OWED_SETTLE) s->trial_x += x;
    if (s->trial <= FPW_OWED_SETTLE + FPW_OWED_TRIAL) return s->n = least;
    double with = s->full_n / s->full_x, without = least * (double)FPW_OWED_TRIAL / s->trial_x;
    s->trial = s->full = 0; s->full_x = s->full_n = s->trial_x = s->debt = 0;
    if (with < without * FPW_OWED_GAIN) {
      s->back = s->back_gap; s->back_gap = fmin(s->back_gap * 2, FPW_OWED_MOST);
      return s->n = least;
    }
    s->next_try = s->try_gap; s->try_gap = fmin(s->try_gap * 2, FPW_OWED_MOST);
  } else if (late && s->n == most) {
    s->full++; s->full_x += x; s->full_n += s->n;
    if (s->full >= FPW_OWED_FULL && s->next_try <= 0) { s->trial = 1; return s->n = least; }
  } else { s->full = 0; s->full_x = s->full_n = 0; }
  int more = s->debt > 0 ? (int)floor(s->debt + FPW_OWED_SLACK) : 0;
  s->n = least + more > most ? most : least + more;
  return s->n;
}
// waits 1: one step of n/60 s, in a value the engine also waits by. A frame of two steps then lasts two vsyncs at least, so a debt can never be paid back, and one long frame would
// keep the game at 30 for good. So the count goes up when the cap is really not held, stays, and goes down to try again
static inline int fpw_owed_wait(struct fpw_owed *s, double x, int least, int most) {
  s->since += x;
  s->mean += (x - s->mean) / 16;
  if (s->settle > 0) { s->settle--; return s->n; }
  s->debt += fmax(-1, fmin(1, x - s->n));
  s->debt -= s->debt / FPW_OWED_LEAK;
  if (s->debt < -1) s->debt = -1;
  if (s->debt > FPW_OWED_LATE && s->n < most) {
    if (s->probing) s->hold = fmin(s->hold * 2, FPW_OWED_HOLD_MAX);
    s->n++; s->debt = 0; s->since = 0; s->mean = s->n; s->settle = FPW_OWED_SETTLE; s->probing = 0;
  } else if (s->n > least && s->since >= s->hold && s->mean < s->n + 0.1) {   // under 60 / n fps the fewer steps have no chance
    s->n--; s->debt = 1; s->since = 0; s->settle = FPW_OWED_SETTLE; s->probing = 1;
  } else if (s->n == least && s->since >= FPW_OWED_BACK) {
    s->hold = FPW_OWED_HOLD; s->probing = 0;
  }
  return s->n;
}
// The steps of the next frame. fps: the cap, one that divides 60. most: the row's. off: a time the cap's own steps stay (online play, a movie, a load without a limit).
// elapsed: the seconds since the present before
static inline int fpw_owed_next(struct fpw_owed *s, int fps, int most, int waits, int off, double elapsed) {
  int least = 60 / fps;
  if (most < least) most = least;
  if (off || s->fps != fps || !isfinite(elapsed) || elapsed <= 0 || elapsed > FPW_OWED_GAP)
    return fpw_owed_reset(s, fps, least);
  return waits ? fpw_owed_wait(s, elapsed * 60, least, most) : fpw_owed_count(s, elapsed * 60, least, most);
}
#endif
