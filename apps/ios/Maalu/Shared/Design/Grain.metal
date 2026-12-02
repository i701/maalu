#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

/// Film grain: a per-pixel noise of `amount` added to the colour, scaled by its alpha so a faded edge stays clean. It also breaks up the banding a soft gradient shows.
[[stitchable]] half4 grain(float2 position, half4 color, float amount) {
    float noise = fract(sin(dot(position, float2(12.9898, 78.233))) * 43758.5453) - 0.5;
    return half4(color.rgb + half(noise * amount) * color.a, color.a);
}
