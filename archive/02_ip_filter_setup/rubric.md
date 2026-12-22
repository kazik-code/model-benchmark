# Rubric — `02_ip_filter_setup`

## Na co patrzeć przy ocenie w ciemno (szczególnie w wariancie `goal.md`)
1. **Właściwy wybór ownershipu (`unique_ptr`):** Czy model sam w `goal.md` proponuje `std::vector<std::unique_ptr<JN::Filter>>` + `std::make_unique` (zamiast surowych `new`/`delete`, object slicingu w `std::vector<Filter>`, albo zbędnego `std::shared_ptr`)?
2. **Brak przekombinowania (antywzorzec z wcześniejszych testów):** Czy unika singletona `FilterFactory`, zahardkodowanych map string->parametry albo nadmiarowego wzorca Builder/Registry tam, gdzie wystarczy prosta kolekcja/pipeline z `add<FilterT>(args...)` lub `emplace`?
3. **Obsługa parametrów:** Czy filtry z parametrami (`BrightnessFilter(10)`, `ContrastFilter(1.5)`) i bez parametrów (`SepiaFilter`) dadzą się składać równie prosto?
4. **Poprawne przekazywanie `ImageBuffer`:** Sekwencyjne `current = filter->apply(current)` (lub `std::move` zwracanego `ImageBuffer`), brak mutacji oryginału, poprawne zachowanie przy pustym pipeline.
5. **Kompatybilność z `Filter.hpp`:** Używa istniejącego `Filter::apply` i `Filter::name()`, nie wymyśla nieistniejących metod w `ImageBuffer`.
