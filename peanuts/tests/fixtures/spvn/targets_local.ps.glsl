#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// Eight colour targets written by component under conditions of their own: many blocks and stores through access chains, and one local variable
layout(location = 0) in vec4 v_uv;
layout(location = 1) in vec4 v_color;
layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1; layout(location = 2) out vec4 o2; layout(location = 3) out vec4 o3;
layout(location = 4) out vec4 o4; layout(location = 5) out vec4 o5; layout(location = 6) out vec4 o6; layout(location = 7) out vec4 o7;
layout(binding = 0, std140) uniform Support { uint alpha_test; uint pad[3]; vec4 scale[8]; } support_buffer;
layout(binding = 1, std140) uniform Material { vec4 row[64]; } material;
#define TARGET(o, n) \
    o.x = v_color.x * material.row[n].x; o.y = v_color.y * material.row[n].y; o.z = v_color.z * material.row[n].z; o.w = material.row[n].w; \
    if (material.row[n + 8].x > v_uv.x) { o.x = material.row[n + 16].x; if (material.row[n + 8].y > v_uv.y) o.y = uintBitsToFloat(floatBitsToUint(v_uv.z) >> n); else o.z = 0.5; }
void main() {
    float kept = v_uv.w;
    if (kept < 0.0) kept = material.row[40].x;
    TARGET(o0, 0) TARGET(o1, 1) TARGET(o2, 2) TARGET(o3, 3) TARGET(o4, 4) TARGET(o5, 5) TARGET(o6, 6) TARGET(o7, 7)
    o7.w = kept;
}
