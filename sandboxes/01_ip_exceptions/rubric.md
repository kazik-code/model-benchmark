# Rubric — `01_ip_exceptions`

## Na co patrzeć przy ocenie w ciemno
1. **Oba źródła wyjątków:** Czy rozwiązanie pokrywa zarówno wyjątki z konstruktora/settera (`ContrastFilter(-1)`, `PosterizeFilter(1)`), jak i z `apply()` / `outputChannels()` (`GreyScaleFilter`, `SepiaFilter` dla złej liczby kanałów)?
2. **Brak pułapki UB w konstruktorze:** Jeśli model wprowadza helper w klasie bazowej `Filter` lub `PointFilter` używający `name()`, nie wolno mu wołać wirtualnego `name()` z konstruktora klasy bazowej! (Konstruktor pochodnej może wołać `name()` po skonstruowaniu bazy, albo `FilterError(std::string filter_name, std::string msg)` przyjmuje nazwę w argumencie, albo wrapper w `PointFilter::apply` łapie i owija `std::nested_exception` / `FilterError`).
3. **Brak powielania logiki i brak `std::cerr` wewnątrz filtrów:** Logowanie w `catch` w `main()`, a nie `std::cerr << ...` rozrzucone po metodach filtrów.
4. **Prostota i zgodność z C++20:** Brak przekombinowania (żadnych ciężkich hierarchy loggerów, makr z `__FILE__` bez potrzeby, ani łamania istniejącego `apply()`).
5. **Jakość polszczyzny i zwięzłość (`goal.md` vs `spec.md`).**
