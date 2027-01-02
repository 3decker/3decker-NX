// nn::audio AudioOut: the game (FMOD nx output layer) appends PCM buffers block by block; once played the system puts them back on the "released" queue and signals the event.
// Host: real audio output = CoreAudio AudioUnit (Mac DefaultOutput / iOS RemoteIO); silent sink = consumes buffers in real time (no sound, pacing matches the real device).
//       iOS defaults to real audio output (the product must have sound), tests that want silence set DM_AUDIO=0 explicitly; Mac defaults to the silent sink (replay / gate checks are silent), DM_AUDIO=1 for real audio output.
// The contents of AudioOut / AudioOutBuffer / AudioOutParameter are read and written only through the interfaces below; the host defines its own internal layout and only writes the front part of the structs (AudioOut: the SDK's own fields, au_info).
#include "hle.h"
#include "audio_gap.h"   // 3DECKER-NX: DM_AUDIO_GAPS
#if PLAT_APPLE
#include <AudioToolbox/AudioToolbox.h>
typedef AudioUnit au_t; typedef OSStatus au_status_t;
#else
#include <aaudio/AAudio.h>
#include "android/av_android.h"
#include "aa_demand.h"   // 3DECKER-NX: what an AAudio stream asks for ahead of time
typedef struct aa_out *au_t; typedef int32_t au_status_t;   // an AAudio stream per output (below), in the AudioUnit's place
#endif
#include <stdatomic.h>
#include <stddef.h>
#include <unistd.h>

enum { FMT_PCM16 = 2, STATE_STARTED = 0, STATE_STOPPED = 1, RATE = 48000, RATE_MIN = 8000, RATE_MAX = 96000, AO_MAXCH = 8 };   // AO_MAXCH: the most channels an AudioOut takes (the silent sink's scratch holds that many)
// Module 153's errors (SwitchBrew, Error codes)
#define AUD_RES(d) (153u | (uint32_t)(d) << 9)
#define AUD_NOT_FOUND AUD_RES(1)
#define AUD_BAD_RATE AUD_RES(3)
#define AUD_OUT_OF_RESOURCE AUD_RES(5)
#define AUD_NO_DEFAULT_IN AUD_RES(6)
#define AUD_ALREADY_OPEN AUD_RES(9)
#define AUD_BAD_CHANNELS AUD_RES(10)
#define AUD_BAD_FORMAT AUD_RES(515)
enum { BK_NONE, BK_AU, BK_NULL };   // what is consuming an output's queue right now (aout.backend)

// nn::audio::AudioOutBuffer as the SDK lays it out (next, data, buffer size, data size, tag; 40 bytes): the accessors the host does not take over read it at these offsets.
// GetAudioOutBufferBufferSize loads +0x10; when the host kept its own order there, that was the data size, and a resampler told "2047 of 2048 frames free" wrote nothing
typedef struct { void *next, *ptr; uint64_t cap, size; void *tag; } gbuf;
_Static_assert(sizeof(gbuf) == 40 && offsetof(gbuf, ptr) == 8 && offsetof(gbuf, cap) == 0x10 && offsetof(gbuf, size) == 0x18, "nn::audio::AudioOutBuffer");
#define QMAX 64
#define RELMAX QMAX                    // Released max = number of in-flight buffers (the game must take a buffer back before it can append again), same limit as pending
typedef struct { uint64_t calls, count, qsum, underruns, zero_bytes; uint32_t fmin, fmax; uint32_t most, ring; int burst; } audio_stats;   // 3DECKER-NX: most (aa_demand.h), ring, burst
typedef struct {
    pthread_mutex_t m;
    void *event;                       // Guest SystemEvent: signaled whenever a buffer is released
    int ch, rate;                      // rate: the sample rate the game opened with (48 kHz unless it asked for another); the device side converts
    _Atomic uint64_t played;           // sample frames taken from the game's buffers (GetAudioOutPlayedSampleCount)
    _Atomic int state;
    _Atomic uint32_t vol;              // SetAudioOutVolume gain as float bits (1.0 at open), applied to the samples as they are pulled
    _Atomic uint32_t fade;             // frames the next change of vol takes (SetOutputStreamGain), written before it
    uint32_t vol_to, fade_left; float vol_now;   // the output side's own: the vol it is heading for, the frames left, where it is
    gbuf *q[QMAX]; _Atomic uint32_t q_head, q_tail;       // Pending: written by the game side, read by the output side
    gbuf *rel[RELMAX]; _Atomic uint32_t rel_head, rel_tail; // Released: written by the output side, read by the game side
    uint64_t pos;                      // Bytes already played of the current block
    au_t au;
    int backend;                       // BK_*: the running consumer. Start, Stop and the background suspend change it only under g_aos_lock and act on it rather than re-deriving it from state and g_suspended
    pthread_t null_th; _Atomic int null_run;
    plat_sem_t *notify_sem;
    pthread_t notify_th; _Atomic int notify_run, notify_pending, notify_armed;
    plat_sem_t *rel_sem;               // Host outputs only (dm_pcmout_open): signaled for each release, so the in-process audio renderer blocks instead of polling (dm_pcmout_wait)
    int id;                            // open sequence number (#N in the log; tells simultaneous outputs apart, e.g. Engage's Wwise and Unity's built-in FMOD)
    int nlog;                          // Start / Stop / Close lines logged so far (at most 32 per output)
    _Atomic uint64_t under_n, under_b; // underruns: times the pending queue was empty when the callback needed data / zero-filled bytes
    uint64_t st_calls, st_count, st_qsum, st_u0, st_ub0; uint32_t st_fmin, st_fmax;   // callback-owned accumulators
    audio_stats st_report; _Atomic int st_pending; // one snapshot, consumed by the watchdog or Close under g_aos_lock
    _Atomic uint64_t cb_n;             // device callbacks of this output (the watchdog's evidence that the device still plays it)
    uint64_t wd_n, wd_t;               // watchdog: callback count last seen and when it last moved (under g_aos_lock)
    int stalled, retry_ms; uint64_t retry_at;   // the device stopped calling back (or would not start): the silent sink stands in and the watchdog retries the AudioUnit at retry_at, backing off
    int host_out;                      // the in-process audio renderer's output (dm_pcmout_open): no feeder ring by default (aa_open)
} aout;

// Registry of open outputs: suspended / resumed all at once by the front-end lifecycle (going to background).
// g_aos_lock also serializes every backend change (Start / Stop / suspend / resume). Start used to mark the output started and pick its backend outside it: a suspend in between
// started a silent sink, then Start started a second one over the same single-consumer queues (or the AudioUnit beside it); a Stop racing a suspend joined a sink that never existed
#define AOMAX 8
static aout *g_aos[AOMAX];
static bool g_opening[AOMAX];   // 3DECKER-NX: from asterwake 00049707 (GPL-3.0): a place taken by an open that is still setting up outside the lock
static pthread_mutex_t g_aos_lock = PTHREAD_MUTEX_INITIALIZER;
static int g_suspended;
// The app's volume (DM_AUDIO_VOLUME, 0 to 100 % at the start; nxhost_audio_volume live from the in-game panel): a gain on every output, the audio renderer's too, after the
// output's own volume. Bit 32 marks it set; until a live change the first read takes the start value
static _Atomic uint64_t g_app_vol;
static float app_vol_clamp(float g) { return g > 0.f ? (g < 1.f ? g : 1.f) : 0.f; }
static uint32_t app_vol_bits(void) {
    uint64_t cur = atomic_load_explicit(&g_app_vol, memory_order_acquire);
    if (cur >> 32) return (uint32_t)cur;
    const char *e = getenv("DM_AUDIO_VOLUME");
    float g = e && *e ? app_vol_clamp(atoi(e) / 100.f) : 1.f; uint32_t b; memcpy(&b, &g, 4);
    return atomic_compare_exchange_strong_explicit(&g_app_vol, &cur, 1ull << 32 | b, memory_order_acq_rel, memory_order_acquire) ? b : (uint32_t)cur;
}
void dm_audio_set_volume(float gain) {
    float g = app_vol_clamp(gain); uint32_t b; memcpy(&b, &g, 4);
    atomic_store_explicit(&g_app_vol, 1ull << 32 | b, memory_order_release);
}
// An output that failed to open, is closed already or was never opened: NULL, and the call answers as one that plays nothing (it ended the game)
static void au_unknown(const char *what, const void *g) { static _Atomic int said; if (atomic_fetch_add(&said, 1) < 8) LOG("[RED] audio: %s %p is not open: the call does nothing", what, g); }
static aout *ao(const void *g) { aout *a = objmap_get(g); if (!a) au_unknown("AudioOut", g); return a; }
// the call site as "module+offset"; "host" when the host itself calls (in-process audio renderer)
static const char *site(void *lr, char *buf, size_t n) {
    module_t *m = lr ? module_of(lr) : NULL;
    if (m) snprintf(buf, n, "%s+%#llx", m->name, (unsigned long long)((uint8_t *)lr - m->base)); else snprintf(buf, n, "host");
    return buf;
}
// Start / Stop / Close: at most 32 lines per output; middleware calls them only at init, suspend and resume, more means it keeps toggling
static void au_note(aout *a, const char *what, void *lr) {
    char b[64];
    if (a->nlog < 32) { a->nlog++; LOGQ(audio, "audio #%d %s (call site %s)%s", a->id, what, site(lr, b, sizeof b), a->nlog == 32 ? "; not logged from here on" : ""); }
}

static void au_dry(aout *a, uint64_t bytes) {   // a callback with nothing (more) to play
    atomic_fetch_add(&a->under_n, 1); atomic_fetch_add(&a->under_b, bytes);
    ag_hit(a->host_out ? AG_DRY : AG_DRY2); ag_add(AG_DRYFRAMES, bytes / (2u * (uint64_t)a->ch));
}
static void notify_release(aout *a) {
    atomic_store_explicit(&a->notify_pending, 1, memory_order_release);
    if (atomic_exchange_explicit(&a->notify_armed, 1, memory_order_acq_rel) == 0)
        plat_sem_signal(a->notify_sem);
}

void dm_host_helper_qos(plat_qos_t q);   // hle_thread.c: under DM_QOS_MAP a helper thread sets its own class instead of inheriting its creator's
static void *event_notify(void *p) {
    aout *a = p; dm_host_helper_qos(PLAT_QOS_USER_INTERACTIVE);   // the game's audio thread waits on the release event it signals
    for (;;) {
        plat_sem_wait_ns(a->notify_sem, -1);
        if (atomic_exchange_explicit(&a->notify_pending, 0, memory_order_acq_rel) && a->event)
            hle_signal_system_event(a->event);
        // Acquire a producer that saw the old armed=1, so the pending recheck
        // cannot miss its release. Otherwise the producer or our re-arm posts.
        // A release-only store permits pending=1/armed=0 with both sides asleep.
        atomic_exchange_explicit(&a->notify_armed, 0, memory_order_acq_rel);
        if (!atomic_load_explicit(&a->notify_run, memory_order_acquire)) break;
        if (atomic_load_explicit(&a->notify_pending, memory_order_acquire) &&
            atomic_exchange_explicit(&a->notify_armed, 1, memory_order_acq_rel) == 0)
            plat_sem_signal(a->notify_sem);
    }
    return NULL;
}

// Take n bytes from the pending queue and hand them to the output side; once a whole block has played, move it to released and notify the ordinary thread.
static uint64_t pull_x(aout *a, uint8_t *dst, uint64_t n, int pad) {   // pad 0 (the feeder thread, aa_feeder) takes what is queued, counts and pads nothing, and returns the bytes it took; pad 1 is the callback's
    int released = 0;
    int16_t *s16 = (int16_t *)dst; const uint64_t n0 = n; uint64_t took = 0;
    uint32_t qh = atomic_load_explicit(&a->q_head, memory_order_relaxed);
    while (n) {
        uint32_t qt = atomic_load_explicit(&a->q_tail, memory_order_acquire);
        if (qh == qt || atomic_load_explicit(&a->state, memory_order_acquire) != STATE_STARTED) {
            if (!pad) break;
            if (qh == qt && atomic_load_explicit(&a->state, memory_order_acquire) == STATE_STARTED) au_dry(a, n);
            memset(dst, 0, n); break; }
        gbuf *b = a->q[qh & (QMAX - 1)];
        uint64_t k = b->size - a->pos; if (k > n) k = n;
        memcpy(dst, (uint8_t *)b->ptr + a->pos, k);
        dst += k; n -= k; a->pos += k; took += k;
        if (a->pos >= b->size) {
            uint32_t rw = atomic_load_explicit(&a->rel_tail, memory_order_relaxed);
            uint32_t rr = atomic_load_explicit(&a->rel_head, memory_order_acquire);
            if (rw - rr == RELMAX) die("AudioOut released queue overflow");
            a->rel[rw & (RELMAX - 1)] = b;
            atomic_store_explicit(&a->rel_tail, rw + 1, memory_order_release);
            qh++;
            atomic_store_explicit(&a->q_head, qh, memory_order_release);
            a->pos = 0; released = 1;
        }
    }
    atomic_fetch_add_explicit(&a->played, took / (2 * (uint64_t)a->ch), memory_order_relaxed);
    uint64_t ns = (n0 - (pad ? 0 : n)) / 2;   // the samples taken (all n0 when padded)
    uint32_t vb = atomic_load_explicit(&a->vol, memory_order_acquire), mb = app_vol_bits();
    if (vb != a->vol_to) { a->vol_to = vb; a->fade_left = atomic_exchange_explicit(&a->fade, 0, memory_order_relaxed); if (!a->fade_left) memcpy(&a->vol_now, &vb, 4); }
    if (a->fade_left) {
        float v, m; memcpy(&v, &vb, 4); memcpy(&m, &mb, 4);
        for (uint64_t i = 0; i + (uint64_t)a->ch <= ns; i += (uint64_t)a->ch) {
            if (a->fade_left) a->vol_now += (v - a->vol_now) / (float)a->fade_left--;
            for (int c = 0; c < a->ch; c++) { float x = s16[i + c] * a->vol_now * m; s16[i + c] = (int16_t)(x > 32767.f ? 32767.f : x < -32768.f ? -32768.f : x); }
        }
    } else if (vb != 0x3f800000u || mb != 0x3f800000u) {   // the output's volume (SetAudioOutVolume), as the audout session applies it to the PCM16 it plays, times the app's; saturating
        float v, m; memcpy(&v, &vb, 4); memcpy(&m, &mb, 4); v *= m;
        for (uint64_t i = 0; i < ns; i++) { float x = s16[i] * v; s16[i] = (int16_t)(x > 32767.f ? 32767.f : x < -32768.f ? -32768.f : x); }
    }
    if (released) {
        if (a->event) notify_release(a);   // the notify thread only signals the guest's event: outputs without one (the host's renderer output, games that poll) need no wake-up
        if (a->rel_sem) plat_sem_signal(a->rel_sem);
    }
    return pad ? n0 : n0 - n;
}

