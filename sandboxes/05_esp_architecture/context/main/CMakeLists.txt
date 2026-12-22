idf_component_register(
    SRCS "esp_hid_device_main.c"
         "esp_hid_gap.c"
    INCLUDE_DIRS "."
    REQUIRES esp_hid nvs_flash esp_event
)
# Note: project root CMakeLists.txt enables MINIMAL_BUILD.
