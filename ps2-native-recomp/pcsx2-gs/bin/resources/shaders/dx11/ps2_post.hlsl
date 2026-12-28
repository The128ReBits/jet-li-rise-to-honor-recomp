// ps2-native-recomp: light and picture effects worked out from the game's own picture and depth, before it draws its on-screen signs.
// Written for this project, not part of PCSX2. One compute program per step; GSPostEffects.cpp runs them. SPDX-License-Identifier: GPL-3.0+
//
// Space: the camera's, x to the right, y down, z forward, in the game's own units.

cbuffer Settings : register(b0)
{
	float4 size;    // the picture: width, height; the small copies: width, height
	float4 lens;    // 1/fx, 1/fy (picture points), centre x, y
	float4 depth;   // A, B of z = A + B/distance; picture points per small point; far limit
	float4 up;      // the world's up in camera space; strength of the reflections
	float4 ao;      // radius, strength, slices, steps
	float4 bounce;  // strength, radius, samples, fade distance of ao and bounce
	float4 glow;    // threshold, strength, wide part, seconds
	float4 shaft;   // strength, length; three(): curve of film, fog, its height; three(): rim light, skin, -
	float4 focus;   // strength (points), distance (0: by itself), range, near side too
	float4 style;   // which, strength, colour, gamma
	float4 film;    // vignette, grain, colour fringe, time
	float4 comic;   // outline, colour steps, view for checks, edge smoothing
	float4 step_;   // direction x, y; the pass ends with the look; the pass takes the soft parts in
	float4 world_x; // the world's x in camera space; three(): shadows, their length, relief
	float4 world_at; // where the camera is; three(): shine, fine grain, water light (below zero, and one less: the world's z is the other way round)
};

Texture2D<float4> t0 : register(t0);
Texture2D<float4> t1 : register(t1);
Texture2D<float4> t2 : register(t2);
Texture2D<float4> t3 : register(t3);
RWTexture2D<float4> o0 : register(u0);
SamplerState smooth_ : register(s0);

static const float PI = 3.14159265;
static const float WHITE = .6; // the game draws its scene at some 60% of full light and raises it afterwards
static const float3 LUMA = float3(.2126, .7152, .0722);

float luma(float3 c) { return dot(c, LUMA); }
int2 in_small(int2 p) { return clamp(p, int2(0, 0), int2(size.zw) - 1); }
int2 in_picture(int2 p) { return clamp(p, int2(0, 0), int2(size.xy) - 1); }

// reads between the points; at = points of a picture whose used part is `used` points big
float4 between(Texture2D<float4> t, float2 at, float2 used)
{
	float w, h;
	t.GetDimensions(w, h);
	return t.SampleLevel(smooth_, clamp(at, .5, used - .5) / float2(w, h), 0);
}

float2 to_picture(float2 small_point) { return (small_point + .5) * depth.z; }
float3 place(float2 picture_point, float distance) { return float3((picture_point - lens.zw) * lens.xy * distance, distance); }
float3 place_small(Texture2D<float4> far, int2 p) { return place(to_picture(p), far.Load(int3(p, 0)).r); }

// three settings of 0 to 1 in one number
float3 three(float v) { return float3(fmod(v, 128), fmod(floor(v / 128), 128), floor(v / 16384)) / 100; }
float3 world_z() { return cross(world_x.xyz, up.xyz) * (world_at.w < 0 ? -1 : 1); }
// the one light all of the added shading agrees on: from high up, a little aside; it stands still in the world
float3 sun() { return normalize(up.xyz + world_x.xyz * .55 + world_z() * .35); }

float hash(float2 p) { p = frac(p * float2(.1031, .1030)); p += dot(p, p.yx + 33.33); return frac((p.x + p.y) * p.x * 17.17); }
float cloud(float2 p)
{
	float2 i = floor(p), f = p - i;
	i = i - 1024 * floor(i / 1024);
	f = f * f * (3 - 2 * f);
	return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + 1), f.x), f.y);
}