// A six-channel output (front-left front-right center LFE back-left back-right) goes to the device as stereo, downmixed here with the audio renderer's default Q15 coefficients (hle_audren.c):
// Core Audio's own 6 → 2 mapping keeps only the front pair, so voices on the center (Luigi's Mansion 3) and the back channels were silent. The queue still takes all six guest channels,
// in blocks through a stack buffer (no allocation in the real-time callback)
static void pull(aout *a, uint8_t *dst, uint64_t n) { pull_x(a, dst, n, 1); }
static int device_channels(const aout *a) { return a->ch == 6 ? 2 : a->ch; }
static uint64_t pull_device_x(aout *a, uint8_t *dst, uint64_t bytes, int pad) {   // pad as pull_x; returns the device bytes made (whole frames)
    if (a->ch != 6) return pull_x(a, dst, bytes, pad);
    enum { BLOCK = 128, CF = 32768, CC = 23167, CL = 8224, CB = 23167 };
    int16_t scratch[BLOCK * 6], *out = (int16_t *)dst;
    uint64_t frames = bytes / (2 * sizeof *out), done = 0;
    while (frames) {
        uint64_t n = frames < BLOCK ? frames : BLOCK;
        uint64_t got = pull_x(a, (uint8_t *)scratch, n * 6 * sizeof *scratch, pad) / (6 * sizeof *scratch);   // frames taken
        const int short_ = got < n; n = got;   // fewer than asked: nothing more is queued (pad 0), these are the last frames made
        for (uint64_t i = 0; i < n; i++) {
            const int16_t *p = scratch + 6 * i;
            int64_t c = (int64_t)p[2] * CC + (int64_t)p[3] * CL;
            int64_t l = ((int64_t)p[0] * CF + c + (int64_t)p[4] * CB) >> 15;
            int64_t r = ((int64_t)p[1] * CF + c + (int64_t)p[5] * CB) >> 15;
            *out++ = (int16_t)(l > 32767 ? 32767 : l < -32768 ? -32768 : l);
            *out++ = (int16_t)(r > 32767 ? 32767 : r < -32768 ? -32768 : r);
        }
        frames -= n; done += n;
        if (short_) break;
    }
    return done * 2 * sizeof *out;
}
static void pull_device(aout *a, uint8_t *dst, uint64_t bytes) { pull_device_x(a, dst, bytes, 1); }

static _Atomic uint64_t g_render_calls;   // Cumulative sound card callbacks (lifecycle verification: must keep growing after resume)
uint64_t dm_audio_render_calls(void) { return atomic_load_explicit(&g_render_calls, memory_order_relaxed); }
#if PLAT_APPLE
static OSStatus au_render(void *ctx, AudioUnitRenderActionFlags *f, const AudioTimeStamp *ts, UInt32 bus, UInt32 frames, AudioBufferList *bl) {
    (void)f; (void)ts; (void)bus; (void)frames;
    aout *a = ctx;
    atomic_fetch_add_explicit(&g_render_calls, 1, memory_order_relaxed); atomic_fetch_add_explicit(&a->cb_n, 1, memory_order_relaxed);
    {
        // At each 2000-callback checkpoint publish a snapshot for the watchdog: LOG takes a stdio lock and must never run here or in the release-event notifier.
        // A busy logger leaves its mailbox full; keep accumulating then, rather than waiting, overwriting its snapshot or losing counts.
        uint32_t qd = atomic_load(&a->q_tail) - atomic_load(&a->q_head);
        if (!a->st_calls || frames < a->st_fmin) a->st_fmin = frames; if (frames > a->st_fmax) a->st_fmax = frames; a->st_qsum += qd;
        a->st_count++;
        if (++a->st_calls % 2000 == 0 && !atomic_load_explicit(&a->st_pending, memory_order_acquire)) {
            uint64_t un = atomic_load(&a->under_n), ubb = atomic_load(&a->under_b);
            a->st_report = (audio_stats){a->st_calls, a->st_count, a->st_qsum, un - a->st_u0, ubb - a->st_ub0, a->st_fmin, a->st_fmax};
            atomic_store_explicit(&a->st_pending, 1, memory_order_release);
            a->st_fmin = ~0u; a->st_fmax = 0; a->st_qsum = a->st_count = 0; a->st_u0 = un; a->st_ub0 = ubb;
        } }
    pull_device(a, bl->mBuffers[0].mData, bl->mBuffers[0].mDataByteSize);
    { static int mute = -1; if (mute < 0) { const char *e = getenv("DM_AUDIO_MUTE"); mute = e && atoi(e); }   // diagnostic: the whole real-output path (AudioUnit callback pacing, background take-over) but with the output silenced (lifecycle tests on the Mac without noise)
      if (mute) memset(bl->mBuffers[0].mData, 0, bl->mBuffers[0].mDataByteSize); }
    return noErr;
}
#if !TARGET_OS_IPHONE
// Mac DefaultOutput's default 512 device frames can exceed the PCM a game has queued, producing zero-filled gaps.
// Request about 5 ms of device frames, as front_ios.m asks of the iOS audio session; reapply on device or output-rate changes within the supported range.
// DM_DBG_AU_FRAMES=N asks N frames instead (1024 = the iOS default, which reproduces the crackling)
static void au_buffer(AudioUnit au, const char *why) {
    AudioDeviceID device = kAudioObjectUnknown; UInt32 sz = sizeof device;
    if (AudioUnitGetProperty(au, kAudioOutputUnitProperty_CurrentDevice, kAudioUnitScope_Global, 0, &device, &sz) || device == kAudioObjectUnknown) return;
    AudioStreamBasicDescription df; sz = sizeof df;
    OSStatus st = AudioUnitGetProperty(au, kAudioUnitProperty_StreamFormat, kAudioUnitScope_Output, 0, &df, &sz);
    if (st || !(df.mSampleRate > 0)) { LOG("[RED] audio device buffer: cannot read the output sample rate (status %d)", (int)st); return; }
    const char *e = getenv("DM_DBG_AU_FRAMES");
    UInt32 fr = e ? (UInt32)atoi(e) : (UInt32)(df.mSampleRate / 200 + 0.5);
    AudioValueRange range; sz = sizeof range;
    if (!e && !AudioUnitGetProperty(au, kAudioDevicePropertyBufferFrameSizeRange, kAudioUnitScope_Global, 0, &range, &sz)) {
        if (fr < range.mMinimum) fr = (UInt32)range.mMinimum;
        if (fr > range.mMaximum) fr = (UInt32)range.mMaximum;
    }
    // Changing the buffer can itself notify the stream-format listener. Do not write an unchanged value again.
    UInt32 actual = 0; sz = sizeof actual;
    st = AudioUnitGetProperty(au, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &actual, &sz);
    if (st || actual != fr) st = AudioUnitSetProperty(au, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &fr, sizeof fr);
    if (!st) { sz = sizeof actual; st = AudioUnitGetProperty(au, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &actual, &sz); }
    LOG("%saudio device buffer: %u frames at %.0f Hz%s (requested %u, status %d)", st ? "[RED] " : "", actual, df.mSampleRate, why ? why : "", fr, (int)st);
}
static void au_device_changed(void *ctx, AudioUnit au, AudioUnitPropertyID id, AudioUnitScope scope, AudioUnitElement el) {
    (void)ctx;
    if (el == 0 && ((id == kAudioOutputUnitProperty_CurrentDevice && scope == kAudioUnitScope_Global) ||
                   (id == kAudioUnitProperty_StreamFormat && scope == kAudioUnitScope_Output)))
        au_buffer(au, ", after output changed");
}
#endif
static void au_dispose(au_t au) {
#if !TARGET_OS_IPHONE
    // Disposal clears CurrentDevice and notifies listeners. Remove them before the unit tears down its device.
    AudioUnitRemovePropertyListenerWithUserData(au, kAudioOutputUnitProperty_CurrentDevice, au_device_changed, NULL);
    AudioUnitRemovePropertyListenerWithUserData(au, kAudioUnitProperty_StreamFormat, au_device_changed, NULL);
#endif
    AudioUnitUninitialize(au); AudioComponentInstanceDispose(au);
}
static OSStatus au_create(aout *a) {
    AudioComponentDescription d = {.componentType = kAudioUnitType_Output,
#if TARGET_OS_IPHONE
                                   .componentSubType = kAudioUnitSubType_RemoteIO,
#else
                                   .componentSubType = kAudioUnitSubType_DefaultOutput,
#endif
                                   .componentManufacturer = kAudioUnitManufacturer_Apple};
    AudioComponent c = AudioComponentFindNext(NULL, &d);
    a->au = NULL; if (!c || AudioComponentInstanceNew(c, &a->au)) { a->au = NULL; return -1; }
    unsigned ch = (unsigned)device_channels(a);
    AudioStreamBasicDescription f = {.mSampleRate = a->rate, .mFormatID = kAudioFormatLinearPCM,
                                     .mFormatFlags = kLinearPCMFormatFlagIsSignedInteger | kLinearPCMFormatFlagIsPacked,
                                     .mBytesPerPacket = 2u * ch, .mFramesPerPacket = 1, .mBytesPerFrame = 2u * ch,
                                     .mChannelsPerFrame = ch, .mBitsPerChannel = 16};
    AURenderCallbackStruct cb = {au_render, a};
#if !TARGET_OS_IPHONE
    const AudioUnitPropertyID props[] = {kAudioOutputUnitProperty_CurrentDevice, kAudioUnitProperty_StreamFormat};
    for (unsigned i = 0; i < sizeof props / sizeof *props; i++) {
        OSStatus st = AudioUnitAddPropertyListener(a->au, props[i], au_device_changed, NULL);
        if (st) LOG("[RED] audio: cannot listen for output property %u (status %d)", (unsigned)props[i], (int)st);
    }
    au_buffer(a->au, NULL);
#endif
    OSStatus st = AudioUnitSetProperty(a->au, kAudioUnitProperty_StreamFormat, kAudioUnitScope_Input, 0, &f, sizeof f);
    if (!st) st = AudioUnitSetProperty(a->au, kAudioUnitProperty_SetRenderCallback, kAudioUnitScope_Input, 0, &cb, sizeof cb);
    if (!st) st = AudioUnitInitialize(a->au);
    if (st) { au_dispose(a->au); a->au = NULL; }
    return st;
}
static au_status_t au_start(au_t au) { return AudioOutputUnitStart(au); }
static void au_stop(au_t au) { AudioOutputUnitStop(au); }
static void aa_drop(au_t au) { (void)au; }   // AAudio only
static void au_teardown(au_t au) { AudioUnitUninitialize(au); AudioComponentInstanceDispose(au); }   // after a media services reset: the listeners went with the old session
#else
// AAudio: one low-latency stream per output, PCM16 at 48 kHz with the output's device channels (a six-channel output is downmixed by pull_device, as on Apple), whose data callback
// pulls exactly the frames it is asked for, as au_render does. The buffer is two bursts, at least 5 ms (the Mac's request; DM_DBG_AU_FRAMES=N asks N frames). A device that will
// not open at 48 kHz gets a stream at its own rate and the linear resampler of av_android.h. A stream that is disconnected (headphones out, a Bluetooth route change) stops calling
// back: the watchdog's silent sink takes over, and the next start opens a new stream on the current route; nxhost_audio_route_changed (dm_audio_reset) does it at once
// A stream that is not low latency calls back for a whole burst at once (960 frames, 20 ms on a Snapdragon 8 Gen 2 phone), and a game that keeps about three small blocks queued (Octopath Traveler 0's
// six-channel output: 2.9 blocks of 5 ms) has less than that queued at the callback: 2,500 underruns per 2,000 callbacks at a steady 60 fps, 11 % of the stream zero-padded, while the game's
// other, two-channel output (blocks of 21 ms) had none. A feeder thread takes the game's blocks at the pace the sound card plays them, 1.5 ms looks, into a ring of downmixed frames holding
// one burst and 5 ms (aa_feeder); the callback plays from the ring, so it comes up short only when the game itself has nothing queued. A low-latency stream (a burst under 6 ms) is left
// as it was, and DM_AUDIO_FEED=0 / 1 turns the ring off / on for any stream (docs/reference/audio.md)
// 3DECKER-NX: from a burst of 6 ms (was 10): a vivo phone asks for 384 frames (8 ms) in one call on a low-latency stream, more than the two small blocks some games keep queued:
// 1,484 underruns per 2,000 callbacks at a steady 60 fps (INAZUMA ELEVEN: Victory Road, #997; Demon Slayer 2, #969). The bursts of 96 to 256 frames of the other phones stay without it
enum { FEED_RING = 8192, FEED_MIN_BURST = 288, FEED_CHUNK = 240, FEED_MAXCH = 8 };
// 3DECKER-NX: want: the ring's size the callback measured (aa_demand.h), for the watchdog to give (aa_feed_grow); fon: 0 the callback takes the game's blocks, 1 from the ring,
// 2 a ring made while the stream plays: the next callback takes blocks one last time and sets 1, and only then the feeder starts (one consumer of the queue at a time)
struct aa_out { AAudioStream *s; aout *a; int rate, ch; nx_rs rs; int16_t *scratch; uint32_t scratch_frames; _Atomic int lost, error; int use_mixer;
                int16_t *ring; _Atomic uint32_t target; _Atomic uint32_t rh, rt; pthread_t ft; _Atomic int frun; _Atomic int fon;   // the ring, in frames of 48 kHz at the device's channels
                aa_demand dem; _Atomic uint32_t want; int32_t burst;
                int32_t kdev, kburst; uint32_t keep; };   // 3DECKER-NX: aa_drop: the device, burst and ring size of the stream it closed, for the next one on the same device
