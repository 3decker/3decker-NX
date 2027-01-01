// 3DECKER-NX: UDP sockets that stay inside the game's own process (DM_NET_LOCAL_UDP=1, off by default; a profile option). CryEngine's network thread (Crysis Remastered 1 to 3)
// makes two datagram sockets on 127.0.0.1 to wake itself, offline too; without them its missions never finish loading. Divinity: Original Sin 2's single player is a server and a client that talk the same way. Nothing leaves the process: only 127.0.0.0/8 and the
// wildcard address are taken, no host socket is made. The idea is seedds/nxnative's (MIT, docs/reference/services.md); the code is ours. Included by hle_net.c.
// A socket is an entry of the eventfd table (used == 2) whose count is its queued datagrams, so Poll, Select, Close and Fcntl serve both
#include <stdlib.h>
enum { LU_USED = 2, LU_MAX_BYTES = 256 * 1024, LU_MAX_DGRAM = 65507, LU_PEEK = 2, LU_DONTWAIT = 0x80,
       LU_EDESTADDRREQ = 89, LU_EMSGSIZE = 90, LU_EADDRINUSE = 98, LU_EADDRNOTAVAIL = 99, LU_ENETUNREACH = 101, LU_ENOTCONN = 107 };   // Linux's numbers, as Horizon's bsd service
