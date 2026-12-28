// Sockets of a game to itself while the network is off (net_local.c), for a profile with net_local_sockets on. dm_lsk_on(): the calls of nn::socket go there. Never together with a
// co-op node (DM_COOP), which has datagram sockets of its own
#pragma once
#include "hle.h"
#include "hle_coop.h"
#define DM_LSK_FD_BASE 576   // 576..639: past the event descriptors of hle_net.c (512..575), below select's 1024
#define dm_lsk_on() (DM_GAME_NET_LOCAL_SOCKETS && !dm_coop_node())
void dm_sk_seterr(int e);   // hle_net.c: the socket error code and the C library's errno
int dm_lsk_socket(int family, int type, int protocol);
int dm_lsk_close(int fd);
int dm_lsk_bind(int fd, const void *a, unsigned n);
int dm_lsk_connect(int fd, const void *a, unsigned n);
int dm_lsk_listen(int fd, int backlog);
int dm_lsk_accept(int fd, void *a, unsigned *n);
int dm_lsk_name(int fd, void *a, unsigned *n, int peer);
int dm_lsk_shutdown(int fd, int how);
int dm_lsk_fcntl(int fd, int cmd, int value);
int dm_lsk_setopt(int fd, int level, int option, const void *value, unsigned size);
int dm_lsk_getopt(int fd, int level, int option, void *value, unsigned *size);
long dm_lsk_sendto(int fd, const void *data, unsigned long n, int flags, const void *a, unsigned al);
long dm_lsk_recvfrom(int fd, void *data, unsigned long n, int flags, void *a, unsigned *al);
long dm_lsk_read(int fd, void *data, unsigned long size);
long dm_lsk_write(int fd, const void *data, unsigned long size);
int dm_lsk_eventfd(uint64_t v, int flags);
int dm_lsk_eventfd_read(int fd, uint64_t *out);
int dm_lsk_eventfd_write(int fd, uint64_t v);
int dm_lsk_poll(void *fds, uint64_t n, int ms);
int dm_lsk_select(int nfds, uint64_t *r, uint64_t *w, uint64_t *e, const int64_t *tv);
void dm_lsk_state(char *out, size_t n);        // the open sockets and what went through them, in one line for the log
void *dm_net_force(const char *name);          // hle_net.c: the host's version of an SDK socket function that only a profile with net_local_sockets takes over; NULL: not one, or not that profile
