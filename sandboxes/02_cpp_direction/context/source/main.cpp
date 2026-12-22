#include <exception>
#include <iostream>

#include "JN/Filter.hpp"
#include "JN/ImageBuffer.hpp"
#include "JN/PointFilters.hpp"

int main() {
    try {
        JN::ImageBuffer image("../images/sample.ppm");
        std::cout << "Image loaded successfully!\n"
                  << "Width: " << image.get_width()
                  << ", Height: " << image.get_height()
                  << ", Channels: " << image.get_channels() << '\n';

        const JN::GreyScaleFilter greyscale;
        const JN::ContrastFilter contrast(-1.0);
        const JN::SepiaFilter sepia;

        const JN::ImageBuffer grey = greyscale.apply(image);
        grey.saveToFile("../images/sample_grey.pgm");

        contrast.apply(image).saveToFile("../images/sample_contrast.ppm");
        sepia.apply(grey).saveToFile("../images/sample_sepia.ppm");
    } catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << '\n';
        return 1;
    }
    return 0;
}
