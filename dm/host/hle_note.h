// 3DECKER-NX: what a game was asking for when the player stopped it (hle_note.c). HLE_NOTE("name") in a hook that answers for a service the host does not have counts the calls and
// keeps the time of the last one; when the player stops the game the list goes to the log, so that a report shows it: a game that waits forever asks for the same thing until the end
// (Mortal Kombat 11's "Updating Game Data", reports #561 and #688). Weak: a program linked without hle_note.c (the unit tests) counts nothing.
#pragma once
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
typedef struct hle_note { const char *name; _Atomic uint64_t n, last_ns; _Atomic int listed; struct hle_note *next; } hle_note_t;
__attribute__((weak)) void hle_note_hit(hle_note_t *e);
__attribute__((weak)) void hle_note_last(char *out, size_t n);   // the newest of those lines, for fs_stop_say (hle_fs.c)
__attribute__((weak)) void hle_note_game_line(const char *s, size_t n);   // a line the game logs itself (hle_sdk16.c): the last ones are kept
__attribute__((weak)) void hle_note_report(void);                         // the player stops the game (hle_oe.c pn_oe_request_exit): the list, once
#define HLE_NOTE(what) do { static hle_note_t note_ = {.name = what}; if (hle_note_hit) hle_note_hit(&note_); } while (0)