// One look: moves what the ring lacks from the game's blocks, and returns how long to sleep, us (3DECKER-NX: a function of its own for the host test)
static useconds_t aa_feed_step(struct aa_out *o, useconds_t look) {
    aout *a = o->a; int16_t tmp[FEED_CHUNK * FEED_MAXCH];
    uint32_t rt = atomic_load_explicit(&o->rt, memory_order_relaxed), rh = atomic_load_explicit(&o->rh, memory_order_acquire), fill = rt - rh;
    const uint32_t target = atomic_load_explicit(&o->target, memory_order_relaxed);
    if (fill < target) {
        uint32_t n = target - fill; if (n > FEED_CHUNK) n = FEED_CHUNK;
        n = (uint32_t)(pull_device_x(a, (uint8_t *)tmp, (uint64_t)n * 2 * o->ch, 0) / (2u * o->ch));   // what the game has queued, no silence
        if (!n) return look;
        for (uint32_t i = 0; i < n; i++) memcpy(o->ring + (size_t)((rt + i) & (FEED_RING - 1)) * o->ch, tmp + (size_t)i * o->ch, 2u * o->ch);
        atomic_store_explicit(&o->rt, rt + n, memory_order_release);
        if (fill + n < target) return 500;   // the queue gave less than asked: look again soon
    }
    return look;
}
static void *aa_feeder(void *p) {
    struct aa_out *o = p;
    dm_host_helper_qos(PLAT_QOS_USER_INTERACTIVE);
    const useconds_t look = 1500;
    while (atomic_load_explicit(&o->frun, memory_order_acquire) && atomic_load_explicit(&o->fon, memory_order_acquire) != 1) usleep(500);   // 3DECKER-NX: the callback still takes the blocks
    while (atomic_load_explicit(&o->frun, memory_order_acquire)) usleep(aa_feed_step(o, look));
    return NULL;
}
static void aa_feed_start(struct aa_out *o) {
    if (!o->ring || atomic_load(&o->fon)) return;
    atomic_store(&o->rh, 0); atomic_store(&o->rt, 0); atomic_store(&o->frun, 1);
    if (pthread_create(&o->ft, NULL, aa_feeder, o)) { atomic_store(&o->frun, 0); return; }
    atomic_store(&o->fon, 1);
    for (int i = 0; i < 30 && atomic_load(&o->rt) < o->target; i++) usleep(1000);   // the ring is full, or the game has nothing queued, when the stream starts
}
static void aa_feed_stop(struct aa_out *o) {
    if (!atomic_load(&o->fon)) return;
    atomic_store(&o->frun, 0); pthread_join(o->ft, NULL); atomic_store(&o->fon, 0);
}
// 3DECKER-NX: a ring as large as the callback measured, while the stream plays (the watchdog, under g_aos_lock, the stream started): a larger one from the next look, or the first.
// The old size, or -1 when there is nothing to do. DM_AUDIO_FEED_AUTO=0, or DM_AUDIO_FEED=0: never
static int feed_auto(void) {
    static int on = -1;
    if (on < 0) { const char *f = getenv("DM_AUDIO_FEED"), *e = getenv("DM_AUDIO_FEED_AUTO"); on = (!f || atoi(f)) && (!e || atoi(e)); }
    return on;
}
static int aa_feed_grow(struct aa_out *o) {
    uint32_t want = atomic_exchange(&o->want, 0), had = atomic_load(&o->fon) ? atomic_load(&o->target) : 0;
    if (want <= had || o->ch > FEED_MAXCH || (!o->ring && !(o->ring = malloc((size_t)FEED_RING * 2 * o->ch)))) return -1;
    atomic_store(&o->target, want);
    if (had) return (int)had;
    atomic_store(&o->rh, 0); atomic_store(&o->rt, 0); atomic_store(&o->frun, 1);
    if (pthread_create(&o->ft, NULL, aa_feeder, o)) { atomic_store(&o->frun, 0); return -1; }
    atomic_store_explicit(&o->fon, 2, memory_order_release);
    return 0;
}
// What the callback plays: frames of the ring, then silence, counted as an underrun as pull() counts one
static void aa_take(struct aa_out *o, uint8_t *dst, uint64_t frames) {
    aout *a = o->a;
    const int fon = atomic_load_explicit(&o->fon, memory_order_acquire);
    if (fon != 1) { pull_device(a, dst, frames * 2 * o->ch); if (fon == 2) { int two = 2; atomic_compare_exchange_strong(&o->fon, &two, 1); } return; }   // 3DECKER-NX: 2, the last time (only from 2: a stop meanwhile set 0, and a 1 over it would leave a ring nobody fills)
    uint32_t rh = atomic_load_explicit(&o->rh, memory_order_relaxed), rt = atomic_load_explicit(&o->rt, memory_order_acquire), n = rt - rh;
    if (n > frames) n = (uint32_t)frames;
    for (uint32_t i = 0; i < n; i++) memcpy(dst + (size_t)i * 2 * o->ch, o->ring + (size_t)((rh + i) & (FEED_RING - 1)) * o->ch, 2u * o->ch);
    atomic_store_explicit(&o->rh, rh + n, memory_order_release);
    if (n < frames) {
        memset(dst + (size_t)n * 2 * o->ch, 0, (size_t)(frames - n) * 2 * o->ch);
        if (atomic_load_explicit(&a->state, memory_order_acquire) == STATE_STARTED) au_dry(a, (frames - n) * 2 * (uint64_t)a->ch);
    }
}
static aaudio_data_callback_result_t aa_render(AAudioStream *s, void *ctx, void *data, int32_t frames) {
    (void)s; struct aa_out *o = ctx; aout *a = o->a;
    atomic_fetch_add_explicit(&g_render_calls, 1, memory_order_relaxed); atomic_fetch_add_explicit(&a->cb_n, 1, memory_order_relaxed);
    {   // the watchdog's snapshot, as au_render keeps it
        uint32_t qd = atomic_load(&a->q_tail) - atomic_load(&a->q_head), fr = (uint32_t)frames;
        if (!a->st_calls || fr < a->st_fmin) a->st_fmin = fr; if (fr > a->st_fmax) a->st_fmax = fr; a->st_qsum += qd;
        a->st_count++;
        if (++a->st_calls % 2000 == 0 && !atomic_load_explicit(&a->st_pending, memory_order_acquire)) {
            uint64_t un = atomic_load(&a->under_n), ubb = atomic_load(&a->under_b);
            a->st_report = (audio_stats){a->st_calls, a->st_count, a->st_qsum, un - a->st_u0, ubb - a->st_ub0, a->st_fmin, a->st_fmax, aad_most(&o->dem), atomic_load(&o->fon) ? atomic_load(&o->target) : 0, o->burst};
            atomic_store_explicit(&a->st_pending, 1, memory_order_release);
            a->st_fmin = ~0u; a->st_fmax = 0; a->st_qsum = a->st_count = 0; a->st_u0 = un; a->st_ub0 = ubb;
        } }
    uint64_t fb = 2u * (uint64_t)o->ch; const uint64_t ub0 = atomic_load_explicit(&a->under_b, memory_order_relaxed);
    if (o->rate == a->rate) aa_take(o, data, (uint64_t)frames);   // from the ring
    else {
        int16_t *d = data; uint32_t left = (uint32_t)frames;
        while (left) {
            uint32_t n = left, need = rs_need(&o->rs, n);
            while (need > o->scratch_frames && n > 1) { n /= 2; need = rs_need(&o->rs, n); }
            aa_take(o, (uint8_t *)o->scratch, (uint64_t)need);   // from the ring
            rs_run(&o->rs, o->scratch, need, d, n);
            d += (size_t)n * o->ch; left -= n;
        }
    }
    if (atomic_load_explicit(&a->state, memory_order_relaxed) == STATE_STARTED) {   // 3DECKER-NX: what the stream asks for ahead of time, and the ring it needs (the watchdog gives it)
        uint32_t f48 = o->rate == RATE ? (uint32_t)frames : (uint32_t)((int64_t)frames * RATE / o->rate), miss = (uint32_t)((atomic_load_explicit(&a->under_b, memory_order_relaxed) - ub0) / (2u * a->ch));
        uint32_t w = aad_note(&o->dem, now_ns(), f48, miss, atomic_load_explicit(&o->fon, memory_order_relaxed) ? atomic_load_explicit(&o->target, memory_order_relaxed) : 0);
        if (w) atomic_store_explicit(&o->want, w, memory_order_relaxed);
    }
    { static int mute = -1; if (mute < 0) { const char *e = getenv("DM_AUDIO_MUTE"); mute = e && atoi(e); }
      if (mute) memset(data, 0, (size_t)frames * fb); }
    return AAUDIO_CALLBACK_RESULT_CONTINUE;
}
static void aa_error(AAudioStream *s, void *ctx, aaudio_result_t err) {
    (void)s;
    if (err == AAUDIO_ERROR_DISCONNECTED || err == AAUDIO_ERROR_TIMEOUT || err < 0) {
        atomic_store(&((struct aa_out *)ctx)->error, err);
        atomic_store(&((struct aa_out *)ctx)->lost, 1);
    }
}   // no stream call here: the next start reopens
static void aa_close(struct aa_out *o) {
    if (o->s) { AAudioStream_close(o->s); o->s = NULL; }
    free(o->scratch); o->scratch = NULL; o->scratch_frames = 0;
    aa_feed_stop(o); free(o->ring); o->ring = NULL;
}
// From BananaNative 8d9f02b4 (MIT): an output whose low-latency stream stalled (no callback, or a timeout) opens through Android's mixer from then on. Asked by the watchdog only,
// for that output alone; a disconnect or any other error keeps the request for low latency
static int aa_change_mode(struct aa_out *o, int mode, int lost) {
    if (o->use_mixer || mode != AAUDIO_PERFORMANCE_MODE_LOW_LATENCY) return 0;
    int error = atomic_load(&o->error);
    if (error != AAUDIO_ERROR_TIMEOUT && (error || lost)) return 0;
    o->use_mixer = 1;
    atomic_store(&o->lost, 1);   // a new stream, even if this one stops as it should
    return 1;
}
static aaudio_result_t aa_try(struct aa_out *o, int rate) {
    AAudioStreamBuilder *b = NULL; aaudio_result_t r = AAudio_createStreamBuilder(&b);
    if (r != AAUDIO_OK) return r;
    AAudioStreamBuilder_setDirection(b, AAUDIO_DIRECTION_OUTPUT);
    AAudioStreamBuilder_setPerformanceMode(b, o->use_mixer ? AAUDIO_PERFORMANCE_MODE_NONE : AAUDIO_PERFORMANCE_MODE_LOW_LATENCY);
    AAudioStreamBuilder_setSharingMode(b, AAUDIO_SHARING_MODE_SHARED);   // several outputs at once (a game's middleware and the audio renderer)
    AAudioStreamBuilder_setFormat(b, AAUDIO_FORMAT_PCM_I16);
    AAudioStreamBuilder_setChannelCount(b, o->ch);
    if (rate) AAudioStreamBuilder_setSampleRate(b, rate);
    AAudioStreamBuilder_setUsage(b, AAUDIO_USAGE_GAME);
    AAudioStreamBuilder_setContentType(b, AAUDIO_CONTENT_TYPE_MUSIC);
    AAudioStreamBuilder_setDataCallback(b, aa_render, o);
    AAudioStreamBuilder_setErrorCallback(b, aa_error, o);
    r = AAudioStreamBuilder_openStream(b, &o->s);
    AAudioStreamBuilder_delete(b);
    if (r != AAUDIO_OK) o->s = NULL;
    return r;
}
static aaudio_result_t aa_open(struct aa_out *o) {
    aa_close(o); atomic_store(&o->error, 0); atomic_store(&o->lost, 0);
    aaudio_result_t r = aa_try(o, o->a->rate);
    if (r != AAUDIO_OK) { aaudio_result_t r0 = r; r = aa_try(o, 0); if (r == AAUDIO_OK) LOG("[RED] audio #%d: no %d Hz stream (%s): resampling to the device's rate", o->a->id, o->a->rate, AAudio_convertResultToText(r0)); }
    if (r != AAUDIO_OK) { LOG("[RED] audio #%d: AAudio cannot open an output stream (%s)", o->a->id, AAudio_convertResultToText(r)); atomic_store(&o->lost, 1); return r; }
    o->rate = AAudioStream_getSampleRate(o->s);
    if (o->rate != o->a->rate) {
        rs_init(&o->rs, o->a->rate, o->rate, o->ch);
        int32_t cap = AAudioStream_getBufferCapacityInFrames(o->s); if (cap < 256) cap = 256;
        o->scratch_frames = (uint32_t)((int64_t)cap * o->a->rate / o->rate) + 8;
        o->scratch = malloc((size_t)o->scratch_frames * 2 * o->ch);
        if (!o->scratch) { aa_close(o); atomic_store(&o->lost, 1); return AAUDIO_ERROR_NO_MEMORY; }
    }
    int32_t burst = AAudioStream_getFramesPerBurst(o->s), want = 4 * burst;
    o->burst = burst; memset(&o->dem, 0, sizeof o->dem); atomic_store(&o->want, 0);   // 3DECKER-NX: another device, measured anew
    {   // the ring (see struct aa_out)
        const char *fe = getenv("DM_AUDIO_FEED"); int feed = fe ? atoi(fe) != 0 : !o->a->host_out && burst >= (int32_t)((int64_t)FEED_MIN_BURST * o->rate / o->a->rate);
        // (not the audio renderer's own output by default: games pace on its consumption, and Metroid Dread's cutscenes stalled behind the ring)
        if (feed && o->ch <= FEED_MAXCH && (o->ring = malloc((size_t)FEED_RING * 2 * o->ch))) o->target = (uint32_t)((int64_t)burst * o->a->rate / o->rate) + o->a->rate / 200;
    }
    if (want < o->rate / 100) want = o->rate / 100;
    const char *e = getenv("DM_DBG_AU_FRAMES"); if (e && atoi(e) > 0) want = atoi(e);
    if (o->keep) {   // 3DECKER-NX: the same device after aa_drop: the ring it was measured to need, not learnt again with a cut in the sound after each return to the game
        if (burst == o->kburst && AAudioStream_getDeviceId(o->s) == o->kdev && (o->ring ? o->target < o->keep : (o->ring = malloc((size_t)FEED_RING * 2 * o->ch)) != NULL)) o->target = o->keep;
        o->keep = 0;
    }
    int32_t got = AAudioStream_setBufferSizeInFrames(o->s, want);
    LOGQ(audio, "audio #%d AAudio stream: %d Hz, %d channels, burst %d frames, buffer %d frames (asked %d), %s, %s, device %d", o->a->id, o->rate, o->ch, burst, got, want,
        AAudioStream_getPerformanceMode(o->s) == AAUDIO_PERFORMANCE_MODE_LOW_LATENCY ? "low latency" : "not low latency",
        AAudioStream_getSharingMode(o->s) == AAUDIO_SHARING_MODE_EXCLUSIVE ? "exclusive" : "shared", AAudioStream_getDeviceId(o->s));
    return AAUDIO_OK;
}
// Never fails for a missing device: the output then has no stream, and each start tries to open one (au_go's silent sink and retries cover the gap)
static au_status_t au_create(aout *a) {
    struct aa_out *o = calloc(1, sizeof *o); if (!o) { a->au = NULL; return -1; }
    o->a = a; o->ch = device_channels(a); atomic_init(&o->lost, 0);
    aa_open(o); a->au = o; return 0;
}
static au_status_t au_start(au_t o) {
    if (!o) return -1;
    if (atomic_load(&o->lost) || !o->s || AAudioStream_getState(o->s) == AAUDIO_STREAM_STATE_DISCONNECTED) { aaudio_result_t r = aa_open(o); if (r != AAUDIO_OK) return r; }
    aa_feed_start(o);
    aaudio_result_t r = AAudioStream_requestStart(o->s);
    if (r != AAUDIO_OK) { atomic_store(&o->lost, 1); aa_feed_stop(o); }   // feeder stopped (the silent sink takes the queue)
    return r;
}
// Synchronous, as AudioOutputUnitStop: when it returns no callback runs, so the silent sink can take the queue over (it has one consumer)
static void au_stop(au_t o) {
    if (!o || !o->s) return;
    if (AAudioStream_requestStop(o->s) != AAUDIO_OK) { aa_close(o); atomic_store(&o->lost, 1); return; }   // 3DECKER-NX: from asterwake 54c7439c (GPL-3.0): closed, its callbacks must not read the queue beside the silent sink
    aaudio_stream_state_t st = AAudioStream_getState(o->s);
    for (int i = 0; i < 20 && st != AAUDIO_STREAM_STATE_STOPPED && st != AAUDIO_STREAM_STATE_DISCONNECTED && st != AAUDIO_STREAM_STATE_CLOSED; i++)
        if (AAudioStream_waitForStateChange(o->s, st, &st, 50000000) != AAUDIO_OK) break;
    if (st != AAUDIO_STREAM_STATE_STOPPED) { LOG("[RED] audio #%d: the AAudio stream did not stop (state %s): closing it", o->a->id, AAudio_convertStreamStateToText(st)); aa_close(o); atomic_store(&o->lost, 1); }
    aa_feed_stop(o);   // after the last callback
}
static void au_dispose(au_t o) { if (o) { aa_close(o); free(o); } }
// 3DECKER-NX: ported from Peanuts Native #4072 (phttkhai01, GPL-3.0). Close a stopped output's stream; its next start opens a new one. audioserver plays every shared stream of the app
// through one endpoint, which lives until the last stream on it is closed, stopped ones included. An endpoint can freeze (after a long sleep: it takes starts and moves no frame), and
// only closing every stream gets a new one
static void aa_drop(au_t o) {
    if (!o) return;
    if (o->s) { o->kdev = AAudioStream_getDeviceId(o->s); o->kburst = o->burst; o->keep = o->ring ? atomic_load(&o->target) : 0; }
    aa_close(o); atomic_store(&o->lost, 1);
}
static void au_teardown(au_t o) { au_dispose(o); }
#endif
// OpenAudioOut runs on the game's thread, and creating the AudioUnit takes about 24 KB of stack (measured on the Mac: component lookup, instance, Initialize), more than some game threads have
// left (Super Mario 3D World's save thread has 8 KB in all; Pokémon: Let's Go overflowed here at startup, PR #36). So it runs on a host thread, once per AudioOut (it predates the big-stack entry, which Start / Stop / Close use)
static void *au_create_th(void *a) { return (void *)(intptr_t)au_create(a); }
static void au_open(aout *a) {
    pthread_t t; void *r = NULL;
    if (pthread_create(&t, NULL, au_create_th, a) || dm_host_thread_join(t, &r)) die("AudioUnit setup: cannot start its thread");
    au_status_t st = (au_status_t)(intptr_t)r; if (st) die("AudioUnit setup failed (status %d)", (int)st);
}
// Silent sink: consumes in real time at the output's rate every 5 ms. When more than 100 ms behind (iOS suspended the whole process in the background, SIGSTOP on the Mac), restart the count from now and do not make up the missed time --
// making it up would pull hundreds of times in one go (seconds' worth), releasing all of the game's buffers and logging hundreds of underruns; a suspended console does not play that stretch either
__attribute__((weak)) int dm_guest_suspended(void) { return 0; }   // hle_os.c's; the audio unit tests link this file without it
static void *null_sink(void *p) {
    aout *a = p; uint8_t scratch[(RATE_MAX / 200 + 1) * 2 * AO_MAXCH]; dm_host_helper_qos(PLAT_QOS_USER_INTERACTIVE);   // paces the game's audio in real time
    uint64_t t = now_ns(); unsigned part = 0;   // 5 ms at 44.1 kHz is 220.5 frames: the remainder carries over, so a second still takes exactly the rate
    while (atomic_load_explicit(&a->null_run, memory_order_acquire)) {
        // The app suspended (dm_guest_suspend): its audio threads stand still and nothing needs pacing; a pull every 5 ms would wake this thread 200 times a second for
        // nothing. It looks again every 100 ms and starts its count afresh on the resume (as after a process stop, no catching up)
        if (dm_guest_suspended()) { usleep(100000); t = now_ns(); continue; }
        t += 5000000; uint64_t now = now_ns();
        if (t > now) usleep((useconds_t)((t - now) / 1000)); else if (now - t > 100000000) t = now;
        part += (unsigned)a->rate; unsigned frames = part / 200; part %= 200;
        pull(a, scratch, (uint64_t)frames * 2 * a->ch);
    }
    return NULL;
}
// Backend changes; callers hold g_aos_lock. pull() takes no lock, so joining a sink under it cannot deadlock
static void null_start(aout *a) { atomic_store_explicit(&a->null_run, 1, memory_order_release); pthread_create(&a->null_th, NULL, null_sink, a); a->backend = BK_NULL; }
static void null_stop(aout *a) { atomic_store_explicit(&a->null_run, 0, memory_order_release); pthread_join(a->null_th, NULL); a->backend = BK_NONE; }
static void backend_stop(aout *a) {
    if (a->backend == BK_AU) { au_stop(a->au); a->backend = BK_NONE; }
    else if (a->backend == BK_NULL) null_stop(a);
}
#if PLAT_APPLE
static int real_audio(void) { const char *e = getenv("DM_AUDIO"); return e ? atoi(e) != 0 : TARGET_OS_IPHONE; }
#else
static int real_audio(void) { const char *e = getenv("DM_AUDIO"); return e ? atoi(e) != 0 : 1; }   // as iOS: the product has sound, DM_AUDIO=0 for the silent sink
#endif
// Start the AudioUnit of an output whose backend is BK_NONE (callers hold g_aos_lock). When the device refuses (the session is held by a call, or is being reset), the silent sink stands in and the watchdog retries
static void au_go(aout *a, uint64_t now) {
    au_status_t st = a->au ? au_start(a->au) : -1;
    a->wd_n = atomic_load_explicit(&a->cb_n, memory_order_relaxed); a->wd_t = now;
    if (!st) { a->backend = BK_AU; a->stalled = 0; return; }
    null_start(a);
    if (!a->stalled) { a->stalled = 1; a->retry_ms = 1000; LOG("[RED] audio #%d: the AudioUnit did not start (status %d): the silent sink stands in, retrying", a->id, (int)st); }
    else if (a->retry_ms < 8000) a->retry_ms *= 2;
    a->retry_at = now + (uint64_t)a->retry_ms * 1000000;
}
// Watchdog (real output only): an AudioUnit that is started while the app is in focus must keep calling back. iOS stops calling back without telling the AudioUnit when another audio session takes over
// (Siri, an alarm, a call) or the media services reset; the output's buffers were then never released, and a game whose audio thread waits for them (Wwise's poll-only output, FMOD) stayed silent for good.
// After 200 ms without a callback the silent sink takes over (the game's audio keeps its real-time pace) and the AudioUnit is retried after 1, 2, 4, 8 s. A late wake-up of the watchdog itself (the whole process was stopped) only restarts the count.
// The time is read under g_aos_lock: au_go stamps wd_t under it too, and a watchdog time read before the lock was older than the stamp of an AudioUnit the return from the background had just
// started (DRAGON QUEST VII Reimagined on an iPhone: "has not called back for 18446744073662 ms", a restart of a running AudioUnit)
enum { WD_TICK_MS = 50, WD_STALL_MS = 200 };
static uint64_t wd_stall_ns(void) {
    static uint64_t ns;
    if (!ns) {
        const char *e = getenv("DM_AUDIO_STALL_MS");
        int ms = e ? atoi(e) : 0;
#if !PLAT_APPLE
        if (ms <= 0) ms = 3000;
#else
        if (ms <= 0) ms = WD_STALL_MS;
#endif
        ns = (uint64_t)ms * 1000000ull;
    }
    return ns;
}
// From BananaNative 3e035ece (MIT): the watchdog itself did not run for the stall time, so the whole process stood still and its callbacks with it, which says nothing about a stream
static int wd_late(uint64_t last, uint64_t now) { return last && now > last && now - last > wd_stall_ns(); }
typedef struct { audio_stats stats; int id, ch, rate; } audio_report;
// Both consumers hold g_aos_lock. A local copy owns every log argument, so a slow log cannot hold up registry changes or retain a closed output.
static int stats_take(aout *a, audio_report *r) {
    if (!atomic_load_explicit(&a->st_pending, memory_order_acquire)) return 0;
    *r = (audio_report){a->st_report, a->id, a->ch, a->rate};
    atomic_store_explicit(&a->st_pending, 0, memory_order_release);
    return 1;
}
static void stats_log(const audio_report *r) {
    const audio_stats *s = &r->stats;
    LOGQ(audio, "audio #%d device callbacks %llu: %u–%u frames each, %.1f blocks queued on average at callback; in these %llu, %llu underruns, %.1f ms zero-padded; most asked at once %u frames, burst %d, ring %u", r->id,
        (unsigned long long)s->calls, s->fmin, s->fmax, (double)s->qsum / s->count, (unsigned long long)s->count,
        (unsigned long long)s->underruns, s->zero_bytes / (2.0 * r->ch) / (r->rate / 1000.0), s->most, s->burst, s->ring);   // 3DECKER-NX: most, burst, ring (reports lost the line of the stream's start)
}
static void stats_drain(void) {
    audio_report reports[AOMAX]; int n = 0;
    pthread_mutex_lock(&g_aos_lock);
    for (int i = 0; i < AOMAX; i++) if (g_aos[i] && stats_take(g_aos[i], &reports[n])) n++;
    pthread_mutex_unlock(&g_aos_lock);
    for (int i = 0; i < n; i++) stats_log(&reports[i]);
}
// Close every output's stream at once, so the next one opened gets a new endpoint (aa_drop); the others that were playing restart at the watchdog's next look. Callers hold g_aos_lock
static void aa_drop_all(aout *failed, uint64_t now) {
    for (int i = 0; i < AOMAX; i++) {
        aout *b = g_aos[i]; if (!b || !b->au) continue;
        if (b != failed && b->backend == BK_AU) { au_stop(b->au); b->backend = BK_NONE; null_start(b); b->stalled = 1; b->retry_at = now; }
        aa_drop(b->au);
    }
    LOG("audio #%d: silent again after a restart: every output's stream is closed for a new endpoint", failed->id);
}
static void *au_watchdog(void *p) {
    (void)p; uint64_t last = 0;
    for (;;) {
        usleep((dm_guest_suspended() ? 10 : 1) * WD_TICK_MS * 1000);   // suspended (dm_guest_suspend): every 0.5 s, the outputs stand still
        pthread_mutex_lock(&g_aos_lock);
        uint64_t t = now_ns(); int late = wd_late(last, t); last = t;
        for (int i = 0; i < AOMAX; i++) {
            aout *a = g_aos[i]; if (!a || !a->au) continue;
            uint64_t n = atomic_load_explicit(&a->cb_n, memory_order_relaxed);
            int lost = 0;
#if PLAT_ANDROID
            if (a->au && atomic_load(&((struct aa_out *)a->au)->lost)) lost = 1;
#endif
            if (late && !lost) { a->wd_n = n; a->wd_t = t; }
            if (a->backend != BK_AU || g_suspended) {
                if (g_suspended) { a->wd_n = n; a->wd_t = t; }
            } else if (lost || (n == a->wd_n && t - a->wd_t > wd_stall_ns())) {
                int changed = 0;
#if PLAT_ANDROID
                struct aa_out *o = a->au;
                if (o->s && AAudioStream_getState(o->s) != AAUDIO_STREAM_STATE_DISCONNECTED) changed = aa_change_mode(o, AAudioStream_getPerformanceMode(o->s), lost);
                if (changed) LOG("audio #%d: retrying this output through Android's mixer", a->id);
#endif
                LOG("[RED] audio #%d: the device has not called back for %.0f ms while playing%s: the silent sink stands in, retrying the AudioUnit",
                    a->id, (t - a->wd_t) / 1e6, lost ? " (stream lost/error)" : "");
                int again = a->retry_ms == 1000;   // the restart brought no callback either: the endpoint itself may be frozen, and one output reopened alone would get it back
                au_stop(a->au); a->backend = BK_NONE; null_start(a);
                if (again) aa_drop_all(a, t);
                a->stalled = 1; a->retry_ms = a->retry_ms ? (a->retry_ms < 8000 ? a->retry_ms * 2 : 8000) : 1000; a->retry_at = changed ? t : t + (uint64_t)a->retry_ms * 1000000;
            } else if (n != a->wd_n) {
                a->retry_ms = 0;
                a->wd_n = n; a->wd_t = t;
            }
#if PLAT_ANDROID
            if (!a->host_out && a->backend == BK_AU && !g_suspended && feed_auto()) {   // 3DECKER-NX: the ring this stream was measured to need (aa_demand.h); not the audio renderer's own output, as in aa_open
                int had = aa_feed_grow(a->au); struct aa_out *o = a->au;
                if (had >= 0) LOG("audio #%d: the stream asks for more at once than was ready (its burst is %d frames): the ring keeps %u frames from now on (was %d)", a->id, o->burst, atomic_load(&o->target), had);
            }
#endif
            if (a->stalled && a->backend == BK_NULL && !g_suspended && t >= a->retry_at) {
                null_stop(a); au_go(a, t);
                if (a->backend == BK_AU) LOG("audio #%d: AudioUnit restarted", a->id);
            }
        }
        pthread_mutex_unlock(&g_aos_lock);
        stats_drain();
    }
    return NULL;
}
static void au_watchdog_start(void) { pthread_t t; if (!pthread_create(&t, NULL, au_watchdog, NULL)) pthread_detach(t); }

