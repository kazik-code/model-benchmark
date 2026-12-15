#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <stdexcept>
#include <string>

#include "JN/Filter.hpp"

namespace JN {

// Level 3: concrete point filters.
class BrightnessFilter final : public PointFilter {
public:
    static constexpr int kMinDelta = -255;
    static constexpr int kMaxDelta = 255;

    explicit BrightnessFilter(int delta = 0) { set_delta(delta); }

    void set_delta(int delta) {
        if (delta < kMinDelta || delta > kMaxDelta) {
            throw std::invalid_argument(name() + ": Delta must be in range [-255, 255]");
        }
        m_delta = delta;
    }

    [[nodiscard]] std::string name() const override { return "Brightness"; }

    [[nodiscard]] std::optional<ParameterInfo> parameter_info() const override {
        return ParameterInfo{
            "delta",
            static_cast<double>(kMinDelta),
            static_cast<double>(kMaxDelta),
            static_cast<double>(m_delta)
        };
    }

private:
    int m_delta{0};

    double set_parameter_value(double value) override {
        set_delta(static_cast<int>(std::lround(value)));
        return static_cast<double>(m_delta);
    }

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
        return in_channels;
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
        const auto grey_u8 = static_cast<uint8_t>(std::clamp(static_cast<int>(grey), 0, 255));
        out_pixel[0] = grey_u8;
        out_pixel[1] = grey_u8;
        out_pixel[2] = grey_u8;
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
    static constexpr uint8_t kMinThreshold = 0;
    static constexpr uint8_t kMaxThreshold = 255;

    explicit ThresholdFilter(uint8_t threshold = 128) { set_threshold(threshold); }

    void set_threshold(uint8_t threshold) {
        m_threshold = threshold;
    }

    [[nodiscard]] std::string name() const override { return "Threshold"; }

    [[nodiscard]] std::optional<ParameterInfo> parameter_info() const override {
        return ParameterInfo{
            "threshold",
            static_cast<double>(kMinThreshold),
            static_cast<double>(kMaxThreshold),
            static_cast<double>(m_threshold)
        };
    }

private:
    uint8_t m_threshold{128};

    double set_parameter_value(double value) override {
        set_threshold(static_cast<uint8_t>(std::lround(value)));
        return static_cast<double>(m_threshold);
    }

    void transformPixel(std::span<const uint8_t> in_pixel, std::span<uint8_t> out_pixel) const override {
        for (std::size_t c = 0; c < in_pixel.size(); ++c) {
            out_pixel[c] = (in_pixel[c] > m_threshold) ? uint8_t{255} : uint8_t{0};
        }
    }
};


class ContrastFilter final : public PointFilter {
public:
    static constexpr double kMinFactor = 0.0;
    static constexpr double kMaxFactor = 10.0;

    explicit ContrastFilter(double factor = 1.0) { set_factor(factor); }

    void set_factor(double factor) {
        if (std::isnan(factor) || factor < kMinFactor || factor > kMaxFactor) {
            throw std::invalid_argument(name() + ": Factor must be in range [0.0, 10.0]");
        }

        m_factor = factor;
    }

    [[nodiscard]] std::string name() const override { return "Contrast"; }

    [[nodiscard]] std::optional<ParameterInfo> parameter_info() const override {
        return ParameterInfo{"factor", kMinFactor, kMaxFactor, m_factor};
    }

private:
    double m_factor{1.0};

    double set_parameter_value(double value) override {
        set_factor(value);
        return m_factor;
    }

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
    static constexpr uint8_t kMinLevels = 2;
    static constexpr uint8_t kMaxLevels = 255;

    [[nodiscard]] std::string name() const override { return "Poster"; }

    explicit PosterizeFilter(uint8_t levels = 3) { set_levels(levels); }

    void set_levels(uint8_t levels = 3) {
        if (levels < kMinLevels) {
            throw std::invalid_argument(name() + ": Levels must be in range [2, 255]");
        }

        m_levels = levels;
    }

    [[nodiscard]] std::optional<ParameterInfo> parameter_info() const override {
        return ParameterInfo{
            "levels",
            static_cast<double>(kMinLevels),
            static_cast<double>(kMaxLevels),
            static_cast<double>(m_levels)
        };
    }

private:
    uint8_t m_levels{3};

    double set_parameter_value(double value) override {
        set_levels(static_cast<uint8_t>(std::lround(value)));
        return static_cast<double>(m_levels);
    }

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
