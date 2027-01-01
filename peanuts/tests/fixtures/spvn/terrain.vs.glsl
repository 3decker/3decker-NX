#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A height field: integer-only inputs (packed normal, whole and by component), a clip-space matrix, a storage buffer of per-instance words, a loop and a helper function
layout(location = 0) in vec4 a_pos;
layout(location = 1) in vec4 a_packed;      // read only as bits
layout(location = 2) in vec4 a_ids;         // read only as bits, by component
layout(location = 3) in vec2 a_uv;
layout(location = 4) in vec4 a_mixed;       // as bits and as a number: stays float
layout(location = 5) in ivec4 a_int;
layout(location = 0) out vec4 v_normal;
layout(location = 1) out vec4 v_uv;
layout(location = 2) out vec2 v_small;      // not a vec4: init_outputs leaves it
layout(location = 4) flat out uvec4 v_id;
layout(binding = 0, std140) uniform Camera { vec4 row[64]; } camera;
layout(binding = 1, std140) uniform Tiles { vec4 row[32]; } tiles;
layout(binding = 2, std430) buffer Heights { uint word[]; } heights;
layout(binding = 3) uniform sampler2D height_map;
out gl_PerVertex { vec4 gl_Position; float gl_PointSize; };

vec3 unpack(uint w) {
    vec3 n = vec3(float(w & 1023u), float((w >> 10) & 1023u), float((w >> 20) & 1023u)) / 511.5 - 1.0;
    return n * inversesqrt(max(dot(n, n), 1e-6));
}

void main() {
    uvec4 bits = floatBitsToUint(a_packed);
    uint id = floatBitsToUint(a_ids.x) + floatBitsToUint(a_ids.w);
    vec3 p = a_pos.xyz; float h = 0.0;
    uint n = min(heights.word[id & 255u], 8u);
    for (uint i = 0u; i < n; i++) {
        if (i == 5u) continue;
        float s = uintBitsToFloat(heights.word[256u + i + (id << 2)]);
        if (s < 0.0) break;
        h += s * camera.row[20u + i].w;
    }
    h += textureLod(height_map, a_uv, 0.0).x;
    p.y += clamp(h, -4.0, max(4.0, a_mixed.y));
    uint sel = floatBitsToUint(a_mixed.x) & 3u;
    vec4 w = vec4(p, 1.0) + tiles.row[sel];
    gl_Position = vec4(dot(camera.row[0], w), dot(camera.row[1], w), dot(camera.row[2], w), dot(camera.row[3], w));
    gl_PointSize = camera.row[4].x;
    v_normal.xyz = unpack(bits.x ^ bits.y);
    v_uv = vec4(a_uv * tiles.row[7].xy + tiles.row[7].zw, h, float(a_int.x));
    v_small = a_uv;
    v_id = uvec4(id, sel, uint(gl_VertexIndex), uint(gl_InstanceIndex));
}
