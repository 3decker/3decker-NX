#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// A colour times one row of the support buffer: the smallest shader with an alpha test, without an unsigned constant of its own
layout(location = 0) in vec4 v_color;
layout(location = 0) out vec4 o_color;
layout(binding = 0, std140) uniform Support { uint alpha_test; vec4 scale; } support_buffer;
void main() { o_color = v_color * support_buffer.scale; }
