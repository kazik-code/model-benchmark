#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>
#include <stdexcept>
#include <string>

#include "JN/Filter.hpp"

namespace JN {

// Level 3: concrete point filters.
class BrightnessFilter final : public PointFilter {
public:
    explicit BrightnessFilter(int delta) : m_delta(delta) {}

    [[nodiscard]] std::string name() const override { return "Brightness"; }

private:
    int m_delta;

    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
        for (std::size_t c = 0; c < in_pixel.size(); ++c) {
            const int val = static_cast<int>(in_pixel[c]) + m_delta;
            out_pixel[c] = static_cast<uint8_t>(std::clamp(val, 0, 255));
        }
    }
};

class GreyScaleFilter final : public PointFilter {
public:
    [[nodiscard]] std::string name() const override { return "GreyScale"; }

private:
    [[nodiscard]] unsigned int outputChannels(unsigned int in_channels) const override {
        if (in_channels != 1 && in_channels != 3) {
            throw std::invalid_argument("GreyScaleFilter requires a 1-channel or 3-channel image");
        }
        return 1;
    }

    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
        if (in_pixel.size() == 1) {
            out_pixel[0] = in_pixel[0];
            return;
        }
        const double grey =
            0.299 * in_pixel[0] +
            0.587 * in_pixel[1] +
            0.114 * in_pixel[2];
        out_pixel[0] = static_cast<uint8_t>(std::clamp(static_cast<int>(grey), 0, 255));
    }
};

class InvertFilter final : public PointFilter {
public:
    [[nodiscard]] std::string name() const override { return "Invert"; }

private:
    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
        for (std::size_t c = 0; c < in_pixel.size(); ++c) {
            out_pixel[c] = static_cast<uint8_t>(255 - in_pixel[c]);
        }
    }
};

class ThresholdFilter final : public PointFilter {
public:
    explicit ThresholdFilter(uint8_t threshold) : m_threshold(threshold) {}

    [[nodiscard]] std::string name() const override { return "Threshold"; }

private:
    uint8_t m_threshold;

    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
        for (std::size_t c = 0; c < in_pixel.size(); ++c) {
            out_pixel[c] = (in_pixel[c] > m_threshold) ? uint8_t{255} : uint8_t{0};
        }
    }
};


class ContrastFilter final : public PointFilter {
public:
    explicit ContrastFilter(double factor) { set_factor(factor); }

    void set_factor(double factor) {
        if ( factor < 0 ) {
            throw std::invalid_argument("Factor must be greater than zero");
        }

        m_factor = factor;
    }

    [[nodiscard]] std::string name() const override { return "Contrast"; }

private: 
    double m_factor {0};

    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {

        for (std::size_t c = 0; c < in_pixel.size(); ++c) {
            double val = (static_cast<double>(in_pixel[c]) - 128.0) * m_factor + 128.0;
            out_pixel[c] = static_cast<uint8_t>(std::clamp(static_cast<int>(val), 0, 255));
        }
    }
};

class SepiaFilter final : public PointFilter {
public:
    [[nodiscard]] std::string name() const override { return "Sepia"; }
private:
    [[nodiscard]] unsigned int outputChannels(unsigned int in_channels) const override {
        if (in_channels != 3) {
            throw std::invalid_argument("SepiaFilter requires a 3-channel image");
        }
        return in_channels;
    }

    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
        double r = 0.393 * in_pixel[0] + 0.769 * in_pixel[1] + 0.189 * in_pixel[2];
        double g = 0.349 * in_pixel[0] + 0.686 * in_pixel[1] + 0.168 * in_pixel[2];
        double b = 0.272 * in_pixel[0] + 0.534 * in_pixel[1] + 0.131 * in_pixel[2];
    
        out_pixel[0] = static_cast<uint8_t>(std::clamp(static_cast<int>(r), 0, 255));
        out_pixel[1] = static_cast<uint8_t>(std::clamp(static_cast<int>(g), 0, 255));
        out_pixel[2] = static_cast<uint8_t>(std::clamp(static_cast<int>(b), 0, 255));
    }
};


class PosterizeFilter final : public PointFilter {
public:
    [[nodiscard]] std::string name() const override { return "Poster"; }

    explicit PosterizeFilter(unsigned int levels) { set_levels(levels); }

    void set_levels(unsigned int levels) {
        if ( levels < 2 || levels > 255 ) {
            throw std::invalid_argument("Choose levels between [3, 254]");
        }

        m_levels = levels;
    }
private:
    unsigned int m_levels {0};
    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
    
        double step = 255.0 / static_cast<double>(m_levels - 1);
        for (std::size_t c = 0; c < in_pixel.size(); ++c) {
            double bucket = std::round((static_cast<double>(in_pixel[c]) / 255.0) * static_cast<double>(m_levels - 1));
            double val = bucket * step;
            out_pixel[c] = static_cast<uint8_t>(std::clamp(static_cast<int>(val), 0, 255));
        }
    }
};
}  // namespace JN
