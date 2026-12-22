# Sandbox & Evaluation Plan

Plan uzgodniony na podstawie rzeczywistego stylu pracy i ograniczeń sprzętowych (**Apple M4, 16 GB RAM, LM Studio**).

## 1. Założenia globalne i limity
- **Pre-flight (przed odejściem użytkownika od komputera):**
  1. Na samym początku wypisz pełną listę wszystkich uprawnień / komend poza sandboxem, których będziesz potrzebować (`lms`, połączenia z `127.0.0.1:1234`, `caffeinate -i`, ew. inne) i **uzgodnij je wszystkie od razu**.
  2. Uruchom `caffeinate -i` jako proces w tle (demon), aby Mac nie uśpił się w trakcie pętli.
  3. Zrób krótki test dostępu (np. `lms ls` / `lms ps` / HTTP check LM Studio) i potwierdź użytkownikowi jednym komunikatem, że **nie będziesz już o nic więcej prosić** i może spokojnie wyjść.
  4. **Zakaz nieprzewidzianych uprawnień po starcie:** nie wywołuj w trakcie pętli żadnych akcji wymagających nowych/nieuzgodnionych przyzwoleń (np. instalacje, `sudo`, dostęp do nieuzgodnionych katalogów). Jeśli coś takiego by się pojawiło, pomiń krok i odnotuj w raporcie.
- **Rozmiar promptu wejściowego:** max **1500–2000 tokenów** na sandbox (bezpiecznie mieści się w codziennej pracy i zostawia duży zapas na `<think>` oraz odpowiedź).
- **Limity podczas benchmarku — maksymalnie liberalne:** nie zabijać modeli sztucznie przed końcem pracy (wyższy timeout, np. **600 s** na odpowiedź, bo samo myślenie może zająć >3 min; `CTX` / `MAX_TOKENS` tak wysokie, jak pozwala dany model i 16 GB RAM bez OOM).
- **Diagnostyka:** logować rzeczywisty `context_length` modelu z LM Studio oraz wyraźnie oznaczać `status=length`, `answer_tokens=0` (np. `bonsai-27b-mlx`), `timeout` i narzut `<think>`.
- **Praca w pętli:** modele w LM Studio uruchamiać **sekwencyjnie** (`unload_all()` przed każdym kolejnym modelem).

## 2. Docelowa lista sandboxów (8)

| # | Nazwa | Kategoria | Warianty | Zakres |
| :- | :--- | :--- | :--- | :--- |
| 1 | `cpp_debug` | Debug (C++) | `goal` + `spec` | Odchudzony `03_ip_compile_error` — `std::span<uint8_t>` vs `std::span<const uint8_t>` + `apply_clamp`, bez `const_cast`. |
| 2 | `cpp_direction` | Kierunek (C++) | `goal` + `spec` | Odchudzony `01_ip_exceptions` — czysta obsługa wyjątków/diagnostyki w hierarchii filtrów bez UB i `std::cerr` w klasach. |
| 3 | `stm32_debug` | Debug (STM32L412) | `goal` + `spec` | Odchudzony `06_emb_stm32_adc_regs` — krótki snippet ADC z klasycznymi bugami (`APB2ENR` zamiast `AHB2ENR`, `GPIOA_ASCR`, `IN0` zamiast `IN5`, brak `DEEPPWD=0`) + minimalny wycinek RM0394. |
| 4 | `stm32_direction` | Kierunek (STM32L412) | `goal` + `spec` | Odchudzony `07_emb_stm32_adc_driver` — plan prostego bare-metal drivera ADC (`CKMODE` vs `ADCSEL` bez nieistniejącego `PLLSAI1`, kalibracja, API). |
| 5 | `esp_architecture` | Kierunek (ESP-IDF) | `goal` + `spec` | Nowy — organizacja kodu/komponentów w ESP-IDF (`MINIMAL_BUILD`, `REQUIRES`, oddzielenie HID descriptor/sampling task od `app_main`, NimBLE pod ESP32-S3 bez Classic BT). |
| 6 | `daily_study_plan` | Codzienny (nauka) | `goal` | Nowy (w stylu `/kolokwium-plan`) — zestaw pytań/zagadnień → priorytetyzowany plan nauki (Pareto: kolejność, bloki, pułapki). |
| 7 | `daily_readme` | Codzienny (pisanie) | `goal` | Nowy — konkretne, techniczne README bez frazesów (*co program robi i jakich mechanizmów używa*, bez „projekt nauczył mnie…”). |
| 8 | `daily_email_lecturer` | Codzienny (komunikacja) | `goal` | Nowy — krótki, rzeczowy, kulturalny mail do prowadzącego na bazie surowych faktów/notatki. |

### Do usunięcia / archiwum
- `05_ip_explain_pl` — usunąć.
- `02_ip_filter_setup` — przenieść do archiwum / wyłączyć z głównego zestawu.
- `esp_hid_debug` — nie tworzyć.

## 3. Schemat oceny outputów

1. **Twarde metryki i surowe kary po fakcie (z `summary.csv`):**
   - Liberalnie zbieramy wynik, ale **surowo oceniamy** przepełnienie kontekstu (`status=length`), brak odpowiedzi (`answer_tokens=0`), `timeout` oraz zauważalnie długi czas myślenia / całkowity (próg referencyjny ~**180 s** i wysoki stosunek `think_tokens / answer_tokens`).
   - Zapisujemy: `status`, `ttft_s`, `total_s`, `tok_s`, `think_tokens`, `answer_tokens`, `think_ratio`.

2. **Ocena jakości treści (blind LLM-judge na `rubric.md`, skala 0–10):**
   - Każdy `rubric.md` ma 4–5 konkretnych punktów ocenianych jako `PASS (2)` / `PARTIAL (1)` / `FAIL (0)` + flagi krytyczne (`UB`, `const_cast`, `GPIOA_ASCR`, `APB2ENR`, `PLLSAI1`, Classic BT na S3, frazesy w README, halucynacja faktów w mailu).
   - **Debug:** czy znalazł wszystkie realne błędy, właściwą przyczynę i poprawną poprawkę.
   - **Kierunek:** jedna jasna rekomendacja, bez przekombinowania i zgodna z platformą.
   - **Codzienny:** konkretność, zwięzłość, trzymanie się faktów z inputu, naturalny polski.

3. **Sposób uruchomienia oceny:**
   - Agent może oceniać samodzielnie lub delegować per sandbox do subagentów — ma wybrać wariant optymalny pod kątem jakości, wydajności i zużycia tokenów.

## 4. Wymagany raport końcowy (`results/REPORT.md` + `eval.json`)
- **Lider dla każdego sandboxa** (ranking jakości każdego modelu osobno per sandbox, a nie jedna średnia).
- **Delta `spec - goal`** dla każdego sandboxa technicznego i modelu (ile realnie zyskuje model na precyzyjnym prompcie `spec`).
- **Sekcja kar / niezawodności:** które modele i gdzie przekroczyły kontekst, wygenerowały samo `<think>` lub myślały zauważalnie długo.
- **Praktyczny playbook:**
  - *Jakiego modelu używać do jakiego zastosowania?*
  - *Jak formować prompty* pod konkretny model i kategorię (kiedy wystarczy `goal`, a kiedy warto pisać `spec`).
