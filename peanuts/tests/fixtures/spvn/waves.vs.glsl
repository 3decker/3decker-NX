#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A sea of 40 waves written out one by one: a long function of many blocks, hundreds of locals, copies of copies of them
layout(location = 0) in vec4 a_pos;
layout(location = 0) out vec4 v_slope;
layout(binding = 0, std140) uniform Sea { vec4 row[64]; } sea;
out gl_PerVertex { invariant vec4 gl_Position; float gl_PointSize; };
#define WAVE(n) { \
    vec4 w = sea.row[8 + n]; vec4 first = w; vec4 again = first; float steep = again.w; float kept = steep; \
    if (kept > 0.0) { float a = dot(again.xy, p.xz) + again.z; float s = a - floor(a); float t = s * (1.0 - s); p.y += kept * t; slope.xy += again.xy * t; } \
    else if (again.z < 0.0) slope.z += kept; }
#define WAVES(n) WAVE(n) WAVE(n + 1) WAVE(n + 2) WAVE(n + 3) WAVE(n + 4) WAVE(n + 5) WAVE(n + 6) WAVE(n + 7)
void main() {
    vec3 p = a_pos.xyz; vec4 slope = vec4(0.0, 0.0, 0.0, 1.0);
    WAVES(0) WAVES(8) WAVES(16) WAVES(24) WAVES(32)
    gl_PointSize = 1.0;
    gl_Position = vec4(dot(sea.row[0], vec4(p, 1.0)), dot(sea.row[1], vec4(p, 1.0)), dot(sea.row[2], vec4(p, 1.0)), dot(sea.row[3], vec4(p, 1.0)));
    v_slope = slope;
}
