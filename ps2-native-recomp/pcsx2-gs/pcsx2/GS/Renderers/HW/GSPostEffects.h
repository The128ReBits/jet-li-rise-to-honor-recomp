// ps2-native-recomp: light and picture effects on the game's 3D picture, before it draws its on-screen signs over it.
// Written for this project, not part of PCSX2. SPDX-License-Identifier: GPL-3.0+
#pragma once

#include "common/Pcsx2Defs.h"

class GSRendererHW;

namespace GSPostEffects
{
	/// The console's memory, where the game keeps its camera (PS2_POST_CAMERA says at which address). None: no effects.
	void SetMemory(const u8* ram, u32 size);

	/// Before each draw: notes the 3D picture's targets, and runs the effects at the first flat draw after it.
	void BeforeDraw(GSRendererHW& r);
// a draw that only darkens or lightens what is there, like a shadow on a floor drawn a second time a little higher: with the effects on it
// leaves no depth behind, or the occlusion would be that of a floor nobody sees
bool OnlyTints(GSRendererHW& r);
	/// Once a shown picture: reads the settings again when their file changed.
	void OnVSync();
void Pause(bool on); // all of them off for now, to compare

	/// One "name=value"; false when there is no such name.
	bool Set(const char* name, float value);
	void Release();
} // namespace GSPostEffects
