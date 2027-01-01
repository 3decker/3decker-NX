#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A copy between storage images, one of a format the base set has not (rg32ui), one read without a format
#extension GL_EXT_shader_image_load_formatted : require
layout(local_size_x = 4, local_size_y = 4) in;
layout(binding = 0) readonly uniform image2D source;
layout(binding = 1, rg32ui) writeonly uniform uimage2D pairs;
layout(binding = 2, r32ui) uniform uimage2D counts;
layout(binding = 3, rgba8) writeonly uniform imageBuffer list;
void main() {
    ivec2 p = ivec2(gl_GlobalInvocationID.xy);
    vec4 c = imageLoad(source, p);
    imageStore(pairs, p, uvec4(packHalf2x16(c.xy), packHalf2x16(c.zw), 0u, 0u));
    imageStore(list, p.x, c);
    imageAtomicAdd(counts, p >> 2, 1u);
}