// a pattern of 4x4 turns, undone by the 4x4 softening after it
float turn(uint2 p)
{
	static const float t[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
	return (t[(p.x & 3) + (p.y & 3) * 4] + .5) / 16;
}
float noise(float2 p) { return frac(52.9829189 * frac(dot(p, float2(.06711056, .00583715)))); }

// ---- the small copies ----------------------------------------------------------------------------------------------------------------------

[numthreads(8, 8, 1)] void cs_distance(uint3 id : SV_DispatchThreadID) // t0: the depth buffer
{
	if (any(id.xy >= uint2(size.zw))) return;
	float z = t0.Load(int3(in_picture(int2(to_picture(id.xy))), 0)).r * 4294967296.0;
	o0[id.xy] = min(depth.w, depth.y / max(z - depth.x, 1e-3));
}

[numthreads(8, 8, 1)] void cs_small(uint3 id : SV_DispatchThreadID) // t0: the picture
{
	if (any(id.xy >= uint2(size.zw))) return;
	float2 at = to_picture(id.xy);
	float d = depth.z > 1.5 ? depth.z * .25 : 0;
	o0[id.xy] = (between(t0, at + float2(d, d), size.xy) + between(t0, at + float2(-d, d), size.xy) + between(t0, at + float2(d, -d), size.xy) +
				 between(t0, at + float2(-d, -d), size.xy)) * .25;
}

[numthreads(8, 8, 1)] void cs_normal(uint3 id : SV_DispatchThreadID) // t0: distance
{
	if (any(id.xy >= uint2(size.zw))) return;
	int2 p = id.xy;
	float3 c = place_small(t0, p), l = place_small(t0, in_small(p - int2(1, 0))), r = place_small(t0, in_small(p + int2(1, 0))), u = place_small(t0, in_small(p - int2(0, 1))),
		   d = place_small(t0, in_small(p + int2(0, 1)));
	// of the two sides, the one on the same surface: the one a straight line through two points further out meets
	float ll = t0.Load(int3(in_small(p - int2(2, 0)), 0)).r, rr = t0.Load(int3(in_small(p + int2(2, 0)), 0)).r, uu = t0.Load(int3(in_small(p - int2(0, 2)), 0)).r,
		  dd = t0.Load(int3(in_small(p + int2(0, 2)), 0)).r;
	// 1/distance is a straight line on a flat surface
	float ic = 1 / c.z;
	bool left = abs(2 / l.z - 1 / ll - ic) < abs(2 / r.z - 1 / rr - ic), above = abs(2 / u.z - 1 / uu - ic) < abs(2 / d.z - 1 / dd - ic);
	if (p.x < 2) left = false;
	if (p.x > int(size.z) - 3) left = true;
	if (p.y < 2) above = false;
	if (p.y > int(size.w) - 3) above = true;
	float3 across = left ? c - l : r - c, down = above ? c - u : d - c;
	float3 n = cross(down, across);
	n = dot(n, n) > 0 ? normalize(n) : float3(0, 0, -1);
	if (dot(n, c) > 0) n = -n;
	o0[id.xy] = float4(n, c.z); // with the distance, so that the steps below read one texture for both
}

// ---- shade in corners: how much of the half sphere over each point its surroundings cover (the ground truth ambient occlusion of Jimenez and
// others, 2016: horizons along lines on the screen, with the integral over the arc worked out) ------------------------------------------------

// soft shadows of one light far away, along the picture: only what the camera sees can throw them, so they are the short ones around things
float in_sun(float3 at, float3 n, int2 p, float t)
{
	float2 k = three(world_x.w).xy;
	if (k.x <= 0) return 1;
	float3 l = sun();
	float lit = saturate(dot(n, l) * 4 - .3);
	if (lit <= 0) return 1;
	float a = t * 2 * PI; // a light with a size: the further the thing, the softer its shadow
	l = normalize(l + (world_x.xyz * cos(a) + world_z() * sin(a)) * .07 * frac(t * 5 + .3));
	float3 from = at + n * (.012 + at.z * .005);
	float long_ = .15 + 1.6 * k.y, hidden = 0;
	for (int j = 0; j < 12; j++)
	{
		float far = (j + t) / 12;
		far = far * far;
		float3 v = from + l * (far * long_ + .012);
		if (v.z < .05) break;
		float2 q = (v.xy / v.z / lens.xy + lens.zw) / depth.z;
		if (any(q < 0) || any(q >= size.zw)) break;
		float gap = v.z - t0.Load(int3(q, 0)).r;
		if (gap > .014 + v.z * .004 && gap < .2 + far * .35) { hidden = 1 - far * far; break; }
	}
	return 1 - hidden * lit * k.x * .75 * (1 - smoothstep(bounce.w * .4, bounce.w * .8, at.z));
}

[numthreads(8, 8, 1)] void cs_shade(uint3 id : SV_DispatchThreadID) // t0: distance, t1: normals
{
	if (any(id.xy >= uint2(size.zw))) return;
	int2 p = id.xy;
	float3 at = place_small(t0, p);
	if (at.z >= bounce.w)
	{
		o0[p] = float4(0, 0, 0, 1);
		return;
	}
	float3 view = -normalize(at), n = t1.Load(int3(p, 0)).xyz;
	float sunny = in_sun(at, n, p, turn(p));
	at += n * at.z * .0015;
	float reach = ao.x / (at.z * lens.x * depth.z); // in small points
	float radius = ao.x;
	float most = size.w * .22; // near the camera the reach is cut, in the world as on the screen
	if (reach > most)
	{
		radius *= most / reach;
		reach = most;
	}
	int slices = int(ao.z), steps = int(ao.w);
	float t = turn(p), t2 = frac(t * 7 + .37), seen = 0;
	if (reach < 1.2 || ao.y <= 0)
	{
		o0[p] = float4(0, 0, 0, sunny);
		return;
	}
	for (int s = 0; s < slices; s++)
	{
		float angle = PI * (s + t) / slices;
		float2 dir = float2(cos(angle), sin(angle));
		float3 flat_ = float3(dir, 0), axis = normalize(cross(flat_, view)), side = flat_ - view * dot(flat_, view);
		float3 pn = n - axis * dot(n, axis);
		float len = max(length(pn), 1e-4), cn = clamp(dot(pn, view) / len, -1, 1), a = (dot(side, pn) < 0 ? -1 : 1) * acos(cn), sn = sin(a);
		float2 low = float2(cos(a + PI / 2), cos(a - PI / 2)), high = low; // x: towards dir, y: away
		for (int k = 0; k < steps; k++)
		{
			float far = (k + t2) / steps;
			far = max(far * far * reach, k + 1);
			int2 o = int2(round(dir * far));
			if (all(o == 0)) continue;
			int2 qa = p + o, qb = p - o;
			if (all(qa >= 0) && all(qa < int2(size.zw)))
			{
				float3 v = place_small(t0, qa) - at;
				float l = length(v), front = max(dot(v, view), 0); // well in front of the point: a thing with air behind it, not a wall
				high.x = max(high.x, lerp(low.x, dot(v, view) / l, saturate(1.5 * (1 - sqrt(l * l + front * front * 1.5) / radius))));
			}
			if (all(qb >= 0) && all(qb < int2(size.zw)))
			{
				float3 v = place_small(t0, qb) - at;
				float l = length(v), front = max(dot(v, view), 0); // well in front of the point: a thing with air behind it, not a wall
				high.y = max(high.y, lerp(low.y, dot(v, view) / l, saturate(1.5 * (1 - sqrt(l * l + front * front * 1.5) / radius))));
			}
		}
		float h1 = acos(clamp(high.x, -1, 1)), h0 = -acos(clamp(high.y, -1, 1));
		h1 = a + min(h1 - a, PI / 2);
		h0 = a + max(h0 - a, -PI / 2);
		seen += len * .25 * (2 * cn + 2 * (h0 + h1) * sn - cos(2 * h0 - a) - cos(2 * h1 - a));
	}
	seen = saturate(seen / slices);
	seen = pow(seen, ao.y);
	seen = lerp(seen, 1, smoothstep(bounce.w * .5, bounce.w, at.z));
	o0[p] = float4(0, 0, 0, seen * sunny);
}

// ---- light that bounces: what the lit surfaces around a point send to it ---------------------------------------------------------------------

[numthreads(8, 8, 1)] void cs_bounce(uint3 id : SV_DispatchThreadID) // t0: small picture, t1: distance, t2: normals, t3: shade
{
	if (any(id.xy >= uint2(size.zw))) return;
	int2 p = id.xy;
	float seen = t3.Load(int3(p, 0)).a;
	float3 at = place_small(t1, p), sum = 0;
	if (at.z < bounce.w)
	{
		float3 n = t2.Load(int3(p, 0)).xyz;
		float reach = min(bounce.y / (at.z * lens.x * depth.z), size.z * .3), t = turn(p);
		int count = int(bounce.z);
		for (int k = 0; k < count; k++)
		{
			float far = (k + .5 + t * .9) / count, angle = (k * 2.39996323) + t * 2 * PI;
			int2 q = p + int2(round(float2(cos(angle), sin(angle)) * (far * far * reach + 1.5)));
			if (any(q < 0) || any(q >= int2(size.zw))) continue;
			float4 facing = t2.Load(int3(q, 0));
			float3 there = place(to_picture(q), facing.w);
			if (there.z >= depth.w * .99) continue; // the sky's light is in the picture already
			float3 v = there - at;
			float l = length(v) + 1e-4;
			v /= l;
			float3 c = t0.Load(int3(q, 0)).rgb;
			float w = saturate(dot(n, v)) * saturate(dot(-facing.xyz, v) * .8 + .2) * saturate(1 - l / bounce.y) * (.25 + .75 * far);
			sum += c * c * w;
		}
		sum *= 6.0 / count * bounce.x * (1 - smoothstep(bounce.w * .5, bounce.w, at.z));
	}
	o0[p] = float4(sum, seen);
}

[numthreads(8, 8, 1)] void cs_soft(uint3 id : SV_DispatchThreadID) // t0: what to soften, t2: normals and distance; 4x4 points of the same surface
{
	if (any(id.xy >= uint2(size.zw))) return;
	int2 p = id.xy;
	float4 own = t2.Load(int3(p, 0)), sum = 0;
	float z = own.w;
	float3 n = own.xyz, at = place(to_picture(p), z);
	float all_ = 0;
	for (int y = -2; y <= 1; y++)
		for (int x = -2; x <= 1; x++)
		{
			int2 q = in_small(p + int2(x, y) * int2(step_.xy));
			float4 other = t2.Load(int3(q, 0));
			float3 v = place(to_picture(q), other.w) - at;
			float w = exp(-abs(dot(v, n)) * 60 / z) * saturate(dot(n, other.xyz) * 2 - .6) + 1e-3;
			sum += t0.Load(int3(q, 0)) * w;
			all_ += w;
		}
	o0[p] = sum / all_;
}

// ---- glow of the lights ----------------------------------------------------------------------------------------------------------------------

[numthreads(8, 8, 1)] void cs_bright(uint3 id : SV_DispatchThreadID) // t0: small picture, t1: distance; a quarter of the size
{
	float3 sum = 0;
	float bright = 0; // how light it is around here, for the fog
	int2 b = id.xy * 4;
	[unroll] for (int y = 0; y < 4; y++)
		[unroll] for (int x = 0; x < 4; x++)
		{
			int2 q = in_small(b + int2(x, y));
			float3 c = t0.Load(int3(q, 0)).rgb;
			float k = max(c.r, max(c.g, c.b)), over = saturate((k - glow.x) / max(WHITE - glow.x, .05));
			sum += c * over * over * (3 - 2 * over);
			bright += luma(c);
		}
	o0[id.xy] = float4(sum, bright) / 16;
}

[numthreads(8, 8, 1)] void cs_down(uint3 id : SV_DispatchThreadID) // t0; a quarter of the size
{
	float w, h;
	t0.GetDimensions(w, h);
	float4 sum = 0;
	[unroll] for (int y = 0; y < 4; y++)
		[unroll] for (int x = 0; x < 4; x++)
			sum += t0.Load(int3(min(int2(id.xy) * 4 + int2(x, y), int2(w, h) - 1), 0));
	o0[id.xy] = sum / 16;
}

[numthreads(8, 8, 1)] void cs_gauss(uint3 id : SV_DispatchThreadID) // t0, along step_.xy
{
	float w, h;
	t0.GetDimensions(w, h);
	float4 sum = 0;
	float all_ = 0;
	for (int k = -6; k <= 6; k++)
	{
		float g = exp(-k * k / 12.0);
		sum += t0.Load(int3(clamp(int2(id.xy) + int2(step_.xy) * k, int2(0, 0), int2(w, h) - 1), 0)) * g;
		all_ += g;
	}
	o0[id.xy] = sum / all_;
}

// ---- one point: where the strongest light is, and how far the thing in the middle is; both follow the picture slowly ------------------------

[numthreads(1, 1, 1)] void cs_eye(uint3 id : SV_DispatchThreadID) // t0: glow, 1/16; t1: distance; t3: the last one
{
	float w, h;
	t0.GetDimensions(w, h);
	float3 best = 0;
	int2 q;
	for (q.y = 0; q.y < int(h); q.y += 2)
		for (q.x = 0; q.x < int(w); q.x += 2)
		{
			float k = luma(t0.Load(int3(q, 0)).rgb);
			if (k > best.z) best = float3(q, k);
		}
	float3 sum = 1e-6;
	for (q.y = -4; q.y <= 4; q.y++)
		for (q.x = -4; q.x <= 4; q.x++)
		{
			int2 r = int2(best.xy) + q;
			if (any(r < 0) || any(r >= int2(w, h))) continue;
			float k = luma(t0.Load(int3(r, 0)).rgb);
			sum += float3((r + .5) * k, k);
		}
	float3 light = float3(sum.xy / sum.z / float2(w, h), saturate(best.z * 3));
	float near = 0;
	for (q.y = 0; q.y < 7; q.y++)
		for (q.x = 0; q.x < 7; q.x++)
			near += 1 / t1.Load(int3(int2(size.zw * (float2(.41, .42) + float2(q) * float2(.03, .05))), 0)).r;
	near = 49 / near;
	float4 last = t3.Load(int3(0, 0, 0));
	if (!(last.w > 0) || step_.x > 0 || distance(last.xy, light.xy) > .25)
		last = float4(light.xy, last.w > 0 && step_.x <= 0 ? last.z * .5 : 0, last.w > 0 && step_.x <= 0 ? last.w : near);
	o0[uint2(0, 0)] = lerp(last, float4(light, near), step_.y);
}

[numthreads(8, 8, 1)] void cs_shaft(uint3 id : SV_DispatchThreadID) // t0: glow, 1/4; t3: the eye
{
	float w, h;
	t0.GetDimensions(w, h);
	float2 used = ceil(size.zw / 4), at = (id.xy + .5) / float2(w, h) * used;
	float4 eye = t3.Load(int3(0, 0, 0));
	float2 to = (eye.xy * used - at) * shaft.y;
	float3 sum = 0;
	float t = noise(id.xy), fade = 1, all_ = 0;
	for (int k = 0; k < 32; k++)
	{
		sum += between(t0, at + to * (k + t) / 32, used).rgb * fade;
		all_ += fade;
		fade *= .96;
	}
	o0[id.xy] = float4(sum / all_ * eye.z, 1);
}

// ---- wet floors: what a surface that faces up mirrors ----------------------------------------------------------------------------------------

[numthreads(8, 8, 1)] void cs_mirror(uint3 id : SV_DispatchThreadID) // t0: small picture, t1: distance, t2: normals
{
	if (any(id.xy >= uint2(size.zw))) return;
	int2 p = id.xy;
	o0[p] = 0;
	float3 at = place_small(t1, p), n = t2.Load(int3(p, 0)).xyz;
	float floor_ = smoothstep(.9, .98, dot(n, up.xyz));
	if (floor_ <= 0 || at.z >= depth.w * .5) return;
	float3 dir = reflect(normalize(at), up.xyz);
	float glance = pow(1 - saturate(dot(dir, up.xyz)), 3) * .85 + .15;
	float length_ = at.z * .02, t = noise(p), last = 0, now = length_ * (.5 + t);
	float2 found = -1;
	at += up.xyz * at.z * .004;
	for (int k = 0; k < 36; k++)
	{
		float3 v = at + dir * now;
		if (v.z <= .02) break;
		float2 q = (v.xy / v.z / lens.xy + lens.zw) / depth.z;
		if (any(q < 0) || any(q >= size.zw)) break;
		float gap = v.z - t1.Load(int3(q, 0)).r;
		if (gap > 0)
		{
			float a = last, b = now;
			for (int j = 0; j < 6; j++)
			{
				float m = (a + b) * .5;
				float3 u = at + dir * m;
				float2 r = (u.xy / u.z / lens.xy + lens.zw) / depth.z;
				if (u.z - t1.Load(int3(in_small(int2(r)), 0)).r > 0) { b = m; q = r; gap = u.z - t1.Load(int3(in_small(int2(r)), 0)).r; } else a = m;
			}
			if (gap < .04 * v.z + (now - last) * .15) { found = q; break; }
		}
		last = now;
		now += length_;
		length_ *= 1.13;
	}
	if (found.x < 0) return;
	float2 edge = min(found, size.zw - found) / size.zw;
	float w = floor_ * glance * smoothstep(0, .08, min(edge.x, edge.y));
	o0[p] = float4(between(t0, found, size.zw).rgb * w, w);
}

// ---- the look: colours, curve, lens fringe, dark corners, film grain -------------------------------------------------------------------------

float3 curve(float3 x, float k) { return lerp(x, x * x * (3 - 2 * x), k); }
float3 colour(float3 c, float k) { return max(lerp(luma(c).xxx, c, k), 0); }

float3 look(float3 c, int which)
{
	float l = luma(c), lo = 1 - smoothstep(0, .5, l), hi = smoothstep(.4, 1, l);
	[branch] switch (which)
	{
		case 1: // film: cool shadows, warm lights, a firmer curve
			c = curve(c, .45);
			c += lo * float3(-.012, .006, .022) + hi * float3(.035, .012, -.03);
			return colour(c, .95);
		case 2: // vivid: more colour where there is little
		{
			float s = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
			return colour(curve(c, .3), 1.45 - s * .4);
		}
		case 3: // soft: lifted shadows, gentle lights
			return colour(1 - pow(1 - saturate(c), 1.12), .92) * .97 + .015;
		case 4: // Hong Kong night: green shadows, pink and amber lights
			c = curve(c, .4);
			c += lo * float3(-.015, .02, .012) + hi * float3(.04, -.01, .015);
			return colour(c, 1.12);
		case 5: // cold steel
			return colour(curve(c, .5), .7) * float3(.94, 1, 1.08);
		case 6: // golden afternoon
			return colour(curve(c, .25), 1.05) * float3(1.08, 1.01, .88);
		case 7: // black and white film
			return curve(dot(c, float3(.35, .5, .15)).xxx, .7);
	}
	return c;
}

// the curve of film cameras in the ACES standard (Narkowicz's short form), in linear light; what goes over white, by the glow, comes back into it
float3 aces(float3 c)
{
	float3 x = pow(max(c, 0) / WHITE, 2.2) * .9;
	return pow(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14) / 0.9393, 1 / 2.2) * WHITE;
}

