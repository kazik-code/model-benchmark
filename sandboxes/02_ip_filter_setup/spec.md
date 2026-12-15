Zaprojektuj lekką klasę lub moduł `FilterPipeline` w C++20 dla załączonego projektu (`Filter.hpp`, `PointFilters.hpp`, `main.cpp`).

Wymagania:
- Przechowuj polimorficzne filtry w jednym kontenerze z wyraźnym właścicielstwem (`std::vector<std::unique_ptr<JN::Filter>>`).
- Umożliwiaj dodawanie dowolnego filtra (z parametrami i bez parametrów) w runtime (np. metoda szablonowa `add<T>(args...)` lub `add(std::unique_ptr<JN::Filter>)`) oraz wypisanie listy dostępnych/dodanych filtrów przez `name()`.
- Uruchamiaj filtry sekwencyjnie w pętli na obiekcie `ImageBuffer` bez niepotrzebnych kopii i z zachowaniem bezpieczeństwa przy wyjątkach.
- Nie używaj singletonów ani globalnych fabryk z zahardkodowanymi parametrami. Pokaż zwięzły kod `FilterPipeline` i przykład użycia w `main.cpp`.