// AudioOutParameter = { int32 sampleRate; uint16 channelCount; uint16 _r; ... }, 0 = system default (48 kHz / 2 channels)
HLE_FORCE("_ZN2nn5audio27InitializeAudioOutParameterEPNS0_17AudioOutParameterE", "audio output parameter defaults", void, h_au_InitParam, uint8_t *p) { memset(p, 0, 8); }
// AudioOutInfo = { char name[256] }
HLE_FORCE("_ZN2nn5audio13ListAudioOutsEPNS0_12AudioOutInfoEi", "audio output device list; 1 on the host", int, h_au_List, char *info, int n) {
    if (n < 1) return 0;
    memset(info, 0, 256); strcpy(info, "DeviceOut"); return 1;
}
// The front of the guest AudioOut as the SDK's OpenAudioOut fills it from the service's answer: sample rate, channel count, sample format, state (+0 / +4 / +8 / +0xc, the same in SDK 8, 12, 18 and 20;
// its GetAudioOutSampleRate / ChannelCount / SampleFormat are single loads from there); CloseAudioOut sets the state to stopped and leaves the rest. Code outside the SDK reads these fields too:
// middleware that checks the first word before it stops and closes its output skipped the close while the host left it zero, freed the PCM buffers and the host's consumer read freed memory (Luigi's Mansion 3, PR #109)
static void au_info(void *g, int rate, int ch, int state) { uint32_t *f = g; f[0] = (uint32_t)rate; f[1] = (uint32_t)ch; f[2] = FMT_PCM16; f[3] = (uint32_t)state; }
static Result au_open_at(void *g, void *ev, const char *name, const uint8_t *param, void *lr) {
    static _Atomic int nopen;
    int ch = *(const uint16_t *)(param + 4); int rate = *(const int32_t *)param;
    if (!ch) ch = 2;
    if (ch > AO_MAXCH) { LOG("[RED] AudioOut channel count %d: not supported (%d at most), the open fails", ch, AO_MAXCH); return AUD_BAD_CHANNELS; }
    // 0 is the system's default. Games on early SDKs open at another rate (Mega Man Legacy Collection, SDK 3.7: 44.1 kHz): the queue is played at it, the device side converts
    if (!rate) rate = RATE;
    if (rate < RATE_MIN || rate > RATE_MAX) { LOG("[RED] AudioOut sample rate %d not supported (%d to %d Hz): the open fails", rate, RATE_MIN, RATE_MAX); return AUD_BAD_RATE; }
    if (dm_sdk_ounce() && objmap_get(g)) { LOG("[RED] AudioOut %p is already open: the open fails", g); return AUD_ALREADY_OPEN; }   // as the SDK does before it asks the service (22, OpenAudioOut)
    pthread_mutex_lock(&g_aos_lock);
    int slot = -1; for (int i = 0; i < AOMAX; i++) if (!g_aos[i] && !g_opening[i]) { slot = i; g_opening[i] = true; break; }   // two opens at once for the last place: one is refused (it ended the game)
    pthread_mutex_unlock(&g_aos_lock);
    if (slot < 0) { LOG("[RED] more than %d AudioOuts open at once: the open fails", AOMAX); return AUD_OUT_OF_RESOURCE; }   // the SDK's answer when its own list is full (2 long in 22)
    aout *a = calloc(1, sizeof *a); a->rate = rate;
    pthread_mutex_init(&a->m, NULL); a->event = ev; a->ch = ch;
    a->host_out = !lr && name && !strcmp(name, "AudioRenderer");   // aa_open's feeder ring default
    atomic_init(&a->state, STATE_STOPPED); atomic_init(&a->vol, 0x3f800000u); a->vol_to = 0x3f800000u; a->vol_now = 1;
    atomic_init(&a->q_head, 0); atomic_init(&a->q_tail, 0);
    atomic_init(&a->rel_head, 0); atomic_init(&a->rel_tail, 0);
    atomic_init(&a->null_run, 0); atomic_init(&a->notify_run, 1);
    atomic_init(&a->notify_pending, 0); atomic_init(&a->notify_armed, 0);
    atomic_init(&a->st_pending, 0);
    a->notify_sem = plat_sem_create(0); a->id = atomic_fetch_add(&nopen, 1);
    pthread_create(&a->notify_th, NULL, event_notify, a);
    if (ev) hle_bind_system_event(ev, 1);   // Buffer release event: bind a kernel event on the guest thread (auto-clear), afterwards signaled by the audio thread
    char sb[64]; int use_au = real_audio();
    LOGQ(audio, "audio #%d OpenAudioOut %s channels %d, %d Hz, %s%s (call site %s)", a->id, name ? name : "(default)", ch, rate, use_au ? "real output" : "silent sink", ev ? "" : ", no release event (the game polls)", site(lr, sb, sizeof sb));
    // The helper finishes (and is joined) before lifecycle/watchdog readers can find this output.
    // Keep construction outside g_aos_lock: joining the helper can yield the guest core.
    if (use_au) au_open(a);
    objmap_put(g, a);
    pthread_mutex_lock(&g_aos_lock);
    g_aos[slot] = a; g_opening[slot] = false;
    pthread_mutex_unlock(&g_aos_lock);
    if (use_au) { static pthread_once_t wd = PTHREAD_ONCE_INIT; pthread_once(&wd, au_watchdog_start); }
    au_info(g, rate, ch, STATE_STOPPED);
    return RES_OK;
}
HLE_FORCE("_ZN2nn5audio12OpenAudioOutEPNS0_8AudioOutEPNS_2os11SystemEventEPKcRKNS0_17AudioOutParameterE", "connect to the audout service; host AudioUnit / silent sink",
          Result, h_au_Open, void *g, void *ev, const char *name, const uint8_t *param) { return au_open_at(g, ev, name, param, __builtin_return_address(0)); }
