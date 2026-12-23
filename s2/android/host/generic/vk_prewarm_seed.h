// The shared host learns its pipelines in the running title's cache. 3DECKER-NX: a named profile's seed and declared programs (its vk_prewarm.bin / vk_progs.bin, which
// its own host compiles in: game.py seed) come with its profile's data at launch (game_rt.h dm_rt); none: length 0, as before
#include <stddef.h>
#include "game_rt.h"
#define dm_vk_prewarm_seed (dm_rt.prewarm_seed)
#define dm_vk_prewarm_seed_len (dm_rt.prewarm_seed_len)
#define dm_vk_known (dm_rt.known)   // the profile's known list (DM_VK_PREWARM_KNOWN)
#define dm_vk_known_len (dm_rt.known_len)
#define dm_vk_progs_seed (dm_rt.progs_seed)
#define dm_vk_progs_seed_len (dm_rt.progs_seed_len)
