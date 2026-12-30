#pragma once
#include <assert.h>
#include "vka.h"
#include "dmsh_abi_vk.h"

struct generic_profile dm_generic;
int dm_generic_render_cond;
struct dm_rt dm_rt;
vka_fns vk;
vka_dev V;
__thread _Atomic int dm_host_work;

// The live settings cache refreshes at a change of generation.
static void set_number(const char *key, int value) {
    char number[32];
    snprintf(number, sizeof number, "%d", value);
    assert(setenv(key, number, 1) == 0);
    vka_env_gen++;
}