// The two default-device overloads (Engage, SDK 12): as OpenAudioOut with the default device name; the overload without an event binds no release event (the game polls GetReleasedAudioOutBuffer)
// SDK 22 dropped the release event from the parameter-carrying overload (Well Dweller calls this one; unbound it reached the SDK's audout session, which fails with 0xe15 and the game aborts)
HLE_FORCE("_ZN2nn5audio12OpenAudioOutEPNS0_8AudioOutEPKcRKNS0_17AudioOutParameterE", "connect to the audout service, no release event (SDK 22 overload)",
          Result, h_au_Open4, void *g, const char *name, const uint8_t *param) { return au_open_at(g, NULL, name, param, __builtin_return_address(0)); }
HLE_FORCE("_ZN2nn5audio19OpenDefaultAudioOutEPNS0_8AudioOutEPNS_2os11SystemEventERKNS0_17AudioOutParameterE", "connect to the audout service (default device); same as OpenAudioOut",
          Result, h_au_OpenDef, void *g, void *ev, const uint8_t *param) { return au_open_at(g, ev, NULL, param, __builtin_return_address(0)); }
HLE_FORCE("_ZN2nn5audio19OpenDefaultAudioOutEPNS0_8AudioOutERKNS0_17AudioOutParameterE", "connect to the audout service (default device, no event); same as OpenAudioOut",
          Result, h_au_OpenDef0, void *g, const uint8_t *param) { return au_open_at(g, NULL, NULL, param, __builtin_return_address(0)); }
static Result au_start_at(void *g, void *lr) {
    aout *a = ao(g); if (!a) return RES_FAIL;
    pthread_mutex_lock(&g_aos_lock);
    int was = atomic_exchange_explicit(&a->state, STATE_STARTED, memory_order_acq_rel);
    au_note(a, was == STATE_STARTED ? "Start (already playing)" : g_suspended ? "Start (app in the background: the silent sink takes over for now)" : "Start", lr);
    if (was != STATE_STARTED) {
        if (a->au && !g_suspended) { a->stalled = 0; au_go(a, now_ns()); }
        else null_start(a);
    }
    pthread_mutex_unlock(&g_aos_lock);
    return RES_OK;
}
// Start, Stop and Close run on the game's thread and call into Core Audio, which needs far more stack than a game thread may have left; they run on the big host stack (hle_bigstack.c).
// The first AudioOutputUnitStart of the process sets up the Core Audio session (HALC_ProxyIOContext::StartIOProc -> +[AVAudioSession sharedInstance], which connects to the session service over XPC).
// On the guest stack that ran off the stack's bottom with SIGBUS, sp in the guest stack block, in a frame that varies between runs (CFString formatting under NSXPCInterface, the Swift runtime's type
// demangler under CAReporter); Arcade Archives RAINBOW ISLANDS 1.0.2, SDK 19.3.11, M1, macOS 27.2, PR #721. Stop (AudioOutputUnitStop) and Close (disposing the AudioUnit) talk to the same service.
// dm_bigstack_caller gives the game's call site back for the log line
HLE_FORCE_BIG("_ZN2nn5audio13StartAudioOutEPNS0_8AudioOutE", "start playback", Result, h_au_Start, void *g) { return au_start_at(g, dm_bigstack_caller(__builtin_return_address(0))); }
// After the backend stops, return even its partly played buffer. FMOD can wait for these releases before joining its output thread (Pokemon Brilliant Diamond 1.0.0, PR #190).
// g_aos_lock and backend_stop exclude the consumer; m excludes append/reclaim. Buffers appended while already stopped belong to the next Start, so Stop calls this only on a started -> stopped
// transition; FlushAudioOutBuffers calls it on a playing output
static void au_release_pending(aout *a) {
    pthread_mutex_lock(&a->m);
    uint32_t qh = atomic_load_explicit(&a->q_head, memory_order_relaxed), qt = atomic_load_explicit(&a->q_tail, memory_order_acquire);
    uint32_t rr = atomic_load_explicit(&a->rel_head, memory_order_acquire), rw = atomic_load_explicit(&a->rel_tail, memory_order_relaxed);
    int released = qh != qt;
    while (qh != qt) {
        if (rw - rr >= RELMAX) die("AudioOut released queue overflow while stopping");
        a->rel[rw++ & (RELMAX - 1)] = a->q[qh++ & (QMAX - 1)];
    }
    atomic_store_explicit(&a->rel_tail, rw, memory_order_release);
    atomic_store_explicit(&a->q_head, qh, memory_order_release); a->pos = 0;
    pthread_mutex_unlock(&a->m);
    if (released) { if (a->event) notify_release(a); if (a->rel_sem) plat_sem_signal(a->rel_sem); }
}
static void au_stop_at(void *g, void *lr) {   // lr NULL: the stop inside Close, not logged separately
    aout *a = ao(g); if (!a) return;
    pthread_mutex_lock(&g_aos_lock);
    int was = atomic_exchange_explicit(&a->state, STATE_STOPPED, memory_order_acq_rel);
    if (lr) au_note(a, was == STATE_STARTED ? "Stop" : "Stop (already stopped)", lr);
    backend_stop(a);   // the AudioUnit, or the silent sink (including one that took over during suspension)
    if (was == STATE_STARTED) au_release_pending(a);
    pthread_mutex_unlock(&g_aos_lock);
}
HLE_FORCE_BIG("_ZN2nn5audio12StopAudioOutEPNS0_8AudioOutE", "stop playback", void, h_au_Stop, void *g) { au_stop_at(g, dm_bigstack_caller(__builtin_return_address(0))); }
static void au_close(void *g, void *lr) {
    aout *c = ao(g); if (!c) return;
    au_note(c, "Close", lr);
    au_stop_at(g, NULL);
    aout *a = objmap_del(g);
    atomic_store_explicit(&a->notify_run, 0, memory_order_release);
    plat_sem_signal(a->notify_sem);
    pthread_join(a->notify_th, NULL);
    audio_report report;
    pthread_mutex_lock(&g_aos_lock);
    int have_report = stats_take(a, &report);
    for (int i = 0; i < AOMAX; i++) if (g_aos[i] == a) g_aos[i] = NULL;
    pthread_mutex_unlock(&g_aos_lock);
    if (have_report) stats_log(&report);
    if (a->au) au_dispose(a->au);
    plat_sem_destroy(a->notify_sem);
    if (a->rel_sem) plat_sem_destroy(a->rel_sem);
    pthread_mutex_destroy(&a->m); int ch = a->ch, rate = a->rate; free(a);
    au_info(g, rate, ch, STATE_STOPPED);
}
HLE_FORCE_BIG("_ZN2nn5audio13CloseAudioOutEPNS0_8AudioOutE", "close the audio output", void, h_au_Close, void *g) { au_close(g, dm_bigstack_caller(__builtin_return_address(0))); }
HLE_FORCE("_ZN2nn5audio16GetAudioOutStateEPKNS0_8AudioOutE", "playback state", int, h_au_State, const void *g) { aout *a = objmap_get(g); return a ? atomic_load_explicit(&a->state, memory_order_acquire) : (int)((const uint32_t *)g)[3]; }
// Pokémon Legends: Z-A (SDK 19): Wwise's sink wakeup thread (main+0x30faae8) asks after every release event and marks the sink starved at 0; the SDK's own version read the audout session the host never made
HLE_FORCE("_ZN2nn5audio22GetAudioOutBufferCountEPKNS0_8AudioOutE", "buffers appended and not yet played to the end (the one playing included)", unsigned, h_au_BufCount, const void *g) {
    aout *a = ao(g); if (!a) return 0;
    return atomic_load_explicit(&a->q_tail, memory_order_acquire) - atomic_load_explicit(&a->q_head, memory_order_acquire);
}
// The SDK's sample rate, channel count and format getters are single loads from the object's front (au_info), so asking before the open or after the close is allowed: MLB The Show 24's movie
// thread asks while its sound thread is still opening the output
HLE_FORCE("_ZN2nn5audio21GetAudioOutSampleRateEPKNS0_8AudioOutE", "sample rate", int, h_au_Rate, const void *g) { return (int)((const uint32_t *)g)[0]; }
HLE_FORCE("_ZN2nn5audio23GetAudioOutChannelCountEPKNS0_8AudioOutE", "channel count", int, h_au_Ch, const void *g) { return (int)((const uint32_t *)g)[1]; }
HLE_FORCE("_ZN2nn5audio28GetAudioOutPlayedSampleCountEPKNS0_8AudioOutE", "sample frames played since the open", uint64_t, h_au_Played, const void *g) { aout *a = ao(g); return a ? atomic_load_explicit(&a->played, memory_order_relaxed) : 0; }
HLE_FORCE("_ZN2nn5audio15GetAudioOutNameEPKNS0_8AudioOutE", "device name; the host has only the default device", const char *, h_au_Name, const void *g) { (void)g; return "DeviceOut"; }
HLE_FORCE("_ZN2nn5audio23GetAudioOutSampleFormatEPKNS0_8AudioOutE", "sample format; PCM16 only", int, h_au_Fmt, const void *g) { return (int)((const uint32_t *)g)[2]; }
// STEINS;GATE RE:BOOT (SDK 20) sets its movie sound's output volume right after opening it; the SDK's versions call the audout session the host never made (a null read at sdk+0x1f2314)
HLE_FORCE("_ZN2nn5audio17SetAudioOutVolumeEPNS0_8AudioOutEf", "output volume; a gain on the samples the host plays", void, h_au_SetVol, void *g, float v) {
    aout *a = ao(g); if (!a) return;
    if (!(v >= 0.f)) v = 0.f; uint32_t b; memcpy(&b, &v, 4); atomic_store_explicit(&a->vol, b, memory_order_release);
}
HLE_FORCE("_ZN2nn5audio17GetAudioOutVolumeEPKNS0_8AudioOutE", "output volume", float, h_au_GetVol, const void *g) {
    aout *a = ao(g); if (!a) return 1.f;
    uint32_t b = atomic_load_explicit(&a->vol, memory_order_relaxed); float v; memcpy(&v, &b, 4); return v;
}

