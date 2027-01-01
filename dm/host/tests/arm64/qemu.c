// What qemu's user mode lacks of the kernel (10.2 answers ENOSYS): process_vm_readv / process_vm_writev on this very process, which plat_mem_read and plat_mem_write copy guest memory
// with. A pipe gives the same answers: the kernel does the copy, so a page that is unmapped or protected ends it instead of a fault. No lock and no allocation, as the real ones.
// syscall(), not write() and read(): AddressSanitizer checks those two, and a copy of guest memory may look beside an object, which the real call allows (hle_codec.c opus_class_member)
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <sys/uio.h>
#include <unistd.h>
static ssize_t copy(const struct iovec *l, unsigned long nl, const struct iovec *r, unsigned long nr, int out) {
    int p[2]; size_t done = 0, lo = 0, ro = 0; unsigned long li = 0, ri = 0;
    if (pipe2(p, O_CLOEXEC)) return -1;
    int e = 0;
    while (li < nl && ri < nr) {
        char *a = (char *)l[li].iov_base + lo, *b = (char *)r[ri].iov_base + ro; size_t n = l[li].iov_len - lo;
        if (n > r[ri].iov_len - ro) n = r[ri].iov_len - ro;
        size_t pa = 4096 - ((uintptr_t)a & 4095), pb = 4096 - ((uintptr_t)b & 4095);   // within a page of each side: all of it or nothing
        if (n > pa) n = pa;
        if (n > pb) n = pb;
        if (n && (syscall(SYS_write, p[1], out ? a : b, n) != (ssize_t)n || syscall(SYS_read, p[0], out ? b : a, n) != (ssize_t)n)) { e = errno; break; }
        done += n; lo += n; ro += n;
        if (lo == l[li].iov_len) { li++; lo = 0; }
        if (ri < nr && ro == r[ri].iov_len) { ri++; ro = 0; }
    }
    close(p[0]); close(p[1]);
    if (e && !done) { errno = e; return -1; }
    return (ssize_t)done;
}
ssize_t process_vm_readv(pid_t pid, const struct iovec *l, unsigned long nl, const struct iovec *r, unsigned long nr, unsigned long f) {
    if (pid != getpid() || f) { errno = EINVAL; return -1; }
    return copy(l, nl, r, nr, 0);
}
ssize_t process_vm_writev(pid_t pid, const struct iovec *l, unsigned long nl, const struct iovec *r, unsigned long nr, unsigned long f) {
    if (pid != getpid() || f) { errno = EINVAL; return -1; }
    return copy(l, nl, r, nr, 1);
}
