#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// Two bones from a uniform block at computed rows, the result chosen in a switch, with an early return
layout(location = 0) in vec4 a_pos;
layout(location = 1) in vec4 a_bones;       // bits through a local
layout(location = 2) in vec4 a_weights;
layout(location = 0) out vec4 v_color;
layout(location = 5) out vec4 v_world;
layout(binding = 0, std140) uniform Bones { vec4 row[256]; } bones;
layout(binding = 1, std140) uniform View { vec4 row[8]; } view;
void main() {
    vec4 raw = a_bones; uvec4 b = floatBitsToUint(raw);
    vec3 p = vec3(0.0);
    for (int i = 0; i < 2; i++) {
        uint r = (b[i] & 63u) * 3u;
        p += a_weights[i] * vec3(dot(bones.row[r], a_pos), dot(bones.row[r + 1u], a_pos), dot(bones.row[r + 2u], a_pos));
    }
    switch (b.w & 3u) {
    case 0u: v_color = view.row[4]; break;
    case 1u: v_color = view.row[5] * a_weights.z; break;
    case 2u: v_color = vec4(min(p, vec3(1.0)), 1.0); // falls through
    default: v_color.w = 0.5;
    }
    v_world = vec4(p, 1.0);
    gl_Position = vec4(dot(view.row[0], v_world), dot(view.row[1], v_world), dot(view.row[2], v_world), dot(view.row[3], v_world));
    if (gl_Position.w < 0.0) { gl_Position = vec4(0.0); return; }
    gl_Position.x *= view.row[6].x;
}
