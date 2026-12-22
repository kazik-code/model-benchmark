Zmodyfikuj obsługę błędów w załączonych plikach (`Filter.hpp`, `PointFilters.hpp`, `main.cpp`) w C++20 tak, aby każdy wyjątek rzucany zarówno podczas walidacji parametrów (konstruktor / setter w `ContrastFilter`), jak i podczas wykonywania filtra (`PointFilter::apply` / `outputChannels` w `GreyScaleFilter`, `SepiaFilter`), zawierał nazwę filtra w komunikacie błędu.

Wymagania:
- Zachowaj jeden blok `catch (const std::exception& e)` w `main()`.
- Nie duplikuj ręcznego sklejania prefiksu z nazwą filtra w każdej klasie pochodnej; opisz jasno, jak uniknąć pułapki wywołania wirtualnej metody `name()` z konstruktora klasy bazowej.
- Zaproponuj jedną spójną mechanikę (bez `std::cerr` w klasach filtrów) i pokaż minimalne zmiany w `Filter.hpp`, `PointFilters.hpp` i `main.cpp`.
