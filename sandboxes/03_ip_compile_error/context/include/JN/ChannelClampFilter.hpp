#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>

#include "JN/Filter.hpp"

namespace JN {

class ChannelClampFilter final : public PointFilter {
public:
    ChannelClampFilter(uint8_t min_val, uint8_t max_val)
        : m_min(min_val), m_max(max_val) {}

    [[nodiscard]] std::string name() const override { return "ChannelClamp"; }

private:
    uint8_t m_min{0};
    uint8_t m_max{255};

    void apply_clamp(std::span<uint8_t> src, std::span<uint8_t> dst) const {
        for (std::size_t c = 0; c < src.size(); ++c) {
            dst[c] = std::clamp(src[c], m_min, m_max);
        }
    }

    void transformPixel(std::span<uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
        apply_clamp(in_pixel, out_pixel);
    }
};

}  // namespace JN
