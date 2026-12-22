Zaproponuj minimalną architekturę refaktoryzacji załączonego projektu ESP-IDF (`esp_hid_device_main.c` + `main/CMakeLists.txt`) dla gamepada **BLE-only (NimBLE)** przenośnego między ESP32 i ESP32-S3.

Wymagania:
- Konkretny podział na pliki/moduły (osobno: `app_main`, deskryptor HID i struktura raportu, task próbkowania wejść, obsługa zdarzeń BLE/HID) — bez przesadnej abstrakcji.
- Wskaż dokładnie, co zmienić w `main/CMakeLists.txt` przy `MINIMAL_BUILD` (nowe pliki `SRCS` oraz `REQUIRES`/`PRIV_REQUIRES` pod przyszłe `esp_adc`/`driver`).
- Wyraźnie oddziel kod NimBLE/BLE-only od niepotrzebnego Bluetooth Classic (`CONFIG_BT_HID_DEVICE_ENABLED`) / Bluedroid.
- Zachowaj bezpieczeństwo FreeRTOS: callback `ble_hidd_event_callback` krótki i nieblokujący; próbkowanie i `esp_hidd_dev_input_set()` w osobnym tasku z `vTaskDelay` (start/stop sterowany przez stan połączenia/suspend).