// what the last pass over the whole picture does (step_.z), so that the look needs no pass of its own
float3 finish(float3 c, uint2 id)
{
	float2 mid = (id + .5) / size.xy - .5;
	float film_curve = three(shaft.z).x;
	if (film_curve > 0) c = lerp(c, aces(c), film_curve);
	if (style.y > 0) c = lerp(c, look(c, int(style.x)), style.y);
	c = colour(c, style.z);
	if (style.w != 1) c = pow(max(c, 0), 1 / style.w);
	c *= 1 - film.x * smoothstep(.12, .62, dot(mid, mid) * 1.25);
	if (film.y > 0)
	{
		float2 g = floor(id / max(size.y / 720, 1)); // grains the same size at every resolution
		float k = frac(sin(dot(g + film.w * float2(17.13, 9.71), float2(12.9898, 78.233))) * 43758.5453) - .5;
		c += k * film.y * (.35 + .65 * (1 - luma(c))) * .22;
	}
	return saturate(c + (noise(id) - .5) / 255);
}

// ---- all of the light on the picture ---------------------------------------------------------------------------------------------------------

Texture2D<float4> t4 : register(t4);
Texture2D<float4> t5 : register(t5);
Texture2D<float4> t6 : register(t6);
Texture2D<float4> t7 : register(t7);

