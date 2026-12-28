#version 450
// 3DECKER-NX: the picture touch-ups (DM_VK_FINISH, vka_present_finish.inc): one pass from the finished picture, already scaled and turned as the swapchain image wants it, into
// that image at the same size. Every step is skipped at its neutral value. In order: smoothed jagged edges, smoothed colour bands, sharpening, vibrance, gamma, colour blindness help, dither.
// Smoothed edges: our own short form of FXAA's idea (Timothy Lottes, NVIDIA 2009): blend along the edge the diagonal neighbours' luma shows, in steps of one game pixel.
// Sharpening: the 5-tap filter of AMD FidelityFX CAS (MIT, Copyright (c) 2017-2019 Advanced Micro Devices, Inc.; android/NOTICE.md), here with a lobe of 0 to CAS's own largest, 1/5.
// Colour blindness: the simulation matrices of Machado, Oliveira and Fernandes, IEEE TVCG 15(6), 2009; what the eye loses is moved to the channels it sees (daltonization).
precision highp float;
precision highp int;
layout(set = 0, binding = 0) uniform highp sampler2D tex;
layout(push_constant) uniform P {
    ivec4 rect;   // the picture in the swapchain image: first and last pixel (inclusive)
    vec4 a;       // sharpening 0..1, vibrance -1..1, 1 / gamma, one game pixel in screen pixels (0: edges left alone)
    ivec4 b;      // colour blindness 0 off, 1 protan, 2 deutan, 3 tritan; 1 = smooth colour bands; 1 = dither
} pc;
layout(location = 0) out vec4 o;

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 at(ivec2 p) { return texelFetch(tex, clamp(p, pc.rect.xy, pc.rect.zw), 0).rgb; }   // never the bars
vec3 smp(vec2 p) { return textureLod(tex, clamp(p, vec2(pc.rect.xy) + 0.5, vec2(pc.rect.zw) + 0.5) / vec2(textureSize(tex, 0)), 0.0).rgb; }
// Still noise from the pixel's place alone, so a still picture stays still (integer hash: Jarzynski and Olano, "Hash Functions for GPU Rendering", JCGT 2020, pcg3d)
vec3 noise(ivec2 p) {
    uvec3 v = uvec3(uvec2(p), 7u) * 1664525u + 1013904223u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    return vec3(v >> 8u) / 16777216.0;
}

void main() {
    ivec2 q = ivec2(gl_FragCoord.xy);
    vec3 c = at(q);
    vec3 n = pc.b.y + pc.b.z > 0 ? noise(q) : vec3(0.5);
    bool edge = false;
    if (pc.a.w > 0.0) {
        vec2 p = vec2(q) + 0.5; float r = pc.a.w;
        float nw = luma(smp(p + vec2(-r, -r))), ne = luma(smp(p + vec2(r, -r))), sw = luma(smp(p + vec2(-r, r))), se = luma(smp(p + vec2(r, r))), m = luma(c);
        float lo = min(m, min(min(nw, ne), min(sw, se))), hi = max(m, max(max(nw, ne), max(sw, se)));
        if (hi - lo > max(0.05, hi * 0.15)) {
            vec2 d = vec2(sw + se - nw - ne, nw + sw - ne - se);
            float red = max((nw + ne + sw + se) * 0.03125, 1.0 / 128.0);
            d = clamp(d / (min(abs(d.x), abs(d.y)) + red), vec2(-6.0), vec2(6.0)) * r;
            vec3 s = 0.5 * (smp(p - d / 6.0) + smp(p + d / 6.0));
            vec3 w = 0.5 * s + 0.25 * (smp(p - d * 0.5) + smp(p + d * 0.5));
            float lw = luma(w);
            c = lw < lo || lw > hi ? s : w;
            edge = true;   // not sharpened below: that would bring the steps back
        }
    }
    if (pc.b.y > 0 && !edge) {
        // Four points at a random distance and angle: where all of them are within three steps of this pixel the area is a gradient, and their mean takes its place
        float ang = n.x * 6.2831853, dist = 3.0 + n.y * 13.0;
        ivec2 d = ivec2(round(vec2(cos(ang), sin(ang)) * dist)), e = ivec2(-d.y, d.x);
        vec3 s0 = at(q + d), s1 = at(q - d), s2 = at(q + e), s3 = at(q - e);
        vec3 far = max(max(abs(s0 - c), abs(s1 - c)), max(abs(s2 - c), abs(s3 - c)));
        c = mix(c, 0.25 * (s0 + s1 + s2 + s3), vec3(lessThan(far, vec3(3.5 / 255.0))));
    }
    if (pc.a.x > 0.0 && !edge) {
        vec3 u = at(q + ivec2(0, -1)), l = at(q + ivec2(-1, 0)), g = at(q + ivec2(1, 0)), w = at(q + ivec2(0, 1));
        u *= u; l *= l; g *= g; w *= w; vec3 x = c * c;   // (about) linear light, which CAS asks for
        vec3 lo = min(x, min(min(u, l), min(g, w))), hi = max(x, max(max(u, l), max(g, w)));
        vec3 k = -0.2 * pc.a.x * sqrt(clamp(min(lo, 1.0 - hi) / max(hi, vec3(1.0 / 65536.0)), 0.0, 1.0));
        c = sqrt(clamp(((u + l + g + w) * k + x) / (1.0 + 4.0 * k), 0.0, 1.0));
    }
    if (pc.a.y != 0.0) {   // vibrance: dull colours gain more than strong ones, greys stay grey
        float sat = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
        c = clamp(mix(vec3(luma(c)), c, 1.0 + pc.a.y * (pc.a.y > 0.0 ? 1.0 - sat : 1.0)), 0.0, 1.0);
    }
    if (pc.a.z != 1.0) c = pow(c, vec3(pc.a.z));
    if (pc.b.x > 0) {
        vec3 x = c * c, s;
        if (pc.b.x == 1) s = vec3(dot(x, vec3(0.152286, 1.052583, -0.204868)), dot(x, vec3(0.114503, 0.786281, 0.099216)), dot(x, vec3(-0.003882, -0.048116, 1.051998)));
        else if (pc.b.x == 2) s = vec3(dot(x, vec3(0.367322, 0.860646, -0.227968)), dot(x, vec3(0.280085, 0.672501, 0.047413)), dot(x, vec3(-0.011820, 0.042940, 0.968881)));
        else s = vec3(dot(x, vec3(1.255528, -0.076749, -0.178779)), dot(x, vec3(-0.078411, 0.930809, 0.147602)), dot(x, vec3(0.004733, 0.691367, 0.303900)));
        vec3 e = x - s;
        x += pc.b.x == 3 ? vec3(e.r + 0.7 * e.b, e.g + 0.7 * e.b, 0.0) : vec3(0.0, 0.7 * e.r + e.g, 0.7 * e.r + e.b);
        c = sqrt(clamp(x, 0.0, 1.0));
    }
    if (pc.b.z > 0) c += (n - 0.5) * (0.9 / 255.0);   // under half a step each way, with room for the GPU's rounding: a value the screen has stays as it is
    o = vec4(c, 1.0);
}
