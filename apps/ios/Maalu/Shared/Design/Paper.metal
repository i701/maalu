#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

static float paperHash(float2 p) {
    return fract(sin(dot(p, float2(127.1, 311.7))) * 43758.5453);
}

static float2 paperHash2(float2 p) {
    return float2(paperHash(p), paperHash(p + float2(41.3, 17.9)));
}

static float paperNoise(float2 p) {
    float2 i = floor(p);
    float2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = paperHash(i);
    float b = paperHash(i + float2(1.0, 0.0));
    float c = paperHash(i + float2(0.0, 1.0));
    float d = paperHash(i + float2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

/// Noise with no direction: each scale is turned a different way and moved, so no grid or streak shows.
static float paperCloud(float2 p) {
    const float2x2 turn = float2x2(0.8, -0.6, 0.6, 0.8);
    float sum = 0.0;
    float amplitude = 0.5;
    for (int octave = 0; octave < 4; octave++) {
        sum += paperNoise(p) * amplitude;
        p = turn * p * 2.03 + float2(17.1, 9.7);
        amplitude *= 0.5;
    }
    return sum;
}

/// Soft facets and shallow creases, as in paper that was held in a hand: a jittered cell pattern, each cell a little lighter or darker, and a faint dip where two cells meet.
static float paperCrumple(float2 p) {
    float2 cell = floor(p);
    float2 local = fract(p);
    float nearest = 8.0;
    float second = 8.0;
    float facet = 0.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            float2 neighbour = float2(x, y);
            float2 point = neighbour + paperHash2(cell + neighbour) - local;
            float distance = dot(point, point);
            if (distance < nearest) {
                second = nearest;
                nearest = distance;
                facet = paperHash(cell + neighbour) - 0.5;
            } else if (distance < second) {
                second = distance;
            }
        }
    }
    // a wide, shallow dip along the borders, which a slow noise fades in and out, so a crease runs a while and fades instead of closing into a network
    float crease = 1.0 - smoothstep(0.0, 0.22, sqrt(second) - sqrt(nearest));
    float fades = smoothstep(0.38, 0.72, paperNoise(p * 0.9 + 31.7));
    return facet * 0.8 - crease * fades * 0.35;
}

/// Paper: a soft cloud of light and dark with no direction, a faint crumple and a fine grain, as a small shift of light over the colour it is given. `warmth` (0 to 1) tints it toward cream; `strength` scales the texture.
[[stitchable]] half4 paper(float2 position, half4 color, float warmth, float strength) {
    float cloud = paperCloud(position / 14.0) - 0.5;
    float crumple = paperCrumple(position / 64.0);
    float grain = paperHash(position) - 0.5;
    float shade = (cloud * 0.030 + crumple * 0.016 + grain * 0.016) * strength;
    half3 tint = mix(half3(1.0h), half3(1.0h, 0.988h, 0.962h), half(warmth));
    return half4(color.rgb * tint + half(shade) * color.a, color.a);
}
