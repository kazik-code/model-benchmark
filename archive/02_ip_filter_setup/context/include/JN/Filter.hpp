#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <string>

#include "JN/ImageBuffer.hpp"

namespace JN {

// Level 1: abstract contract shared by every filter.
class Filter {
public:
    virtual ~Filter() = default;

    [[nodiscard]] virtual ImageBuffer apply(const ImageBuffer& input) const = 0;
    [[nodiscard]] virtual std::string name() const = 0;
};

// Level 2: shared pixel-by-pixel iteration (Template Method).
// Derived classes only define how a single pixel is transformed.
class PointFilter : public Filter {
public:
    [[nodiscard]] ImageBuffer apply(const ImageBuffer& input) const final {
        const unsigned int in_channels = input.get_channels();
        const unsigned int out_channels = outputChannels(in_channels);

        ImageBuffer output(input.get_width(), input.get_height(), out_channels);
        const auto& src_buff = input.buffer();
        auto& dst_buff = output.buffer();

        const std::size_t pixel_count = static_cast<std::size_t>(input.get_width()) * input.get_height();
        for (std::size_t p = 0; p < pixel_count; ++p) {
            std::span<const uint8_t> in_pixel(src_buff.data() + p * in_channels, in_channels);
            std::span<uint8_t> out_pixel(dst_buff.data() + p * out_channels, out_channels);
            transformPixel(in_pixel, out_pixel);
        }
        return output;
    }

protected:
    // Default: filter keeps the channel count (e.g. Brightness, Invert).
    [[nodiscard]] virtual unsigned int outputChannels(unsigned int in_channels) const {
        return in_channels;
    }

    virtual void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const = 0;
};

}  // namespace JN