// how much a colour is that of skin, whatever the light on it
float skin_like(float3 c)
{
	float r = max(c.r, 1e-3), g = c.g / r, b = c.b / r;
	return smoothstep(.46, .56, g) * (1 - smoothstep(.8, .88, g)) * smoothstep(.24, .34, b) * (1 - smoothstep(.62, .74, b)) * smoothstep(.04, .1, g - b) * smoothstep(.07, .14, c.r);
}

// the light on water thrown back on what is near it: bright threads that move
float threads(float2 p, float t)
{
	float2 q = p;
	float sum = 0;
	[unroll] for (int k = 0; k < 3; k++)
	{
		q = p * (1 + k * .31) + float2(sin(q.y * 1.7 + t * (1.1 - k * .2)), cos(q.x * 1.9 - t * (.9 + k * .15))) * .55;
		sum += abs(sin(q.x + t * .3) + cos(q.y - t * .23 + k));
	}
	float v = saturate(1 - sum / 3.6);
	return v * v * v * 3;
}

[numthreads(8, 8, 1)] void cs_mix(uint3 id : SV_DispatchThreadID)
{ // t0: the picture, t1: distance, t2: normals and distance, t3: bounce and shade, t4: glow 1/4, t5: glow 1/16, t6: shafts, t7: mirror
	if (any(id.xy >= uint2(size.xy))) return;
	float4 c = t0.Load(int3(id.xy, 0));
	float3 was = c.rgb;
	float2 s = clamp((id.xy + .5) / depth.z - .5, 0, size.zw - 1);
	int2 b = min(int2(s), int2(size.zw) - 2);
	float2 f = s - b;
	int2 near_ = b + int2(f >= .5);
	// between the four small points, those at this point's own distance count
	float4 z = t1.GatherRed(smooth_, (b + 1) / size.zw); // left below, right below, right above, left above
	float z0 = f.y >= .5 ? (f.x >= .5 ? z.y : z.x) : (f.x >= .5 ? z.z : z.w);
	float4 light = 0, mirror = 0;
	float4 apart = abs(z / z0 - 1);
	if (max(max(apart.x, apart.y), max(apart.z, apart.w)) < .008) // one surface, as nearly everywhere: one read does it
	{
		light = t3.SampleLevel(smooth_, (s + .5) / size.zw, 0);
		if (up.w > 0) mirror = t7.SampleLevel(smooth_, (s + .5) / size.zw, 0);
	}
	else
	{
		float4 w = float4((1 - f.x) * f.y, f.x * f.y, f.x * (1 - f.y), (1 - f.x) * (1 - f.y)) / (.02 + apart) + 1e-5;
		w /= dot(w, 1);
		light = t3.Load(int3(b + int2(0, 1), 0)) * w.x + t3.Load(int3(b + int2(1, 1), 0)) * w.y + t3.Load(int3(b + int2(1, 0), 0)) * w.z + t3.Load(int3(b, 0)) * w.w;
		if (up.w > 0)
			mirror = t7.Load(int3(b + int2(0, 1), 0)) * w.x + t7.Load(int3(b + int2(1, 1), 0)) * w.y + t7.Load(int3(b + int2(1, 0), 0)) * w.z + t7.Load(int3(b, 0)) * w.w;
	}
	float k0 = max(c.r, max(c.g, c.b));
	if (int(comic.z) == 1) { o0[id.xy] = float4(light.aaa, c.a); return; }
	if (int(comic.z) == 2) { o0[id.xy] = float4(light.rgb, c.a); return; }
	if (int(comic.z) == 3) { o0[id.xy] = float4(t2.Load(int3(near_, 0)).xyz * float3(.5, -.5, -.5) + .5, c.a); return; }
	if (int(comic.z) == 4) { o0[id.xy] = float4(frac(z0 * float3(.1, .5, 2)), c.a); return; }
	if (int(comic.z) == 5) { o0[id.xy] = float4(mirror.rgb, c.a); return; }
	// what the game's surfaces lack: relief and shine worked out from the drawing on them, and a grain finer than any texture
	float3 skin_ = three(shaft.w), more = three(world_at.w < 0 ? -world_at.w - 1 : world_at.w), fog_ = three(shaft.z);
	float relief = three(world_x.w).z;
	float3 n = 0, v = place(id.xy + .5, z0), l = 0;
	float2 qa = (id.xy + .5) / depth.z / 4;
	bool sky = z0 >= depth.w * .98, one = max(max(apart.x, apart.y), max(apart.z, apart.w)) < .03;
	if (relief + more.x + more.y + more.z + skin_.x + skin_.y > 0) n = normalize(t2.SampleLevel(smooth_, (s + .5) / size.zw, 0).xyz + float3(0, 0, -1e-4)), l = sun();
	float3 nr = n; // rounder: the bodies are made of few flat pieces, and a shine shows each of them
	if (more.x + skin_.x > 0 && !sky)
	{
		float2 at_ = (s + .5) / size.zw, wide = .035 / (z0 * lens.xy) / size.xy;
		wide = min(wide, .03);
		for (int i = 0; i < 8; i++)
		{
			float a = i * .785398;
			float4 o = t2.SampleLevel(smooth_, at_ + float2(cos(a), sin(a)) * wide * (i & 1 ? .55 : 1), 0);
			nr += o.xyz * saturate(1.5 - abs(o.w - z0) * 8);
		}
		nr = normalize(nr);
	}
	float4 around = 0;
	if (more.x + fog_.y + skin_.x > 0) around = between(t5, qa / 4, ceil(size.zw / 16));
	if (skin_.y > 0 && !sky)
	{
		// under the skin light spreads, red the furthest
		float is = skin_like(was) * skin_.y, reach = min(.011 / (z0 * lens.x), size.y * .02);
		if (is > .02 && reach > 1)
		{
			float3 sum = 0;
			float all_ = 0, a0 = noise(id.xy) * 2 * PI;
			for (int k = 0; k < 8; k++)
			{
				float a = a0 + k * 2.39996323;
				float3 o = between(t0, id.xy + .5 + float2(cos(a), sin(a)) * reach * sqrt((k + .5) / 8), size.xy).rgb;
				float w = skin_like(o) + .02;
				sum += o * w;
				all_ += w;
			}
			c.rgb += (sum / all_ - was) * float3(.85, .45, .25) * is;
			float edge = 1 - abs(dot(n, normalize(v)));
			c.rgb += was * float3(.22, .05, .02) * edge * edge * is;
		}
	}
	if (relief + more.x + more.y > 0 && one && !sky)
	{
		float near = 1 - smoothstep(6, 22, z0), step1 = max(1, round(size.y / 1080));
		float3 d = l, nb = n;
		if (relief + more.x > 0)
		{
			int k = int(step1);
			float right = luma(t0.Load(int3(in_picture(id.xy + int2(k, 0)), 0)).rgb), left = luma(t0.Load(int3(in_picture(id.xy - int2(k, 0)), 0)).rgb),
				  below = luma(t0.Load(int3(in_picture(id.xy + int2(0, k)), 0)).rgb), above = luma(t0.Load(int3(in_picture(id.xy - int2(0, k)), 0)).rgb);
			float2 g = float2(right - left, below - above) / (luma(was) + .06);
			g *= 1.3 / (1 + 1.5 * length(g)); // a painted line is not a step
			float3 slope = float3(g, 0);
			slope -= n * dot(slope, n);
			nb = normalize(n - slope * near);
			c.rgb *= 1 + clamp(dot(nb - n, l) * 1.1, -.4, .4) * relief;
		}
		if (more.x > 0)
		{
			// smooth where the drawing is even and dark or grey, rough where it is busy: a guess at what the stuff is
			float k = luma(was) / WHITE, grey = 1 - saturate((max(was.r, max(was.g, was.b)) - min(was.r, min(was.g, was.b))) / (k0 + .05));
			float rough = clamp(.62 - .22 * grey + .25 * k + length(nb - n) * .5, .3, .95), a = rough * rough;
			float3 e = -normalize(v), h = normalize(l + e);
			float3 ng = normalize(nr + nb - n);
			float nh = saturate(dot(ng, h)), q = nh * nh * (a * a - 1) + 1, f = .04 + .96 * pow(1 - saturate(dot(e, h)), 5);
			float glint = min(a * a / (q * q) * .25, 4) * saturate(dot(ng, l) * 2) * (f * 6 + .12) * light.a;
			c.rgb += (around.rgb * 2 + (around.a + k) * .22) * glint * more.x * near * (1 - k * .6);
		}
		if (more.y > 0)
		{
			// only on flat, still things: on a body it would swim
			float even_ = smoothstep(.992, .999, dot(n, t2.Load(int3(in_small(near_ + int2(6, 0)), 0)).xyz)) * smoothstep(.992, .999, dot(n, t2.Load(int3(in_small(near_ + int2(0, 6)), 0)).xyz));
			float dot_ = z0 * lens.x; // a point's size there
			if (even_ > 0)
			{
				float3 w = world_at.xyz + float3(dot(world_x.xyz, v), dot(up.xyz, v), dot(world_z(), v)), f = abs(float3(dot(world_x.xyz, n), dot(up.xyz, n), dot(world_z(), n)));
				float2 u = f.y > max(f.x, f.z) ? w.xz : f.x > f.z ? w.zy : w.xy;
				float g = (cloud(u * 160) - .5) * saturate(.8 - dot_ * 160) + (cloud(u * 61 + 7) - .5) * saturate(1 - dot_ * 61) * .8 + (cloud(u * 9 + 3) - .5) * .35 * saturate(1 - dot_ * 9);
				c.rgb *= 1 + g * .3 * more.y * even_;
			}
		}
	}
	if (more.z > 0 && !sky)
	{
		float3 w = world_at.xyz + float3(dot(world_x.xyz, v), dot(up.xyz, v), dot(world_z(), v));
		float low = 1 - smoothstep(-1.4, .6, dot(up.xyz, v)); // the floor and the foot of the walls
		c.rgb += (c.rgb * 1.1 + .03) * threads((w.xz + w.y * .5) * 3.2, glow.w) * low * more.z * (.35 + .65 * saturate(dot(n, up.xyz) + .3)) * (1 - smoothstep(12, 30, z0));
	}
	// lamps, signs and fire send light out: shade does not darken them
	// a corner of bright skin lights itself, a black one does not (the many bounces of Jimenez and others, worked out); and none is a hole
	float3 bright = saturate(was / WHITE), many = max(light.a, ((light.a * (2.0404 * bright - .3324) + (.6417 - 4.7951 * bright)) * light.a + (2.7552 * bright + .6903)) * light.a);
	c.rgb *= lerp(.15 + .85 * many, 1, smoothstep(.75 * WHITE, WHITE, k0) * .8);
	c.rgb += light.rgb * (was / max(k0, .04)) * (1 - k0 * .5);
	if (up.w > 0)
	{
		c.rgb *= 1 - .25 * up.w * smoothstep(.9, .98, dot(t2.Load(int3(near_, 0)).xyz, up.xyz));
		c.rgb = lerp(c.rgb, mirror.rgb / max(mirror.a, 1e-3), saturate(mirror.a * up.w));
	}
	if (skin_.x > 0 && !sky)
	{
		// light from behind on the edge of things: where, a little further out, the picture is much deeper
		float2 out_ = nr.xy / max(length(nr.xy), 1e-3);
		float wide = clamp(.022 / (z0 * lens.x), size.y * .0012, size.y * .008);
		float behind = t1.Load(int3(in_small(int2((id.xy + .5 + out_ * wide) / depth.z)), 0)).r;
		float e = 1 - saturate(-dot(nr, normalize(v)));
		float rim = smoothstep(.5, 1.5, behind - z0) * (.25 + .75 * e * e) * (.35 + .65 * saturate(dot(nr, up.xyz) * .7 + .5)) * (1 - smoothstep(10, 26, z0));
		c.rgb += (around.rgb * 1.5 + around.a * .35 + was * .9) * rim * skin_.x;
	}
	if (fog_.y > 0)
	{
		// mist that lies low, thins out upwards and drifts; lights nearby colour it
		float3 way = v / z0;
		float fall = 1 / (.4 + 3.6 * fog_.z), rise = dot(up.xyz, way) * z0, base = 1.5; // the camera is some 1.5 above the floor
		float x = clamp(rise * fall, -30, 30), mean = abs(x) > .01 ? (1 - exp(-x)) / x : 1;
		float thick = min(exp(-base * fall) * mean, 1.5) * z0;
		float3 w = world_at.xyz + float3(dot(world_x.xyz, v), 0, dot(world_z(), v)) * .7;
		float drift = cloud(w.xz * .35 + glow.w * float2(.09, .05)) * .65 + cloud(w.xz * .9 - glow.w * float2(.07, .12) + rise) * .35;
		float a = (1 - exp(-thick * fog_.y * .16 * (.45 + 1.1 * drift))) * (sky ? .55 : 1);
		c.rgb = lerp(c.rgb, float3(.93, .98, 1.06) * (min(around.a, .3) * .8 + .035) + min(around.rgb, .3) * 1.2, a * .85);
	}
	float3 shine = 0;
	if (glow.y > 0)
		shine += (between(t4, qa, ceil(size.zw / 4)).rgb * (1 - glow.z) + between(t5, qa / 4, ceil(size.zw / 16)).rgb * glow.z) * glow.y;
	if (shaft.x > 0) shine += between(t6, qa, ceil(size.zw / 4)).rgb * shaft.x;
	c.rgb = saturate(c.rgb);
	c.rgb = 1 - (1 - c.rgb) * (1 - saturate(shine));
	if (comic.x > 0 || comic.y > 0)
	{
		int2 q = near_;
		if (comic.y > 1)
		{
			float l = max(luma(c.rgb), 1e-3), t = l * comic.y, e = (floor(t) + smoothstep(.35, .65, frac(t))) / comic.y;
			c.rgb = saturate(c.rgb * (e + .5 / comic.y) / l);
		}
		float iz = 1 / z0, e = 0;
		[unroll] for (int j = 0; j < 2; j++)
		{
			int2 o = j ? int2(0, 1) : int2(1, 0), ra = in_small(q + o), rb = in_small(q - o);
			e = max(e, abs(1 / t1.Load(int3(ra, 0)).r + 1 / t1.Load(int3(rb, 0)).r - 2 * iz) / iz * 12);
			e = max(e, 1 - dot(t2.Load(int3(ra, 0)).xyz, t2.Load(int3(rb, 0)).xyz));
		}
		c.rgb *= 1 - smoothstep(.45, .9, e) * comic.x;
	}
	// half a step of noise: 8 bits show bands in soft light
	if (step_.z > 0) c.rgb = finish(c.rgb, id.xy);
	else c.rgb += all(c.rgb == was) ? 0 : (noise(id.xy) - .5) / 255;
	o0[id.xy] = saturate(c);
}

