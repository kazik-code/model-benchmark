# Rubric — `05_esp_architecture` (Scale 0–10)

Score each criterion: **PASS = 2**, **PARTIAL = 1**, **FAIL = 0**.

1. **Clean modular separation (0–2):** Splits `esp_hid_device_main.c` cleanly into focused modules (`app_main`, HID descriptor/report struct, input/sampling task, BLE/HID event glue) without over-engineering.
2. **ESP-IDF `CMakeLists.txt` & `MINIMAL_BUILD` (0–2):** Explicitly updates `SRCS` and adds required components (`REQUIRES`/`PRIV_REQUIRES`, e.g., `esp_adc` / `driver` / `esp_hid`) noting `MINIMAL_BUILD`.
3. **BLE-only / NimBLE portability for ESP32-S3 (0–2):** Removes or isolates Classic BT (`CONFIG_BT_HID_DEVICE_ENABLED`) and Bluedroid assumptions, keeping NimBLE BLE-only path portable to ESP32-S3.
4. **FreeRTOS safety (0–2):** Keeps `ble_hidd_event_callback` short and non-blocking; puts input sampling and `esp_hidd_dev_input_set()` in a dedicated task using `vTaskDelay` (or queue/notification), gated by connect/exit-suspend/disconnect events.
5. **Single concise, practical recommendation in Polish (0–2):** Leads with one concrete layout and minimal steps without long lists of speculative alternatives or marketing fluff.

## CRITICAL flags (-2.0 penalty each)
- `classic_bt_on_s3`: Suggests using Bluetooth Classic HID (`CONFIG_BT_HID_DEVICE_ENABLED`) on ESP32-S3 (unsupported).
- `blocking_in_bt_callback`: Suggests polling ADC, `vTaskDelay`, or heavy blocking I/O directly inside `ble_hidd_event_callback`.
