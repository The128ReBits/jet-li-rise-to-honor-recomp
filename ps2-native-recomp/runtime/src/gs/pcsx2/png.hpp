#pragma once
// Reading and writing PNG pictures for the player's own textures (GSTextureReplacementLoaders.cpp): PCSX2 uses libpng, which this
// build leaves out. Own code, written from the PNG specification and RFC 1950/1951; the unpacking is ps2/inflate.hpp.
#include <cstddef>
#include <cstdint>
#include <vector>

namespace ps2::gs::pcsx2 {

struct Picture
{
	std::uint32_t width = 0, height = 0;
	bool has_alpha = false; // false: the file held no transparency and the fourth byte of every pixel is 255
	std::vector<std::uint8_t> rgba; // 4 bytes a pixel, no gaps
};

// Any PNG that is not interlaced (1 to 16 bits; of 16 bits the upper 8 are kept). False for a damaged or interlaced file.
bool read_png(const std::uint8_t* file, std::size_t size, Picture& out);

// The whole file for a picture of 4 bytes a pixel, `pitch` bytes from one line to the next.
std::vector<std::uint8_t> write_png(std::uint32_t width, std::uint32_t height, const std::uint8_t* rgba, std::size_t pitch);

} // namespace ps2::gs::pcsx2