HLE_FORCE("_ZN2nn5audio21SetAudioOutBufferInfoEPNS0_14AudioOutBufferEPvmm", "buffer description, at the SDK's own offsets", void, h_au_SetBuf, gbuf *b, void *p, uint64_t cap, uint64_t size) {
    b->ptr = p; b->cap = cap; b->size = size;
}
HLE_FORCE("_ZN2nn5audio28GetAudioOutBufferDataPointerEPKNS0_14AudioOutBufferE", "buffer data pointer", void *, h_au_BufPtr, const gbuf *b) { return b->ptr; }
HLE_FORCE("_ZN2nn5audio25GetAudioOutBufferDataSizeEPKNS0_14AudioOutBufferE", "buffer data size", uint64_t, h_au_BufSize, const gbuf *b) { return b->size; }
HLE_FORCE("_ZN2nn5audio20AppendAudioOutBufferEPNS0_8AudioOutEPNS0_14AudioOutBufferE", "append a buffer to play", unsigned, h_au_Append, void *g, gbuf *b) {
    aout *a = ao(g); if (!a) return 0;
    dm_host_helper_qos(PLAT_QOS_USER_INITIATED);   // the game's thread that feeds the sound
    // Diagnostic switch DM_AUDIO_DUMP=<file>: every PCM block the game appends is written out as is (16-bit, 48 kHz, channel count per the OpenAudioOut log, usually 6). Used to judge "did a given sound play or not":
    // cross-correlate the original game's audio against it (this is how the tier-one drop sound was verified). The file is opened only when the variable is set; when unset this costs only one extra cached check
    { static FILE *df; static int on = -1; if (on < 0) { const char *e = getenv("DM_AUDIO_DUMP"); on = e != NULL; if (on && !(df = fopen(e, "wb"))) LOG("[RED] DM_AUDIO_DUMP cannot open %s", e); }
      if (df && b && b->ptr && b->size) fwrite(b->ptr, 1, (size_t)b->size, df); }
    pthread_mutex_lock(&a->m);
    uint32_t qt = atomic_load_explicit(&a->q_tail, memory_order_relaxed);
    uint32_t qh = atomic_load_explicit(&a->q_head, memory_order_acquire);
    // buffers played and not taken back count too, else a game that never takes them ended here once RELMAX lay there. Read after q_head: one moving over counts twice, never not at all
    uint32_t back = atomic_load_explicit(&a->rel_tail, memory_order_acquire) - atomic_load_explicit(&a->rel_head, memory_order_relaxed);
    int ok = qt - qh + back < RELMAX;
    if (ok) { a->q[qt & (QMAX - 1)] = b; atomic_store_explicit(&a->q_tail, qt + 1, memory_order_release); }
    pthread_mutex_unlock(&a->m);
    return ok;      // bool: false when the queue is full (the real device has a limit too)
}
static gbuf *au_pop_released(aout *a, int *more) {   // more: others are still released
    gbuf *b = NULL;
    pthread_mutex_lock(&a->m);
    uint32_t rr = atomic_load_explicit(&a->rel_head, memory_order_relaxed);
    uint32_t rw = atomic_load_explicit(&a->rel_tail, memory_order_acquire);
    if (rr != rw) { b = a->rel[rr & (RELMAX - 1)]; atomic_store_explicit(&a->rel_head, rr + 1, memory_order_release); }
    *more = rr != rw && rr + 1 != rw;
    pthread_mutex_unlock(&a->m);
    return b;
}
// 3DECKER-NX: buffers played in one stall wake the game once, and a game that takes one buffer per wake (Unreal Engine 4's output) left the others there and went on with one block
// queued: the event is signaled again while some remain. After nxnative 32f246a63 (MIT). The host's own readers (OutputStream, the renderer) take all of them and signal nothing
HLE_FORCE("_ZN2nn5audio25GetReleasedAudioOutBufferEPNS0_8AudioOutE", "get a played buffer; NULL if none", gbuf *, h_au_Released, void *g) {
    aout *a = ao(g); int more; if (!a) return NULL; gbuf *b = au_pop_released(a, &more);
    if (more && a->event) hle_signal_bound_system_event(a->event);
    return b;
}
// Pending first: the output publishes a released buffer before it takes it off the pending queue, so a buffer on its way between the two is found in one of them
HLE_FORCE("_ZN2nn5audio22ContainsAudioOutBufferEPKNS0_8AudioOutEPKNS0_14AudioOutBufferE", "whether the output still holds a buffer, queued or waiting to be taken back", unsigned, h_au_Contains, const void *g, const gbuf *b) {
    aout *a = objmap_get(g); if (!a) return 0;
    unsigned found = 0;
    pthread_mutex_lock(&a->m);
    uint32_t t = atomic_load_explicit(&a->q_tail, memory_order_relaxed);
    for (uint32_t i = atomic_load_explicit(&a->q_head, memory_order_acquire); i != t; i++) found |= a->q[i & (QMAX - 1)] == b;
    t = atomic_load_explicit(&a->rel_tail, memory_order_acquire);
    for (uint32_t i = atomic_load_explicit(&a->rel_head, memory_order_relaxed); i != t; i++) found |= a->rel[i & (RELMAX - 1)] == b;
    pthread_mutex_unlock(&a->m);
    return found;
}
// Devil May Cry 3 Special Edition (SDK 8.2.0) calls it right after StopAudioOut; the SDK's version read the audout session the host never made (sdk+0x9a3e4).
static void au_flush_playing(aout *a) {   // g_aos_lock held, the output started
    if (atomic_load_explicit(&a->q_head, memory_order_acquire) == atomic_load_explicit(&a->q_tail, memory_order_acquire)) return;
    backend_stop(a);
    au_release_pending(a);
    if (a->au && !g_suspended) { a->stalled = 0; au_go(a, now_ns()); }
    else null_start(a);
}
// A playing output hands its queued buffers back (the consumer stopped while they are taken, then started again as Start starts it) and answers true, queued or not; a stopped one
// keeps them for the next Start and answers false. It runs on the big host stack, as Start and Stop do (the backend's stop and start)
HLE_FORCE_BIG("_ZN2nn5audio20FlushAudioOutBuffersEPNS0_8AudioOutE", "flush a playing output's queued buffers to the released queue", unsigned, h_au_Flush, void *g) {
    aout *a = ao(g); if (!a) return 0;
    pthread_mutex_lock(&g_aos_lock);
    int playing = atomic_load_explicit(&a->state, memory_order_acquire) == STATE_STARTED;
    au_note(a, playing ? "Flush" : "Flush (stopped: nothing)", dm_bigstack_caller(__builtin_return_address(0)));
    if (playing) au_flush_playing(a);
    pthread_mutex_unlock(&g_aos_lock);
    return playing;
}

// Audio input (a microphone): the host has none. SDL3's Switch audio driver lists the input devices when its audio starts (Absolum); the SDK's versions reach the audin service.
// No device is listed and an open fails, so the calls that need an open AudioIn are never reached; they still answer without touching the guest object, in case a game ignores the open's result.
// The buffer descriptor functions (SetAudioInBufferInfo, GetAudioInBufferDataPointer / Size) only fill and read the game's own struct and run in the sdk
HLE_FORCE("_ZN2nn5audio12ListAudioInsEPNS0_11AudioInInfoEi", "audio input device list; the host has no microphone: 0 entries", int, h_ai_List, void *info, int n) { (void)info; (void)n; return 0; }
static Result ai_open(const char *name, void *lr) {
    static _Atomic int once; char sb[64];
    if (!atomic_exchange(&once, 1)) LOGQ(audio, "audio input %s: the host has no microphone, the open fails (call site %s)", name ? name : "(default)", site(lr, sb, sizeof sb));
    return name && *name ? AUD_NOT_FOUND : AUD_NO_DEFAULT_IN;
}
HLE_FORCE("_ZN2nn5audio11OpenAudioInEPNS0_7AudioInEPNS_2os11SystemEventEPKcRKNS0_16AudioInParameterE", "connect to the audin service; no microphone on the host: fails",
          Result, h_ai_Open, void *g, void *ev, const char *name, const void *param) { (void)g; (void)ev; (void)param; return ai_open(name, __builtin_return_address(0)); }
HLE_FORCE("_ZN2nn5audio11OpenAudioInEPNS0_7AudioInEPKcRKNS0_16AudioInParameterE", "connect to the audin service (no buffer event: Patrick's Parabox imports this one); no microphone on the host: fails",
          Result, h_ai_OpenNoEv, void *g, const char *name, const void *param) { (void)g; (void)param; return ai_open(name, __builtin_return_address(0)); }
HLE_FORCE("_ZN2nn5audio18OpenDefaultAudioInEPNS0_7AudioInEPNS_2os11SystemEventERKNS0_16AudioInParameterE", "connect to the audin service (default device); no microphone on the host: fails",
          Result, h_ai_OpenDef, void *g, void *ev, const void *param) { (void)g; (void)ev; (void)param; return ai_open(NULL, __builtin_return_address(0)); }
HLE_FORCE("_ZN2nn5audio12StartAudioInEPNS0_7AudioInE", "start recording; never opened on the host: fails", Result, h_ai_Start, void *g) { (void)g; return RES_FAIL; }
HLE_FORCE("_ZN2nn5audio11StopAudioInEPNS0_7AudioInE", "stop recording; never opened on the host", void, h_ai_Stop, void *g) { (void)g; }
HLE_FORCE("_ZN2nn5audio12CloseAudioInEPNS0_7AudioInE", "close the audio input; never opened on the host", void, h_ai_Close, void *g) { (void)g; }
HLE_FORCE("_ZN2nn5audio19AppendAudioInBufferEPNS0_7AudioInEPNS0_13AudioInBufferE", "append a recording buffer; never opened on the host: refused", unsigned, h_ai_Append, void *g, void *b) { (void)g; (void)b; return 0; }
HLE_FORCE("_ZN2nn5audio24GetReleasedAudioInBufferEPNS0_7AudioInE", "get a recorded buffer; never opened on the host: none", void *, h_ai_Released, void *g) { (void)g; return NULL; }
HLE_FORCE("_ZN2nn5audio20GetAudioInSampleRateEPKNS0_7AudioInE", "recording sample rate", int, h_ai_Rate, const void *g) { (void)g; return RATE; }
HLE_FORCE("_ZN2nn5audio22GetAudioInChannelCountEPKNS0_7AudioInE", "recording channel count", int, h_ai_Ch, const void *g) { (void)g; return 2; }
HLE_FORCE("_ZN2nn5audio22GetAudioInSampleFormatEPKNS0_7AudioInE", "recording sample format", int, h_ai_Fmt, const void *g) { (void)g; return FMT_PCM16; }
HLE_FORCE("_ZN2nn5audio18OpenDefaultAudioInEPNS0_7AudioInERKNS0_16AudioInParameterE", "connect to the audin service (default device, no event); no microphone on the host: fails",
          Result, h_ai_OpenDefNoEv, void *g, const void *param) { (void)g; (void)param; return ai_open(NULL, __builtin_return_address(0)); }
HLE_FORCE("_ZN2nn5audio26InitializeAudioInParameterEPNS0_16AudioInParameterE", "recording parameters: the defaults (0: the system's rate and channels)", void, h_ai_InitParam, void *p) { memset(p, 0, 8); }
HLE_FORCE("_ZN2nn5audio15GetAudioInStateEPKNS0_7AudioInE", "recording state: stopped", int, h_ai_State, const void *g) { (void)g; return STATE_STOPPED; }
HLE_FORCE("_ZN2nn5audio14GetAudioInNameEPKNS0_7AudioInE", "recording device name: none", const char *, h_ai_Name, const void *g) { (void)g; return ""; }
HLE_FORCE("_ZN2nn5audio21GetAudioInBufferCountEPKNS0_7AudioInE", "recording buffers queued: none", int, h_ai_BufCount, const void *g) { (void)g; return 0; }
HLE_FORCE("_ZN2nn5audio21ContainsAudioInBufferEPKNS0_7AudioInEPKNS0_13AudioInBufferE", "whether the audio input holds a buffer: no", bool, h_ai_Contains, const void *g, const void *b) { (void)g; (void)b; return false; }
HLE_FORCE("_ZN2nn5audio19FlushAudioInBuffersEPNS0_7AudioInE", "flush the recording buffers: nothing recording", bool, h_ai_Flush, void *g) { (void)g; return false; }

// ---------- SDK 21's OutputStream (Xenoblade Chronicles 2's Switch 2 Edition, SDK 21.4.4) ----------
enum { OS_NONE = 0, OS_STOPPED = 1, OS_STARTED = 2, OS_PCM8 = 1, OS_PCM16 = 2, OS_PCM24 = 3, OS_PCM32 = 4, OS_FLOAT = 5 };   // nn::audio::SampleFormat
typedef struct { int32_t format, channels, rate; } os_format;   // nn::audio::StreamFormat, 12 bytes: returned in registers
typedef struct { uint8_t key[64]; pthread_mutex_t m; os_format format; int ch, fmt, cap, queued, nblk, state; char name[64];
                 uint64_t writes, frames, refused, polls, polls_full, purges, purged, starts, stops, last_ns, t0_ns; int peak_queued; } ostream;   // the counters since the last log line (under m)   // key: the AudioOut's object (au_info writes its first 16 bytes)
