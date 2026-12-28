#include "png.hpp"

#include "ps2/inflate.hpp"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <cstring>

namespace ps2::gs::pcsx2 {

namespace {

constexpr std::uint8_t kSignature[8] = {0x89, 'P', 'N', 'G', '\r', '\n', 0x1A, '\n'};
constexpr std::uint32_t kMaxSide = 16384;

std::uint32_t big32(const std::uint8_t* p) { return std::uint32_t(p[0]) << 24 | p[1] << 16 | p[2] << 8 | p[3]; }

void put32(std::vector<std::uint8_t>& out, std::uint32_t value)
{
	for (int shift = 24; shift >= 0; shift -= 8)
		out.push_back(static_cast<std::uint8_t>(value >> shift));
}

std::uint32_t crc32(const std::uint8_t* data, std::size_t size)
{
	static const std::array<std::uint32_t, 256> table = [] {
		std::array<std::uint32_t, 256> made{};
		for (std::uint32_t n = 0; n < 256; ++n)
		{
			std::uint32_t c = n;
			for (int bit = 0; bit < 8; ++bit)
				c = c & 1 ? 0xEDB88320u ^ (c >> 1) : c >> 1;
			made[n] = c;
		}
		return made;
	}();
	std::uint32_t c = ~0u;
	for (std::size_t i = 0; i < size; ++i)
		c = table[(c ^ data[i]) & 0xFF] ^ (c >> 8);
	return ~c;
}

std::uint32_t adler32(const std::uint8_t* data, std::size_t size)
{
	std::uint32_t a = 1, b = 0;
	while (size)
	{
		const std::size_t part = std::min<std::size_t>(size, 5552); // the most bytes before b can overflow
		for (std::size_t i = 0; i < part; ++i)
			b += a += data[i];
		a %= 65521, b %= 65521;
		data += part, size -= part;
	}
	return b << 16 | a;
}

int paeth(int a, int b, int c)
{
	const int pa = std::abs(b - c), pb = std::abs(a - c), pc = std::abs(a + b - 2 * c);
	return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
}

// One deflate block with the fixed codes: the lengths need not be sent, and textures shrink well enough.
class Packer
{
public:
	explicit Packer(std::vector<std::uint8_t>& out) : m_out(out) {}

	void run(const std::uint8_t* data, std::size_t size)
	{
		bits(1, 1); // the last block
		bits(1, 2); // fixed codes
		constexpr std::size_t kNone = ~std::size_t(0), kWindow = 32768, kLongest = 258;
		std::vector<std::size_t> seen(1 << 15, kNone); // the last place where three bytes with this hash stood
		for (std::size_t at = 0; at < size;)
		{
			std::size_t length = 0, from = 0;
			if (at + 3 <= size)
			{
				std::size_t& last = seen[hash(data + at)];
				if (last != kNone && at - last <= kWindow)
				{
					from = last;
					const std::size_t most = std::min(kLongest, size - at);
					while (length < most && data[from + length] == data[at + length])
						++length;
				}
				last = at;
			}
			if (length < 4)
			{
				literal(data[at++]);
				continue;
			}
			match(length, at - from);
			for (std::size_t i = 1; i < length && at + i + 3 <= size; ++i)
				seen[hash(data + at + i)] = at + i;
			at += length;
		}
		literal(256); // the end
		if (m_count)
			m_out.push_back(static_cast<std::uint8_t>(m_held));
	}

private:
	static std::size_t hash(const std::uint8_t* p) { return (std::uint32_t(p[0] | p[1] << 8 | p[2] << 16) * 0x9E3779B1u) >> 17; }

	void bits(std::uint32_t value, int count)
	{
		m_held |= std::uint64_t(value) << m_count;
		for (m_count += count; m_count >= 8; m_count -= 8, m_held >>= 8)
			m_out.push_back(static_cast<std::uint8_t>(m_held));
	}

	void code(std::uint32_t value, int count) // Huffman codes go in from their highest bit
	{
		std::uint32_t turned = 0;
		for (int i = 0; i < count; ++i)
			turned |= (value >> i & 1) << (count - 1 - i);
		bits(turned, count);
	}

