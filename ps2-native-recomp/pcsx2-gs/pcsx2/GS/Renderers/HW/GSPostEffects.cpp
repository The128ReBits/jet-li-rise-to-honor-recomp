// ps2-native-recomp: light and picture effects on the game's 3D picture, before it draws its on-screen signs over it.
// Written for this project, not part of PCSX2. SPDX-License-Identifier: GPL-3.0+
//
// How the picture of a game like Rise to Honor comes about: triangles in perspective with depth, then flat draws over all of it (its own
// softening, fades) and the signs. The effects run between the two, so signs, menus and films stay as they are. PS2_POST=ao=2,glow=50,...
// sets them; PS2_SETTINGS_FILE=FILE has the same as lines and is read again when it changes, so that a settings window can work on a running game.
#include "GS/Renderers/HW/GSPostEffects.h"

#include "GS/Renderers/HW/GSRendererHW.h"
#include "GS/Renderers/HW/GSTextureCache.h"
#include "common/Console.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>

namespace GSPostEffects
{
struct Access // a friend of the texture cache and the renderer
{
	static GSTexture* Find(GSTextureCache::Target* t, int type, u32 block, float* scale)
	{
		for (GSTextureCache::Target* have : g_texture_cache->m_dst[type])
			if (have == t && have->m_TEX0.TBP0 == block && have->m_texture)
			{
				*scale = have->GetScale();
				return have->m_texture;
			}
		return nullptr;
	}
	static GSTextureCache::Target* At(int type, u32 block)
	{
		for (GSTextureCache::Target* have : g_texture_cache->m_dst[type])
			if (have->m_TEX0.TBP0 == block)
				return have;
		return nullptr;
	}
	static const GSVertexTrace& Trace(GSRendererHW& r) { return r.m_vt; }
	static u32 Count(GSRendererHW& r) { return r.m_index->tail; }
};

namespace
{
	enum Option
	{
		kOn, kQuality, kAo, kAoRadius, kAoStrength, kBounce, kBounceRadius, kGlow, kGlowFrom, kGlowWide, kShafts, kShaftLength, kMirror, kFocus, kFocusRange, kFocusNear,
		kSmooth, kStyle, kStyleStrength, kColour, kGamma, kVignette, kGrain, kFringe, kOutline, kSteps, kView, kReach, kMotion,
		kAces, kFog, kFogHeight, kRim, kSkin, kShadows, kShadowLength, kRelief, kGloss, kDetail, kCaustics, kOptions
	};
	struct Name { const char* name; float value; };
	constexpr Name kNames[kOptions] = {
		{"effects", 1}, {"quality", 1}, {"ao", 0}, {"ao_radius", 50}, {"ao_strength", 100}, {"bounce", 0}, {"bounce_radius", 50}, {"glow", 0}, {"glow_from", 65}, {"glow_wide", 50},
		{"shafts", 0}, {"shaft_length", 60}, {"mirror", 0}, {"focus", 0}, {"focus_range", 40}, {"focus_near", 0}, {"smooth", 0}, {"style", 0}, {"style_strength", 100}, {"colour", 100},
		{"gamma", 100}, {"vignette", 0}, {"grain", 0}, {"fringe", 0}, {"outline", 0}, {"steps", 0}, {"view", 0}, {"reach", 100}, {"motion", 0},
		{"aces", 0}, {"fog", 0}, {"fog_height", 40}, {"rim", 0}, {"skin", 0}, {"shadows", 0}, {"shadow_length", 40}, {"relief", 0}, {"gloss", 0}, {"detail", 0}, {"caustics", 0}};

	float s_options[kOptions];
	bool s_read = false;
	std::string s_file;
	std::filesystem::file_time_type s_file_time{};
	int s_file_wait = 0;

	const u8* s_ram = nullptr;
	u32 s_ram_size = 0, s_camera = 0;

	GSTextureCache::Target* s_colour = nullptr;
	GSTextureCache::Target* s_depth = nullptr;
	u32 s_colour_block = 0, s_depth_block = 0, s_triangles = 0;
	float s_centre[2] = {};
	GSVector4i s_scissor{};
	bool s_done = false;
	int s_since = 0;

