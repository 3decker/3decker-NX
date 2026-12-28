// A host lookup of an IPv4 address written in digits, which needs no network (hle_net.c sk_gethost; test: dm/tools/tests/test_net_ipv4.py). After nxnative 1bb632da9 / ad3ce0bf0
// (hle_net_resolve.c, MIT, Copyright (c) 2026 seedds): World War Z's embedded server parses "0.0.0.0" of its listen address this way before it opens a socket
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
typedef struct { char *name; char **aliases; int32_t family, length; char **addresses; } net_hostent;   // Horizon's hostent (nn::socket::HostEnt)
_Static_assert(sizeof(net_hostent) == 32 && offsetof(net_hostent, addresses) == 24, "Horizon hostent");
// Four decimal numbers of 0..255 with no leading zero, nothing before or after (inet_pton's rule); out: network byte order
static int net_ipv4_parse(const char *s, uint8_t out[4]) {
    if (!s) return 0;
    for (int i = 0; i < 4; i++) {
        unsigned v = 0; int n = 0;
        for (; *s >= '0' && *s <= '9'; s++, n++) { if (n && !v) return 0; v = v * 10 + (unsigned)(*s - '0'); if (v > 255) return 0; }
        if (!n || *s++ != (i < 3 ? '.' : '\0')) return 0;
        out[i] = (uint8_t)v;
    }
    return 1;
}
// The thread's entry, valid until its next lookup as on Horizon; NULL when the name is not an address
static net_hostent *net_ipv4_hostent(const char *name) {
    static __thread struct { net_hostent e; char name[16], *aliases[1], *addresses[2]; uint8_t data[4]; } h;
    uint8_t a[4]; if (!net_ipv4_parse(name, a)) return NULL;
    for (int i = 0; i < 4; i++) h.data[i] = a[i];
    snprintf(h.name, sizeof h.name, "%u.%u.%u.%u", a[0], a[1], a[2], a[3]);   // (name may be the last entry's own)
    h.aliases[0] = NULL; h.addresses[0] = (char *)h.data; h.addresses[1] = NULL;
    h.e = (net_hostent){h.name, h.aliases, 2, 4, h.addresses};   // AF_INET
    return &h.e;
}
