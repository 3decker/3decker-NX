#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// Points to quads, twice: vertices emitted in loops and after them, outputs set before each
layout(points, invocations = 1) in;
layout(triangle_strip, max_vertices = 8) out;
layout(location = 0) in vec4 v_size[];
layout(location = 1) in vec4 v_color[];
layout(location = 0) out vec4 g_color;
layout(location = 1) out vec4 g_uv;
layout(binding = 0, std140) uniform View { vec4 row[16]; } view;
in gl_PerVertex { vec4 gl_Position; } gl_in[];
out gl_PerVertex { vec4 gl_Position; };
void corner(vec2 k) {
    gl_Position = gl_in[0].gl_Position + vec4(k * v_size[0].xy, 0.0, 0.0);
    g_color = v_color[0]; g_uv = vec4(k * 0.5 + 0.5, view.row[5].xy);
}
void main() {
    if (v_size[0].x <= 0.0) return;
    for (int i = 0; i < 4; i++) {
        vec2 k = vec2(float(i & 1), float(i >> 1)) * 2.0 - 1.0;
        gl_Position = gl_in[0].gl_Position + k.x * view.row[0] + k.y * view.row[1];
        g_color = v_color[0]; g_uv = vec4(k, 0.0, 1.0);
        EmitVertex();
    }
    EndPrimitive();
    corner(vec2(-1.0)); EmitVertex();
    corner(vec2(1.0, -1.0)); EmitVertex();
    corner(vec2(-1.0, 1.0)); EmitVertex();
    EndPrimitive();
}
