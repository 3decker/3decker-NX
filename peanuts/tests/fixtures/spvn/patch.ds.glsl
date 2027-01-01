#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A flat patch of four points, pushed out by a texture
layout(quads, equal_spacing, cw) in;
layout(location = 0) in vec4 v_uv[];
layout(location = 0) out vec4 d_uv;
layout(binding = 0) uniform sampler2D bump;
in gl_PerVertex { vec4 gl_Position; } gl_in[gl_MaxPatchVertices];
out gl_PerVertex { vec4 gl_Position; };
void main() {
    vec2 t = gl_TessCoord.xy;
    vec4 p = mix(mix(gl_in[0].gl_Position, gl_in[1].gl_Position, t.x), mix(gl_in[2].gl_Position, gl_in[3].gl_Position, t.x), t.y);
    d_uv = mix(v_uv[0], v_uv[1], t.x);
    p.z += textureLod(bump, d_uv.xy, 0.0).x;
    gl_Position = p;
}
