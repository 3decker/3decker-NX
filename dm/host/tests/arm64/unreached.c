// What the host file a test includes calls in the host's other files and the test never reaches (the macOS linker let those stay undefined). Each is weak, so a test's own version wins,
// and stops the test by name when it is reached after all
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define UNREACHED(name) __attribute__((weak, noreturn)) void name(void) { fprintf(stderr, "%s: reached, but this test brings none (tests/arm64/unreached.c)\n", #name); abort(); }
UNREACHED(dm_program_return)
UNREACHED(dm_ss_host_stack)
UNREACHED(module_sym)
UNREACHED(guest_sym)
UNREACHED(dm_gfx_ctl)
UNREACHED(dm_gfx_ctl_env)
UNREACHED(dm_state_ctl)
UNREACHED(touch_history)
UNREACHED(dm_guest_pause_asked)
UNREACHED(dm_call_on)
UNREACHED(dm_gate_finish)
UNREACHED(guest_tls_slot_of)
UNREACHED(dm_host_has_pac)
UNREACHED(dm_map_source_overlap)
UNREACHED(gate_obs_present)
UNREACHED(ueh_free)
UNREACHED(ueh_owns)
UNREACHED(ueh_realloc)
UNREACHED(ueh_size)
UNREACHED(dm_spawn_tramp)
UNREACHED(dm_spawn_resume)
__attribute__((weak)) uint64_t dm_gate_top[1024];   // entry.S's gate tables
__attribute__((weak)) const uint8_t dm_gate_stubs[16 * 1024];
__attribute__((weak)) int dm_guest_ptr4;            // a32_host_app.c's: a 64-bit game
__attribute__((weak)) void *guest_thread_own_tls(void) { return NULL; }                 // thread.c's: a thread without a block of its own
__attribute__((weak)) void *pn_force_lookup(const char *name) { (void)name; return NULL; }    // no companion runtime takes a symbol over
__attribute__((weak)) void *vka_guest_import(const char *name) { (void)name; return NULL; }   // no Vulkan game
__attribute__((weak)) __thread int guest_tls_want = -1;
__attribute__((weak)) int dm_guest_as_contains(uintptr_t a) { (void)a; return 0; }   // hle_svc.c's: no guest address space, so hle_bigstack.c's entry keeps the caller's stack
__attribute__((weak)) int dm_guest_suspended(void) { return 0; }                      // hle_os.c's: the app is in front