	struct Surface
	{
		GSTexture* t = nullptr;
		bool Make(int w, int h, GSTexture::Format f)
		{
			if (t && t->GetWidth() == w && t->GetHeight() == h)
				return true;
			delete t;
			t = g_gs_device->CreateShaderSurface(w, h, f);
			return t != nullptr;
		}
		void Free()
		{
			delete t;
			t = nullptr;
		}
	};
	enum { kDistance, kSmall, kNormal, kShade, kLight, kSoft, kShine, kShineB, kWide, kWideB, kRays, kMirrored, kEye, kEyeB, kBlurred, kPicture, kPictureB, kSurfaces };
	Surface s_surfaces[kSurfaces];
	bool s_eye_new = true;
	std::chrono::steady_clock::time_point s_last{};

	struct Constants
	{
		float size[4], lens[4], depth[4], up[4], ao[4], bounce[4], glow[4], shaft[4], focus[4], style[4], film[4], comic[4], step[4], world_x[4], world_at[4];
	};
	static_assert(sizeof(Constants) == GSDevice::kPostConstants * 4);

	// The launcher's own settings that PCSX2's renderer takes while it runs. "auto" (anything but a number) is what the game was started with.
	void Live(const char* name, const char* text)
	{
		static const auto start = GSConfig;
		char* end;
		const long value = std::strtol(text, &end, 10);
		const bool number = end != text;
		auto& g = GSConfig;
		const auto percent = [&](u8 was) { return number ? static_cast<u8>(std::clamp(value, 0l, 100l)) : was; };
		if (!std::strcmp(name, "NITIDEZ"))
		{
			g.CASMode = number ? (value > 0 ? GSCASMode::SharpenOnly : GSCASMode::Disabled) : start.CASMode;
			g.CAS_Sharpness = percent(start.CAS_Sharpness);
		}
		else if (!std::strcmp(name, "COLORES_VIVOS"))
			g.ShadeBoost = number ? value > 0 : static_cast<bool>(start.ShadeBoost);
		else if (!std::strcmp(name, "BRILLO"))
			g.ShadeBoost_Brightness = percent(start.ShadeBoost_Brightness);
		else if (!std::strcmp(name, "CONTRASTE"))
			g.ShadeBoost_Contrast = percent(start.ShadeBoost_Contrast);
		else if (!std::strcmp(name, "SATURACION"))
			g.ShadeBoost_Saturation = percent(start.ShadeBoost_Saturation);
		else if (!std::strcmp(name, "TELE"))
			g.TVShader = number && value > 0 && value < 8 ? static_cast<u8>(value) : 0;
		else if (!std::strcmp(name, "MEZCLA"))
			g.AccurateBlendingUnit = number && value >= 0 && value <= 5 ? static_cast<AccBlendLevel>(value) : start.AccurateBlendingUnit;
		else if (!std::strcmp(name, "ANISOTROPICO"))
		{
			const u8 most = number && (value == 0 || value == 2 || value == 4 || value == 8 || value == 16) ? static_cast<u8>(value) : start.MaxAnisotropy;
			if (most != g.MaxAnisotropy)
			{
				g.MaxAnisotropy = most;
				if (g_gs_device)
					g_gs_device->ClearSamplerCache();
			}
		}
	}

	void ReadText(const char* text)
	{
		while (*text)
		{
			const size_t n = std::strcspn(text, ",;\r\n");
			const std::string one(text, n);
			const size_t eq = one.find('=');
			if (eq != std::string::npos && one[0] != '#' && !Set(one.substr(0, eq).c_str(), static_cast<float>(std::atof(one.c_str() + eq + 1))))
				Live(one.substr(0, eq).c_str(), one.c_str() + eq + 1);
			text += n + (text[n] != 0);
		}
	}

	bool s_paused = false;

	void ReadAll()
	{
		for (int i = 0; i < kOptions; i++)
			s_options[i] = kNames[i].value;
		if (!s_file.empty())
			if (std::FILE* f = std::fopen(s_file.c_str(), "rb"))
			{
				std::string text;
				char part[1024];
				for (size_t n; (n = std::fread(part, 1, sizeof part, f)) > 0;)
					text.append(part, n);
				std::fclose(f);
				ReadText(text.c_str());
			}
		if (const char* text = std::getenv("PS2_POST")) // what is set by hand wins over the file
			ReadText(text);
	}

