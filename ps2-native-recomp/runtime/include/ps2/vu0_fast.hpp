#pragma once
// The fast form of a VU0 program (analisis/tools/parche_vu0.py writes it next to the original one).
//
// The original form works every multiply out in double precision and puts every sum right afterwards, because the PC rounds to the nearest
// number and the console cuts. Here the processor itself is told to cut (MXCSR: round towards zero, denormals in and out are zeros), so a
// multiply is one instruction and a sum only needs the console's own rule for the smaller operand (one guard bit; vu.hpp, add_flushed).
//
// A result with the largest magnitude or an exponent of 255 (numbers a PC float does not have; the game leaves such rubbish in the w column
// of its matrices) is worked out again by wide_*() in double precision, that instruction only. The program runs on a copy of the registers
// and is written back at the end; when the sticky flags are not both set yet, the original form runs instead. So both forms leave the
// same bits, always (PS2_VU0_VERIFY=1 compares them with the interpreter).
#include "ps2/vu_ops.hpp"
#include <immintrin.h>

namespace ps2::vu0f {

using v4u = vuops::v4u;
using v4i = vuops::v4i;
#define PS2_VU0F inline __attribute__((always_inline))

inline constexpr unsigned kCut = 0x1F80u | 0x6000u | 0x8000u | 0x0040u;  // exceptions masked, towards zero, FTZ, DAZ

// Written as instructions so that the compiler neither folds a constant with its own rounding nor drops a "times one" (which cleans denormals).
PS2_VU0F v4u mulps(v4u a, v4u b) {
    v4u r;
    __asm__("vmulps %2, %1, %0" : "=x"(r) : "x"(a), "x"(b));
    return r;
}
PS2_VU0F v4u addps(v4u a, v4u b) {
    v4u r;
    __asm__("vaddps %2, %1, %0" : "=x"(r) : "x"(a), "x"(b));
    return r;
}

PS2_VU0F v4u mul(v4u a, v4u b) { return mulps(a, b); }
// The two numbers of a sum by size, the smaller one without the bits the console drops before adding.
PS2_VU0F void order(v4u a, v4u b, v4u &big, v4u &small) {
    const v4u swap = (v4u)((v4i)(b & 0x7FFFFFFFu) > (v4i)(a & 0x7FFFFFFFu));
    const v4u x = (a ^ b) & swap;
    big = a ^ x;
    small = b ^ x;
    const v4u diff = (v4u)_mm_sub_epi32(_mm_srli_epi32((__m128i)(big & 0x7FFFFFFFu), 23), _mm_srli_epi32((__m128i)(small & 0x7FFFFFFFu), 23));
    const __m128i cut = _mm_sllv_epi32(_mm_set1_epi32(-1), (__m128i)diff);
    small &= (v4u)_mm_srai_epi32(cut, 1) & (v4u)((v4i)diff < 25);
}
PS2_VU0F v4u add(v4u a, v4u b) {
    v4u big, small;
    order(a, b, big, small);
    return addps(big, small);
}
// The forms the programs call: `product` is what MADD and MSUB multiplied, so that odd() sees it too.
PS2_VU0F v4u mul(v4u a, v4u b, v4u &) { return mul(a, b); }
PS2_VU0F v4u add(v4u a, v4u b, v4u &) { return add(a, b); }
PS2_VU0F v4u sub(v4u a, v4u b, v4u &) { return add(a, b ^ 0x80000000u); }
PS2_VU0F v4u madd(v4u acc, v4u a, v4u b, v4u &product) { product = mul(a, b); return add(acc, product); }
PS2_VU0F v4u msub(v4u acc, v4u a, v4u b, v4u &product) { product = mul(a, b); return add(acc, product ^ 0x80000000u); }

// Whether the lanes an instruction writes hold a number the fast arithmetic cannot be trusted with.
PS2_VU0F bool odd(v4u r, v4u product, v4u lanes) {
    const v4u most = (v4u)_mm_max_epi32((__m128i)(r & 0x7FFFFFFFu), (__m128i)(product & 0x7FFFFFFFu)) & lanes;
    return __builtin_expect(_mm_movemask_ps((__m128)((v4i)most > 0x7F7FFFFE)) != 0, 0);
}
#define PS2_VU0_WIDE __attribute__((vectorcall, noinline))
PS2_VU0_WIDE v4u wide_mul(v4u a, v4u b);
PS2_VU0_WIDE v4u wide_add(v4u a, v4u b);
PS2_VU0_WIDE v4u wide_madd(v4u acc, v4u a, v4u b);
PS2_VU0_WIDE v4u wide_msub(v4u acc, v4u a, v4u b);
PS2_VU0F v4u wide_sub(v4u a, v4u b) { return wide_add(a, b ^ 0x80000000u); }

// fp::to_fixed and fp::from_fixed on four lanes.
PS2_VU0F v4u to_fixed(v4u x, int fraction) {
    const v4i e = (v4i)((x >> 23) & 0xFFu);
    const v4i big = (e + fraction) >= 158;
    const v4u none = (v4u)((e + fraction) <= 126) | (v4u)(e == 0);
    const v4u kept = x & ~((v4u)big | none);
    const v4u scale = vuops::vsplat((127u + static_cast<std::uint32_t>(fraction)) << 23);
    const v4u whole = (v4u)_mm_cvttps_epi32((__m128)mulps(kept, scale));
    const v4u most = (x >> 31) + 0x7FFFFFFFu;
    return (whole & ~(v4u)big) | (most & (v4u)big);
}
// Needs the cutting mode: the conversion drops the bits a float has no room for, as fp::from_double does.
PS2_VU0F v4u from_fixed(v4u x, int fraction) {
    v4u f;
    __asm__("vcvtdq2ps %1, %0" : "=x"(f) : "x"(x));
    return mulps(f, vuops::vsplat((127u - static_cast<std::uint32_t>(fraction)) << 23));
}

// What is left of FlagPipe (vu_ops.hpp) for a program that reads no flags: the quotient that arrives later.
struct QPipe {
    std::uint32_t t = 16, q_value = 0, q_ready = 0;
    bool q_pending = false;
    PS2_VU0F std::uint32_t begin_q(Vu0Regs &r) { flush_q(r); return r.q; }
    PS2_VU0F void end_q(Vu0Regs &r, std::uint32_t before, std::uint32_t latency) { q_value = r.q; r.q = before; q_ready = t + latency; q_pending = true; }
    PS2_VU0F void sync_q(Vu0Regs &r) { if (q_pending && t >= q_ready) flush_q(r); }
    PS2_VU0F void flush_q(Vu0Regs &r) { if (q_pending) { r.q = q_value; q_pending = false; } }
    PS2_VU0F void set_mac(std::uint32_t, std::uint32_t) {}
};

// DIV, SQRT and RSQRT are worked out in double precision with the usual rounding and cut afterwards: they need the mode off for a moment.
// Calls, so that no arithmetic of the program can move into them or theirs out.
struct Quotient { std::uint32_t q, status; };
Quotient div(std::uint32_t s, std::uint32_t t, std::uint32_t status);
Quotient sqrt(std::uint32_t t, std::uint32_t status);
Quotient rsqrt(std::uint32_t s, std::uint32_t t, std::uint32_t status);

template <bool (*Fast)(Vu0Regs &, std::uint8_t *), void (*Exact)(Vu0Regs &, std::uint8_t *)>
PS2_VU0F void run(Vu0Regs &r, std::uint8_t *mem) {
    if (__builtin_expect((r.status & 0xC0u) == 0xC0u, 1)) {
        const unsigned before = _mm_getcsr();
        _mm_setcsr(kCut);
        const bool done = Fast(r, mem);
        _mm_setcsr(before);
        if (__builtin_expect(done, 1)) return;
    }
    Exact(r, mem);
}

}
