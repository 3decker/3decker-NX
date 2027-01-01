#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A clear drawn as a quad: every output a constant
layout(location = 0) out vec4 o_color;
layout(location = 1) out vec4 o_second;
void main() { o_color = vec4(0.0); o_second.x = 0.0; o_second.y = 0.0; o_second.z = 0.0; o_second.w = 1.0; }
