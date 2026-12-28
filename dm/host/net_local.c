// Sockets between a game's own threads while the network is off: TCP and UDP on 127.x.x.x / 0.0.0.0 and event descriptors, all in this process. For a profile with net_local_sockets on
// (net_local.h): World War Z's campaign runs its server inside the game and joins it over 127.0.0.1. No host socket is ever opened here: an address that is not this machine's own fails
// with ENETDOWN, as with the service off, and no file of the system's network interface is included.
// From nxnative dm/host/hle_net.c (c29bd1516c, https://github.com/seedds/nxnative, MIT, Copyright (c) 2026 seedds) without its network mode. 3DECKER-NX: the waits are this host's
// native waits, left without the lock (hle_net.c efd_wait), and a failed call sets this host's socket error code and the C library's errno (dm_sk_seterr, Linux's numbers).
// dm/tools/tests/test_net_local.py runs it on a PC
#include "hle.h"
#include "net_local.h"
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>

void dm_guest_sleep_ns(int64_t ns);
// For dm_lsk_state: how many calls failed (an empty non-blocking socket, EAGAIN, is not one), and the last one with its error; of a refused option, the level and the option
static _Atomic unsigned g_sk_bad; static const char *_Atomic g_sk_bad_call; static _Atomic int g_sk_bad_err, g_sk_bad_level, g_sk_bad_option;
static int sk_error_at(int error, const char *call) {
    if (error != 11) { atomic_fetch_add(&g_sk_bad, 1); atomic_store(&g_sk_bad_call, call); atomic_store(&g_sk_bad_err, error); }
    dm_sk_seterr(error); return -1;
}
#define sk_error(error) sk_error_at(error, __func__)
#define sk_fail() sk_error(100)   // ENETDOWN
static int sk_idle(int64_t ms) { dm_thread_native_wait(1); dm_guest_sleep_ns((ms < 0 ? 100 : ms) * 1000000); dm_thread_native_wait(0); return 0; }
typedef struct { int32_t fd; int16_t events, revents; } sk_pollfd;
enum { EFD_MAX = 64, SK_POLLIN = 1, SK_POLLPRI = 2, SK_POLLOUT = 4, SK_POLLERR = 8, SK_POLLHUP = 0x10, SK_POLLNVAL = 0x20, SK_POLLRDNORM = 0x40, SK_POLLWRNORM = 4,
       SK_EBADF = 9, SK_EAGAIN = 11, SK_EINVAL = 22, SK_EPIPE = 32, SK_EDESTADDRREQ = 89, SK_EMSGSIZE = 90, SK_ENOPROTOOPT = 92, SK_EOPNOTSUPP = 95,
       SK_EADDRINUSE = 98, SK_ENOBUFS = 105, SK_EISCONN = 106, SK_ENOTCONN = 107, SK_ECONNREFUSED = 111,
       SK_NONBLOCK = 0x800, SK_MSG_PEEK = 2, SK_MSG_WAITALL = 0x40, SK_MSG_DONTWAIT = 0x80, SK_EFD = 1, SK_UDP = 2, SK_TCP = 3,
       SK_SOCK_NONBLOCK = 0x20000000, SK_SOCK_CLOEXEC = 0x10000000,   // in a socket() type, above its low four bits
       SK_UDP_MAX = 65507, SK_QUEUE_MAX = 1024 * 1024, SK_PACKET_MAX = 256, SK_DEFAULT_BUF = 256 * 1024, SK_BACKLOG_MAX = 16, SK_PIPE_INIT_CAP = 4096 };
