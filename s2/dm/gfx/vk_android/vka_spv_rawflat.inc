// vka_spv_rawflat (part of vka_spvpatch.c, before vka_spv_rawgroup): raw loads that each stand behind an `if` of their own, made one straight block.
//
// A console shader that reads a constant buffer through an address has one predicated load a word: "when the buffer is long enough, load it, else 0". The translator makes
// each an `if`, so a material that reads 52 words this way is 52 blocks, vka_spv_rawgroup finds one call in each and groups none, and every load waits for the one before.
// Here a run of such ifs (H: selection to M, taken T; T: raw loads, arithmetic and stores to the function's own variables, then M) becomes part of H: the loads always
// run, and each store keeps the variable's old value where the condition is false.
//
// Running a load that the console would not: a raw load function takes any address (outside every pool it reads the table's sink). It would search the table for each
// such address, though, so where the condition is false the call gets the start of the entry kept at the head of the run, which the check finds at once (of the table's
// first entry while none is kept: one search for the run).
typedef struct { size_t sel; uint32_t c, m, fn; int on; } rf_if;   // sel: the selection's word; on: 1 taken, 2 the first of its run
static int rf_scalar(const rl_mod *m, uint32_t t) { uint32_t op = rl_op(m, t); return op == OpTypeInt || op == OpTypeFloat || op == OpTypeBool; }
// The selection at i in the form above (refs: how often each label is named): 1 and *f
static int rf_shape(rg_t *s, const uint32_t *refs, const uint8_t *badfn, size_t i, rf_if *f) {
    const rl_mod *m = &s->m; const uint32_t *w = m->w; size_t nw = m->nw, j = i + 3, e; int n = 0;
    if ((w[i] >> 16) != 3 || (w[i + 2] & 2) || j + 6 > nw || (w[j] & 0xffff) != OpBranchConditional || w[j + 3] != w[i + 1] || w[j + 2] == w[i + 1]) return 0;   // (2: DontFlatten)
    uint32_t t = w[j + 2]; *f = (rf_if){.sel = i, .c = w[j + 1], .m = w[i + 1]};
    e = j + (w[j] >> 16); if (e + 2 > nw || (w[e] & 0xffff) != OpLabel || w[e + 1] != t || refs[t] != 1 || refs[f->m] != 3) return 0;
    for (e += 2; e < nw && !is_term(w[e] & 0xffff); e += w[e] >> 16) {
        const uint32_t *x = w + e; uint32_t op = x[0] & 0xffff; rg_fn *q = rg_called(s, x);
        if (++n > 32) return 0;
        if (q) { uint32_t k = s->isfn[x[3]]; if (!q->tb || badfn[k] || (f->fn && f->fn != k)) return 0; f->fn = k; }
        else if (op == OpLoad) { uint32_t sc = rg_class(m, x[3]); if (!rg_plain(x) || (sc != SCPrivate && sc != RL_SCFunction)) return 0; }
        else if (op == OpStore) { if (rl_op(m, x[1]) != OpVariable || rg_class(m, x[1]) != RL_SCFunction || (x[0] >> 16) != 3 || !rf_scalar(m, rl_w(m, rl_w(m, x[1], 1), 3))) return 0; }
        else if (op != 8 && op != 317 && !sv_pure(x, s->glsl)) return 0;   // (OpLine, OpNoLine)
    }
    if (!f->fn || e + 4 >= nw || (w[e] & 0xffff) != OpBranch || w[e + 1] != f->m || (w[e + 2] & 0xffff) != OpLabel || w[e + 3] != f->m || (w[e + 4] & 0xffff) == OpPhi) return 0;
    return 1;
}
// A malloc'd copy (*out_nw words; *ifs the selections gone), NULL: no run of them
uint32_t *vka_spv_rawflat(const uint32_t *w, size_t nw, size_t *out_nw, int *ifs) {
    rg_t S = {.m = {w, nw, nw, 0, NULL}}, *s = &S; rl_mod *m = &s->m; size_t ep = 0, nf = 0, n = 0, cap = 0; int any = 0; uint32_t *refs = NULL, *root = NULL; uint8_t *badfn = NULL; rf_if *L = NULL;
    *out_nw = 0; *ifs = 0; if (nw < 5 || w[0] != 0x07230203 || w[3] > (1u << 22)) return NULL;
    for (size_t i = 5; i < nw; i += w[i] >> 16) { if (!(w[i] >> 16) || i + (w[i] >> 16) > nw) return NULL; any |= (w[i] & 0xffff) == OpConvertUToPtr; nf += (w[i] & 0xffff) == OpFunction; }
    if (!rg_read(s, &ep, any, nf) || !(refs = calloc(m->bound, 4)) || !(root = calloc(m->bound, 4)) || !(badfn = calloc(s->nfn + 1, 1))) goto out;
    uint32_t seen = 0;   // the raw load functions called so far in the block (the first 31)
    for (size_t i = m->first_fn; i < nw; i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, len = x[0] >> 16; rg_fn *q = rg_called(s, x);
        if (op == OpLabel) seen = 0; if (q && s->isfn[x[3]] < 32) seen |= 1u << s->isfn[x[3]];
        if (op == OpLoad) for (size_t k = 0; k < s->nfn; k++) if (s->fn[k].arr && rg_root(m, x[3]) == s->fn[k].arr && (k > 30 || !(seen >> (k + 1) & 1))) badfn[k + 1] = 1;   // (words of an earlier block's call: one more call would change them)
        uint32_t from = op == OpBranch || op == OpSelectionMerge || op == OpLoopMerge ? 1 : op == OpBranchConditional ? 2 : op == OpSwitch ? 2 : 0;
        uint32_t to = op == OpBranch || op == OpSelectionMerge ? 2 : op == OpLoopMerge ? 3 : op == OpBranchConditional ? 4 : len;
        if (from) for (uint32_t k = from; k < to && k < len; k++) if (x[k] < m->bound) refs[x[k]]++;   // (a switch's literals too: at worst an if stays)
    }
    uint32_t last = 0; int raw = 0;   // last: the block that the selection before it, when it has the form, goes on in
    for (size_t i = m->first_fn, blk = 0; i < nw; i += w[i] >> 16) {
        uint32_t op = w[i] & 0xffff; rf_if f;
        if (op == OpFunction) raw = s->isfn[w[i + 2]] != 0; if (op == OpLabel) blk = i;
        if (op != OpSelectionMerge || raw) continue;
        if (!rf_shape(s, refs, badfn, i, &f)) continue;
        if (n == cap) { rf_if *g = realloc(L, (cap = cap ? 2 * cap : 64) * sizeof *L); if (!g) goto out; L = g; }
        if (n && last == w[blk + 1] && L[n - 1].fn == f.fn) { if (!L[n - 1].on) L[n - 1].on = 2; f.on = 1; }   // two in a row at least: one alone gains nothing
        last = f.m; L[n++] = f;
    }
    uint32_t cur = 0; size_t k = 0;
    for (size_t i = m->first_fn; i < nw; i += w[i] >> 16) {   // the block each block that goes ends up in
        if ((w[i] & 0xffff) == OpLabel && !root[w[i + 1]]) cur = w[i + 1];
        while (k < n && L[k].sel < i) k++;
        if (k < n && L[k].sel == i && L[k].on) { root[L[k].m] = cur; ++*ifs; }
    }
    if (!*ifs) goto out;
    s->bad |= !put_n(&s->o, w, m->first_fn); k = 0; uint32_t safe[2] = {0}, c = 0, zero = s->nb++, first[2] = {s->nb, s->nb + 1}; s->nb += 2;   // c: the condition of the if whose body this is
    RGE(&s->o, RGI(4, OpConstant), s->u32, zero, 0, RGI(4, OpConstant), s->u32, first[0], 8, RGI(4, OpConstant), s->u32, first[1], 9);   // (the table's entry 1: words 8 and 9)
    for (size_t i = m->first_fn; i < nw && !s->bad; i += w[i] >> 16) {
        const uint32_t *x = w + i; uint32_t op = x[0] & 0xffff, len = x[0] >> 16;
        while (k < n && L[k].sel < i) k++;
        if (k < n && L[k].sel == i && L[k].on) {
            const rf_if *f = L + k; const rg_fn *q = s->fn + f->fn - 1;
            if (f->on == 2) {   // the start of the entry kept, or while none is kept (its end 0) of the table's first
                uint32_t v[4], t[2], ne = s->nb++, none = s->nb++;
                for (int j = 0; j < 4; j++) { v[j] = s->nb++; RGE(&s->o, RGI(4, OpLoad), s->u32, v[j], q->kept[j]); }
                RGE(&s->o, RGI(5, 197), s->u32, ne, v[2], v[3], RGI(5, OpIEqual), s->tbool, none, ne, zero);   // (OpBitwiseOr)
                for (int j = 0; j < 2; j++) {
                    uint32_t g = s->nb++; t[j] = s->nb++; safe[j] = s->nb++;
                    RGE(&s->o, RGI(6, OpAccessChain), q->tp, g, q->tb, q->c0, first[j], RGI(4, OpLoad), s->u32, t[j], g, RGI(6, OpSelect), s->u32, safe[j], none, t[j], v[j]);
                    if (q->pt[j] != s->u32) { uint32_t r = s->nb++; RGE(&s->o, RGI(4, OpBitcast), q->pt[j], r, safe[j]); safe[j] = r; }
                }
            }
            c = f->c; i += w[i] >> 16; i += w[i] >> 16; continue;   // the selection, its branch, the body's label
        }
        if (c && op == OpBranch) { c = 0; i += len; continue; }   // the branch and the merge's label
        if (c && rg_called(s, x)) {
            uint32_t a = s->nb++, b = s->nb++; const rg_fn *q = rg_called(s, x);
            RGE(&s->o, RGI(6, OpSelect), q->pt[0], a, c, x[4], safe[0], RGI(6, OpSelect), q->pt[1], b, c, x[5], safe[1], x[0], x[1], x[2], x[3], a, b); continue;
        }
        if (c && op == OpStore) {
            uint32_t t = rl_w(m, rl_w(m, x[1], 1), 3), old = s->nb++, r = s->nb++;
            RGE(&s->o, RGI(4, OpLoad), t, old, x[1], RGI(6, OpSelect), t, r, c, x[2], old, x[0], x[1], r); continue;
        }
        if (op == OpPhi) {
            s->bad |= !put_n(&s->o, x, 3);
            for (uint32_t j = 3; j + 1 < len; j += 2) s->bad |= !put(&s->o, x[j]) || !put(&s->o, root[x[j + 1]] ? root[x[j + 1]] : x[j + 1]);
            continue;
        }
        s->bad |= !put_n(&s->o, x, len);
    }
out:;
    uint32_t *r = NULL; if (*ifs && !s->bad) { r = s->o.w; r[3] = s->nb; *out_nw = s->o.n; s->o.w = NULL; } else *ifs = 0;
    free(refs); free(root); free(badfn); free(L); rg_free(s); return r;
}
