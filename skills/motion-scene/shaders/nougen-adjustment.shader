// NouGen adjustment pass for obs-shaderfilter (Exeldro)
// Live version of the motion-scene template adjustment instrument:
// purple grade lift + chromatic split + scanlines + vignette.
// Load via Filters -> User-defined shader. Uniforms appear as sliders.

uniform float purple_lift<
    string label = "Purple lift";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 1.0;
    float step = 0.01;
> = 0.35;

uniform float chromatic<
    string label = "Chromatic split (px)";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 8.0;
    float step = 0.1;
> = 1.5;

uniform float scanline<
    string label = "Scanline depth";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 1.0;
    float step = 0.01;
> = 0.18;

uniform float vignette<
    string label = "Vignette";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 1.0;
    float step = 0.01;
> = 0.45;

float4 mainImage(VertData v_in) : TARGET
{
    float2 uv = v_in.uv;
    float2 off = float2(chromatic * uv_pixel_interval.x, 0.0);

    float4 color;
    color.r = image.Sample(textureSampler, uv + off).r;
    color.g = image.Sample(textureSampler, uv).g;
    color.b = image.Sample(textureSampler, uv - off).b;
    color.a = image.Sample(textureSampler, uv).a;

    // Purple grade: lift shadows toward #2a1052, keep signal green honest
    float lum = dot(color.rgb, float3(0.299, 0.587, 0.114));
    float3 purple = float3(0.165, 0.063, 0.322);
    color.rgb = lerp(color.rgb, purple + color.rgb * 0.85,
                     purple_lift * (1.0 - lum));

    // Scanlines
    float line = sin(uv.y / uv_pixel_interval.y * 3.14159265);
    color.rgb *= 1.0 - scanline * 0.5 * (0.5 + 0.5 * line);

    // Vignette
    float2 d = uv - 0.5;
    float vig = 1.0 - vignette * dot(d, d) * 2.2;
    color.rgb *= clamp(vig, 0.0, 1.0);

    return color;
}