typedef struct sk_packet { struct sk_packet *next; uint32_t addr; uint16_t port; size_t size; uint8_t data[]; } sk_packet;
typedef struct sk_pipe {
    struct sk_pipe *accept_next;
    uint8_t *buf[2];
    size_t cap[2], max_cap[2], head[2], len[2];
    int shut_write[2], closed[2], refs;
    uint32_t addr[2];
    uint16_t port[2];
} sk_pipe;
static struct {
    uint64_t count, generation; int used, flags, fdflags;
    uint32_t addr, peer_addr; uint16_t port, peer_port;
    int connected, listening, accepted, backlog, accept_count, pipe_side;
    int shut_read, shut_write, reuse, broadcast, keepalive, nosigpipe, nodelay, linger_on, linger_sec;
    int rcvbuf, sndbuf, ip_tos, ip_ttl, mcast_ttl, mcast_loop;
    int no_offload;   // SO_NO_OFFLOAD (0x4000) | SO_NO_DDP (0x8000) as set: FreeBSD's offload hints, which a socket keeps and a local socket has no use for
    int64_t recv_timeout, send_timeout; sk_packet *head, *tail; size_t queued; unsigned packets;
    sk_pipe *pipe, *accept_head, *accept_tail;
} g_efd[EFD_MAX];
static uint64_t g_sk_generation, g_sk_sent, g_sk_taken, g_sk_lost;   // datagrams queued for a socket, read from one, and sent to a port nobody has or a full queue
static uint16_t g_sk_ephemeral = 49152;
static pthread_mutex_t g_efd_m = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_efd_c = PTHREAD_COND_INITIALIZER;
static void sk_wait(int64_t ns) {   // waits for a change, at most ns and 100 ms; the caller holds g_efd_m and looks at everything again after it
    if (ns > 100000000) ns = 100000000;
    struct timespec ts; clock_gettime(CLOCK_REALTIME, &ts);
    ns += ts.tv_nsec; ts.tv_sec += ns / 1000000000; ts.tv_nsec = ns % 1000000000;
    dm_thread_native_wait(1);
    pthread_cond_timedwait(&g_efd_c, &g_efd_m, &ts);
    pthread_mutex_unlock(&g_efd_m); dm_thread_native_wait(0); pthread_mutex_lock(&g_efd_m);   // a thread stopped here must not hold the lock
}
static int sk_slot(int fd) { return fd >= DM_LSK_FD_BASE && fd < DM_LSK_FD_BASE + EFD_MAX ? fd - DM_LSK_FD_BASE : -1; }
static int sk_is_sock(int kind) { return kind == SK_UDP || kind == SK_TCP; }
static int sk_kind_locked(int fd) { int s = sk_slot(fd); return s >= 0 ? g_efd[s].used : 0; }
static int efd_used(int fd) { return sk_kind_locked(fd) == SK_EFD; }
static void sk_pipe_release_locked(sk_pipe *pipe, int side) {
    if (!pipe) return;
    pipe->shut_write[side] = 1;
    pipe->closed[side] = 1;
    if (--pipe->refs <= 0) { free(pipe->buf[0]); free(pipe->buf[1]); free(pipe); }
}
static long sk_pipe_write_locked(sk_pipe *pipe, int dst, const uint8_t *src, size_t n) {
    size_t avail = pipe->len[dst] < pipe->max_cap[dst] ? pipe->max_cap[dst] - pipe->len[dst] : 0;
    size_t take = n < avail ? n : avail;
    if (!take) return 0;
    size_t need = pipe->len[dst] + take;
    if (need > pipe->cap[dst]) {
        size_t ncap = pipe->cap[dst] ? pipe->cap[dst] : SK_PIPE_INIT_CAP;
        while (ncap < need && ncap < pipe->max_cap[dst]) ncap = ncap > pipe->max_cap[dst] / 2 ? pipe->max_cap[dst] : ncap * 2;
        if (ncap < need) ncap = need;
        uint8_t *nb = malloc(ncap);
        if (!nb) return -SK_ENOBUFS;
        if (pipe->len[dst]) {
            size_t first = pipe->cap[dst] - pipe->head[dst];
            if (first > pipe->len[dst]) first = pipe->len[dst];
            memcpy(nb, pipe->buf[dst] + pipe->head[dst], first);
            if (pipe->len[dst] > first) memcpy(nb + first, pipe->buf[dst], pipe->len[dst] - first);
        }
        free(pipe->buf[dst]); pipe->buf[dst] = nb; pipe->cap[dst] = ncap; pipe->head[dst] = 0;
    }
    size_t tail = (pipe->head[dst] + pipe->len[dst]) % pipe->cap[dst];
    size_t first = pipe->cap[dst] - tail;
    if (first > take) first = take;
    memcpy(pipe->buf[dst] + tail, src, first);
    if (take > first) memcpy(pipe->buf[dst], src + first, take - first);
    pipe->len[dst] += take;
    return (long)take;
}
static size_t sk_pipe_read_locked(sk_pipe *pipe, int src, uint8_t *dst, size_t n, int peek) {
    size_t take = n < pipe->len[src] ? n : pipe->len[src];
    if (!take) return 0;
    size_t first = pipe->cap[src] - pipe->head[src];
    if (first > take) first = take;
    memcpy(dst, pipe->buf[src] + pipe->head[src], first);
    if (take > first) memcpy(dst + first, pipe->buf[src], take - first);
    if (!peek) {
        pipe->head[src] = (pipe->head[src] + take) % pipe->cap[src];
        pipe->len[src] -= take;
        if (!pipe->len[src]) pipe->head[src] = 0;
    }
    return take;
}
static int sk_new_locked(int kind) {
    for (int i = 0; i < EFD_MAX; i++) if (!g_efd[i].used) {
        memset(&g_efd[i], 0, sizeof g_efd[i]); g_efd[i].used = kind; g_efd[i].generation = ++g_sk_generation;
        g_efd[i].rcvbuf = g_efd[i].sndbuf = SK_DEFAULT_BUF; g_efd[i].ip_ttl = 64; g_efd[i].mcast_ttl = 1; g_efd[i].mcast_loop = 1; return i;
    }
    return -24;   // EMFILE
}
int dm_lsk_eventfd(uint64_t v, int flags) {
    dm_host_mutex_lock(&g_efd_m); int s = sk_new_locked(SK_EFD);
    if (s >= 0) { g_efd[s].count = v; g_efd[s].flags = flags; }
    pthread_mutex_unlock(&g_efd_m); return s < 0 ? sk_error(-s) : DM_LSK_FD_BASE + s;
}
// The type's SOCK_NONBLOCK and SOCK_CLOEXEC bits set O_NONBLOCK and FD_CLOEXEC from creation, as Fcntl(F_SETFL / F_SETFD) would. DOOM (2016) creates its lobby's
// UDP socket as SOCK_DGRAM | SOCK_NONBLOCK (main+0xa74f0); refused as an unknown type, it warned and retried 24 times a second from its title screen on.
int dm_lsk_socket(int family, int type, int protocol) {
    unsigned base = (unsigned)type & 0xf, flags = (unsigned)type & ~0xfu;
    if (family != 2 || (flags & ~(unsigned)(SK_SOCK_NONBLOCK | SK_SOCK_CLOEXEC))) return sk_fail();
    int kind = 0;
    if (base == 2 && (!protocol || protocol == 17)) kind = SK_UDP;
    else if (base == 1 && (!protocol || protocol == 6)) kind = SK_TCP;
    else return sk_fail();
    dm_host_mutex_lock(&g_efd_m); int s = sk_new_locked(kind);
    if (s >= 0) { g_efd[s].flags = flags & SK_SOCK_NONBLOCK ? SK_NONBLOCK : 0; g_efd[s].fdflags = flags & SK_SOCK_CLOEXEC ? 1 : 0; }
    pthread_mutex_unlock(&g_efd_m); return s < 0 ? sk_error(-s) : DM_LSK_FD_BASE + s;
}
int dm_lsk_close(int fd) {
    int s = sk_slot(fd);
    if (s < 0) return sk_fail();
    dm_host_mutex_lock(&g_efd_m);
    if (!g_efd[s].used) { pthread_mutex_unlock(&g_efd_m); return sk_fail(); }
    sk_packet *p = g_efd[s].head;
    while (p) { sk_packet *next = p->next; free(p); p = next; }
    g_efd[s].head = g_efd[s].tail = NULL;
    if (g_efd[s].pipe) { sk_pipe_release_locked(g_efd[s].pipe, g_efd[s].pipe_side); g_efd[s].pipe = NULL; }
    for (sk_pipe *q = g_efd[s].accept_head; q;) { sk_pipe *next = q->accept_next; q->accept_next = NULL; sk_pipe_release_locked(q, 1); q = next; }
    g_efd[s].accept_head = g_efd[s].accept_tail = NULL; g_efd[s].accept_count = 0; g_efd[s].listening = 0;
    g_efd[s].used = 0; pthread_cond_broadcast(&g_efd_c);
    pthread_mutex_unlock(&g_efd_m); return 0;
}
int dm_lsk_eventfd_read(int fd, uint64_t *out) {
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int r = -1, err = 0;
    uint64_t gen = g_efd[s].used == SK_EFD ? g_efd[s].generation : 0;
    for (;;) {
        if (g_efd[s].used != SK_EFD || g_efd[s].generation != gen) { err = SK_EBADF; break; }
        uint64_t *c = &g_efd[s].count; int f = g_efd[s].flags;
        if (*c) { if (f & 1) { *out = 1; *c -= 1; } else { *out = *c; *c = 0; } r = 0; break; }
        if (f & 6) { err = SK_EAGAIN; break; }
        sk_wait(dm_detclock_enabled() ? 1000000 : 100000000);
    }
    pthread_mutex_unlock(&g_efd_m); return r < 0 ? sk_error(err) : 0;
}
int dm_lsk_eventfd_write(int fd, uint64_t v) {
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int ok = g_efd[s].used == SK_EFD;
    if (ok) { g_efd[s].count += v; pthread_cond_broadcast(&g_efd_c); }
    pthread_mutex_unlock(&g_efd_m); return ok ? 0 : sk_error(SK_EBADF);
}
// sockaddr_in is {u8 length, u8 family, u16 port, u32 address, padding}, port/address in network byte order.
// The internal sin_len byte is ignored, as Horizon's bsd service does (FreeBSD's getsockaddr takes the caller's length argument).
static int sk_addr_read(const void *a, unsigned n, uint32_t *addr, uint16_t *port) {
    if (!a || n < 16) return sk_error(SK_EINVAL);
    const uint8_t *b = a;
    if (b[1] != 2) return sk_error(SK_EINVAL);
    *port = (uint16_t)((unsigned)b[2] << 8 | b[3]);
    *addr = (uint32_t)b[4] << 24 | (uint32_t)b[5] << 16 | (uint32_t)b[6] << 8 | b[7];
    if (*addr && (*addr >> 24) != 127) return sk_fail();
    return 0;
}
static void sk_addr_write(void *a, unsigned *n, uint32_t addr, uint16_t port) {
    if (!a || !n) return;
    uint8_t b[16] = {16, 2, (uint8_t)(port >> 8), (uint8_t)port, (uint8_t)(addr >> 24), (uint8_t)(addr >> 16), (uint8_t)(addr >> 8), (uint8_t)addr};
    memcpy(a, b, *n < sizeof b ? *n : sizeof b); *n = sizeof b;
}
static int sk_port_free(int slot, uint32_t addr, uint16_t port) {
    int kind = g_efd[slot].used;
    for (int i = 0; i < EFD_MAX; i++) if (i != slot && g_efd[i].used == kind && !g_efd[i].accepted && g_efd[i].port == port && (!addr || !g_efd[i].addr || addr == g_efd[i].addr)) {
        int both = g_efd[i].reuse & g_efd[slot].reuse;
        if (!(both & 0x200) && !((both & 4) && addr != g_efd[i].addr)) return 0;
    }
    return 1;
}
static int sk_bind_locked(int slot, uint32_t addr, uint16_t port) {
    if (g_efd[slot].port) return SK_EINVAL;
    if (!port) {
        for (unsigned i = 0; i < 16384; i++) {
            uint16_t candidate = g_sk_ephemeral; g_sk_ephemeral = candidate == 65535 ? 49152 : (uint16_t)(candidate + 1);
            if (sk_port_free(slot, addr, candidate)) { port = candidate; break; }
        }
        if (!port) return SK_EADDRINUSE;
    } else if (!sk_port_free(slot, addr, port)) return SK_EADDRINUSE;
    g_efd[slot].addr = addr; g_efd[slot].port = port; return 0;
}
int dm_lsk_bind(int fd, const void *a, unsigned n) {
    uint32_t addr; uint16_t port; if (sk_addr_read(a, n, &addr, &port)) return -1;
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m);
    int err = !sk_is_sock(g_efd[s].used) ? SK_EBADF : (g_efd[s].used == SK_TCP && (g_efd[s].listening || g_efd[s].connected)) ? SK_EINVAL : sk_bind_locked(s, addr, port);
    pthread_mutex_unlock(&g_efd_m);
    return err ? sk_error(err) : 0;
}
int dm_lsk_connect(int fd, const void *a, unsigned n) {
    uint32_t addr = 0; uint16_t port = 0; int disconnect = a && n >= 2 && ((const uint8_t *)a)[1] == 0;
    if (!disconnect && sk_addr_read(a, n, &addr, &port)) return -1;
    if (!disconnect && !port) return sk_error(SK_EINVAL);
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int err = 0;
    if (g_efd[s].used == SK_UDP) {
        if (!g_efd[s].port && (err = sk_bind_locked(s, 0, 0))) {}
        else { g_efd[s].connected = !disconnect; g_efd[s].peer_addr = addr ? addr : 0x7f000001; g_efd[s].peer_port = port; }
    } else if (g_efd[s].used == SK_TCP) {
        if (disconnect || g_efd[s].listening) err = SK_EINVAL;
        else if (g_efd[s].connected) err = SK_EISCONN;
        else {
            uint32_t target_addr = addr ? addr : 0x7f000001;
            int listener = -1;
            for (int i = 0; i < EFD_MAX; i++) if (g_efd[i].used == SK_TCP && g_efd[i].listening && g_efd[i].port == port && (!g_efd[i].addr || g_efd[i].addr == target_addr)) {
                if (listener < 0 || (g_efd[i].addr && !g_efd[listener].addr)) listener = i;
            }
            if (listener < 0 || g_efd[listener].accept_count >= g_efd[listener].backlog) err = SK_ECONNREFUSED;
            else if (!g_efd[s].port && (err = sk_bind_locked(s, 0, 0))) {}
            else {
                sk_pipe *pipe = calloc(1, sizeof *pipe);
                if (!pipe) err = SK_ENOBUFS;
                else {
                    pipe->refs = 2;
                    pipe->max_cap[0] = (size_t)g_efd[s].rcvbuf;
                    pipe->max_cap[1] = (size_t)g_efd[listener].rcvbuf;
                    pipe->addr[0] = g_efd[s].addr ? g_efd[s].addr : 0x7f000001;
                    pipe->port[0] = g_efd[s].port;
                    pipe->addr[1] = g_efd[listener].addr ? g_efd[listener].addr : target_addr;
                    pipe->port[1] = g_efd[listener].port;
                    g_efd[s].pipe = pipe; g_efd[s].pipe_side = 0; g_efd[s].connected = 1;
                    g_efd[s].peer_addr = pipe->addr[1]; g_efd[s].peer_port = pipe->port[1];
                    if (g_efd[listener].accept_tail) g_efd[listener].accept_tail->accept_next = pipe;
                    else g_efd[listener].accept_head = pipe;
                    g_efd[listener].accept_tail = pipe; g_efd[listener].accept_count++;
                    pthread_cond_broadcast(&g_efd_c);
                }
            }
        }
    } else err = SK_EBADF;
    pthread_mutex_unlock(&g_efd_m); return err ? sk_error(err) : 0;
}
int dm_lsk_name(int fd, void *a, unsigned *n, int peer) {
    if (!a || !n) return sk_error(SK_EINVAL);
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int err = 0;
    if (!sk_is_sock(g_efd[s].used)) err = SK_EBADF;
    else {
        if (peer && !g_efd[s].connected) err = SK_ENOTCONN;
        else sk_addr_write(a, n, peer ? g_efd[s].peer_addr : g_efd[s].addr, peer ? g_efd[s].peer_port : g_efd[s].port);
    }
    pthread_mutex_unlock(&g_efd_m); return err ? sk_error(err) : 0;
}
int dm_lsk_shutdown(int fd, int how) {
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int err = 0;
    if (!sk_is_sock(g_efd[s].used)) err = SK_EBADF;
    else if (how < 0 || how > 2) err = SK_EINVAL;
    else {
        if (!g_efd[s].connected) err = SK_ENOTCONN;
        else {
            if (how != 1) g_efd[s].shut_read = 1;
            if (how != 0) {
                g_efd[s].shut_write = 1;
                if (g_efd[s].pipe) g_efd[s].pipe->shut_write[g_efd[s].pipe_side] = 1;
            }
            pthread_cond_broadcast(&g_efd_c);
        }
    }
    pthread_mutex_unlock(&g_efd_m); return err ? sk_error(err) : 0;
}
int dm_lsk_fcntl(int fd, int cmd, int value) {
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int r = 0, err = 0;
    if (!g_efd[s].used) err = SK_EBADF;
    else {
        if (cmd == 1) r = g_efd[s].fdflags;
        else if (cmd == 2) g_efd[s].fdflags = value & 1;
        else if (cmd == 3) r = g_efd[s].used == SK_EFD ? (g_efd[s].flags & 6 ? SK_NONBLOCK : 0) : g_efd[s].flags;
        else if (cmd == 4) { if (g_efd[s].used == SK_EFD) g_efd[s].flags = (g_efd[s].flags & ~6) | (value & SK_NONBLOCK ? 2 : 0); else g_efd[s].flags = value & SK_NONBLOCK; }
        else err = SK_EINVAL;
    }
    pthread_mutex_unlock(&g_efd_m); return err ? sk_error(err) : r;
}
int dm_lsk_setopt(int fd, int level, int option, const void *value, unsigned size) {
    if (!value) return sk_error(SK_EINVAL);
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int err = 0;
    if (!sk_is_sock(g_efd[s].used)) err = SK_EBADF;
    else if (level == 0xffff && (option == 0x1006 || option == 0x1005) && size >= 16) {
        int64_t tv[2]; memcpy(tv, value, sizeof tv);
        if (tv[0] < 0 || tv[0] > INT64_MAX / 1000000000 - 1 || tv[1] < 0 || tv[1] >= 1000000) err = SK_EINVAL;
        else if (option == 0x1006) g_efd[s].recv_timeout = tv[0] * 1000000000 + tv[1] * 1000;
        else g_efd[s].send_timeout = tv[0] * 1000000000 + tv[1] * 1000;
    } else if (level == 0xffff && option == 0x80) {
        if (size < 8) err = SK_EINVAL;
        else { int lg[2]; memcpy(lg, value, sizeof lg); g_efd[s].linger_on = !!lg[0]; g_efd[s].linger_sec = lg[1]; }
    } else if (level == 0xffff && size >= sizeof(int)) {
        int v; memcpy(&v, value, sizeof v);
        if (option == 4 || option == 0x200) { g_efd[s].reuse &= ~option; if (v) g_efd[s].reuse |= option; }
        // Horizon's sockets are FreeBSD's, where SO_NO_OFFLOAD and SO_NO_DDP are plain so_options bits any socket takes. Crysis 3 Remastered's CryNetwork sets
        // SO_NO_OFFLOAD on its two wake-up sockets at start-up (main+0x102666c) and gives up its socket manager for a null one when the call fails
        else if (option == 0x4000 || option == 0x8000) { g_efd[s].no_offload &= ~option; if (v) g_efd[s].no_offload |= option; }
        else if (option == 8) g_efd[s].keepalive = !!v;
        else if (option == 0x20) g_efd[s].broadcast = !!v;
        else if (option == 0x800) g_efd[s].nosigpipe = !!v;
        else if (option == 0x1001 || option == 0x1002) {
            if (v <= 0) err = SK_EINVAL;
            else {
                if (v > SK_QUEUE_MAX) v = SK_QUEUE_MAX;
                if (option == 0x1001) g_efd[s].sndbuf = v;
                else {
                    g_efd[s].rcvbuf = v;
                    if (g_efd[s].pipe) {
                        int side = g_efd[s].pipe_side;
                        size_t mc = (size_t)v;
                        if (mc < g_efd[s].pipe->len[side]) mc = g_efd[s].pipe->len[side];
                        g_efd[s].pipe->max_cap[side] = mc;
                        pthread_cond_broadcast(&g_efd_c);
                    }
                }
            }
        } else err = SK_ENOPROTOOPT;
    } else if (level == 6 && g_efd[s].used == SK_TCP) {
        if (option == 1) {
            if (size < sizeof(int)) err = SK_EINVAL;
            else { int v; memcpy(&v, value, sizeof v); g_efd[s].nodelay = !!v; }
        } else err = SK_ENOPROTOOPT;
    } else if (level == 0) {
        // Basic IPPROTO_IP options (IP_TOS, IP_TTL, IP_MULTICAST_TTL, IP_MULTICAST_LOOP) used by UE4 FUdpSocketBuilder on local UDP sockets.
        int v = 0;
        if (option == 3 || option == 4) {
            if (size < sizeof(int)) err = SK_EINVAL;
            else {
                memcpy(&v, value, sizeof v);
                if (option == 4 && (v < 0 || v > 255)) err = SK_EINVAL;
                else if (option == 3) g_efd[s].ip_tos = v;
                else g_efd[s].ip_ttl = v;
            }
        } else if (option == 10 || option == 11) {
            if (size == 1) v = *(const uint8_t *)value;
            else if (size >= sizeof(int)) memcpy(&v, value, sizeof v);
            else err = SK_EINVAL;
            if (!err) {
                if (option == 10) { if (v < 0 || v > 255) err = SK_EINVAL; else g_efd[s].mcast_ttl = v; }
                else g_efd[s].mcast_loop = !!v;
            }
        } else err = SK_ENOPROTOOPT;
    } else err = SK_ENOPROTOOPT;
    if (err == SK_ENOPROTOOPT) { atomic_store(&g_sk_bad_level, level); atomic_store(&g_sk_bad_option, option); }
    pthread_mutex_unlock(&g_efd_m); return err ? sk_error(err) : 0;
}
int dm_lsk_getopt(int fd, int level, int option, void *value, unsigned *size) {
    if (!value || !size) return sk_error(SK_EINVAL);
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int err = 0, v = 0;
    if (!sk_is_sock(g_efd[s].used)) err = SK_EBADF;
    else if (level == 0) {
        if (option == 3 || option == 4) {
            if (*size < sizeof v) err = SK_EINVAL;
            else { v = option == 3 ? g_efd[s].ip_tos : g_efd[s].ip_ttl; memcpy(value, &v, sizeof v); *size = sizeof v; }
        } else if (option == 10 || option == 11) {
            v = option == 10 ? g_efd[s].mcast_ttl : g_efd[s].mcast_loop;
            if (*size == 1) { *(uint8_t *)value = (uint8_t)v; *size = 1; }
            else if (*size >= sizeof v) { memcpy(value, &v, sizeof v); *size = sizeof v; }
            else err = SK_EINVAL;
        } else err = SK_ENOPROTOOPT;
    } else if (level == 6 && g_efd[s].used == SK_TCP) {
        if (option == 1) {
            if (*size < sizeof v) err = SK_EINVAL;
            else { v = g_efd[s].nodelay; memcpy(value, &v, sizeof v); *size = sizeof v; }
        } else err = SK_ENOPROTOOPT;
    } else if (level != 0xffff) err = SK_ENOPROTOOPT;
    else if ((option == 0x1006 || option == 0x1005) && *size >= 16) {
        int64_t ns = option == 0x1006 ? g_efd[s].recv_timeout : g_efd[s].send_timeout;
        int64_t tv[2] = {ns / 1000000000, ns % 1000000000 / 1000}; memcpy(value, tv, sizeof tv); *size = sizeof tv;
    } else if (option == 0x80) {
        if (*size < 8) err = SK_EINVAL;
        else { int lg[2] = {g_efd[s].linger_on, g_efd[s].linger_sec}; memcpy(value, lg, sizeof lg); *size = sizeof lg; }
    } else if (*size < sizeof v) err = SK_EINVAL;
    else {
        if (option == 0x1008) v = g_efd[s].used == SK_TCP ? 1 : 2;
        else if (option == 0x1007) v = 0;
        else if (option == 0x1016) v = g_efd[s].used == SK_TCP ? 6 : 17;
        else if (option == 2) v = !!g_efd[s].listening;
        else if (option == 4 || option == 0x200) v = !!(g_efd[s].reuse & option);
        else if (option == 8) v = g_efd[s].keepalive;
        else if (option == 0x4000 || option == 0x8000) v = g_efd[s].no_offload & option;   // FreeBSD returns the option's bit
        else if (option == 0x20) v = g_efd[s].broadcast;
        else if (option == 0x800) v = g_efd[s].nosigpipe;
        else if (option == 0x1001) v = g_efd[s].sndbuf; else if (option == 0x1002) v = g_efd[s].rcvbuf;
        else err = SK_ENOPROTOOPT;
        if (!err) { memcpy(value, &v, sizeof v); *size = sizeof v; }
    }
    pthread_mutex_unlock(&g_efd_m); return err ? sk_error(err) : 0;
}
long dm_lsk_sendto(int fd, const void *data, unsigned long n, int flags, const void *a, unsigned al) {
    if (!data && n) return sk_error(SK_EINVAL);
    if (flags & ~(SK_MSG_DONTWAIT | 4 | 0x20000)) return sk_error(SK_EOPNOTSUPP);
    uint32_t addr = 0; uint16_t port = 0; if (a && sk_addr_read(a, al, &addr, &port)) return -1;
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); long r = -1; int err = 0;
    if (g_efd[s].used == SK_TCP) {
        if (!g_efd[s].connected || !g_efd[s].pipe) { err = SK_ENOTCONN; goto done; }
        if (!n) { r = 0; goto done; }
        uint64_t gen = g_efd[s].generation, start = guest_ns();
        for (;;) {
            if (g_efd[s].used != SK_TCP || g_efd[s].generation != gen) { err = SK_EBADF; break; }
            sk_pipe *pipe = g_efd[s].pipe;
            int side = g_efd[s].pipe_side, peer = 1 - side;
            if (!pipe) { err = SK_ENOTCONN; break; }
            if (g_efd[s].shut_write || pipe->shut_write[side] || pipe->closed[peer]) { err = SK_EPIPE; break; }
            long wrote = sk_pipe_write_locked(pipe, peer, data, n);
            if (wrote < 0) { err = (int)-wrote; break; }
            if (wrote > 0) { pthread_cond_broadcast(&g_efd_c); r = wrote; break; }
            if (flags & SK_MSG_DONTWAIT || g_efd[s].flags & SK_NONBLOCK) { err = SK_EAGAIN; break; }
            int64_t left = g_efd[s].send_timeout ? g_efd[s].send_timeout - (int64_t)(guest_ns() - start) : 100000000;
            if (left <= 0) { err = SK_EAGAIN; break; }
            if (dm_detclock_enabled() && left > 1000000) left = 1000000;
            sk_wait(left);
        }
        goto done;
    }
    if (g_efd[s].used != SK_UDP) { err = SK_EBADF; goto done; }
    if (n > SK_UDP_MAX) { err = SK_EMSGSIZE; goto done; }
    if (g_efd[s].shut_write) { err = SK_EPIPE; goto done; }
    if (!a) { if (!g_efd[s].connected) { err = SK_EDESTADDRREQ; goto done; } addr = g_efd[s].peer_addr; port = g_efd[s].peer_port; }
    if (!port) { err = SK_EINVAL; goto done; }
    if (!addr) addr = 0x7f000001;
    if (!g_efd[s].port && (err = sk_bind_locked(s, 0, 0))) goto done;
    uint32_t src = g_efd[s].addr ? g_efd[s].addr : 0x7f000001;
    int target = -1, specificity = -1;
    for (int i = 0; i < EFD_MAX; i++) if (g_efd[i].used == SK_UDP && !g_efd[i].shut_read && g_efd[i].port == port && (!g_efd[i].addr || g_efd[i].addr == addr)) {
        if (g_efd[i].connected && (g_efd[i].peer_addr != src || g_efd[i].peer_port != g_efd[s].port)) continue;
        int score = (g_efd[i].addr != 0) + 2 * g_efd[i].connected;
        if (score > specificity) { target = i; specificity = score; }
    }
    if (target >= 0) { int i = target;
        // UDP drops a datagram when the receive queue is full; the sender still succeeds, as it has no delivery acknowledgement.
        if (g_efd[i].packets < SK_PACKET_MAX && n <= (size_t)g_efd[i].rcvbuf && g_efd[i].queued <= (size_t)g_efd[i].rcvbuf - n) {
            sk_packet *p = malloc(sizeof *p + n);
            if (!p) { err = SK_ENOBUFS; goto done; }
            p->next = NULL; p->addr = src; p->port = g_efd[s].port; p->size = n; if (n) memcpy(p->data, data, n);
            if (g_efd[i].tail) g_efd[i].tail->next = p; else g_efd[i].head = p;
            g_efd[i].tail = p; g_efd[i].queued += n; g_efd[i].packets++; g_sk_sent++; pthread_cond_broadcast(&g_efd_c);
        } else g_sk_lost++;
    } else g_sk_lost++;
    r = (long)n;
