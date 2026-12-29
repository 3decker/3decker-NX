// Included first in every C file of the tests' arm64 build (arm64/cc): what Bionic gives without asking and glibc only with _GNU_SOURCE, which some tests define themselves
#ifndef __cplusplus
#define _GNU_SOURCE
#include <features.h>
#undef _GNU_SOURCE
#endif
#ifndef __ASSEMBLER__
#include <stdbool.h>
#include <stddef.h>
#endif
