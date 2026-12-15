Zmodyfikuj obsługę błędów w załączonych plikach (`Filter.hpp`, `PointFilters.hpp`, `main.cpp`) w C++20 tak, aby każdy wyjątek rzucany zarówno podczas walidacji parametrów (konstruktor / setter, np. `ContrastFilter`, `PosterizeFilter`), jak i podczas wykonywania filtra (`PointFilter::apply` / `outputChannels`, np. `GreyScaleFilter`, `SepiaFilter`), zawierał nazwę filtra w komunikacie błędu.

Wymagania:
- Zachowaj jeden blok `catch (const std::exception& e)` w `main()`.
- Nie duplikuj ręcznego sklejania prefiksu z nazwą filtra w każdej klasie pochodnej, jeśli da się to scentralizować (lub opisz dokładnie, jak uniknąć pułapki wywołania metody wirtualnej `name()` z konstruktora klasy bazowej).
- Zaproponuj jedną spójną mechanikę (np. własny typ wyjątku lub pomocniczą metodę/konwencję) i pokaż minimalny diff / fragmenty zmian w `Filter.hpp`, `PointFilters.hpp` i `main.cpp`.