	void literal(std::uint32_t symbol)
	{
		if (symbol < 144)
			code(0x30 + symbol, 8);
		else if (symbol < 256)
			code(0x190 + symbol - 144, 9);
		else if (symbol < 280)
			code(symbol - 256, 7);
		else
			code(0xC0 + symbol - 280, 8);
	}

	void match(std::size_t length, std::size_t distance)
	{
		if (length == 258)
			literal(285);
		else
		{
			const auto [symbol, extra] = split(static_cast<std::uint32_t>(length - 3), 4);
			literal(257 + symbol);
			bits(static_cast<std::uint32_t>(length - 3) & ((1u << extra) - 1), extra);
		}
		const auto [symbol, extra] = split(static_cast<std::uint32_t>(distance - 1), 2);
		code(symbol, 5);
		bits(static_cast<std::uint32_t>(distance - 1) & ((1u << extra) - 1), extra);
	}

	// Lengths and distances are cut the same way: `steps` symbols for each number of extra bits, and twice as many without any.
	static std::pair<std::uint32_t, int> split(std::uint32_t value, std::uint32_t steps)
	{
		int extra = 0;
		while ((value >> extra) >= 2 * steps)
			++extra;
		return {static_cast<std::uint32_t>(extra) * steps + (value >> extra), extra};
	}

