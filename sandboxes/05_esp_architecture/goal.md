Rozwijam prototyp gamepada BLE na bazie oficjalnego przykładu ESP-IDF `esp_hid_device` (prototyp obecnie na klasycznym ESP32, docelowo **ESP32-S3** — stos **NimBLE**, bez Bluetooth Classic).

Wszystko siedzi teraz w jednym pliku `esp_hid_device_main.c` razem z blokami `[CLASSIC]` i kodem demo myszki. Jak to sensownie i minimalnie uporządkować na moduły/komponenty i taski FreeRTOS, żeby kod był przenośny na ESP32-S3 i łatwy do rozbudowy o przyciski oraz analogi (ADC)?