done:
    pthread_mutex_unlock(&g_efd_m); if (r < 0) sk_error(err); return r;
}
long dm_lsk_read(int fd, void *data, unsigned long size) {
    dm_host_mutex_lock(&g_efd_m); int event = efd_used(fd); pthread_mutex_unlock(&g_efd_m);
    if (!event) return dm_lsk_recvfrom(fd, data, size, 0, NULL, NULL);
    if (!data || size < sizeof(uint64_t)) return sk_error(SK_EINVAL);
    uint64_t v; if (dm_lsk_eventfd_read(fd, &v)) return -1; memcpy(data, &v, sizeof v); return sizeof v;
}
long dm_lsk_write(int fd, const void *data, unsigned long size) {
    dm_host_mutex_lock(&g_efd_m); int event = efd_used(fd); pthread_mutex_unlock(&g_efd_m);
    if (!event) return dm_lsk_sendto(fd, data, size, 0, NULL, 0);
    if (!data || size < sizeof(uint64_t)) return sk_error(SK_EINVAL);
    uint64_t v; memcpy(&v, data, sizeof v); return dm_lsk_eventfd_write(fd, v) ? -1 : (long)sizeof v;
}
long dm_lsk_recvfrom(int fd, void *data, unsigned long n, int flags, void *a, unsigned *al) {
    if ((!data && n) || (a && !al)) return sk_error(SK_EINVAL);
    if (flags & ~(SK_MSG_DONTWAIT | SK_MSG_PEEK | SK_MSG_WAITALL)) return sk_error(SK_EOPNOTSUPP);
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); long r = -1; int err = 0;
    if (g_efd[s].used == SK_TCP) {
        if (!g_efd[s].connected || !g_efd[s].pipe) { err = SK_ENOTCONN; goto done; }
        if (!n) { r = 0; goto done; }
        uint64_t gen = g_efd[s].generation, start = guest_ns();
        size_t total = 0;
        for (;;) {
            if (g_efd[s].used != SK_TCP || g_efd[s].generation != gen) { err = SK_EBADF; break; }
            if (g_efd[s].shut_read) { r = (long)total; break; }
            sk_pipe *pipe = g_efd[s].pipe;
            int side = g_efd[s].pipe_side, peer = 1 - side;
            if (!pipe) { err = SK_ENOTCONN; break; }
            if (pipe->len[side]) {
                size_t got = sk_pipe_read_locked(pipe, side, (uint8_t *)data + total, n - total, !!(flags & SK_MSG_PEEK));
                total += got;
                if (!(flags & SK_MSG_PEEK)) pthread_cond_broadcast(&g_efd_c);
                if ((flags & SK_MSG_PEEK) || !(flags & SK_MSG_WAITALL) || total == n) {
                    if (al) *al = 0;
                    r = (long)total; break;
                }
                continue;
            }
            if (pipe->shut_write[peer] || pipe->closed[peer]) {
                if (total && al) *al = 0;
                r = (long)total; break;
            }
            if (flags & SK_MSG_DONTWAIT || g_efd[s].flags & SK_NONBLOCK) {
                if (total) { if (al) *al = 0; r = (long)total; }
                else err = SK_EAGAIN;
                break;
            }
            int64_t left = g_efd[s].recv_timeout ? g_efd[s].recv_timeout - (int64_t)(guest_ns() - start) : 100000000;
            if (left <= 0) {
                if (total) { if (al) *al = 0; r = (long)total; }
                else err = SK_EAGAIN;
                break;
            }
            if (dm_detclock_enabled() && left > 1000000) left = 1000000;
            sk_wait(left);
        }
        goto done;
    }
    if (g_efd[s].used != SK_UDP) { err = SK_EBADF; goto done; }
    if (flags & SK_MSG_WAITALL) { err = SK_EOPNOTSUPP; goto done; }
    uint64_t gen = g_efd[s].generation, start = guest_ns();
    for (;;) {
        if (g_efd[s].used != SK_UDP || g_efd[s].generation != gen) { err = SK_EBADF; break; }
        sk_packet *p = g_efd[s].head;
        if (p) {
            size_t copied = n < p->size ? n : p->size; if (copied) memcpy(data, p->data, copied); sk_addr_write(a, al, p->addr, p->port); r = (long)copied;
            if (!(flags & SK_MSG_PEEK)) { g_efd[s].head = p->next; if (!p->next) g_efd[s].tail = NULL; g_efd[s].queued -= p->size; g_efd[s].packets--; g_sk_taken++; free(p); }
            break;
        }
        if (g_efd[s].shut_read) { r = 0; break; }
        if (flags & SK_MSG_DONTWAIT || g_efd[s].flags & SK_NONBLOCK) { err = SK_EAGAIN; break; }
        int64_t left = g_efd[s].recv_timeout ? g_efd[s].recv_timeout - (int64_t)(guest_ns() - start) : 100000000;
        if (left <= 0) { err = SK_EAGAIN; break; }
        if (dm_detclock_enabled() && left > 1000000) left = 1000000;
        sk_wait(left);
    }