	std::vector<std::uint8_t>& m_out;
	std::uint64_t m_held = 0;
	int m_count = 0;
};

void chunk(std::vector<std::uint8_t>& out, const char (&type)[5], const std::vector<std::uint8_t>& data)
{
	put32(out, static_cast<std::uint32_t>(data.size()));
	const std::size_t start = out.size();
	out.insert(out.end(), type, type + 4);
	out.insert(out.end(), data.begin(), data.end());
	put32(out, crc32(out.data() + start, out.size() - start));
}

} // namespace

std::vector<std::uint8_t> write_png(std::uint32_t width, std::uint32_t height, const std::uint8_t* rgba, std::size_t pitch)
{
	const std::size_t line = std::size_t(width) * 4;
	std::vector<std::uint8_t> raw;
	raw.reserve((line + 1) * height);
	for (std::uint32_t y = 0; y < height; ++y)
	{
		raw.push_back(0); // no filter: these textures have few colours, and repeats pack better than differences
		raw.insert(raw.end(), rgba + y * pitch, rgba + y * pitch + line);
	}

	std::vector<std::uint8_t> head;
	put32(head, width);
	put32(head, height);
	head.insert(head.end(), {8, 6, 0, 0, 0}); // 8 bits, RGBA, not interlaced

	std::vector<std::uint8_t> packed = {0x78, 0x01};
	Packer(packed).run(raw.data(), raw.size());
	put32(packed, adler32(raw.data(), raw.size()));

	std::vector<std::uint8_t> out(kSignature, kSignature + 8);
	chunk(out, "IHDR", head);
	chunk(out, "IDAT", packed);
	chunk(out, "IEND", {});
	return out;
}

bool read_png(const std::uint8_t* file, std::size_t size, Picture& out)
{
	if (size < 8 || std::memcmp(file, kSignature, 8))
		return false;

	std::uint32_t width = 0, height = 0;
	int depth = 0, type = -1;
	std::vector<std::uint8_t> packed;
	std::array<std::array<std::uint8_t, 4>, 256> palette;
	palette.fill({0, 0, 0, 255});
	int key[3] = {-1, -1, -1}; // the one colour that is transparent in a picture without its own transparency
	bool clear = false, ended = false;
	for (std::size_t at = 8; !ended && size - at >= 12;)
	{
		const std::uint32_t length = big32(file + at);
		if (length > size - at - 12)
			return false;
		const std::uint8_t* const name = file + at + 4;
		const std::uint8_t* const data = file + at + 8;
		if (big32(data + length) != crc32(name, length + 4))
			return false;
		if (!std::memcmp(name, "IHDR", 4))
		{
			if (length != 13 || data[10] || data[11] || data[12]) // packing, filters, interlaced
				return false;
			width = big32(data), height = big32(data + 4), depth = data[8], type = data[9];
		}
		else if (!std::memcmp(name, "PLTE", 4))
		{
			for (std::uint32_t i = 0; i < std::min(length / 3, 256u); ++i)
				std::memcpy(palette[i].data(), data + i * 3, 3);
		}
		else if (!std::memcmp(name, "tRNS", 4))
		{
			clear = true;
			if (type == 3)
				for (std::uint32_t i = 0; i < std::min(length, 256u); ++i)
					palette[i][3] = data[i];
			else
				for (std::uint32_t i = 0; i < std::min(length / 2, 3u); ++i)
					key[i] = data[i * 2] << 8 | data[i * 2 + 1];
		}
		else if (!std::memcmp(name, "IDAT", 4))
			packed.insert(packed.end(), data, data + length);
		else
			ended = !std::memcmp(name, "IEND", 4);
		at += std::size_t(length) + 12;
	}

	const int samples = type == 0 || type == 3 ? 1 : type == 2 ? 3 : type == 4 ? 2 : type == 6 ? 4 : 0;
	const bool depth_fits = depth == 8 || (depth == 16 && type != 3) || ((depth == 1 || depth == 2 || depth == 4) && samples == 1);
	if (!samples || !depth_fits || !width || !height || width > kMaxSide || height > kMaxSide || packed.size() < 6)
		return false;

	const std::size_t line = (std::size_t(width) * samples * depth + 7) / 8;
	const std::size_t step = std::max<std::size_t>(1, samples * depth / 8); // from a byte to the one of the pixel to its left
	std::vector<std::uint8_t> raw((line + 1) * height);
	std::size_t produced = 0;
	const char* error = nullptr;
	if (!inflate_raw(packed.data() + 2, packed.size() - 2, raw.data(), raw.size(), &produced, &error) || produced != raw.size())
		return false;

	out.width = width, out.height = height;
	out.has_alpha = clear || type == 4 || type == 6;
	out.rgba.resize(std::size_t(width) * height * 4);
	const std::vector<std::uint8_t> nothing(line);
	const std::uint8_t* above = nothing.data();
	for (std::uint32_t y = 0; y < height; ++y)
	{
		std::uint8_t* const row = raw.data() + y * (line + 1) + 1;
		const int filter = row[-1];
		if (filter > 4)
			return false;
		for (std::size_t i = 0; filter && i < line; ++i)
		{
			const int left = i >= step ? row[i - step] : 0, corner = i >= step ? above[i - step] : 0;
			row[i] += static_cast<std::uint8_t>(
				filter == 1 ? left : filter == 2 ? above[i] : filter == 3 ? (left + above[i]) / 2 : paeth(left, above[i], corner));
		}
		above = row;

		std::uint8_t* pixel = out.rgba.data() + std::size_t(y) * width * 4;
		for (std::uint32_t x = 0; x < width; ++x, pixel += 4)
		{
			int full[4], value[4]; // as the file has it, and in 8 bits
			for (int s = 0; s < samples; ++s)
			{
				const std::size_t n = std::size_t(x) * samples + s;
				if (depth == 8)
					full[s] = value[s] = row[n];
				else if (depth == 16)
					full[s] = row[n * 2] << 8 | row[n * 2 + 1], value[s] = row[n * 2];
				else
				{
					full[s] = row[n * depth / 8] >> (8 - depth - n * depth % 8) & ((1 << depth) - 1);
					value[s] = type == 3 ? full[s] : full[s] * 255 / ((1 << depth) - 1);
				}
			}
			if (type == 3)
			{
				std::memcpy(pixel, palette[value[0]].data(), 4);
				continue;
			}
			const bool grey = samples < 3;
			pixel[0] = static_cast<std::uint8_t>(value[0]);
			pixel[1] = static_cast<std::uint8_t>(value[grey ? 0 : 1]);
			pixel[2] = static_cast<std::uint8_t>(value[grey ? 0 : 2]);
			pixel[3] = 255;
			if (samples == 2 || samples == 4)
				pixel[3] = static_cast<std::uint8_t>(value[samples - 1]);
			else if (clear && full[0] == key[0] && (grey || (full[1] == key[1] && full[2] == key[2])))
				pixel[3] = 0;
		}
	}
	return true;
}

} // namespace ps2::gs::pcsx2
