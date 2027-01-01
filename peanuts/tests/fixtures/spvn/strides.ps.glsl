#version 450
// SPDX-FileCopyrightText: Copyright 2027 3decker-NX contributors
// SPDX-License-Identifier: GPL-3.0-or-later
// Eight locals whose ids are four apart (each takes a load, its component and a negation), which puts them all in the same half of spvn.c's hash tables
layout(location = 0) in vec4 v_color;
layout(location = 0) out vec4 o_color;
void main() {
    o_color.x = v_color.x;
    float a = -v_color.x; float b = -v_color.x; float c = -v_color.x; float d = -v_color.x; float e = -v_color.x; float f = -v_color.x; float g = -v_color.x; float h = -v_color.x;
    o_color.y = a + b + c + d; o_color.z = e * f; o_color.w = g * h;
}