typedef struct lu_pkt { struct lu_pkt *next; uint32_t addr; uint16_t port; uint32_t n; uint8_t d[]; } lu_pkt;
static struct { lu_pkt *head, *tail; size_t bytes; uint32_t addr, paddr; uint16_t port, pport; int64_t rcv_ms; } g_lu[EFD_MAX];   // addresses and ports in host order; under g_efd_mu
static int lu_on(void) { static int on = -1; if (on < 0) { const char *e = getenv("DM_NET_LOCAL_UDP"); on = e && atoi(e) != 0; } return on; }
static int lu_slot(int fd) { int i = efd_slot(fd); return i >= 0 && g_efd[i].used == LU_USED ? i : -1; }   // caller holds g_efd_mu
static void lu_free(int i) { lu_pkt *p = g_lu[i].head; while (p) { lu_pkt *q = p->next; free(p); p = q; } memset(&g_lu[i], 0, sizeof g_lu[i]); }   // caller holds g_efd_mu
static uint32_t lu_be32(const uint8_t *p) { return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3]; }
static int lu_get(const void *sa, uint32_t len, uint32_t *a, uint16_t *p) {   // sockaddr_in: u8 length, u8 family 2, port and address in network order
    const uint8_t *b = sa; if (!b || len < 8 || b[1] != 2) return 0;
    *p = (uint16_t)(b[2] << 8 | b[3]); *a = lu_be32(b + 4); return 1;
}
static void lu_put(void *sa, uint32_t *len, uint32_t a, uint16_t p) {
    uint8_t b[16] = {16, 2, (uint8_t)(p >> 8), (uint8_t)p, (uint8_t)(a >> 24), (uint8_t)(a >> 16), (uint8_t)(a >> 8), (uint8_t)a};
    if (!len) return;
    if (sa) memcpy(sa, b, *len < 16 ? *len : 16);
    *len = 16;
}
static int lu_local(uint32_t a) { return !a || a >> 24 == 127; }
static int lu_taken(int self, uint32_t a, uint16_t p) { for (int i = 0; i < EFD_MAX; i++) if (i != self && g_efd[i].used == LU_USED && g_lu[i].port == p && (!a || !g_lu[i].addr || g_lu[i].addr == a)) return 1; return 0; }
static int lu_bind(int i, uint32_t a, uint16_t p) {   // 0 or an error number
    if (!lu_local(a)) return LU_EADDRNOTAVAIL;
    if (g_lu[i].port) return SK_EINVAL;
    if (p) { if (lu_taken(i, a, p)) return LU_EADDRINUSE; }
    else { for (p = 49152; p && lu_taken(i, 0, p); p++) {} if (!p) return LU_EADDRINUSE; }
    g_lu[i].addr = a; g_lu[i].port = p; return 0;
}
static int lu_socket(int family, int type, int proto) {   // 0: not one of these, else the descriptor or -1
    if (!lu_on() || family != 2 || (type & 15) != 2 || (proto && proto != 17)) return 0;
    pthread_mutex_lock(&g_efd_mu); int i = 0;
    while (i < EFD_MAX && g_efd[i].used) i++;
    if (i < EFD_MAX) { memset(&g_efd[i], 0, sizeof g_efd[i]); lu_free(i); g_efd[i].used = LU_USED; g_efd[i].nonblock = (type & 0x20000000) != 0; g_lu[i].rcv_ms = -1; }
    pthread_mutex_unlock(&g_efd_mu);
    if (i == EFD_MAX) return efd_err(24, 24);   // EMFILE
    { static _Atomic int once; if (!atomic_exchange(&once, 1)) LOG("socket: a datagram socket inside this process (DM_NET_LOCAL_UDP, descriptor %d)", EFD_BASE + i); }
    HLE_NOTE("own UDP socket");   // the count in [asked]
    return EFD_BASE + i;
}
int dm_ludp_on(void) { return lu_on(); }
int dm_ludp_socket(int family, int type, int proto) { return lu_socket(family, type, proto); }   // for hle_offline.c's Socket(int, int, int): 0 when it is not one of these
// Each dm_ludp_<call> takes the arguments of coop_vnet_<call> and answers 1 with the result in *r, or 0 when the descriptor is not a local socket
#define LU_IN int i; if (!lu_on()) return 0; pthread_mutex_lock(&g_efd_mu); i = lu_slot(s); if (i < 0) { pthread_mutex_unlock(&g_efd_mu); return 0; } int e = 0; *r = 0
#define LU_OUT pthread_mutex_unlock(&g_efd_mu); if (e) *r = efd_err(e, e); return 1
int dm_ludp_bind(int64_t *r, int s, const void *sa, uint32_t len) { LU_IN; uint32_t a; uint16_t p; e = lu_get(sa, len, &a, &p) ? lu_bind(i, a, p) : SK_EINVAL; LU_OUT; }
int dm_ludp_connect(int64_t *r, int s, const void *sa, uint32_t len) {
    LU_IN; uint32_t a; uint16_t p;
    if (!lu_get(sa, len, &a, &p)) { if (sa && len >= 2 && !((const uint8_t *)sa)[1]) g_lu[i].paddr = g_lu[i].pport = 0; else e = SK_EINVAL; }   // AF_UNSPEC: no peer
    else if (!lu_local(a)) e = LU_ENETUNREACH;
    else if (g_lu[i].port || !(e = lu_bind(i, 0, 0))) { g_lu[i].paddr = a ? a : 0x7f000001; g_lu[i].pport = p; }
    LU_OUT;
}
int dm_ludp_shutdown(int64_t *r, int s) { LU_IN; (void)i; LU_OUT; }   // nothing to end: a datagram socket has no stream, and Close frees it
int dm_ludp_getsockname(int64_t *r, int s, void *sa, uint32_t *len) { LU_IN; lu_put(sa, len, g_lu[i].addr, g_lu[i].port); LU_OUT; }
int dm_ludp_getpeername(int64_t *r, int s, void *sa, uint32_t *len) { LU_IN; if (g_lu[i].pport) lu_put(sa, len, g_lu[i].paddr, g_lu[i].pport); else e = LU_ENOTCONN; LU_OUT; }
int dm_ludp_setsockopt(int64_t *r, int s, int l, int o, const void *v, uint32_t n) {   // every option is accepted; SO_RCVTIMEO (0x1006, a timeval) is the one that changes anything here
    LU_IN; if (l == 0xffff && o == 0x1006 && v && n >= 16) { int64_t t[2]; memcpy(t, v, 16); int64_t ms = t[0] * 1000 + t[1] / 1000; g_lu[i].rcv_ms = ms > 0 ? ms : -1; }
    LU_OUT;
}
int dm_ludp_getsockopt(int64_t *r, int s, int l, int o, void *v, uint32_t *n) {   // SO_TYPE, and the buffer sizes; any other reads 0 (SO_ERROR: none)
    LU_IN; int32_t x = l == 0xffff ? o == 0x1008 ? 2 : o == 0x1001 || o == 0x1002 ? LU_MAX_BYTES : 0 : 0;
    if (n && v) { uint32_t k = *n < 4 ? *n : 4; memset(v, 0, *n); memcpy(v, &x, k); *n = k; }
    LU_OUT;
}
int dm_ludp_fcntl(int64_t *r, int s, int cmd, int v) {
    LU_IN; if (cmd == SK_F_GETFL) *r = g_efd[i].nonblock ? 0x800 : 0;   // O_NONBLOCK as the guest's C library has it (0x800; 4 is taken too, as for an eventfd)
    else if (cmd == SK_F_SETFL) g_efd[i].nonblock = (v & (0x800 | SK_O_NONBLOCK)) != 0;
    else if (cmd != SK_F_GETFD && cmd != SK_F_SETFD) e = SK_EINVAL;
    LU_OUT;
}
int dm_ludp_ioctl(int64_t *r, int s, uint32_t req, void *d) {   // FIONREAD, FIONBIO
    LU_IN; if (!d) e = SK_EINVAL;
    else if (req == 0x4004667f) *(int32_t *)d = g_lu[i].head ? (int32_t)g_lu[i].head->n : 0;
    else if (req == 0x8004667e) g_efd[i].nonblock = *(const int32_t *)d != 0;
    else e = SK_EINVAL;
    LU_OUT;
}
int dm_ludp_sendto(int64_t *r, int s, const void *b, uint64_t n, int f, const void *sa, uint32_t len) {
    (void)f; LU_IN; uint32_t a = g_lu[i].paddr; uint16_t p = g_lu[i].pport; lu_pkt *k = NULL; int to = -1;
    if (sa && !lu_get(sa, len, &a, &p)) e = SK_EINVAL;
    else if (!p) e = LU_EDESTADDRREQ;
    else if (n > LU_MAX_DGRAM) e = LU_EMSGSIZE;
    else if (!lu_local(a)) e = LU_ENETUNREACH;   // nothing leaves the process
    else if (g_lu[i].port || !(e = lu_bind(i, 0, 0))) {
        if (!a) a = 0x7f000001;
        for (int j = 0; j < EFD_MAX; j++) if (g_efd[j].used == LU_USED && g_lu[j].port == p && (!g_lu[j].addr || g_lu[j].addr == a)) to = j;
        uint32_t from = g_lu[i].addr ? g_lu[i].addr : 0x7f000001;
        if (to >= 0 && g_lu[to].pport && (g_lu[to].pport != g_lu[i].port || g_lu[to].paddr != from)) to = -1;   // a connected socket hears its peer only
        // no receiver, or a full one: the datagram is lost and the sender hears nothing, as with UDP
        if (to >= 0 && g_lu[to].bytes + n <= LU_MAX_BYTES && (k = malloc(sizeof *k + n))) {
            *k = (lu_pkt){NULL, from, g_lu[i].port, (uint32_t)n}; if (n) memcpy(k->d, b, n);
            if (g_lu[to].tail) g_lu[to].tail->next = k; else g_lu[to].head = k;
            g_lu[to].tail = k; g_lu[to].bytes += n; g_efd[to].count++; pthread_cond_broadcast(&g_efd_cv);
        }
        *r = (int64_t)n;
    }
    LU_OUT;
}
int dm_ludp_recvfrom(int64_t *r, int s, void *b, uint64_t n, int f, void *sa, uint32_t *len) {
    LU_IN; int64_t left = g_lu[i].rcv_ms;
    while ((i = lu_slot(s)) >= 0 && !g_lu[i].head && !g_efd[i].nonblock && !(f & LU_DONTWAIT) && left) { int64_t w = left < 0 || left > 100 ? 100 : left; efd_wait(w); if (left > 0) left -= w; }
    lu_pkt *k = i >= 0 ? g_lu[i].head : NULL;
    if (i < 0) e = SK_EBADF;
    else if (!k) e = SK_EAGAIN;
    else {
        uint64_t c = n < k->n ? n : k->n; if (c) memcpy(b, k->d, c);
        if (sa) lu_put(sa, len, k->addr, k->port);
        *r = (int64_t)c;
        if (!(f & LU_PEEK)) { if (!(g_lu[i].head = k->next)) g_lu[i].tail = NULL; g_lu[i].bytes -= k->n; g_efd[i].count--; free(k); }
    }
    LU_OUT;
}
