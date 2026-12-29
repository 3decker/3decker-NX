// The phone's sound output for the tests' arm64 build: a 48 kHz AAudio device that asks a started stream for one burst every 5 ms in real time, as audioserver does, and plays nothing.
// Linked only where a test does not bring calls of its own (t_audio_feed.c does)
#include <aaudio/AAudio.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
enum { DEV_RATE = 48000, BURST = 240, STARTED = 4, OPEN = 2 };
struct AAudioStreamBuilder { AAudioStream_dataCallback cb; void *ctx; int ch; };
struct AAudioStream { AAudioStream_dataCallback cb; void *ctx; int ch; pthread_t t; int run; _Atomic int stop, state; int32_t buf; };
aaudio_result_t AAudio_createStreamBuilder(AAudioStreamBuilder **b) { *b = calloc(1, sizeof **b); return *b ? AAUDIO_OK : AAUDIO_ERROR_NO_MEMORY; }
const char *AAudio_convertResultToText(aaudio_result_t r) { return r ? "an error" : "AAUDIO_OK"; }
const char *AAudio_convertStreamStateToText(aaudio_stream_state_t s) { (void)s; return "a state"; }
#define NOTHING(name) void AAudioStreamBuilder_set##name(AAudioStreamBuilder *b, int v) { (void)b; (void)v; }
NOTHING(Direction) NOTHING(PerformanceMode) NOTHING(SharingMode) NOTHING(Format) NOTHING(SampleRate) NOTHING(Usage) NOTHING(ContentType)
void AAudioStreamBuilder_setChannelCount(AAudioStreamBuilder *b, int ch) { b->ch = ch; }
void AAudioStreamBuilder_setDataCallback(AAudioStreamBuilder *b, AAudioStream_dataCallback cb, void *ctx) { b->cb = cb; b->ctx = ctx; }
void AAudioStreamBuilder_setErrorCallback(AAudioStreamBuilder *b, AAudioStream_errorCallback cb, void *ctx) { (void)b; (void)cb; (void)ctx; }
aaudio_result_t AAudioStreamBuilder_openStream(AAudioStreamBuilder *b, AAudioStream **s) {
    AAudioStream *n = calloc(1, sizeof *n); if (!n) return AAUDIO_ERROR_NO_MEMORY;
    n->cb = b->cb; n->ctx = b->ctx; n->ch = b->ch; n->buf = 2 * BURST; atomic_store(&n->state, OPEN); *s = n; return AAUDIO_OK;
}
aaudio_result_t AAudioStreamBuilder_delete(AAudioStreamBuilder *b) { free(b); return AAUDIO_OK; }
static void *device(void *p) {
    AAudioStream *s = p; int16_t *pcm = malloc((size_t)BURST * 2 * s->ch); struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    while (!atomic_load(&s->stop)) {
        s->cb(s, s->ctx, pcm, BURST);
        t.tv_nsec += 1000000000 / DEV_RATE * BURST; if (t.tv_nsec >= 1000000000) { t.tv_nsec -= 1000000000; t.tv_sec++; }
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, NULL);
    }
    free(pcm); return NULL;
}
aaudio_result_t AAudioStream_requestStart(AAudioStream *s) {
    if (s->run) return AAUDIO_OK;
    atomic_store(&s->stop, 0); if (pthread_create(&s->t, NULL, device, s)) return AAUDIO_ERROR_NO_MEMORY;
    s->run = 1; atomic_store(&s->state, STARTED); return AAUDIO_OK;
}
aaudio_result_t AAudioStream_requestStop(AAudioStream *s) {   // no callback runs once it returns
    if (s->run) { atomic_store(&s->stop, 1); pthread_join(s->t, NULL); s->run = 0; }
    atomic_store(&s->state, AAUDIO_STREAM_STATE_STOPPED); return AAUDIO_OK;
}
aaudio_result_t AAudioStream_close(AAudioStream *s) { AAudioStream_requestStop(s); free(s); return AAUDIO_OK; }
int32_t AAudioStream_getBufferCapacityInFrames(AAudioStream *s) { (void)s; return 16 * BURST; }
int32_t AAudioStream_getDeviceId(AAudioStream *s) { (void)s; return 1; }
int32_t AAudioStream_getFramesPerBurst(AAudioStream *s) { (void)s; return BURST; }
int32_t AAudioStream_getPerformanceMode(AAudioStream *s) { (void)s; return AAUDIO_PERFORMANCE_MODE_LOW_LATENCY; }
int32_t AAudioStream_getSampleRate(AAudioStream *s) { (void)s; return DEV_RATE; }
int32_t AAudioStream_getSharingMode(AAudioStream *s) { (void)s; return AAUDIO_SHARING_MODE_SHARED; }
aaudio_stream_state_t AAudioStream_getState(AAudioStream *s) { return atomic_load(&s->state); }
aaudio_result_t AAudioStream_setBufferSizeInFrames(AAudioStream *s, int32_t n) { return s->buf = n; }
aaudio_result_t AAudioStream_waitForStateChange(AAudioStream *s, aaudio_stream_state_t was, aaudio_stream_state_t *now, int64_t ns) { (void)was; (void)ns; *now = atomic_load(&s->state); return AAUDIO_OK; }
