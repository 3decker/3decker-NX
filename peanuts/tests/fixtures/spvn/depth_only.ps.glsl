#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// No colour output: a depth of its own and a discard from a storage buffer
layout(location = 0) in vec4 v_uv;
layout(binding = 2, std430) buffer Masks { uint word[]; } masks;
void main() {
    uint w = masks.word[uint(gl_FragCoord.x) & 15u];
    if (((w >> (uint(gl_FragCoord.y) & 31u)) & 1u) == 0u) discard;
    gl_FragDepth = v_uv.z / v_uv.w;
}
