#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// One target that is not a vec4, and a branch without an else
layout(location = 0) in vec4 v_uv;
layout(location = 0) out float o_value;
layout(binding = 0) uniform sampler2DMS samples;
void main() {
    float v = 0.0;
    for (int i = 0; i < 4; i++) v = max(v, texelFetch(samples, ivec2(gl_FragCoord.xy), i).x);
    if (v_uv.x > 0.5) v = v * v;
    o_value = v;
}