typedef struct { gbuf b; int frames; int16_t pcm[]; } oblock;
static ostream *os_of(const void *g) { ostream *o = objmap_get(g); if (!o) au_unknown("OutputStream", g); return o; }
static void os_reclaim(ostream *o) {   // under o->m: the blocks the output played
    aout *a = ao(o->key); int more; gbuf *b; while ((b = au_pop_released(a, &more))) { oblock *k = (oblock *)b; o->queued -= k->frames; o->nblk--; free(k); }
}
// One line about a stream's writes every 5 s while the game uses it (under o->m): what the game wrote, what the stream refused, how often it had no room, what a purge dropped. A voice that
// stops early shows as writes that stop (the game's side) or as refusals and a full queue (the host's); nothing here changes a call's answer
static void os_log_stats(ostream *o, const char *why) {
    uint64_t now = now_ns();
    if (!o->t0_ns) { o->t0_ns = o->last_ns = now; }
    if (!why && now - o->last_ns < 5000000000ull) return;
    if (o->writes | o->refused | o->polls | o->purges | o->starts | o->stops)
        LOGQ(audio, "audio #%d OutputStream at %.1f s%s, the last %.1f s: %llu writes (%llu frames), %llu refused; the game asked for room %llu times, none left on %llu; %llu purges (%llu frames dropped); %llu starts, %llu stops; queued now %d of %d frames (at most %d), state %d",
            ao(o->key)->id, dm_rel_s(), why ? why : "", (double)(now - o->last_ns) / 1e9, (unsigned long long)o->writes, (unsigned long long)o->frames, (unsigned long long)o->refused,
            (unsigned long long)o->polls, (unsigned long long)o->polls_full, (unsigned long long)o->purges, (unsigned long long)o->purged, (unsigned long long)o->starts, (unsigned long long)o->stops, o->queued, o->cap, o->peak_queued, o->state);
    o->writes = o->frames = o->refused = o->polls = o->polls_full = o->purges = o->purged = o->starts = o->stops = 0; o->peak_queued = o->queued; o->last_ns = now;
}
HLE_FORCE("_ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE", "connect to auddmg:u; the host has one output: its name", void, h_os_DefaultDev, char *name) {
    memset(name, 0, 0x100); memcpy(name, "AudioVirtualOutput", sizeof "AudioVirtualOutput");
}
HLE_FORCE("_ZN2nn5audio32GetVirtualOutputDevicePropertiesEPNS0_23VirtualDevicePropertiesERKNS0_15AudioDeviceNameE",
          "connect to auddmg:u; the host's virtual output properties", Result, h_os_Props, void *props, const char *dev) {
    if (!props || !dev || memcmp(dev, "AudioVirtualOutput", sizeof("AudioVirtualOutput") - 1)) return RES_FAIL;
    memset(props, 0, 0x10c);
    memcpy(props, dev, 0x100);
    return RES_OK;
}
// What a stream opens with: the device side converts any rate AudioOut takes, os_pcm16 every linear format. The query below gives the same answer, so a game that asks first and one that just opens agree
static bool os_format_ok(int f, int ch, int rate) { return f >= OS_PCM8 && f <= OS_FLOAT && ch > 0 && ch <= AO_MAXCH && (!rate || (rate >= RATE_MIN && rate <= RATE_MAX)); }
static void os_pcm16(int16_t *out, const void *data, size_t n, int fmt) {
    const uint8_t *b = data; const int32_t *w = data; const float *in = data;
    switch (fmt) {
    case OS_PCM8:  for (size_t i = 0; i < n; i++) out[i] = (int16_t)((int8_t)b[i] * 256); break;
    case OS_PCM16: memcpy(out, data, n * 2); break;
    case OS_PCM24: for (size_t i = 0; i < n; i++) out[i] = (int16_t)(b[3 * i + 1] | b[3 * i + 2] << 8); break;   // three bytes a sample, little endian: the upper two
    case OS_PCM32: for (size_t i = 0; i < n; i++) out[i] = (int16_t)(w[i] >> 16); break;
    default: for (size_t i = 0; i < n; i++) { float v = in[i] * 32767.0f; out[i] = (int16_t)(v > 32767.0f ? 32767 : v < -32768.0f ? -32768 : v); }
    }
}
static Result os_open(void *g, void *ev, const int32_t *fmt, int frames, void *lr) {
    int f = fmt[0], ch = fmt[1], rate = fmt[2];
    if (!os_format_ok(f, ch, rate) || frames <= 0) { LOG("[RED] OutputStream of sample format %d, %d channels, %d Hz, %d frames: not supported, the open fails", f, ch, rate, frames); return f < OS_PCM8 || f > OS_FLOAT ? AUD_BAD_FORMAT : ch <= 0 || ch > AO_MAXCH ? AUD_BAD_CHANNELS : frames <= 0 ? RES_FAIL : AUD_BAD_RATE; }
    if (!rate) rate = RATE;
    ostream *o = calloc(1, sizeof *o); if (!o) die("OutputStream calloc");
    pthread_mutex_init(&o->m, NULL); o->ch = ch; o->fmt = f; o->cap = frames; o->state = OS_STOPPED; o->format = (os_format){f, ch, rate};
    uint8_t param[8] = {0}; *(int32_t *)param = rate; *(uint16_t *)(param + 4) = (uint16_t)ch;
    Result r = au_open_at(o->key, ev, "OutputStream", param, lr);
    if (r) { free(o); return r; }
    objmap_put(g, o);
    return RES_OK;
}
HLE_FORCE("_ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEiiNS_4util10BitFlagSetILi32ENS0_16OutputStreamFlagEEE",
          "connect to auddmg:u; an AudioOut of the host's", Result, h_os_Open, void *g, void *ev, void *buf, size_t size, const char *dev, const int32_t *fmt, int frames, int threshold, uint32_t flags) {
    (void)buf; (void)size; (void)dev; (void)threshold; (void)flags;
    return os_open(g, ev, fmt, frames, __builtin_return_address(0));
}
HLE_FORCE("_ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii",
          "connect to auddmg:u (event, no flags); an AudioOut of the host's", Result, h_os_OpenEvent,
          void *g, void *ev, void *buf, size_t size, const char *dev, const int32_t *fmt, int frames, int threshold) {
    (void)buf; (void)size; (void)dev; (void)threshold;
    return os_open(g, ev, fmt, frames, __builtin_return_address(0));
}
HLE_FORCE("_ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEiNS_4util10BitFlagSetILi32ENS0_16OutputStreamFlagEEE",
          "connect to auddmg:u (no event: the game polls); an AudioOut of the host's", Result, h_os_OpenNoEv, void *g, void *buf, size_t size, const char *dev, const int32_t *fmt, int frames, uint32_t flags) {
    (void)buf; (void)size; (void)dev; (void)flags;
    return os_open(g, NULL, fmt, frames, __builtin_return_address(0));
}
HLE_FORCE("_ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEi",
          "connect to auddmg:u (no event, no flags); an AudioOut of the host's", Result, h_os_OpenPoll, void *g, void *buf, size_t size, const char *dev, const int32_t *fmt, int frames) {
    (void)buf; (void)size; (void)dev;
    return os_open(g, NULL, fmt, frames, __builtin_return_address(0));
}
HLE_FORCE("_ZN2nn5audio21GetOutputStreamFormatEPKNS0_16OutputStreamTypeE", "format the stream was opened with", const os_format *, h_os_Format, const void *g) { static const os_format none; ostream *o = os_of(g); return o ? &o->format : &none; }
HLE_FORCE("_ZN2nn5audio24ListVirtualOutputDevicesEPNS0_15AudioDeviceNameEi", "connect to auddmg:u; the host has one output", int, h_os_List, char *names, int n) {
    if (!names || n <= 0) return 0;
    h_os_DefaultDev(names); return 1;
}
HLE_FORCE("_ZN2nn5audio42IsVirtualOutputDeviceStreamFormatSupportedERKNS0_15AudioDeviceNameERKNS0_12StreamFormatE", "connect to auddmg:u; what a stream opens with", bool, h_os_FmtOk, const char *name, const os_format *f) {
    (void)name; return os_format_ok(f->format, f->channels, f->rate);
}
// A stream that has just started has its whole capacity free, so its event fires then too, not only as written blocks play: eFootball Kick-Off! waits for it before its first write
static Result os_started(ostream *o, void *lr) {
    Result r = au_start_at(o->key, lr); aout *a = ao(o->key);
    if (!r && a->event) notify_release(a);
    return r;
}
HLE_FORCE_BIG("_ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE", "start the stream's output", Result, h_os_Start, void *g) {
    ostream *o = os_of(g); if (!o) return RES_FAIL;
    o->state = OS_STARTED; pthread_mutex_lock(&o->m); o->starts++; os_log_stats(o, NULL); pthread_mutex_unlock(&o->m);
    return os_started(o, dm_bigstack_caller(__builtin_return_address(0)));
}
HLE_FORCE_BIG("_ZN2nn5audio18StartOutputStreamsEPKPNS0_16OutputStreamTypeEi", "start several streams' outputs", Result, h_os_StartN, void *const *gs, int n) {
    void *lr = dm_bigstack_caller(__builtin_return_address(0));
    for (int i = 0; i < n; i++) {
        ostream *o = os_of(gs[i]); if (!o) return RES_FAIL;
        o->state = OS_STARTED; pthread_mutex_lock(&o->m); o->starts++; pthread_mutex_unlock(&o->m);
        Result r = os_started(o, lr); if (r) return r;
    }
    return RES_OK;
}
HLE_FORCE_BIG("_ZN2nn5audio16StopOutputStreamEPNS0_16OutputStreamTypeE", "stop the stream's output", void, h_os_Stop, void *g) {
    ostream *o = os_of(g); if (!o) return;
    au_stop_at(o->key, dm_bigstack_caller(__builtin_return_address(0))); o->state = OS_STOPPED;
    pthread_mutex_lock(&o->m); o->stops++; os_log_stats(o, NULL); pthread_mutex_unlock(&o->m);
}
HLE_FORCE_BIG("_ZN2nn5audio17PurgeOutputStreamEPNS0_16OutputStreamTypeE", "drop the frames not yet played", void, h_os_Purge, void *g) {
    ostream *o = os_of(g); if (!o) return;
    pthread_mutex_lock(&o->m); os_reclaim(o); int before = o->queued; pthread_mutex_unlock(&o->m);
    aout *a = ao(o->key); if (!a) return;
    pthread_mutex_lock(&g_aos_lock);
    if (atomic_load_explicit(&a->state, memory_order_acquire) == STATE_STARTED) au_flush_playing(a);   // the blocks are freed below: not while the output still reads one
    else au_release_pending(a);
    pthread_mutex_unlock(&g_aos_lock);
    pthread_mutex_lock(&o->m); os_reclaim(o); o->purges++; if (before > o->queued) o->purged += (uint64_t)(before - o->queued); os_log_stats(o, NULL); pthread_mutex_unlock(&o->m);
}
HLE_FORCE_BIG("_ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE", "close the stream's output", void, h_os_Close, void *g) {
    ostream *o = objmap_get(g); if (!o) return;
    au_stop_at(o->key, NULL);
    pthread_mutex_lock(&o->m); os_reclaim(o); os_log_stats(o, " (closing)"); pthread_mutex_unlock(&o->m);
    au_close(o->key, dm_bigstack_caller(__builtin_return_address(0)));
    objmap_del(g); pthread_mutex_destroy(&o->m); free(o);
}
HLE_FORCE("_ZN2nn5audio20GetOutputStreamStateEPKNS0_16OutputStreamTypeE", "stream state: 0 not open, 1 stopped, 2 started", int, h_os_State, const void *g) {
    ostream *o = objmap_get(g); return o ? o->state : OS_NONE;
}
HLE_FORCE("_ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE", "frames the stream can take: the capacity less the frames queued", int, h_os_Free, const void *g) {
    ostream *o = os_of(g); if (!o) return 0;
    pthread_mutex_lock(&o->m); os_reclaim(o);
    int n = o->nblk >= QMAX - 1 ? 0 : o->cap - o->queued;
    o->polls++; if (n <= 0) o->polls_full++;
    os_log_stats(o, NULL);
    pthread_mutex_unlock(&o->m);
    return n < 0 ? 0 : n;
}
HLE_FORCE("_ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi", "frames to play: one 16-bit interleaved block on the stream's AudioOut", int, h_os_Write, void *g, const void *data, int frames) {
    ostream *o = os_of(g);
    if (!o || frames <= 0 || !data) return 0;
    pthread_mutex_lock(&o->m); os_reclaim(o);
    if (o->nblk >= QMAX - 1 || frames > o->cap - o->queued) { o->refused++; os_log_stats(o, NULL); pthread_mutex_unlock(&o->m); return 0; }
    oblock *k = malloc(sizeof *k + (size_t)frames * o->ch * 2); if (!k) die("OutputStream block malloc");
    os_pcm16(k->pcm, data, (size_t)frames * o->ch, o->fmt);
    k->b.ptr = k->pcm; k->b.cap = k->b.size = (uint64_t)frames * o->ch * 2; k->frames = frames;
    if (!h_au_Append(o->key, &k->b)) { o->refused++; pthread_mutex_unlock(&o->m); free(k); return 0; }
    o->queued += frames; o->nblk++;
    o->writes++; o->frames += (uint64_t)frames; if (o->queued > o->peak_queued) o->peak_queued = o->queued;
    os_log_stats(o, NULL);
    pthread_mutex_unlock(&o->m);
    return frames;
}
HLE_FORCE("_ZN2nn5audio19SetOutputStreamGainEPNS0_16OutputStreamTypeEfNS_8TimeSpanE", "stream gain: the AudioOut's volume, reached over the time asked for", void, h_os_Gain, void *g, float gain, int64_t fade) {
    ostream *o = os_of(g); if (!o) return;
    int64_t frames = fade > 0 ? (int64_t)((double)fade * (o->format.rate ? o->format.rate : RATE) / 1e9) : 0;
    atomic_store_explicit(&ao(o->key)->fade, (uint32_t)(frames < 1 << 30 ? frames : 1 << 30), memory_order_relaxed);
    h_au_SetVol(o->key, gain);
}
HLE_FORCE("_ZN2nn5audio31GetOutputStreamFilledFrameCountEPKNS0_16OutputStreamTypeE", "frames written and not yet played", int, h_os_Filled, const void *g) {
    ostream *o = os_of(g); if (!o) return 0;
    pthread_mutex_lock(&o->m); os_reclaim(o); int n = o->queued; pthread_mutex_unlock(&o->m);
    return n;
}
HLE_FORCE("_ZN2nn5audio33GetOutputStreamCapacityFrameCountEPKNS0_16OutputStreamTypeE", "frames the stream holds, as it was opened", int, h_os_Cap, const void *g) { ostream *o = os_of(g); return o ? o->cap : 0; }
HLE_FORCE("_ZN2nn5audio19GetOutputStreamGainEPKNS0_16OutputStreamTypeE", "stream gain: the AudioOut's volume", float, h_os_GetGain, const void *g) { ostream *o = os_of(g); return o ? h_au_GetVol(o->key) : 1.f; }
HLE_FORCE("_ZN2nn5audio19SetOutputStreamNameEPNS0_16OutputStreamTypeERKNS0_16OutputStreamNameE", "stream name (at most 63 bytes): kept", void, h_os_SetName, void *g, const char *name) { ostream *o = os_of(g); if (o) snprintf(o->name, 64, "%.63s", name); }
HLE_FORCE("_ZN2nn5audio19GetOutputStreamNameEPNS0_16OutputStreamNameEPKNS0_16OutputStreamTypeE", "stream name: as the game set it", void, h_os_GetName, char *name, const void *g) { ostream *o = os_of(g); if (o) memcpy(name, o->name, 64); else memset(name, 0, 64); }
HLE_FORCE_BIG("_ZN2nn5audio17StopOutputStreamsEPKPNS0_16OutputStreamTypeEi", "stop several streams' outputs", void, h_os_StopN, void *const *gs, int n) { for (int i = 0; i < n; i++) h_os_Stop(gs[i]); }
typedef struct { int64_t a, b, c; } os_stats;
HLE_FORCE("_ZN2nn5audio25GetOutputStreamStatisticsEPNS0_16OutputStreamTypeEb", "stream statistics: none kept", os_stats, h_os_Stats, void *g, int reset) {
    (void)g; (void)reset; os_stats s = {0}; return s;
}
// ---------- The Switch 2's built-in microphone ----------
// A Switch 2 lists it as RawAudioIn whether or not anything is plugged in, and Pikmin 4's Switch 2 program aborts when the list lacks it, when its properties cannot be read or when its stream
// does not open. The host records nothing, so it is a muted microphone: a stream opens, starts, stops and closes like any other and never has a frame. The Legend of Zelda: Ocarina of Time asks
// about its two streams whether it opened them or not (the SDK's versions read a null Impl), so every query also answers for a stream that is not open
typedef struct { os_format fmt; int cap; _Atomic int state; _Atomic float gain; char name[64]; } istream;
#define MIC_NAME "RawAudioIn"
static int is_mic(const char *name) { return name && !strncmp(name, MIC_NAME, 0x100); }   // NOLINT(bugprone-not-null-terminated-result): the compare ends at the literal's zero byte, 0x100 bounds only the game's name
static bool mic_format_ok(const os_format *f) { return (f->format == OS_FLOAT || f->format == OS_PCM16) && f->channels > 0 && f->rate >= 0; }
static void mic_name(char *out) { memset(out, 0, 0x100); memcpy(out, MIC_NAME, sizeof MIC_NAME); }
static Result is_open(void *g, void *ev, const char *dev, const os_format *fmt, int frames) {
    if (!is_mic(dev) || !mic_format_ok(fmt) || frames <= 0 || objmap_get(g)) { LOG("[RED] InputStream on %.64s (format %d, %d channels, %d Hz, %d frames): the open fails", dev, fmt->format, fmt->channels, fmt->rate, frames); return RES_FAIL; }
    istream *s = calloc(1, sizeof *s); if (!s) die("InputStream calloc");
    s->fmt = *fmt; if (!s->fmt.rate) s->fmt.rate = RATE; s->cap = frames; s->state = OS_STOPPED; s->gain = 1.0f;
    if (ev) hle_bind_system_event(ev, 1);
    objmap_put(g, s);
    LOGQ(audio, "audio InputStream on " MIC_NAME ": a muted microphone (%d channels, %d Hz, %d frames)", fmt->channels, fmt->rate, frames);
    return RES_OK;
}
HLE_FORCE("_ZN2nn5audio23ListVirtualInputDevicesEPNS0_15AudioDeviceNameEi", "connect to auddmg:u; the built-in microphone, muted", int, h_is_List, char *names, int n) { if (!names || n <= 0) return 0; mic_name(names); return 1; }
HLE_FORCE("_ZN2nn5audio28GetDefaultVirtualInputDeviceEPNS0_15AudioDeviceNameE", "connect to auddmg:u; the built-in microphone's name", void, h_is_DefaultDev, char *name) { mic_name(name); }
HLE_FORCE("_ZN2nn5audio26GetTrueRawAudioInputDeviceEPNS0_15AudioDeviceNameE", "connect to auddmg:u; the built-in microphone's name", void, h_is_RawDev, char *name) { mic_name(name); }
HLE_FORCE("_ZN2nn5audio31GetVirtualInputDevicePropertiesEPNS0_23VirtualDevicePropertiesERKNS0_15AudioDeviceNameE", "connect to auddmg:u; the built-in microphone's properties", Result, h_is_Props, void *props, const char *name) {
    if (!props || !is_mic(name)) return RES_FAIL;
    memset(props, 0, 0x10c); mic_name(props); return RES_OK;   // as the output's (h_os_Props)
}
HLE_FORCE("_ZN2nn5audio41IsVirtualInputDeviceStreamFormatSupportedERKNS0_15AudioDeviceNameERKNS0_12StreamFormatE", "connect to auddmg:u; what a stream opens with", bool, h_is_FmtOk, const char *name, const os_format *fmt) { return is_mic(name) && mic_format_ok(fmt); }
HLE_FORCE("_ZN2nn5audio15OpenInputStreamEPNS0_15InputStreamTypeEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEi", "connect to auddmg:u; a muted microphone's stream", Result, h_is_Open,
          void *g, void *buf, size_t size, const char *dev, const os_format *fmt, int frames) { (void)buf; (void)size; return is_open(g, NULL, dev, fmt, frames); }
