// vka_spv_int_uses (part of vka_spvpatch.c): which float textures and images of a module hold whole numbers, by what its code does with their texels, so that the module's integer form
// (vka_spv_img_retype) can be made before the game binds a texture to them. A texel is followed through copies, selections and the shader's own variables: integer arithmetic, compares, shifts,
// bit fields and conversions from an integer say whole number, any float operation on it says float, and for a texel that is written what made it says the same. *all: the bindings (base + n) that say whole
// number; for a buffer texture also those that say nothing (it is only copied on: 32-bit texels are the same words in either form). *buf: the buffer textures among them.
// A guess: the caller keeps the float form beside it. Against the textures bound in recorded play (issues-823/inttex, 2026-12-25): right for 123 of 123 of Sparking! Zero, 302 of 308 of Prime 4,
// 54 of 56 of EVERSPACE, 28 of 35 of Z-A; about 1 in 30 of the other textures is called whole number too
enum { IU_INT = 1, IU_FLOAT = 2, IU_UINT = 4, IU_SINT = 8 };
static int iu_op(uint32_t op) {   // what an operation says about its operands
    switch (op) {
    case 111: case 112: case 126: case 128: case 130: case 132: case 134: case 135: case 137: case 138: case 139: case 149: case 150: case 151: case 152:
    case 194: case 195: case 196: case 197: case 198: case 199: case 200: case 201: case 202: case 203: case 204: case 205: return IU_INT;
    case 109: case 110: case 115: case 116: case 127: case 129: case 131: case 133: case 136: case 140: case 141: case 142: case 143: case 145: case 148: case 156: case 157: return IU_FLOAT;
    default: return (op >= 170 && op <= 179) ? IU_INT : (op >= 180 && op <= 191) || (op >= 207 && op <= 215) ? IU_FLOAT : 0;
    }
}
static int iu_ext(uint32_t n, int result) {   // a GLSL.std.450 instruction, the same; result: about what it makes (54 to 59 pack floats into a word, 60 to 65 unpack one)
    return n == 5 || n == 7 || n == 38 || n == 39 || n == 41 || n == 42 || n == 44 || n == 45 || (n >= 54 && n < 60 && result) || (n >= 60 && n < 66 && !result) || (n >= 73 && n <= 75) ? IU_INT : IU_FLOAT;
}
// For vertex inputs follow the same uses from a load of an Input vec4 instead of a texel. The bitcast to an integer gives the sign.
// Neither a bitcast alone nor a numerical conversion from float is evidence for an integer fetch.
static void iu_uses(const uint32_t *w, size_t nw, uint32_t base, int vin, uint64_t *all, uint64_t *buf) {
    *all = *buf = 0;
    if (nw < 5 || w[0] != 0x07230203 || !w[3] || w[3] > 1u << 22) return;
    const uint32_t bound = w[3];
    uint8_t *use = calloc(bound, 1), *made = calloc(bound, 1), *type = calloc(bound, 1), *own = calloc(bound, 1), *exp = calloc(bound, 1);   // type: 1 a float image, 2 a float buffer image (1 and 2: of the variable too); own: 1 the shader's own variable; exp: the constant of an exponent mask
    uint32_t *bind = malloc(bound * sizeof *bind), *set = calloc(bound, sizeof *set), *root = calloc(bound, sizeof *root), t_f32 = 0; uint64_t cand[2] = {0}, seen = 0, rw[2][2] = {{0}};
    if (!use || !made || !type || !own || !exp || !bind || !set || !root) goto out;
    memset(bind, 0xff, bound * sizeof *bind);
    size_t fn = nw;
    for (size_t i = 5; i < nw; i += w[i] >> 16) {   // every operand read below is checked here
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16; const uint32_t *a = w + i + 1;
        if (!len || i + len > nw) goto out;
        if (op == OpFunction && fn == nw) fn = i;
        if (len < 3 || a[0] >= bound) continue;
        if (op == OpDecorate && len >= 4) { if (a[1] == (vin ? DecLocation : DecBinding)) bind[a[0]] = a[2]; else if (a[1] == DecDescriptorSet) set[a[0]] = a[2]; }
        else if (op == OpTypeFloat && a[1] == 32) t_f32 = a[0];
        else if (vin && op == OpTypeInt && len >= 4 && a[1] == 32) type[a[0]] = a[2] ? IU_SINT : IU_UINT;
        else if (vin && op == OpTypeVector && len >= 4 && a[1] < bound) type[a[0]] = a[1] == t_f32 && a[2] == 4 ? 1 : type[a[1]];
        else if (!vin && op == OpTypeImage && len >= 9) type[a[0]] = a[1] == t_f32 && a[3] != 1 ? a[2] == 5 ? 2 : 1 : 0;
        else if (!vin && (op == OpTypeSampledImage || op == OpTypeArray) && a[1] < bound) { if (op == OpTypeSampledImage || type[a[1]] == 2) type[a[0]] = type[a[1]]; }   // (an array of images that are no buffers is not retyped)
        else if (op == OpTypePointer && len >= 4 && a[2] < bound) { if (a[1] == (vin ? SCInput : SCUniformConstant)) type[a[0]] = type[a[2]]; }
        else if (op == OpConstant && len >= 4 && a[1] < bound) exp[a[1]] = a[2] == 0x7f800000u;
        else if (op == OpVariable && len >= 4 && a[1] < bound) {
            root[a[1]] = a[1]; own[a[1]] = a[2] == 7 || a[2] == 6;   // Function, Private
            uint32_t b = bind[a[1]]; int t = vin ? a[2] == SCInput && type[a[0]] == 1 && b < 32 : a[2] == SCUniformConstant ? type[a[0]] : 0;
            if (t && !set[a[1]] && b >= base && b - base < 64) { cand[t - 1] |= 1ull << (b - base); type[a[1]] = (uint8_t)t; } else type[a[1]] = 0;
        }
    }
    if (!(cand[0] | cand[1])) goto out;
    #define ID(x) ((x) < bound ? (x) : 0)
    #define JOIN(to, from) do { uint8_t v_ = (to) | (from); if (v_ != (to)) { (to) = v_; again = 1; } } while (0)
    for (size_t i = fn; i < nw; i += w[i] >> 16) {   // what each value is used for and made by, itself; and the image behind each loaded one
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16; const uint32_t *a = w + i + 1; int k = iu_op(op);
        if (len < 4) continue;
        if (op == OpLoad || op == OpAccessChain || op == OpInBoundsAccessChain || op == OpSampledImage || op == OpImage || op == 83) root[ID(a[1])] = root[ID(a[2])];
        if (op == 12 && len >= 6) { for (uint32_t j = 4; j < len - 1; j++) use[ID(a[j])] |= iu_ext(a[3], 0); made[ID(a[1])] |= iu_ext(a[3], 1); }   // (iu_op has none for it)
        if (vin && (op == OpAccessChain || op == OpInBoundsAccessChain)) for (uint32_t j = 3; j < len - 1; j++) use[ID(a[j])] |= IU_INT;
        if (!k) continue;
        made[ID(a[1])] |= op == 111 || op == 112 ? IU_FLOAT : op == 109 || op == 110 ? IU_INT : k;   // (a conversion makes the other kind)
        if (op == 199 && len >= 5 && (exp[ID(a[2])] || exp[ID(a[3])])) continue;   // (a test for NaN: a float's words)
        for (uint32_t j = 2; j < len - 1 && (op < 201 || op > 203 || j < 6); j++) use[ID(a[j])] |= k;
    }
    use[0] = made[0] = 0;
    for (int again = 1, n = 0; again && n < 64; n++) {   // along the copies until nothing changes: a loop's values come round again
        again = 0;
        for (size_t i = fn; i < nw; i += w[i] >> 16) {
            uint32_t op = w[i] & 0xffff, len = w[i] >> 16, from = 0, to = 0, step = 1; const uint32_t *a = w + i + 1;
            if (op == OpStore && len >= 3) { uint32_t v = root[ID(a[0])], x = ID(a[1]); if (own[v]) { JOIN(use[x], use[v]); JOIN(made[v], made[x]); } continue; }
            if (len < 4) continue;
            if (op == OpLoad) { uint32_t v = root[ID(a[2])], x = ID(a[1]); if (own[v]) { JOIN(use[v], use[x]); JOIN(made[x], made[v]); } continue; }
            if (vin && op == OpBitcast && (use[ID(a[1])] & IU_INT)) JOIN(use[ID(a[1])], type[ID(a[0])] & (IU_UINT | IU_SINT));
            switch (op) {
            case OpBitcast: case 81: case 83: from = 2; to = 3; break;   // composite extract, copy
            case 79: case 82: from = 2; to = 4; break;                   // vector shuffle, composite insert
            case 80: from = 2; to = len - 1; break;                      // composite construct
            case 169: from = 3; to = 5; break;                           // select
            case 245: from = 2; to = len - 1; step = 2; break;           // phi
            default: continue;
            }
            for (uint32_t j = from; j < to && j < len - 1; j += step) { JOIN(use[ID(a[j])], use[ID(a[1])]); JOIN(made[ID(a[1])], made[ID(a[j])]); }
        }
    }
    for (size_t i = fn; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff, len = w[i] >> 16, v; const uint32_t *a = w + i + 1; int k;
        if (vin) {
            if (op != OpLoad || len < 4) continue;
            v = root[ID(a[2])]; k = use[ID(a[1])];
            if (type[v] != 1 || bind[v] >= 32) continue;
            uint64_t bit = 1ull << bind[v];
            if (k & IU_FLOAT) seen |= bit;
            if (k & IU_UINT) rw[0][0] |= bit;
            if (k & IU_SINT) rw[1][0] |= bit;
            continue;
        }
        if (texel_read_op(op) && len >= 5) { v = root[ID(a[2])]; k = use[ID(a[1])]; }
        else if (op == OpImageWrite && len >= 4) { v = root[ID(a[0])]; k = made[ID(a[2])]; }
        else continue;
        if (!type[v] || bind[v] < base || bind[v] - base > 63) continue;
        uint64_t bit = 1ull << (bind[v] - base); seen |= bit;
        if (k & IU_INT) rw[0][type[v] - 1] |= bit;
        if (k & IU_FLOAT) rw[1][type[v] - 1] |= bit;
    }
    #undef ID
    #undef JOIN
    if (vin) {   // evidence for both signs at a location is ambiguous; both bits set would request a numerical conversion
        *all = rw[0][0] & ~(seen | rw[1][0]); *buf = rw[1][0] & ~(seen | rw[0][0]);
        goto out;
    }
    *buf = cand[1] & ~cand[0] & seen & ~rw[1][1]; *all = *buf | (rw[0][0] & ~rw[1][0] & ~cand[1]);
out:
    free(use); free(made); free(type); free(own); free(exp); free(bind); free(set); free(root);
}
void vka_spv_int_uses(const uint32_t *w, size_t nw, uint32_t base, uint64_t *all, uint64_t *buf) {
    iu_uses(w, nw, base, 0, all, buf);
}
void vka_spv_vin_uses(const uint32_t *w, size_t nw, uint32_t *u, uint32_t *s) {
    uint64_t a, b; iu_uses(w, nw, 0, 1, &a, &b); *u = (uint32_t)a; *s = (uint32_t)b;
}
