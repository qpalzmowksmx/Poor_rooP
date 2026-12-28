// A bit per column instead of a list of lanes. Bit 4*i+j refers to x[i+8*j].
// Keep the masks across tiles, and read values directly from the same input.
#pragma once

namespace {
namespace masks {
static_assert(L3_BLOCKS >= 0 && L3_BLOCKS <= 4 && !L3_COLUMNS && !L3_SCALES);
using Selection = std::array<uint32_t, B>;
static_assert(sizeof(Selection) == 512);

inline void prepare(Selection& plan, const float* x) {
    for (int b = 0; b < B; ++b) plan[b] = layout::selections(x+32*b);
}

inline void request(const Block& block, unsigned active) {
    if (!active) return;
    l3::request(block.scales);
    l3::request(block.scales+64);
    do {
        l3::request(block.columns[std::countr_zero(active)]);
        active &= active-1;
    } while (active);
}

// For each of 16 possible four-bit patterns, list columns in FMA order.
constexpr auto offsets = [] {
    std::array<std::array<unsigned char,4>,16> table{};
    for (unsigned flags = 1; flags < 16; ++flags) {
        int n = 0;
        for (unsigned j = 0; j < 4; ++j)
            if (flags & (1u<<j)) table[flags][n++] = j;
    }
    return table;
}();

template<int Count>
inline void add(const float* x, unsigned i, unsigned flags, const Block& block, float* out) {
    Lane lane;
    #pragma GCC unroll 4
    for (int j = 0; j < Count; ++j) {
        const unsigned col = offsets[flags][j];
        lane.pos[j] = 4*i+col;
        lane.value[j] = x[i+8*col];
    }
    apply<Count>(lane, block, out);
}

void compute(const Block* tile, const Selection& plan, const float* x, float* output) {
    alignas(64) float accum[8][N] = {};
    constexpr int ahead = L3_BLOCKS;
    for (int b = 0; b < ahead; ++b) request(tile[b], plan[b]);
    for (int b = 0; b < B; ++b) {
        if constexpr (ahead > 0)
            if (b+ahead < B) request(tile[b+ahead], plan[b+ahead]);
        for (unsigned bits = plan[b]; bits;) {
            const unsigned i = std::countr_zero(bits)/4;
            const unsigned flags = (bits >> (4*i)) & 15u;
            bits &= ~(15u << (4*i));
            const float* base = x+32*b;
            switch (std::popcount(flags)) {
                case 1: add<1>(base,i,flags,tile[b],accum[i]); break;
                case 2: add<2>(base,i,flags,tile[b],accum[i]); break;
                case 3: add<3>(base,i,flags,tile[b],accum[i]); break;
                case 4: add<4>(base,i,flags,tile[b],accum[i]); break;
                default: std::abort();
            }
        }
    }
    reduce_tile(accum, output);
}
} // namespace masks
} // namespace
