// The fixtures' mmap for vka_treg.h: one that can be refused
#include <sys/mman.h>
static int no_reservation;
#define VKA_TREG_MMAP(...) (no_reservation ? MAP_FAILED : mmap(__VA_ARGS__))
