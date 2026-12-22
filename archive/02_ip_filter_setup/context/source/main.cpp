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

        const JN::BrightnessFilter brightness(10);
        const JN::GreyScaleFilter greyscale;
        const JN::InvertFilter invert;
        const JN::ContrastFilter contrast(10000);
        const JN::SepiaFilter sepia;
        const JN::PosterizeFilter posterize(5);

        brightness.apply(image).saveToFile("../images/sample_bright.ppm");
        std::cout << brightness.name() << " applied\n";

        const JN::ImageBuffer grey = greyscale.apply(image);
        grey.saveToFile("../images/sample_grey.pgm");
        std::cout << greyscale.name() << " applied\n";

        invert.apply(image).saveToFile("../images/sample_invert.ppm");
        std::cout << invert.name() << " applied\n";

        // Polymorphism through a base-class reference:
        const JN::Filter& generic = invert;
        generic.apply(grey).saveToFile("../images/sample_grey_invert.pgm");
        std::cout << generic.name() << " applied via Filter&\n";


        contrast.apply(image).saveToFile("../images/sample_contrast.ppm");
        std::cout << contrast.name() << " applied \n";

        sepia.apply(brightness.apply(image)).saveToFile("../images/sample_sepia.ppm");
        std::cout << sepia.name() << " applied \n";

        posterize.apply(image).saveToFile("../images/basic_posterize.ppm");
        std::cout << posterize.name() << " applied!\n";

        posterize.apply(sepia.apply(brightness.apply(image))).saveToFile("../images/sepia_poster.ppm");

    } catch (const std::exception& e) {
        std::cerr << "Error: " << e.what() << '\n';
        return 1;
    }

    return 0;
}
