// The Joy-Con IR camera's service (irs) for a game that links nn::irsensor into its own main and talks HIPC to it: L.A. Noire 1.2 (SDK 1.3.1). Refused by sm, its client object stays null and
// the game reads it (main+0xeaca34). The host has no IR camera: the shared status lists every camera unconnected and no processor gives a sample. A game that calls the SDK's nn::irsensor never
// comes here (hle_offline.c takes those functions over). Commands, results and the status layout after nxnative's hle_irs.c (https://github.com/seedds/nxnative, MIT; NOTICE)
#include "hle.h"

#define IRS_CAMERAS 9   // players 1-8, handheld
static const struct {
    struct { uint32_t status, rest[0xe30 / 4 - 1]; } camera[IRS_CAMERAS];
    uint32_t applets[0x50 / 4];   // +0x7fb0
} g_irs_status = {.camera = {[0 ... IRS_CAMERAS - 1] = {.status = 2 /* unconnected */}}};
_Static_assert(sizeof g_irs_status == 0x8000, "the IR sensor's status memory is 0x8000 bytes");
static const hle_shmem g_irs_shmem = {&g_irs_status, sizeof g_irs_status};

Result dm_irs_serve(sf_req *r) {
    switch (r->cmd) {
    case SF_CLOSE: case 302: case 303: case 319: return RES_OK;   // ActivateIrsensor, DeactivateIrsensor, ActivateIrsensorWithFunctionLevel
    case 304: r->copy = hle_new_shmem(&g_irs_shmem); return RES_OK;   // GetIrsensorSharedMemoryHandle
    case 311: {   // GetNpadIrCameraHandle: the player's number in the low byte
        uint32_t npad;
        if (r->nin < sizeof npad) return 0x1ce0au;   // sf: the header does not hold the arguments
        memcpy(&npad, r->in, sizeof npad);
        if (npad == 0x20) npad = IRS_CAMERAS - 1;   // handheld
        else if (npad >= IRS_CAMERAS - 1) return 0xdecdu;   // no camera there
        memcpy(r->out, &npad, sizeof npad); r->nout = sizeof npad;
        return RES_OK;
    }
    // On the console a valid start succeeds before the camera is looked for; that it is missing shows in the status memory
    case 305: case 306: case 307: case 308: case 309: case 310: case 312: case 313: case 314: case 315: case 316: case 317: case 318:
        if (r->nin < 4) return 0x1ce0au;
        if (r->in[0] >= IRS_CAMERAS || r->in[1]) return 0x198cdu;   // not a camera's handle
        return r->cmd == 309 ? 0xf0cdu /* GetImageTransferProcessorState: no image */ : r->cmd == 314 ? 0xdecdu /* CheckFirmwareVersion: no camera */ : RES_OK;
    default:
        LOG("[RED] irs: command %u is not served", r->cmd);
        return 0x1ba0au;   // sf: unknown command
    }
}
