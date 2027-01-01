#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A blur through workgroup memory: storage images without a format, a barrier, atomics, a texture
layout(local_size_x = 8, local_size_y = 8) in;
layout(binding = 0) uniform sampler2D source;
layout(binding = 1) writeonly uniform image2D target;
layout(binding = 2, std430) buffer Totals { uint word[]; } totals;
layout(binding = 3, std140) uniform Kernel { vec4 row[16]; } kernel;
shared uint line[64];
void main() {
    uint at = gl_LocalInvocationIndex;
    line[at] = packUnorm4x8(textureLod(source, (vec2(gl_GlobalInvocationID.xy) + 0.5) * kernel.row[0].xy, 0.0));
    barrier();
    vec4 sum = vec4(0.0);
    for (int k = -3; k <= 3; k++) {
        int x = clamp(int(gl_LocalInvocationID.x) + k, 0, 7);
        sum += unpackUnorm4x8(line[gl_LocalInvocationID.y * 8u + uint(x)]) * kernel.row[4 + abs(k)].x;
    }
    atomicAdd(totals.word[at & 3u], uint(sum.x * 255.0));
    imageStore(target, ivec2(gl_GlobalInvocationID.xy), min(sum, vec4(1.0)));
}
