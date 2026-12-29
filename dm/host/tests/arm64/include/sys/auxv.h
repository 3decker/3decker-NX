// Bionic's <sys/auxv.h> does not bring the ELF types in, which dm.h names itself; glibc's does
#pragma once
#include <linux/auxvec.h>
#include <asm/hwcap.h>
#ifdef __cplusplus
extern "C"
#endif
unsigned long getauxval(unsigned long type);