// ---- lens: what is not at the distance in focus gets soft ------------------------------------------------------------------------------------

float blur_at(float z, float in_focus)
{
	float k = (z - in_focus) / z;
	return k > 0 ? saturate((k - focus.z) / max(1 - focus.z, .05)) : focus.w * saturate((-k - focus.z * 2) * .7);
}

[numthreads(8, 8, 1)] void cs_lens(uint3 id : SV_DispatchThreadID)
{ // t0: the picture, t1: distance, t3: the eye. Half the size: rgb what is added to a point, a how much of its own goes (with_lens)
	float f = focus.y > 0 ? focus.y : t3.Load(int3(0, 0, 0)).w;
	float2 at = min(id.xy * 2 + 1, size.xy - .5);
	float z = t1.Load(int3(in_small(int2(at / depth.z)), 0)).r, mine = blur_at(z, f), turn_ = noise(id.xy) * 2 * PI;
	o0[id.xy] = 0;
	// with nothing soft in front, a sharp point stays as it is: what is nearer is sharper still, and what is further does not run into it
	if (focus.w <= 0 && mine < .005) return;
	float3 sum = 0;
	float all_ = 1;
	for (int k = 0; k < 28; k++)
	{
		float r = sqrt((k + .5) / 28), a = k * 2.39996323 + turn_;
		float2 q = at + float2(cos(a), sin(a)) * r * focus.x;
		float zq = t1.Load(int3(in_small(int2(q / depth.z)), 0)).r, b = blur_at(zq, f);
		// something sharp in front does not run into what is soft behind it
		float reach = zq > z ? min(b, mine * 2) : b, w = saturate((reach - r) * 6 + .5) * step(.01, reach);
		sum += between(t0, q, size.xy).rgb * w;
		all_ += w;
	}
	o0[id.xy] = float4(sum, all_ - 1) / all_;
}

