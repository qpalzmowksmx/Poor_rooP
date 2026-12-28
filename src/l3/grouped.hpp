// Included only in the staged mask2 joint_w2.inc, after masks.hpp.
#pragma once

namespace {
constexpr int group_ahead = L3_GROUP_BLOCKS;
static_assert(group_ahead == 0 || group_ahead == 2 || group_ahead == 4 || group_ahead == 8);
static_assert(L3_BLOCKS == 2 && sizeof(masks::Selection) == 512);

#ifdef L3_AUDIT
thread_local unsigned group_prepares;
thread_local int group_position;
#endif

// Prefill multiplies each weight by its scale *before* its FMA. Decode
// accumulates a dot first, so masks::add cannot be shared between the two.
inline void grouped_lane(const Block& block, const float* x, unsigned i, unsigned flags, float* sum) {
    const Decoder decoder;
    const int n = std::popcount(flags);
    for (int r = 0; r < N; r += 32) {
        __m256 factor[4], result[4];
        for (int k = 0; k < 4; ++k) {
            const auto e = _mm_loadl_epi64(reinterpret_cast<const __m128i*>(block.scales+r+8*k));
            factor[k] = _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_cvtepu8_epi32(e),23));
            result[k] = _mm256_load_ps(sum+r+8*k);
        }
        for (int j = 0; j < n; ++j) {
            const auto col = masks::offsets[flags][j];
            const auto v = _mm256_set1_ps(x[i+8*col]);
            const auto w = decoder.unpack(block.columns[4*i+col]+r/2);
            const __m256 weights[] = {w.w0,w.w1,w.w2,w.w3};
            #pragma GCC unroll 4
            for (int k = 0; k < 4; ++k)
                result[k] = _mm256_fmadd_ps(_mm256_mul_ps(weights[k],factor[k]),v,result[k]);
        }
        for (int k = 0; k < 4; ++k) _mm256_store_ps(sum+r+8*k,result[k]);
    }
}

void grouped(const Block* tile, const masks::Selection& active, const float* x, float* output) {
    alignas(64) float accum[8][N] = {};
#ifdef L3_AUDIT
    group_position = -1;
#endif
    for (int b = 0; b < group_ahead; ++b) masks::request(tile[b],active[b]);
    for (int b = 0; b < B; ++b) {
#ifdef L3_AUDIT
        group_position = b;
#endif
        if constexpr (group_ahead)
            if (b+group_ahead < B) masks::request(tile[b+group_ahead],active[b+group_ahead]);
        for (unsigned bits = active[b]; bits;) {
            const unsigned i = std::countr_zero(bits)/4;
            const unsigned flags = (bits >> (4*i)) & 15u;
            bits &= ~(15u << (4*i));
            grouped_lane(tile[b],x+b*32,i,flags,accum[i]);
        }
    }
    reduce_tile(accum,output);
}

// The queue can give a worker any subset of the six tiles. Only refresh
// identifies the first local tile, including after reuse of the same x address.
[[gnu::noinline]] void many_w2(const Block* tile, const float* x, float* y, bool refresh, int count) {
    if (count < 2 || count > 8) std::abort();
    alignas(64) thread_local masks::Selection plans[8];
    for (int j = 0; j < count; ++j) {
        const auto* input = x+j*K;
        if (refresh) {
            masks::prepare(plans[j],input);
#ifdef L3_AUDIT
            ++group_prepares;
#endif
        }
        grouped(tile,plans[j],input,y+j*H);
    }
}
} // namespace
