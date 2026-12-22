#include "esp_hid_gap.h"
#include "esp_hidd.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#if CONFIG_BT_HID_DEVICE_ENABLED
static const unsigned char bt_hid_demo_report_map[] = { /* Classic BT mouse */ };
#endif

#if CONFIG_BT_NIMBLE_ENABLED
static const unsigned char mouseReportMap[] = { /* BLE mouse descriptor */ };

static esp_hid_raw_report_map_t ble_report_maps[] = {
    { .data = mouseReportMap, .len = sizeof(mouseReportMap) }
};

static void send_mouse(uint8_t buttons, int8_t dx, int8_t dy, int8_t wheel) {
    uint8_t buf[4] = { buttons, (uint8_t)dx, (uint8_t)dy, (uint8_t)wheel };
    esp_hidd_dev_input_set(s_dev, 0, 1, buf, sizeof(buf));
}

static void ble_hid_demo_task_mouse(void *pvParameters) {
    while (1) {
        if (sec_conn) {
            send_mouse(0, 10, 0, 0);
        }
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

static void ble_hidd_event_callback(void *arg, esp_event_base_t base, int32_t id, void *data) {
    switch (id) {
    case ESP_HIDD_START_EVENT:
        esp_hid_ble_gap_adv_start();
        break;
    case ESP_HIDD_CONNECT_EVENT:
        sec_conn = true;
        break;
    case ESP_HIDD_CONTROL_EVENT:
        /* exit/enter suspend */
        break;
    case ESP_HIDD_DISCONNECT_EVENT:
        sec_conn = false;
        esp_hid_ble_gap_adv_start();
        break;
    default:
        break;
    }
}
#endif

void app_main(void) {
    nvs_flash_init();
    esp_hid_gap_init(HIDD_BLE_MODE);
    esp_hid_ble_gap_adv_init(ESP_HID_APPEARANCE_GAMEPAD, "Custom Gamepad");
    esp_hidd_dev_init(&ble_hid_config, ESP_HID_TRANSPORT_BLE, ble_hidd_event_callback, &s_dev);
    xTaskCreate(ble_hid_demo_task_mouse, "hid_task", 3072, NULL, 2, NULL);
}