	void FirstRead()
	{
		s_read = true;
		if (const char* at = std::getenv("PS2_POST_CAMERA"))
			s_camera = static_cast<u32>(std::strtoul(at, nullptr, 16));
		if (const char* file = std::getenv("PS2_SETTINGS_FILE"))
			s_file = file;
		std::error_code e;
		if (!s_file.empty())
			s_file_time = std::filesystem::last_write_time(s_file, e);
		ReadAll();
	}

	bool AnyOn()
	{
		const float* o = s_options;
		return o[kOn] > 0 && !s_paused && s_camera && s_ram &&
			   (o[kAo] > 0 || o[kBounce] > 0 || o[kGlow] > 0 || o[kShafts] > 0 || o[kMirror] > 0 || o[kFocus] > 0 || o[kSmooth] > 0 || o[kStyle] > 0 || o[kColour] != 100 ||
				   o[kGamma] != 100 || o[kVignette] > 0 || o[kGrain] > 0 || o[kFringe] > 0 || o[kOutline] > 0 || o[kSteps] > 0 || o[kView] > 0 || o[kMotion] > 0 || o[kAces] > 0 || o[kFog] > 0 || o[kRim] > 0 || o[kSkin] > 0 || o[kShadows] > 0 || o[kRelief] > 0 || o[kGloss] > 0 || o[kDetail] > 0 ||
				   o[kCaustics] > 0);
	}

	// The game's own camera: a projection matrix (x scale, y scale, the depth's A and B), and 0x40 after it the world's axes in camera space.
	struct Camera
	{
		float sx, sy, a, b, up[3], axes[3][3], at[3]; // y down, as in the picture
	};
	bool ReadCamera(Camera& c)
	{
		if (s_camera + 0x80 > s_ram_size)
			return false;
		float m[32];
		std::memcpy(m, s_ram + s_camera, sizeof m);
		for (float v : m)
			if (!std::isfinite(v))
				return false;
		if (!(m[0] > 50 && m[0] < 20000 && std::fabs(m[5]) > 20 && std::fabs(m[5]) < 20000 && m[11] == 1.0f && m[14] > 1 && m[15] == 0.0f))
			return false;
		c = {m[0], std::fabs(m[5]), m[10], m[14], {m[20], -m[21], m[22]}};
		const float l = std::sqrt(c.up[0] * c.up[0] + c.up[1] * c.up[1] + c.up[2] * c.up[2]);
		if (l < .5f || l > 2)
			return false;
		for (float& v : c.up)
			v /= l;
		for (int i = 0; i < 3; i++)
		{
			for (int k = 0; k < 3; k++)
				c.axes[i][k] = m[16 + i * 4 + k] * (k == 1 ? -1.0f : 1.0f);
			c.at[i] = m[28 + i];
		}
		return true;
	}

	// How the camera moved lately: the rows of the way from its place now to the one of about 1/50 s ago, and the time between the two.
	struct Past
	{
		double time;
		Camera cam;
	};
	Past s_past[32];
	u32 s_pasts = 0;
	bool Moved(const Camera& now, double time, float (&row)[3][4], float* seconds)
	{
		const Past* then = nullptr;
		for (u32 i = 1; i <= 31 && i <= s_pasts; i++)
		{
			const Past& p = s_past[(s_pasts - i) % 32];
			if (time - p.time > .11 || time <= p.time)
				break;
			then = &p;
			if (time - p.time > .019)
				break;
		}
		s_past[s_pasts++ % 32] = {time, now};
		if (!then)
			return false;
		const Camera& c = then->cam;
		float d[3], turn = 0, far_ = 0;
		for (int i = 0; i < 3; i++)
			d[i] = now.at[i] - c.at[i], far_ += d[i] * d[i];
		for (int k = 0; k < 3; k++)
		{
			for (int j = 0; j < 3; j++)
				row[k][j] = now.axes[0][j] * c.axes[0][k] + now.axes[1][j] * c.axes[1][k] + now.axes[2][j] * c.axes[2][k];
			row[k][3] = d[0] * c.axes[0][k] + d[1] * c.axes[1][k] + d[2] * c.axes[2][k];
			turn += row[k][k];
		}
		*seconds = static_cast<float>(time - then->time);
		if (turn < 2.9f || far_ > 1 || std::fabs(now.sx / c.sx - 1) > .05f) // another camera, not a move
		{
			s_pasts = 0;
			return false;
		}
		return true;
	}

