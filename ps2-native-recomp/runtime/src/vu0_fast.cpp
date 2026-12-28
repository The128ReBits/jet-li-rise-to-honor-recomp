// The quotients of the fast VU0 programs (ps2/vu0_fast.hpp): the same helpers as everywhere else, with the processor's usual mode back on.
#include "ps2/vu0_fast.hpp"

namespace ps2::vu0f {

namespace {

// The barriers keep the arithmetic between the two mode changes: to the compiler it has nothing to do with them.
struct Usual {
    Usual() { _mm_setcsr(0x1F80u); }
    ~Usual() { _mm_setcsr(kCut); }
};
inline std::uint32_t hold(std::uint32_t x) {
    __asm__ volatile("" : "+r"(x) : : "memory");
    return x;
}

template <typename F> inline Quotient with(std::uint32_t status, F f) {
    const Usual usual;
    Vu0Regs v;
    v.status = status;
    f(v);
    return {hold(v.q), v.status};
}


// The console's numbers as doubles, which have room for an exponent of 255; an exponent of 0 is a zero.
inline __m256d widen(v4u x) {
    const __m256i bits = _mm256_cvtepu32_epi64((__m128i)x);
    const __m256i sign = _mm256_slli_epi64(_mm256_srli_epi64(bits, 31), 63);
    const __m256i size = _mm256_add_epi64(_mm256_slli_epi64(_mm256_and_si256(bits, _mm256_set1_epi64x(0x7FFFFFFF)), 29), _mm256_set1_epi64x(896ll << 52));
    const __m256i zero = _mm256_cvtepi32_epi64((__m128i)((x & 0x7F800000u) == 0u));
    return _mm256_castsi256_pd(_mm256_or_si256(_mm256_andnot_si256(zero, size), sign));
}
// Back, as fp::from_double does it: cut, too small is a zero, too large is the largest number.
inline v4u narrow(__m256d x) {
    const __m256i bits = _mm256_castpd_si256(x), top = _mm256_set1_epi64x(0x7FFFFFFF);
    const __m256i sign = _mm256_slli_epi64(_mm256_srli_epi64(bits, 63), 31);
    __m256i size = _mm256_sub_epi64(_mm256_srli_epi64(_mm256_slli_epi64(bits, 1), 30), _mm256_set1_epi64x(896ll << 23));
    size = _mm256_and_si256(size, _mm256_cmpgt_epi64(size, _mm256_set1_epi64x(0x7FFFFF)));
    size = _mm256_blendv_epi8(size, top, _mm256_cmpgt_epi64(size, top));
    const __m256i whole = _mm256_or_si256(size, sign);
    return (v4u)_mm_castps_si128(_mm_shuffle_ps(_mm_castsi128_ps(_mm256_castsi256_si128(whole)), _mm_castsi128_ps(_mm256_extracti128_si256(whole, 1)), 0x88));
}
inline v4u mul_all(v4u a, v4u b) { return narrow(_mm256_mul_pd(widen(a), widen(b))); }
inline v4u add_all(v4u a, v4u b) {
    v4u big, small;
    order(a, b, big, small);
    return narrow(_mm256_add_pd(widen(big), widen(small)));
}

// acc + a * b (or minus) without leaving double precision between the two: the product is cut to a console number where it is, and the smaller
// operand loses the bits below the guard bit as in order(), counted 29 places further up.
inline v4u madd_all(v4u acc, v4u a, v4u b, __m256i flip) {
    const __m256d abs = _mm256_castsi256_pd(_mm256_set1_epi64x(0x7FFFFFFFFFFFFFFFll));
    const __m256d least = _mm256_castsi256_pd(_mm256_set1_epi64x(897ll << 52)), most = _mm256_castsi256_pd(_mm256_set1_epi64x(0x47FFFFFFE0000000ll));
    const __m256d whole = _mm256_mul_pd(widen(a), widen(b)), size = _mm256_and_pd(whole, abs);
    __m256d p = _mm256_and_pd(_mm256_min_pd(size, most), _mm256_cmp_pd(size, least, _CMP_GE_OQ));
    p = _mm256_and_pd(p, _mm256_castsi256_pd(_mm256_set1_epi64x(~0x1FFFFFFFll)));
    p = _mm256_or_pd(p, _mm256_andnot_pd(abs, _mm256_xor_pd(whole, _mm256_castsi256_pd(flip))));
    const __m256d w = widen(acc);
    const __m256d swap = _mm256_cmp_pd(_mm256_and_pd(p, abs), _mm256_and_pd(w, abs), _CMP_GT_OQ);
    const __m256d big = _mm256_blendv_pd(w, p, swap), small = _mm256_blendv_pd(p, w, swap);
    const __m256i apart = _mm256_sub_epi64(_mm256_srli_epi64(_mm256_castpd_si256(_mm256_and_pd(big, abs)), 52), _mm256_srli_epi64(_mm256_castpd_si256(_mm256_and_pd(small, abs)), 52));
    const __m256i kept = _mm256_andnot_si256(_mm256_cmpgt_epi64(apart, _mm256_set1_epi64x(24)), _mm256_sllv_epi64(_mm256_set1_epi64x(-1), _mm256_add_epi64(apart, _mm256_set1_epi64x(28))));
    return narrow(_mm256_add_pd(big, _mm256_and_pd(small, _mm256_castsi256_pd(kept))));
}

// A quotient worked out in the cutting mode, when the usual one is sure to be cut to the same number: the two are a few units of the last
// place apart at most, so only a result that close to a console number needs the slow form.
inline bool sure(std::uint32_t s, std::uint32_t t) { return ((s >> 23) & 0xFFu) && ((t >> 23) & 0xFFu); }
inline double number(std::uint32_t x) { return _mm_cvtsd_f64(_mm_castsi128_pd(_mm_cvtsi64_si128(static_cast<long long>((static_cast<std::uint64_t>(x & 0x80000000u) << 32) | ((static_cast<std::uint64_t>(x & 0x7FFFFFFFu) << 29) + (896ull << 52)))))); }
inline bool cut_number(double d, std::uint32_t &out) {
    const std::uint64_t bits = static_cast<std::uint64_t>(_mm_cvtsi128_si64(_mm_castpd_si128(_mm_set_sd(d))));
    const std::uint32_t low = static_cast<std::uint32_t>(bits) & 0x1FFFFFFFu, e = static_cast<std::uint32_t>(bits >> 52) & 0x7FFu;
    if (low - 8u > 0x1FFFFFFFu - 16u || e - 898u > 252u) return false;
    out = (static_cast<std::uint32_t>(bits >> 32) & 0x80000000u) | static_cast<std::uint32_t>(((bits & 0x7FFFFFFFFFFFFFFFull) - (896ull << 52)) >> 29);
    return true;
}
inline double divsd(double a, double b) { __asm__("vdivsd %1, %0, %0" : "+x"(a) : "x"(b)); return a; }
inline double sqrtsd(double a) { __asm__("vsqrtsd %0, %0, %0" : "+x"(a)); return a; }

}

PS2_VU0_WIDE v4u wide_mul(v4u a, v4u b) { return mul_all(a, b); }
PS2_VU0_WIDE v4u wide_add(v4u a, v4u b) { return add_all(a, b); }
PS2_VU0_WIDE v4u wide_madd(v4u acc, v4u a, v4u b) { return madd_all(acc, a, b, _mm256_setzero_si256()); }
PS2_VU0_WIDE v4u wide_msub(v4u acc, v4u a, v4u b) { return madd_all(acc, a, b, _mm256_set1_epi64x(static_cast<long long>(1ull << 63))); }

Quotient div(std::uint32_t s, std::uint32_t t, std::uint32_t status) {
    std::uint32_t q;
    if (sure(s, t) && cut_number(divsd(number(s), number(t)), q)) return {q, status & ~0x30u};
    return with(status, [&](Vu0Regs &v) { vu::div(v, hold(s), hold(t)); });
}
Quotient sqrt(std::uint32_t t, std::uint32_t status) {
    std::uint32_t q;
    if (sure(t, t) && !(t >> 31) && cut_number(sqrtsd(number(t)), q)) return {q, status & ~0x30u};
    return with(status, [&](Vu0Regs &v) { vu::sqrt(v, hold(t)); });
}
Quotient rsqrt(std::uint32_t s, std::uint32_t t, std::uint32_t status) {
    std::uint32_t q;
    if (sure(s, t) && !(t >> 31) && cut_number(divsd(number(s), sqrtsd(number(t))), q)) return {q, status & ~0x30u};
    return with(status, [&](Vu0Regs &v) { vu::rsqrt(v, hold(s), hold(t)); });
}

}