done:
    pthread_mutex_unlock(&g_efd_m); if (r < 0) sk_error(err); return r;
}
// Closed/reused descriptors from this wait report POLLNVAL. Descriptors the host never made retain the prior offline behavior: nothing ready at the timeout.
static int efd_ready(sk_pollfd *p, uint64_t n, uint64_t open, const uint64_t generation[EFD_MAX]) {
    int ready = 0;
    for (uint64_t i = 0; i < n; i++) {
        p[i].revents = 0; int s = sk_slot(p[i].fd);
        if (s < 0 || !(open >> s & 1)) continue;
        if (!g_efd[s].used || g_efd[s].generation != generation[s]) { p[i].revents = SK_POLLNVAL; ready++; continue; }
        if (g_efd[s].used == SK_TCP) {
            if (g_efd[s].listening) {
                if (g_efd[s].accept_head) p[i].revents |= p[i].events & (SK_POLLIN | SK_POLLRDNORM);
            } else if (g_efd[s].connected && g_efd[s].pipe) {
                sk_pipe *pipe = g_efd[s].pipe;
                int side = g_efd[s].pipe_side, peer = 1 - side;
                if (pipe->len[side] || pipe->shut_write[peer] || pipe->closed[peer] || g_efd[s].shut_read)
                    p[i].revents |= p[i].events & (SK_POLLIN | SK_POLLRDNORM);
                if (!g_efd[s].shut_write && !pipe->shut_write[side] && !pipe->closed[peer] && pipe->len[peer] < pipe->max_cap[peer])
                    p[i].revents |= p[i].events & (SK_POLLOUT | SK_POLLWRNORM);
                if (pipe->closed[peer]) p[i].revents |= SK_POLLHUP;
            }
        } else {
            if (g_efd[s].used == SK_EFD ? g_efd[s].count != 0 : (g_efd[s].head != NULL || g_efd[s].shut_read)) p[i].revents |= p[i].events & (SK_POLLIN | SK_POLLRDNORM);
            if (g_efd[s].used == SK_EFD || !g_efd[s].shut_write) p[i].revents |= p[i].events & (SK_POLLOUT | SK_POLLWRNORM);
        }
        if (p[i].revents) ready++;
    }
    return ready;
}
int dm_lsk_poll(void *fds, uint64_t n, int ms) {
    sk_pollfd *p = fds; uint64_t open = 0, generation[EFD_MAX] = {0};
    if (!p && n) return sk_error(SK_EINVAL);
    dm_host_mutex_lock(&g_efd_m);
    for (uint64_t i = 0; i < n; i++) {
        int s = sk_slot(p[i].fd);
        if (s >= 0 && g_efd[s].used) { open |= 1ull << s; generation[s] = g_efd[s].generation; }
    }
    for (uint64_t i = 0; i < n; i++) p[i].revents = 0;
    if (!open) { pthread_mutex_unlock(&g_efd_m); return sk_idle(ms); }
    // Periodically return from an endless wait, as before, so guest garbage collection/shutdown can observe a thread outside the host hook.
    int64_t limit = (ms < 0 ? 100 : (int64_t)ms) * 1000000; uint64_t start = guest_ns(); int ready;
    while (!(ready = efd_ready(p, n, open, generation))) {
        int64_t left = limit - (int64_t)(guest_ns() - start); if (left <= 0) break;
        sk_wait(dm_detclock_enabled() && left > 1000000 ? 1000000 : left);
    }
    pthread_mutex_unlock(&g_efd_m); return ready;
}
// fd_set is 1024 bits; timeval is {i64 seconds, i64 microseconds}. Only this service's descriptors can become ready. As in BSD, the result counts every bit set across the sets
int dm_lsk_select(int nfds, uint64_t *r, uint64_t *w, uint64_t *e, const int64_t *tv) {
    if (nfds < 0 || (tv && (tv[0] < 0 || tv[1] < 0 || tv[1] >= 1000000))) return sk_error(SK_EINVAL);
    if (nfds > 1024) nfds = 1024;
    uint64_t *sets[3] = {r, w, e}; static const int16_t ask[3] = {SK_POLLIN, SK_POLLOUT, 0};
    sk_pollfd p[EFD_MAX]; int np = 0;
    for (int fd = DM_LSK_FD_BASE; fd < nfds && fd < DM_LSK_FD_BASE + EFD_MAX; fd++) { int in = 0; int16_t ev = 0;
        for (int k = 0; k < 3; k++) if (sets[k] && sets[k][fd >> 6] >> (fd & 63) & 1) { in = 1; ev |= ask[k]; }
        if (in) p[np++] = (sk_pollfd){fd, ev, 0};
    }
    int64_t ms = tv ? (tv[0] > 0x7fffffff / 1000 ? 0x7fffffff : tv[0] * 1000 + tv[1] / 1000) : -1;
    if (ms > 0x7fffffff) ms = 0x7fffffff;
    if (dm_lsk_poll(p, (uint64_t)np, (int)ms) < 0) return -1;
    for (int i = 0; i < np; i++) if (p[i].revents & SK_POLLNVAL) return sk_error(SK_EBADF);
    for (int k = 0; k < 3; k++) if (sets[k]) for (int fd = 0; fd < nfds; fd++) sets[k][fd >> 6] &= ~(1ull << (fd & 63));
    int n = 0;
    for (int i = 0; i < np; i++) {
        int gone = p[i].revents & (SK_POLLERR | SK_POLLHUP);   // an error or hangup makes a read or write return at once, so select reports it ready
        uint64_t bit = 1ull << (p[i].fd & 63); int at = p[i].fd >> 6;
        if ((p[i].revents & (SK_POLLIN | SK_POLLRDNORM) || (gone && p[i].events & SK_POLLIN)) && r) { r[at] |= bit; n++; }
        if ((p[i].revents & SK_POLLOUT || (gone && p[i].events & SK_POLLOUT)) && w) { w[at] |= bit; n++; }
    }
    return n;
}
int dm_lsk_listen(int fd, int backlog) {
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int err = 0;
    if (g_efd[s].used != SK_TCP) err = g_efd[s].used == SK_UDP ? SK_EOPNOTSUPP : SK_EBADF;
    else if (g_efd[s].connected) err = SK_EINVAL;
    else if (!g_efd[s].port && (err = sk_bind_locked(s, 0, 0))) {}
    else {
        g_efd[s].listening = 1;
        g_efd[s].backlog = backlog <= 0 ? 1 : backlog > SK_BACKLOG_MAX ? SK_BACKLOG_MAX : backlog;
    }
    pthread_mutex_unlock(&g_efd_m); return err ? sk_error(err) : 0;
}
int dm_lsk_accept(int fd, void *a, unsigned *n) {
    if (a && !n) return sk_error(SK_EINVAL);
    int s = sk_slot(fd);
    if (s < 0) return sk_error(SK_EBADF);
    dm_host_mutex_lock(&g_efd_m); int r = -1, err = 0;
    if (g_efd[s].used != SK_TCP) { err = g_efd[s].used == SK_UDP ? SK_EOPNOTSUPP : SK_EBADF; goto done; }
    if (!g_efd[s].listening) { err = SK_EINVAL; goto done; }
    uint64_t gen = g_efd[s].generation, start = guest_ns();
    for (;;) {
        if (g_efd[s].used != SK_TCP || g_efd[s].generation != gen || !g_efd[s].listening) { err = SK_EBADF; break; }
        if (g_efd[s].accept_head) {
            int acc = sk_new_locked(SK_TCP);
            if (acc < 0) { err = -acc; break; }
            sk_pipe *pipe = g_efd[s].accept_head;
            g_efd[s].accept_head = pipe->accept_next;
            if (!g_efd[s].accept_head) g_efd[s].accept_tail = NULL;
            pipe->accept_next = NULL; g_efd[s].accept_count--;
            g_efd[acc].pipe = pipe; g_efd[acc].pipe_side = 1; g_efd[acc].connected = 1; g_efd[acc].accepted = 1;
            g_efd[acc].flags = g_efd[s].flags; g_efd[acc].reuse = g_efd[s].reuse;
            g_efd[acc].rcvbuf = g_efd[s].rcvbuf; g_efd[acc].sndbuf = g_efd[s].sndbuf;
            g_efd[acc].nodelay = g_efd[s].nodelay; g_efd[acc].keepalive = g_efd[s].keepalive;
            g_efd[acc].nosigpipe = g_efd[s].nosigpipe; g_efd[acc].no_offload = g_efd[s].no_offload;
            g_efd[acc].addr = pipe->addr[1]; g_efd[acc].port = pipe->port[1];
            g_efd[acc].peer_addr = pipe->addr[0]; g_efd[acc].peer_port = pipe->port[0];
            sk_addr_write(a, n, g_efd[acc].peer_addr, g_efd[acc].peer_port);
            r = DM_LSK_FD_BASE + acc; break;
        }
        if (g_efd[s].flags & SK_NONBLOCK) { err = SK_EAGAIN; break; }
        int64_t left = g_efd[s].recv_timeout ? g_efd[s].recv_timeout - (int64_t)(guest_ns() - start) : 100000000;
        if (left <= 0) { err = SK_EAGAIN; break; }
        if (dm_detclock_enabled() && left > 1000000) left = 1000000;
        sk_wait(left);
    }
done:
    pthread_mutex_unlock(&g_efd_m); return r < 0 ? sk_error(err) : r;
}
// The sockets in one line, for the log of a picture that stopped (hle_thread.c still_report): which are open, with their ports, and whether anything goes through them
void dm_lsk_state(char *out, size_t n) {
    dm_host_mutex_lock(&g_efd_m); size_t o = 0; int events = 0, any = 0;
    for (int i = 0; i < EFD_MAX && o < n; i++) {
        if (g_efd[i].used == SK_EFD) events++;
        if (!sk_is_sock(g_efd[i].used)) continue;
        o += (size_t)snprintf(out + o, n - o, "%s%s port %u%s", any++ ? ", " : "open: ", g_efd[i].used == SK_TCP ? "TCP" : "UDP", g_efd[i].port, g_efd[i].listening ? " listening" : "");
        if (o < n && g_efd[i].connected) o += (size_t)snprintf(out + o, n - o, " to %u", g_efd[i].peer_port);
        if (o < n && g_efd[i].packets) o += (size_t)snprintf(out + o, n - o, " (%u unread)", g_efd[i].packets);
    }
    if (o < n) o += (size_t)snprintf(out + o, n - o, "%s; %d event descriptors; datagrams %llu delivered, %llu read, %llu lost; ", any ? "" : "none open", events,
                                     (unsigned long long)g_sk_sent, (unsigned long long)g_sk_taken, (unsigned long long)g_sk_lost);
    pthread_mutex_unlock(&g_efd_m);
    unsigned bad = atomic_load(&g_sk_bad); const char *call = atomic_load(&g_sk_bad_call); int err = atomic_load(&g_sk_bad_err);
    if (o < n) o += (size_t)snprintf(out + o, n - o, "%u calls failed", bad);
    if (o < n && bad && call) o += (size_t)snprintf(out + o, n - o, ", the last %s with %d", call, err);
    if (o < n && atomic_load(&g_sk_bad_option)) snprintf(out + o, n - o, "; option %#x of level %#x refused", (unsigned)atomic_load(&g_sk_bad_option), (unsigned)atomic_load(&g_sk_bad_level));
}