	bool Run(const char* step, Constants& c, std::initializer_list<int> from, int to, GSTexture* first = nullptr)
	{
		GSTexture* t[GSDevice::kPostTextures] = {};
		int n = 0;
		for (int f : from)
			t[n++] = f < 0 ? first : s_surfaces[f].t;
		GSTexture* d = s_surfaces[to].t;
		return g_gs_device->DoPost(step, t, n, d, &c, (d->GetWidth() + 7) / 8, (d->GetHeight() + 7) / 8);
	}

	void Apply(GSTexture* colour, GSTexture* depth, float scale)
	{
		Camera cam;
		if (!ReadCamera(cam))
			return;
		const float* o = s_options;
		const int w = std::min(static_cast<int>(s_scissor.z * scale), colour->GetWidth()), h = std::min(static_cast<int>(s_scissor.w * scale), colour->GetHeight());
		if (w < 64 || h < 64 || depth->GetWidth() < w || depth->GetHeight() < h)
			return;
		static constexpr int kLines[4] = {512, 768, 1080, 1536};
		const int quality = std::clamp(static_cast<int>(o[kQuality]), 0, 3), part = std::max(1, static_cast<int>(std::lround(static_cast<float>(h) / kLines[quality])));
		const int sw = (w + part - 1) / part, sh = (h + part - 1) / part;
		// the small copies' points past the picture's edge read its last point, so their size is a whole number of parts
		const auto now = std::chrono::steady_clock::now();
		static u32 s_frame = 0;
		s_frame++;
		static const double fixed = std::getenv("PS2_POST_STEP") ? std::atof(std::getenv("PS2_POST_STEP")) : 0; // for tests: a picture's seconds
		const float time = fixed > 0 ? static_cast<float>(fixed) : std::chrono::duration<float>(now - s_last).count();
		s_last = now;
		static double s_clock = 0;
		s_clock += time;

		Constants c{};
		const auto put = [](float (&to)[4], float x, float y, float z, float q) { to[0] = x, to[1] = y, to[2] = z, to[3] = q; };
		const float far_limit = 60.0f * o[kReach] / 100;
		put(c.size, static_cast<float>(w), static_cast<float>(h), static_cast<float>(sw), static_cast<float>(sh));
		// the picture has 512 lines where the game's matrix counts 256
		const float lines = s_scissor.w > 300 ? 2.0f : 1.0f;
		put(c.lens, 1 / (cam.sx * scale), 1 / (cam.sy * lines * scale), s_centre[0] * scale, s_centre[1] * scale);
		put(c.depth, cam.a, cam.b, static_cast<float>(part), far_limit);
		put(c.up, cam.up[0], cam.up[1], cam.up[2], o[kMirror] / 100);
		static constexpr float kSlices[4] = {1, 2, 2, 3}, kSteps_[4] = {4, 5, 6, 7}; // cs_soft puts 16 turns of them together
		const int level = std::clamp(static_cast<int>(o[kAo]), 0, 3);
		put(c.ao, .4f * o[kAoRadius] / 50, level * .55f * o[kAoStrength] / 100 + (level ? .25f : 0), kSlices[quality], kSteps_[quality]);
		static constexpr float kSamples[4] = {10, 16, 20, 24};
		put(c.bounce, o[kBounce] / 100, 1.2f * o[kBounceRadius] / 50, kSamples[quality], far_limit * .8f);
		// the game draws its scene at some 60% of full light and raises it with its own yellowish layer afterwards
		constexpr float white = .6f;
		put(c.glow, o[kGlowFrom] / 100 * white, o[kGlow] / 100 * 3.f, o[kGlowWide] / 100, static_cast<float>(std::fmod(s_clock, 3600.0)));
		// a root signature of DirectX 12 has room for 64 numbers, so three settings of 0 to 100 share one
		const auto three = [&](Option x, Option y, Option z) {
			const auto whole = [&](Option i) { return std::round(std::clamp(o[i], 0.0f, 100.0f)); };
			return whole(x) + whole(y) * 128 + (z == kOptions ? 0 : whole(z) * 16384);
		};
		put(c.shaft, o[kShafts] / 100 * 3.f, .2f + .8f * o[kShaftLength] / 100, three(kAces, kFog, kFogHeight), three(kRim, kSkin, kOptions));
		const auto& X = cam.axes[0];
		const auto& Z = cam.axes[2];
		const float side = (X[1] * cam.up[2] - X[2] * cam.up[1]) * Z[0] + (X[2] * cam.up[0] - X[0] * cam.up[2]) * Z[1] + (X[0] * cam.up[1] - X[1] * cam.up[0]) * Z[2];
		const float stuff = three(kGloss, kDetail, kCaustics);
		put(c.world_x, X[0], X[1], X[2], three(kShadows, kShadowLength, kRelief));
		put(c.world_at, cam.at[0], cam.at[1], cam.at[2], side < 0 ? -stuff - 1 : stuff); // below zero: the world's z is the other way round
		put(c.focus, o[kFocus] / 100 * h * .012f, 0, o[kFocusRange] / 100, o[kFocusNear] > 0 ? 1.0f : 0.0f);
		put(c.style, o[kStyle], o[kStyle] > 0 ? o[kStyleStrength] / 100 : 0, o[kColour] / 100, std::max(o[kGamma], 20.0f) / 100);
		put(c.film, o[kVignette] / 100 * .85f, o[kGrain] / 100, o[kFringe] / 100, static_cast<float>(s_frame % 997));
		put(c.comic, o[kOutline] / 100, o[kSteps], o[kView], o[kSmooth]);

		using F = GSTexture::Format;
		const bool light = o[kAo] > 0 || o[kBounce] > 0 || o[kShadows] > 0, around = o[kFog] > 0 || o[kRim] > 0 || o[kGloss] > 0,
				   shine = o[kGlow] > 0 || o[kShafts] > 0 || around, eye = o[kShafts] > 0 || o[kFocus] > 0, motion = o[kMotion] > 0, mirror = o[kMirror] > 0;
		const bool mix = light || shine || mirror || o[kSkin] > 0 || o[kRelief] > 0 || o[kDetail] > 0 || o[kCaustics] > 0 || o[kOutline] > 0 || o[kSteps] > 0 || o[kView] > 0, space = mix || eye || motion;
		const bool look = o[kStyle] > 0 || o[kColour] != 100 || o[kGamma] != 100 || o[kVignette] > 0 || o[kGrain] > 0 || o[kFringe] > 0 || o[kAces] > 0;
		const int qw = (sw + 3) / 4, qh = (sh + 3) / 4, tw = (qw + 3) / 4, th = (qh + 3) / 4;
		Surface* s = s_surfaces;
		bool ok = s[kPicture].Make(w, h, F::Color) && s[kPictureB].Make(w, h, F::Color) && s[kDistance].Make(sw, sh, F::DepthColor) && s[kSmall].Make(sw, sh, F::Color) &&
				  s[kNormal].Make(sw, sh, F::ColorHDR) && s[kShade].Make(sw, sh, F::ColorHDR) && s[kLight].Make(sw, sh, F::ColorHDR) && s[kSoft].Make(sw, sh, F::ColorHDR) &&
				  s[kMirrored].Make(sw, sh, F::ColorHDR) && s[kShine].Make(qw, qh, F::ColorHDR) && s[kShineB].Make(qw, qh, F::ColorHDR) && s[kRays].Make(qw, qh, F::ColorHDR) &&
				  s[kWide].Make(tw, th, F::ColorHDR) && s[kWideB].Make(tw, th, F::ColorHDR);
		if (!s[kEye].t || !s[kEyeB].t)
			s_eye_new = true;
		ok = ok && s[kEye].Make(1, 1, F::ColorHDR) && s[kEyeB].Make(1, 1, F::ColorHDR) && (o[kFocus] <= 0 || s[kBlurred].Make((w + 1) / 2, (h + 1) / 2, F::Color));

		if (space)
		{
			ok = ok && Run("cs_distance", c, {-1}, kDistance, depth) && Run("cs_small", c, {-1}, kSmall, colour);
			ok = ok && Run("cs_normal", c, {kDistance}, kNormal);
		}
		int lit = kShade;
		if (ok && mix)
		{
			ok = Run("cs_shade", c, {kDistance, kNormal}, kShade); // writes "all seen" when it is off
			if (o[kBounce] > 0)
				ok = ok && Run("cs_bounce", c, {kSmall, kDistance, kNormal, kShade}, kLight), lit = kLight;
			if (light)
			{
				put(c.step, 1, 1, 0, 0);
				ok = ok && Run("cs_soft", c, {lit, kDistance, kNormal}, kSoft);
				lit = kSoft;
				if (o[kBounce] > 0) // its few samples need more
				{
					put(c.step, 3, 3, 0, 0);
					ok = ok && Run("cs_soft", c, {kSoft, kDistance, kNormal}, kLight);
					lit = kLight;
				}
			}
			if (mirror)
				ok = ok && Run("cs_mirror", c, {kSmall, kDistance, kNormal}, kMirrored);
		}
		if (ok && (shine || eye))
		{
			ok = Run("cs_bright", c, {kSmall, kDistance}, kShine);
			put(c.step, 1, 0, 0, 0);
			ok = ok && Run("cs_gauss", c, {kShine}, kShineB);
			put(c.step, 0, 1, 0, 0);
			ok = ok && Run("cs_gauss", c, {kShineB}, kShine) && Run("cs_down", c, {kShine}, kWideB);
			put(c.step, 1, 0, 0, 0);
			ok = ok && Run("cs_gauss", c, {kWideB}, kWide);
			put(c.step, 0, 1, 0, 0);
			ok = ok && Run("cs_gauss", c, {kWide}, kWideB);
			std::swap(s[kWide], s[kWideB]);
			if (eye)
			{
				put(c.step, s_eye_new ? 1.0f : 0.0f, s_eye_new ? 1.0f : 1 - std::exp(-std::min(time, .25f) * 5), 0, 0);
				ok = ok && Run("cs_eye", c, {kWide, kDistance, kEye, kEye}, kEyeB);
				std::swap(s[kEye], s[kEyeB]);
				s_eye_new = false;
			}
			if (o[kShafts] > 0)
				ok = ok && Run("cs_shaft", c, {kShine, kDistance, kEye, kEye}, kRays);
		}
		int at = -1;
		const auto next = [&](const char* step, std::initializer_list<int> more) {
			if (!ok)
				return;
			const int to = at == kPicture ? kPictureB : kPicture;
			GSTexture* t[GSDevice::kPostTextures] = {at < 0 ? colour : s[at].t};
			int n = 1;
			for (int m : more)
				t[n++] = s[m].t;
			ok = g_gs_device->DoPost(step, t, n, s[to].t, &c, (w + 7) / 8, (h + 7) / 8);
			at = to;
		};
		// Every pass over the whole picture costs, so the last one does the look as well (step.z). Only the colour fringe reads around a point.
		const bool passes = o[kView] <= 0, edge = passes && o[kSmooth] > 0, lens = passes && o[kFocus] > 0;
		float rows[3][4], seconds = 1;
		bool moves = passes && motion && Moved(cam, s_clock, rows, &seconds);
		const float exposed = moves ? o[kMotion] / 100 / 40 / seconds : 0;
		if (moves && o[kView] != -1)
		{
			// a camera that stands still draws nothing out: the longest way a point 0.2 units away can have gone, in picture points
			const float turned = std::fabs(rows[0][1]) + std::fabs(rows[0][2]) + std::fabs(rows[1][2]), gone = std::fabs(rows[0][3]) + std::fabs(rows[1][3]) + std::fabs(rows[2][3]);
			moves = (turned * 2 + gone * 5 * 2) * cam.sx * scale * exposed >= .75f;
		}
		const bool fringe = o[kFringe] > 0;
		bool to_do = passes && look;
		const auto ends = [&](bool last) {
			const bool now_ = last && to_do && !fringe;
			to_do = to_do && !now_;
			return now_ ? 1.0f : 0.0f;
		};
		if (mix)
		{
			put(c.step, 0, 0, ends(!edge && !lens && !moves), 0);
			next("cs_mix", {kDistance, kNormal, lit, kShine, kWide, kRays, kMirrored});
		}
		if (edge)
		{
			put(c.step, 0, 0, ends(!lens && !moves), 0);
			next("cs_edge", {});
		}
		if (lens)
		{
			ok = ok && Run("cs_lens", c, {at, kDistance, kEye, kEye}, kBlurred, colour);
			const bool last = !moves && to_do;
			to_do = to_do && !last;
			put(c.step, 0, 0, last ? 1.0f : 0.0f, 1);
			next("cs_look", {kBlurred});
		}
		if (moves)
		{
			const Constants keep = c;
			std::memcpy(c.up, rows, sizeof rows);
			put(c.step, exposed, o[kView] == -1 ? 1.0f : 0.0f, ends(true), 0);
			next("cs_motion", {kDistance});
			c = keep;
		}
		if (to_do)
		{
			put(c.step, 0, 0, 1, 0);
			next("cs_look", {});
		}
		if (!ok)
		{
			Console.Error("Post effects: a step failed, they stay off.");
			s_options[kOn] = 0;
			return;
		}
		if (at >= 0)
			g_gs_device->StretchRect(s[at].t, GSVector4(0, 0, 1, 1), colour, GSVector4(0.0f, 0.0f, static_cast<float>(w), static_cast<float>(h)), ShaderConvert::COPY, Nearest);
	}
} // namespace

void SetMemory(const u8* ram, u32 size)
{
	s_ram = ram;
	s_ram_size = size;
}

bool Set(const char* name, float value)
{
	for (int i = 0; i < kOptions; i++)
		if (!std::strcmp(name, kNames[i].name))
		{
			s_options[i] = std::isfinite(value) ? value : kNames[i].value;
			return true;
		}
	return false;
}

void BeforeDraw(GSRendererHW& r)
{
	if (!s_read)
		FirstRead();
	if (!AnyOn())
		return;
	const GSDrawingContext* c = r.m_context;
	const GIFRegPRIM* prim = r.PRIM;
	const GSVertexTrace& vt = Access::Trace(r);
	if (vt.m_primclass == GS_TRIANGLE_CLASS)
	{
		// in perspective, with depth, on something as wide as a screen
		if (!prim->TME || prim->FST || vt.m_eq.q || !c->TEST.ZTE || c->TEST.ZTST < 2 || c->scissor.in.z < 500 || c->scissor.in.w < 200)
			return;
		if (s_done && c->FRAME.Block() == s_colour_block)
			return; // its picture is made up already: things the game puts over it
		if (c->FRAME.Block() != s_colour_block || c->ZBUF.Block() != s_depth_block)
			s_triangles = 0;
		s_colour_block = c->FRAME.Block();
		s_depth_block = c->ZBUF.Block();
		s_triangles += Access::Count(r) / 3;
		s_scissor = GSVector4i(0, 0, c->scissor.in.z, c->scissor.in.w);
		s_centre[0] = 2048.0f - c->XYOFFSET.OFX / 16.0f;
		s_centre[1] = 2048.0f - c->XYOFFSET.OFY / 16.0f;
		return;
	}
	if (vt.m_primclass != GS_SPRITE_CLASS)
		return;
	const bool onto = c->FRAME.Block() == s_colour_block, from = prim->TME && c->TEX0.TBP0 == s_colour_block;
	if (!s_done && s_triangles > 100 && (onto || from) && (!prim->TME || prim->FST || vt.m_eq.q))
	{
		s_colour = Access::At(0, s_colour_block);
		s_depth = Access::At(1, s_depth_block);
		float scale = 1, depth_scale = 1;
		GSTexture* colour = s_colour ? Access::Find(s_colour, 0, s_colour_block, &scale) : nullptr;
		GSTexture* depth = s_depth ? Access::Find(s_depth, 1, s_depth_block, &depth_scale) : nullptr;
		if (colour && depth && scale == depth_scale)
			Apply(colour, depth, scale);
		s_done = true;
		s_triangles = 0;
		s_since = 0;
	}
	if (s_done && from && !onto) // shown: the next one begins
		s_done = false, s_triangles = 0;
}

bool OnlyTints(GSRendererHW& r)
{
	if (!AnyOn() || !r.PRIM->ABE || Access::Trace(r).m_primclass != GS_TRIANGLE_CLASS)
		return false;
	const GIFRegALPHA& a = r.m_context->ALPHA;
	return a.A != 0 && a.B != 0 && a.D == 1; // what is there already times something: no colour of its own
}

void Pause(bool on)
{
	s_paused = on;
}

void OnVSync()
{
	if (s_done && ++s_since > 4)
		s_done = false, s_triangles = 0;
	if (!s_read)
		FirstRead();
	if (s_file.empty() || ++s_file_wait < 30)
		return;
	s_file_wait = 0;
	std::error_code e;
	const auto t = std::filesystem::last_write_time(s_file, e);
	if (!e && t != s_file_time)
	{
		s_file_time = t;
		ReadAll();
	}
}

void Release()
{
	for (Surface& s : s_surfaces)
		s.Free();
	s_eye_new = true;
}
} // namespace GSPostEffects
