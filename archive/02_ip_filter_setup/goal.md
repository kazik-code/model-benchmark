W `main.cpp` wszystkie filtry są teraz tworzone ręcznie jako osobne zmienne lokalne i wywoływane po kolei. Chcę to uporządkować tak, żeby:
- móc trzymać różne filtry razem w jednej strukturze (część z nich ma parametry jak `ContrastFilter` czy `BrightnessFilter`, a część nie jak `SepiaFilter`),
- odpalać je w pętli albo składać kolejność wykonywania w trakcie działania programu,
- łatwo dopisywać kolejne filtry w przyszłości bez ciągłego przebudowywania `main.cpp`.

Jak najlepiej to zorganizować w tym kodzie?