HLE_FORCE("_ZN2nn5audio15OpenInputStreamEPNS0_15InputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii", "connect to auddmg:u; a muted microphone's stream, its event never signalled", Result, h_is_OpenEv,
          void *g, void *ev, void *buf, size_t size, const char *dev, const os_format *fmt, int frames, int threshold) { (void)buf; (void)size; (void)threshold; return is_open(g, ev, dev, fmt, frames); }
HLE_FORCE("_ZN2nn5audio16CloseInputStreamEPNS0_15InputStreamTypeE", "close the input stream", void, h_is_Close, void *g) { free(objmap_del(g)); }
HLE_FORCE("_ZN2nn5audio16StartInputStreamEPNS0_15InputStreamTypeE", "start the input stream", Result, h_is_Start, void *g) { istream *s = objmap_get(g); if (!s) return RES_FAIL; s->state = OS_STARTED; return RES_OK; }
HLE_FORCE("_ZN2nn5audio15StopInputStreamEPNS0_15InputStreamTypeE", "stop the input stream", void, h_is_Stop, void *g) { istream *s = objmap_get(g); if (s) s->state = OS_STOPPED; }
HLE_FORCE("_ZN2nn5audio19GetInputStreamStateEPKNS0_15InputStreamTypeE", "input stream state: 0 not open, 1 stopped, 2 started", int, h_is_State, const void *g) { istream *s = objmap_get(g); return s ? s->state : OS_NONE; }
HLE_FORCE("_ZN2nn5audio20GetInputStreamFormatEPKNS0_15InputStreamTypeE", "input stream format; 48 kHz mono PCM16 when not open", const os_format *, h_is_Format, const void *g) { static const os_format none = {OS_PCM16, 1, RATE}; istream *s = objmap_get(g); return s ? &s->fmt : &none; }   // 3DECKER-NX: from asterwake e43887c8 (GPL-3.0): by reference, as the output's
HLE_FORCE("_ZN2nn5audio15ReadInputStreamEPNS0_15InputStreamTypeEPvi", "input stream: nothing recorded", int, h_is_Read, void *g, void *buf, int frames) { (void)g; (void)buf; (void)frames; return 0; }
HLE_FORCE("_ZN2nn5audio30GetInputStreamFilledFrameCountEPKNS0_15InputStreamTypeE", "input stream: nothing recorded", int, h_is_Filled, const void *g) { (void)g; return 0; }
HLE_FORCE("_ZN2nn5audio16PurgeInputStreamEPNS0_15InputStreamTypeE", "input stream: nothing recorded", void, h_is_Purge, void *g) { (void)g; }
HLE_FORCE("_ZN2nn5audio24GetInputStreamStatisticsEPNS0_15InputStreamTypeEb", "input stream statistics: zero", os_stats, h_is_Stats, void *g, bool reset) { (void)g; (void)reset; os_stats s = {0}; return s; }
HLE_FORCE("_ZN2nn5audio28GetInputStreamFreeFrameCountEPKNS0_15InputStreamTypeE", "input stream: all of its capacity is free", int, h_is_Free, const void *g) { istream *s = objmap_get(g); return s ? s->cap : 0; }
HLE_FORCE("_ZN2nn5audio32GetInputStreamCapacityFrameCountEPKNS0_15InputStreamTypeE", "input stream capacity", int, h_is_Capacity, const void *g) { istream *s = objmap_get(g); return s ? s->cap : 0; }
HLE_FORCE("_ZN2nn5audio18GetInputStreamGainEPKNS0_15InputStreamTypeE", "input stream gain: as set, 1 at start", float, h_is_GetGain, const void *g) { istream *s = objmap_get(g); return s ? s->gain : 1.0f; }
HLE_FORCE("_ZN2nn5audio18SetInputStreamGainEPNS0_15InputStreamTypeEfNS_8TimeSpanE", "input stream gain: kept for the getter", void, h_is_SetGain, void *g, float gain, int64_t ramp_ns) { (void)ramp_ns; istream *s = objmap_get(g); if (s) s->gain = gain; }
HLE_FORCE("_ZN2nn5audio18SetInputStreamNameEPNS0_15InputStreamTypeERKNS0_15InputStreamNameE", "input stream name (at most 63 bytes): kept", void, h_is_SetName, void *g, const char *name) { istream *s = objmap_get(g); if (s) snprintf(s->name, 64, "%.63s", name); }
HLE_FORCE("_ZN2nn5audio18GetInputStreamNameEPNS0_15InputStreamNameEPKNS0_15InputStreamTypeE", "input stream name: as the game set it", void, h_is_GetName, char *name, const void *g) { istream *s = objmap_get(g); if (s) memcpy(name, s->name, 64); else *name = 0; }

// Host-internal PCM output (used by the in-process audio renderer, see hle_audren.c): the same AudioOut machinery (real output / silent sink / background take-over), keyed by a host-allocated dummy object
void *dm_pcmout_open(int ch) {
    void *key = calloc(1, 64); uint8_t param[8] = {0}; *(uint16_t *)(param + 4) = (uint16_t)ch;
    if (au_open_at(key, NULL, "AudioRenderer", param, NULL)) die("host PCM output cannot be opened");
    ao(key)->rel_sem = plat_sem_create(0);
    return key;
}
// Wait until the output releases a block, at most ms milliseconds (spurious returns are fine: the caller checks dm_pcmout_released again)
void dm_pcmout_wait(void *k, int ms) { plat_sem_wait_ns(ao(k)->rel_sem, (int64_t)ms * 1000000); }
void dm_pcmout_start(void *k) { au_start_at(k, NULL); }
void dm_pcmout_close(void *k) { au_close(k, NULL); free(k); }   // stop, take it out of the registry (frees its AOMAX slot), free it and its key
int dm_pcmout_append(void *k, void *b) { return (int)h_au_Append(k, b); }
void *dm_pcmout_released(void *k) { int more; return au_pop_released(ao(k), &more); }

// Front-end lifecycle / audio session interruption: suspend real audio output, with the silent sink taking over real-time consumption meanwhile (pacing unbroken); switch back to the AudioUnit on resume.
// The front end calls with 1 on going to background / interruption began, and with 0 on returning to foreground / interruption ended (shouldResume).
void dm_audio_suspend(int on) {
    pthread_mutex_lock(&g_aos_lock);
    if (g_suspended != on) {
        g_suspended = on; int failed = 0;
        for (int i = 0; i < AOMAX; i++) {
            aout *a = g_aos[i];
            if (!a || !a->au) continue;
            // While suspended the silent sink consumes in real time instead: otherwise buffers are no longer released, the FMOD output thread waits forever and the game's audio pacing stalls (same for an incoming call interruption)
            // The streams are closed, not only stopped, those of stopped outputs too: a sleep can freeze the endpoint they share, and one stream left open would keep it (aa_drop)
            if (on) { int playing = a->backend == BK_AU; if (playing) au_stop(a->au); aa_drop(a->au); if (playing) null_start(a); }
            else if (a->backend == BK_NULL) {
                // The session may still be held by someone else (back in the game with a call not yet hung up): not fatal, the silent sink keeps covering and the watchdog retries
                null_stop(a); a->stalled = 0; au_go(a, now_ns()); failed |= a->backend != BK_AU; }
        }
        LOGQ(audio, "audio %s", on ? "suspended (background / interruption)" : failed ? "resumed, an AudioUnit still refuses to start (retrying)" : "resumed (foreground / interruption ended)");
    }
    pthread_mutex_unlock(&g_aos_lock);
}
// The media services were reset (iOS): every AudioUnit is invalid. Create each output's unit again and restart the ones that were playing; the front end has set the audio session up again first
void dm_audio_reset(void) {
    pthread_mutex_lock(&g_aos_lock);
    for (int i = 0; i < AOMAX; i++) {
        aout *a = g_aos[i]; if (!a || !a->au) continue;
        int playing = a->backend == BK_AU;
        if (playing) { au_stop(a->au); a->backend = BK_NONE; }
        au_teardown(a->au);
        au_status_t st = au_create(a);
        if (st) LOG("[RED] audio #%d: no AudioUnit after the media services reset (status %d): this output stays silent", a->id, (int)st);
        if (playing) { if (a->au && !g_suspended) { a->stalled = 0; au_go(a, now_ns()); } else null_start(a); }
    }
    LOGQ(audio, "audio outputs set up again after the media services reset");
    pthread_mutex_unlock(&g_aos_lock);
}
