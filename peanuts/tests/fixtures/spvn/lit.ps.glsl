#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A lit surface with two colour targets written by component: textures of several kinds, a discard, the support buffer the alpha test reads, loops, min / max / clamp
layout(location = 0) in vec4 v_uv;
layout(location = 1) in vec4 v_normal;
layout(location = 2) flat in uvec4 v_id;
layout(location = 0) out vec4 o_color;
layout(location = 1) out vec4 o_second;
layout(binding = 0, std140) uniform Support { uint alpha_test; uint pad[3]; vec4 scale[8]; } support_buffer;
layout(binding = 1, std140) uniform Lights { vec4 row[128]; } lights;
layout(binding = 2) uniform sampler2D albedo;
layout(binding = 3) uniform sampler2DArray layers;
layout(binding = 4) uniform samplerCube sky;
layout(binding = 5) uniform sampler2DShadow shadow;
layout(binding = 6) uniform sampler3D fog;
layout(binding = 7) uniform usampler2D ids;
void main() {
    vec4 c = texture(albedo, v_uv.xy);
    if (c.w < 0.25) discard;
    vec3 n = normalize(v_normal.xyz), sum = vec3(0.0);
    uint count = v_id.x & 7u, i = 0u;
    while (true) {
        if (i >= count) break;
        vec4 l = lights.row[8u + i];
        float d = max(dot(n, l.xyz), 0.0);
        if (d > 0.0) sum += d * lights.row[40u + i].xyz * textureLod(shadow, vec3(v_uv.zw, d), 0.0);
        i++;
    }
    vec3 layer = texture(layers, vec3(v_uv.xy, float(v_id.y))).xyz, env = texture(sky, reflect(vec3(0.0, 0.0, -1.0), n)).xyz;
    float f = clamp(textureLod(fog, v_uv.xyz, 1.0).x, 0.0, 1.0);
    uint id = texelFetch(ids, ivec2(gl_FragCoord.xy), 0).x;
    vec3 rgb = mix(c.xyz * sum + layer, env, f) * support_buffer.scale[0].x;
    o_color.x = rgb.x; o_color.y = rgb.y; o_color.z = rgb.z; o_color.w = min(c.w, lights.row[0].w);
    if (support_buffer.alpha_test == 1u) rgb = vec3(0.0);
    o_second.x = f; o_second.y = float(id); o_second.z = gl_FrontFacing ? 1.0 : 0.0; o_second.w = 1.0;
}