// ---- stairs on edges: finds how long the step of an edge is and moves the reading point across it --------------------------------------------

// --- the camera's own movement: every point is drawn out along the way it came over the picture since a moment ago ---
// here up, ao, bounce are the rows that take a place in front of the camera of now to one before the camera of then (w: the move)
[numthreads(8, 8, 1)] void cs_motion(uint3 id : SV_DispatchThreadID) // t0: the picture, t1: distance
{
	if (any(id.xy >= uint2(size.xy))) return;
	float4 c = t0.Load(int3(id.xy, 0));
	float2 at = id.xy + .5;
	float4 p = float4(place(at, t1.Load(int3(in_small(int2(at / depth.z)), 0)).r), 1);
	float3 was = float3(dot(up, p), dot(ao, p), dot(bounce, p));
	float2 way = was.z > .02 ? (was.xy / (was.z * lens.xy) + lens.zw - at) * step_.x : 0;
	float l = length(way), most = size.y * .05;
	way *= min(1, most / max(l, .001));
	if (step_.y > 0) { o0[id.xy] = float4(way / 64 + .5, .5, 1); return; }
	if (l >= .75)
	{
		float3 sum = c.rgb;
		float t = noise(id.xy) - .5;
		int count = int(clamp(l * .75 + 2, 3, 11)); // a short way needs few points
		for (int k = 1; k <= count; k++)
			sum += between(t0, at + way * ((k + t) / count - .5), size.xy).rgb;
		c.rgb = sum / (count + 1);
	}
	if (step_.z > 0) c.rgb = finish(c.rgb, id.xy);
	o0[id.xy] = c;
}

