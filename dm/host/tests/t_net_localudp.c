// Datagram sockets inside the process (net_localudp.h, DM_NET_LOCAL_UDP): off, a socket fails as before; on, what CryEngine's wake-up sockets do, and datagram rules
#include "../hle_net.c"
void dm_thread_native_wait(int entering) { (void)entering; }
void dm_guest_sleep_ns(int64_t ns) { struct timespec t = {ns / 1000000000, ns % 1000000000}; nanosleep(&t, NULL); }
static int g_errno;
static int *errno_loc(void) { return &g_errno; }
void *guest_sym(const char *name) { return !strcmp(name, "__errno_location") ? (void *)errno_loc : NULL; }
static int fails;
#define CHECK(c, s) do { if (!(c)) { fails++; printf("✗ %s\n", s); } } while (0)
static void addr(uint8_t *b, uint32_t a, int port) { uint8_t v[16] = {16, 2, (uint8_t)(port >> 8), (uint8_t)port, (uint8_t)(a >> 24), (uint8_t)(a >> 16), (uint8_t)(a >> 8), (uint8_t)a}; memcpy(b, v, 16); }
static int g_to;
static void *late(void *p) { (void)p; dm_guest_sleep_ns(50000000); uint8_t a[16]; addr(a, 0x7f000001, 0x401); dm_ludp_sendto(&(int64_t){0}, g_to, "w", 1, 0, a, 16); return NULL; }
int main(int argc, char **argv) {
    (void)argv;
#ifdef _WIN32
    if (argc == 1) _putenv("DM_NET_LOCAL_UDP=1");
#else
    if (argc == 1) setenv("DM_NET_LOCAL_UDP", "1", 1);
#endif
    int s = h_sk_Socket(2, 2, 0), one = 1;
    if (argc > 1) { CHECK(s == -1 && t_skerr == SK_ENETDOWN_OFF, "off: no socket"); goto end; }
    int t = h_sk_Socket(2, 2, 17), u = h_sk_Socket(2, 2, 0);
    CHECK(s >= 512 && t > s && s < 1024, "two datagram sockets");
    CHECK(h_sk_Socket(2, 1, 6) == -1, "a stream socket still fails");
    uint8_t a[16], b[16]; unsigned n = 16; char buf[8];
    addr(a, 0x7f000001, 0x401);
    CHECK(!h_sk_Bind(s, a, 16), "bind to 127.0.0.1:0x401");
    CHECK(h_sk_Bind(t, a, 16) == -1 && t_skerr == 98 && g_errno == 98, "the same port again: in use");
    addr(b, 0, 0); CHECK(!h_sk_Bind(t, b, 16), "bind to any address");
    CHECK(!h_sk_GetSockName(t, b, &n) && n == 16 && (b[2] << 8 | b[3]) >= 49152, "with a port of its own");
    CHECK(!h_sk_SetSockOpt(s, 0xffff, 0x4000, &one, 4) && !h_sk_SetSockOpt(t, 0xffff, 0x4000, &one, 4), "option 0x4000 (SO_NO_OFFLOAD) is accepted");
    CHECK(!h_sk_Fcntl(s, 4, 0x800) && h_sk_Fcntl(s, 3, 0) == 0x800, "O_NONBLOCK");
    CHECK(h_sk_Recv(s, buf, 8, 0) == -1 && t_skerr == 11, "nothing there: EAGAIN");
    sk_pollfd p = {s, SK_POLLIN | SK_POLLOUT, 0};
    CHECK(dm_sk_poll(&p, 1, 0) == 1 && p.revents == SK_POLLOUT, "writable, not readable");
    CHECK(h_sk_Send(t, "x", 1, 0) == -1 && t_skerr == 89, "no destination");
    CHECK(dm_ludp_sendto(&(int64_t){0}, t, "hello", 5, 0, a, 16) == 1, "a datagram to the first");
    CHECK(dm_sk_poll(&p, 1, 0) == 1 && (p.revents & SK_POLLIN), "readable");
    uint64_t rd[16] = {0}; rd[s >> 6] = 1ull << (s & 63); int64_t tv[2] = {0, 0};
    CHECK(dm_sk_select(s + 1, rd, NULL, NULL, tv) == 1 && rd[s >> 6], "and select says so");
    uint8_t f[16] = {0}; n = 16;
    CHECK(h_sk_RecvFrom(s, buf, 3, 2, f, &n) == 3 && !memcmp(f, b, 2) && f[2] == b[2] && f[3] == b[3] && f[4] == 127, "a look at it, from the second's port");
    CHECK(h_sk_Recv(s, buf, 8, 0) == 5 && !memcmp(buf, "hello", 5) && h_sk_Recv(s, buf, 8, 0) == -1, "taken once");
    addr(b, 0x08080808, 53); CHECK(dm_ludp_sendto(&(int64_t){0}, t, "x", 1, 0, b, 16) && t_skerr == 101, "another machine cannot be reached");
    CHECK(!h_sk_Connect(u, a, 16) && h_sk_Send(u, "", 0, 0) == 0 && h_sk_Recv(s, buf, 8, 0) == 0, "a connected socket sends an empty datagram");
    h_sk_Fcntl(s, 4, 0); g_to = t; pthread_t th; pthread_create(&th, NULL, late, NULL);
    CHECK(h_sk_Recv(s, buf, 8, 0) == 1 && buf[0] == 'w', "a blocking read waits for another thread's datagram"); pthread_join(th, NULL);
    int64_t two[2] = {0, 30000}; h_sk_SetSockOpt(s, 0xffff, 0x1006, two, 16);
    CHECK(h_sk_Recv(s, buf, 8, 0) == -1 && t_skerr == 11, "SO_RCVTIMEO ends one");
    CHECK(dm_ludp_sendto(&(int64_t){0}, t, "left", 4, 0, a, 16) && !h_sk_Close(s) && h_sk_Recv(s, buf, 8, 0) == -1, "closed with a datagram queued");
    CHECK(h_sk_Socket(2, 2, 0) == s && (h_sk_Fcntl(s, 4, 0x800), h_sk_Recv(s, buf, 8, 0) == -1), "its number again, with nothing queued");
end:
    printf("t_net_localudp: %s\n", fails ? "FAILED" : "ok"); return fails != 0;
}
