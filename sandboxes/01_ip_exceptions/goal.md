Gdy uruchamiam program, dostaję na wyjściu:

```text
Image loaded successfully!
Width: 640, Height: 426, Channels: 3
Error: Factor must be greater than zero
```

W `main()` tworzę i uruchamiam kilka różnych filtrów, a jeden `catch` na końcu łapie wszystkie wyjątki. W obecnej postaci w ogóle nie wiadomo, który konkretnie filtr rzucił błąd — czy to problem w konstruktorze, czy podczas `apply()`.

Jak zaprojektować to najczyściej i bez powielania kodu w każdej klasie, żeby w `catch` zawsze było jasno widać, który filtr zawiódł?