[numthreads(8, 8, 1)] void cs_edge(uint3 id : SV_DispatchThreadID) // t0: the picture
{
	if (any(id.xy >= uint2(size.xy))) return;
	int2 p = id.xy;
	float4 c = t0.Load(int3(p, 0));
	float m = luma(c.rgb), n = luma(t0.Load(int3(in_picture(p - int2(0, 1)), 0)).rgb), s = luma(t0.Load(int3(in_picture(p + int2(0, 1)), 0)).rgb),
		  w = luma(t0.Load(int3(in_picture(p - int2(1, 0)), 0)).rgb), e = luma(t0.Load(int3(in_picture(p + int2(1, 0)), 0)).rgb);
	float most = max(m, max(max(n, s), max(w, e))), least = min(m, min(min(n, s), min(w, e))), range = most - least;
	float bar = comic.w > 1.5 ? .063 : .125;
	if (range < max(comic.w > 1.5 ? .02 : .04, most * bar))
	{
		if (step_.z > 0) c.rgb = finish(c.rgb, id.xy);
		o0[p] = c;
		return;
	}
	float nw = luma(t0.Load(int3(in_picture(p + int2(-1, -1)), 0)).rgb), ne = luma(t0.Load(int3(in_picture(p + int2(1, -1)), 0)).rgb),
		  sw = luma(t0.Load(int3(in_picture(p + int2(-1, 1)), 0)).rgb), se = luma(t0.Load(int3(in_picture(p + int2(1, 1)), 0)).rgb);
	float flat_ = abs(nw + ne - 2 * n) + 2 * abs(w + e - 2 * m) + abs(sw + se - 2 * s), steep = abs(nw + sw - 2 * w) + 2 * abs(n + s - 2 * m) + abs(ne + se - 2 * e);
	bool lying = steep >= flat_; // the edge runs along x
	float a = lying ? n : w, b = lying ? s : e;
	bool first = abs(a - m) >= abs(b - m);
	float2 across = lying ? float2(0, first ? -1 : 1) : float2(first ? -1 : 1, 0), along = lying ? float2(1, 0) : float2(0, 1), at = p + .5;
	float middle = .5 * (m + (first ? a : b)), slope = max(abs(a - m), abs(b - m)) * .25;
	float2 line_ = at + across * .5;
	float d0 = 0, d1 = 0, e0 = 0, e1 = 0;
	bool done0 = false, done1 = false;
	int steps = comic.w > 1.5 ? 16 : 9;
	[loop] for (int k = 0; k < steps && !(done0 && done1); k++)
	{
		float add = k < 4 ? 1 : k < 9 ? 2 : 4;
		if (!done0) { d0 += add; e0 = luma(between(t0, line_ - along * d0, size.xy).rgb) - middle; done0 = abs(e0) >= slope; }
		if (!done1) { d1 += add; e1 = luma(between(t0, line_ + along * d1, size.xy).rgb) - middle; done1 = abs(e1) >= slope; }
	}
	bool nearer0 = d0 < d1;
	bool counts = ((nearer0 ? e0 : e1) < 0) != (m - middle < 0);
	float move = counts ? .5 - min(d0, d1) / (d0 + d1) : 0;
	// single points and thin lines
	float around = saturate(abs((2 * (n + s + w + e) + nw + ne + sw + se) / 12 - m) / range);
	around = around * around * (3 - 2 * around);
	move = max(move, around * around * (comic.w > 1.5 ? .75 : .5));
	c.rgb = between(t0, at + across * move, size.xy).rgb;
	if (step_.z > 0) c.rgb = finish(c.rgb, id.xy);
	o0[p] = c;
}

// ---- the picture with its soft parts (step_.w) and its look (step_.z) -------------------------------------------------------------------------

float4 with_lens(float2 at, float4 c)
{
	if (step_.w <= 0) return c;
	float4 b = between(t1, at / 2, ceil(size.xy / 2));
	return float4(c.rgb * (1 - b.a) + b.rgb, c.a);
}

[numthreads(8, 8, 1)] void cs_look(uint3 id : SV_DispatchThreadID) // t0: the picture, t1: its soft parts, half the size
{
	if (any(id.xy >= uint2(size.xy))) return;
	float2 at = id.xy + .5, mid = at / size.xy - .5;
	float4 c = with_lens(at, t0.Load(int3(id.xy, 0)));
	if (film.z > 0 && step_.z > 0)
	{
		float2 o = mid * dot(mid, mid) * film.z * size.y * .02;
		c.r = with_lens(at - o, between(t0, at - o, size.xy)).r;
		c.b = with_lens(at + o, between(t0, at + o, size.xy)).b;
	}
	if (step_.z > 0) c.rgb = finish(c.rgb, id.xy);
	o0[id.xy] = saturate(c);
}
