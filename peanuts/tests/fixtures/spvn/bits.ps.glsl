#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// Colour targets fed with integer bits, whole and by component, beside one that holds numbers; loads of an output.
// The id of o_float is 50, the number of a capability the module has (ImageQuery) as well: a literal is not a use of it
layout(location = 0) in vec4 v_uv;
layout(location = 0) out vec4 o_bits;
layout(location = 1) out vec4 o_parts;
layout(location = 2) out vec4 o_float;
layout(location = 3) out vec2 o_pair;
layout(location = 4) out uvec4 o_uint;
layout(binding = 0, std140) uniform Support { uint alpha_test; uint pad[3]; vec4 scale[8]; } support_buffer;
layout(binding = 1) uniform usampler2D source;
layout(binding = 2) uniform samplerBuffer table;
void main() {
    uvec4 t = texture(source, v_uv.xy);
    o_bits = uintBitsToFloat(t);
    o_parts.x = uintBitsToFloat(t.x >> 3); o_parts.y = uintBitsToFloat(~t.y); o_parts.z = 1.0; o_parts.w = 0.0;
    o_float = vec4(t) * support_buffer.scale[1];
    if (o_float.x > 2.0) { o_float.x = 2.0; o_uint = t; return; }
    o_pair = v_uv.xy + texelFetch(table, int(t.w)).xy;
    o_uint = t + uvec4(textureSize(source, 0), 1u, 1u);
}
