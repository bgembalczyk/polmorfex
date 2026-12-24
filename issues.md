# Otwarte sprawy

## Zadania refaktoryzacyjne (2026-12-21)

### REF-183 — ocena i grupowanie pól `InflectionalSegmentationOptions` i `InflectionalSegmentationResult`

- [x] Ocenić liczbę pól w `InflectionalSegmentationOptions` (16 pól) oraz
  `InflectionalSegmentationResult` (28 pól) w
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py` i
  rozważyć ich pogrupowanie w spójne podobiekty.

  Wykonano 2026-12-22: ocena wykonana — zdecydowano zachować płaską
  strukturę obu klas (bez pogrupowania w podobiekty i bez usuwania pól).
  Uzasadnienie: (1) wszystkie 16 pól opcji jest faktycznie czytanych —
  5 ścieżek ustawiają obaj konstruenci (CLI `cmd_segment_inflections`,
  runner `stage_tasks.py`), a 4 progi i 7 modułów czyta wnętrze etapu
  03d (`functions.py`, `dataclasses.py`), więc nie ma zbędnych pól;
  (2) pogrupowanie pól opcji w podobiekty złamałoby generyczną
  serializację `stage_parameters` (`pipeline/run_manifest/functions.py`),
  która zapisuje do `RUN_MANIFEST.yaml` płaskie pola-skalary —
  pogrupowanie wymagałoby zmian w generycznym kodzie manifestu i zmieniło
  format etapu 03d, tracąc porównywalność z ranami historycznymi;
  (3) wszystkie 28 pól wyniku jest czytanych przez CLI i testy, a wynik
  nie jest serializowany do manifestu — pogrupowanie dałoby wyłącznie
  pośredni dostęp bez korzyści, a klasę i tak przenosi `REF-223`.
  Decyzja była wiążąca dla `REF-188` i innych zadań odwołujących się do
  `REF-183` (uchylona 2026-12-23 dla klas wyniku). Bramki: `ruff check --fix`, `ruff format`,
  `mypy --strict src tests`, `pytest` — bez błędów (brak zmian w kodzie).

Aktualizacja 2026-12-23: użytkownik ponownie zgłosił, że 28 pól
`InflectionalSegmentationResult` to zdecydowanie za dużo. Wznawiamy
zadanie w zakresie klasy wyniku, uchylając wcześniejszą decyzję o jej
płaskiej strukturze. Ustalenie dotyczące opcji etapu pozostaje aktualne.

- [ ] Zmniejszyć liczbę bezpośrednich pól klasy
  `src/polmorfex/pipeline/inflectional_segmentation/inflectional_segmentation_result.py`
  poprzez pogrupowanie danych w spójne zamrożone podobiekty.
- Wybrana postać (użytkownik ponowił zgłoszenie 2026-12-23): klasa
  dziedziczy po `StageResult` (REF-258), a z 28 pól zostaje 6:

  | Pole | Typ i zawartość |
  | --- | --- |
  | `summary_path`, `elapsed_seconds` | z `StageResult` |
  | `tables` | `InflectionTables`: 8 tabel jako `OutputTable(path, rows)` |
  | `rows` | `InflectionRowCounts`: `citation`, `prefixed`, `separated`, `clitic`, `zero_ending` |
  | `morphs` | `InflectionMorphCounts`: `prefixes`, `separators`, `clitics`, `unique_stems`, `unique_endings` |
  | `linguistic` | `dict[str, int]`, bez zmian |

- Tabele w `InflectionTables`: `segmentations`, `proper_segmentations`,
  `propagated`, `adverbs`, `uninflected`, `non_alpha`, `alternations`
  i `removed_urls`. Dostęp np. `result.tables.adverbs.rows`.
- Wszystkie nowe typy to zamrożone klasy danych w osobnych modułach
  pakietu, a `OutputTable` w `pipeline/output_table.py`, bo użyje jej
  też etap 04 (REF-188). Tabele muszą być polami, a nie słownikiem ani krotką:
  `relocate` w `atomic_stage` zmienia ścieżki tylko w polach
  dataclassów, więc inne zostałyby w katalogu tymczasowym.
- `OutputTable` nie zawiera skrótu SHA-256, dlatego nie używać
  `TableInfo.from_file`, które ponownie czyta cały plik.
- `from_run` składa wynik z `OutputTables` i `BuildCounters`, ale nie
  przechowuje writerów. Zaktualizować ją, `cmd_segment_inflections`
  i `tests/test_inflectional_segmentation.py`. Komunikat CLI ma pozostać
  identyczny. Dodać asercję, że ścieżki wyniku wskazują katalog docelowy.
- REF-323 zmienia nazwę tej klasy na `InflectionalSegmentation`
  i przenosi ją do innego pliku; użyć nazw obowiązujących w chwili
  wykonania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_inflectional_segmentation.py`, `test_cli.py`,
  `test_run_manifest.py` i `test_golden.py`.

Analiza (stan `HEAD` po `cb726d8`):

- `InflectionalSegmentationOptions` (`dataclasses.py:839-857`, 16 pól)
  łączy trzy wyraźne grupy konfiguracji:
  1. ścieżki (5): `word_relations_dir`, `derivations_seg_dir`,
     `compounds_dir`, `output_dir`, `sources_dir`;
  2. progi lingwistyczne (4): `min_prefix_lemmas`, `min_clitic_lemmas`,
     `min_stem_length`, `min_adverb_stem_length`;
  3. moduły próbek (7): `segmentation_sample_modulus`,
     `proper_sample_modulus`, `propagated_sample_modulus`,
     `adverb_sample_modulus`, `uninflected_sample_modulus`,
     `alternation_sample_modulus`, `non_alpha_sample_modulus`.
- `InflectionalSegmentationResult` (`dataclasses.py:861-891`, 28 pól)
  łączy cztery grupy danych wynikowych:
  1. ścieżki wyjściowe (9): `segmentations_path` … `summary_path`;
  2. liczniki wierszy (12): `clean_rows` … `removed_url_rows`;
  3. rozkłady i liczby unikatów (6): `linguistic`, `prefixes`, `separators`,
     `clitics`, `unique_stems`, `unique_endings`;
  4. czas wykonania (1): `elapsed_seconds`.
- Zakres oceny i ewentualnej refaktoryzacji:
  1. Sprawdzić wszystkich konsumentów obu klas (`cli/`, `pipeline/runner/`,
     `pipeline/run_manifest/` — serializacja `stage_parameters`, oraz
     `tests/test_inflectional_segmentation.py` i pozostałe testy), które
     pola są faktycznie czytane poza etapem 03d.
  2. Rozstrzygnąć, czy pogrupować pola w małe zamrożone klasy danych (np.
     `Thresholds` / `SampleModuli` w opcjach oraz `OutputPaths` /
     `SegmentationCounts` lub `TableInfo` w wyniku), czy ograniczyć zmianę
     do uproszczenia konstruktora / usunięcia zbędnych pól wyniku.
  3. Uwaga na zgodność `RUN_MANIFEST.yaml`: zmiana struktury pól
     `InflectionalSegmentationOptions` wpływa na serializację parametrów
     etapu w `run_manifest` (`stage_parameters`); upewnić się, że format
     manifestu pozostaje czytelny i deterministyczny.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_inflectional_segmentation.py`, `tests/test_cli.py`,
  `tests/test_run_manifest.py`, `tests/test_golden.py`).

### REF-188 — ocena i grupowanie pól `MorphInventoryResult`

- [x] Ocenić liczbę pól w `MorphInventoryResult` (22 pola) w
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py` i rozważyć ich
  pogrupowanie w spójne podobiekty (analogicznie do `REF-183`).

Wykonano 2026-12-22: ocena wykonana — zdecydowano zachować płaską
strukturę klasy (bez pogrupowania w podobiekty i bez `TableInfo`).
Uzasadnienie: (1) wszystkie 22 pola są faktycznie czytane — CLI
(`cmd_morph_inventory` drukuje 14 pól, `cmd_run` czyta `elapsed_seconds`
i `summary_path` każdego etapu) oraz `tests/test_morph_inventory.py`
(9 ścieżek, `summary_path`, 3 liczniki słów), więc nie ma zbędnych pól;
(2) wynik nie jest serializowany — SUMMARY.yaml powstaje z `collector`
i `ctx.audit` (`functions.py`), a `asdict` obsługuje wyłącznie
`BenchmarkReport` — pogrupowanie dałoby wyłącznie pośredni dostęp bez
korzyści; (3) `TableInfo` nie pasuje: wynik nie niesie liczników
wierszy ani skrótów sha256 per tabela, a ich doliczenie oznaczałoby
hashowanie 9 tabel bez konsumenta; (4) `REF-88` jest wykonane —
fabryka `from_run` składa wszystkie 22 płaskie pola, a pogrupowanie
wymagałoby przepisać fabrykę i wszystkich konsumentów. Zgodnie z
wiążącą decyzją `REF-183` zachowano płaską strukturę; brak zmian w
kodzie. Bramki: `ruff check --fix`, `ruff format`,
`mypy --strict src tests`, `pytest` (449 passed) — bez błędów.

Aktualizacja 2026-12-23: użytkownik wznowił zadanie z takim samym
podziałem jak w `REF-183`. Decyzja o płaskiej strukturze z 2026-12-22
jest uchylona.

- [ ] Zmniejszyć liczbę bezpośrednich pól klasy
  `src/polmorfex/pipeline/morph_inventory/morph_inventory_result.py`
  z 22 do 5. Klasa ma dziedziczyć po `StageResult` (REF-258):

  | Pole | Typ i zawartość |
  | --- | --- |
  | `summary_path`, `elapsed_seconds` | z `StageResult` |
  | `tables` | `InventoryTables`: 9 tabel jako `OutputTable(path, rows)` |
  | `unique_words`, `dual_analysis_words` | `int`, bez zmian |

- Tabele w `InventoryTables`: `word_morphs`, `prefixes`, `suffixes`,
  `interfixes`, `separators`, `clitics`, `endings`, `stems`
  i `morph_roles`. Ich `rows` zastępują dotychczasowe liczniki, bo mają
  te same wartości: `word_rows` to wiersze `word_morphs`, liczby morfów
  to wiersze tabel ról, a `multi_role_morphs` to wiersze `morph_roles`.
- Użyć wspólnej klasy `OutputTable` z `REF-183`. Tabele muszą być polami
  zamrożonej klasy danych, a nie słownikiem, żeby `relocate`
  w `atomic_stage` poprawił ścieżki.
- Zaktualizować `from_run`, `cmd_morph_inventory`,
  `tests/test_morph_inventory.py` i `tests/test_helpers.py`. Komunikat
  CLI ma pozostać identyczny. Nie liczyć skrótów SHA-256 dla wyniku.
- REF-324 zmienia nazwę tej klasy na `MorphInventory` i przenosi ją do
  innego pliku; użyć nazw obowiązujących w chwili wykonania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_morph_inventory.py`, `test_cli.py` i `test_golden.py`.

Analiza (stan `HEAD` po `cb726d8`):

- Istniejące `REF-88` dotyczy wyłącznie dodania fabryki
  `MorphInventoryResult.from_run` z zachowaniem wszystkich 22 płaskich pól;
  nie obejmuje uproszczenia samej struktury klasy.
- `MorphInventoryResult` (`dataclasses.py:64-88`, 22 pola) łączy cztery
  wyraźne grupy danych:
  1. ścieżki wyjściowe (10): `word_morphs_path`, `prefixes_path`,
     `suffixes_path`, `interfixes_path`, `separators_path`, `clitics_path`,
     `endings_path`, `stems_path`, `morph_roles_path`, `summary_path`;
  2. liczniki słów (3): `word_rows`, `unique_words`, `dual_analysis_words`;
  3. liczniki morfów (8): `prefixes`, `suffixes`, `interfixes`,
     `separators`, `clitics`, `endings`, `stems`, `multi_role_morphs`;
  4. czas wykonania (1): `elapsed_seconds`.
- Zakres:
  1. Sprawdzić konsumentów (`cli/`, `pipeline/runner/`,
     `tests/test_morph_inventory.py`, `tests/test_public_projection.py`,
     `tests/test_manual_segmentations.py`), które pola są faktycznie czytane.
  2. Rozstrzygnąć pogrupowanie w zamrożone podobiekty (np. `OutputPaths` /
     `MorphCounts` / `WordCounts`) albo użycie istniejącego `TableInfo`,
     spójnie z decyzją dla `REF-183` (`InflectionalSegmentationResult`).
  3. Skoordynować kolejność z `REF-88` (`from_run`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_morph_inventory.py`, `tests/test_cli.py`,
  `tests/test_golden.py`).

### REF-223 — wydzielić klasy z metodami z 11 plików `dataclasses.py` / `data_classes.py` do osobnych modułów

- [x] Wydzielić wskazane klasy (wszystkie klasy z metodami, po jednej
  klasie na plik `snake_case.py` w ramach tego samego pakietu, z zachowaniem
  re-eksportów w `__init__.py` i zaktualizowaniem importów) z poniższych
  11 plików:
  - `src/polmorfex/pipeline/words/dataclasses.py` → `MergedWords`
  - `src/polmorfex/pipeline/word_relations/dataclasses.py` →
    `PairAccumulator`, `WordRelationsResult`, `RunSummary`
  - `src/polmorfex/pipeline/runner/dataclasses.py` → `PipelineResult`
  - `src/polmorfex/pipeline/relation_tables/data_classes.py` →
    `WrittenRelationTables`, `PairAnnotations`
  - `src/polmorfex/pipeline/relation_partition/dataclasses.py` →
    `PartitionedRelations`, `QualifiedSplit`
  - `src/polmorfex/pipeline/morph_stats/dataclasses.py` → `BaseMorphStats`,
    `CliticStats`, `EndingStats`, `InterfixStats`, `PrefixStats`,
    `RecordContext`, `SeparatorStats`, `StemStats`, `SuffixStats`,
    `WordRecord`, `RoleStats`, `CoverageCounters`
  - `src/polmorfex/pipeline/morph_inventory/dataclasses.py` → `StreamAudit`
  - `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py` →
    `BuildCounters`, `InflectionInputs`, `OutputTables`,
    `ProcessingContext`, `InflectionalSegmentationResult`
  - `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py` →
    `Pair`, `CutSets`, `SortedOutputs`, `SortContext`, `DeferredSummaries`,
    `SegmentationCounts`, `SegmentationContext`,
    `DerivationalSegmentationResult`
  - `src/polmorfex/pipeline/compound_detection/dataclasses.py` →
    `Boundaries`, `BoundaryAcc`, `ChainConfig`, `CompoundDetectionResult`,
    `WordIndex`, `CompoundPaths`, `MorphologyData`, `CompoundRows`
  - `src/polmorfex/sources/dataclasses.py` → `SourceFile`, `SourceManifest`

Analiza (stan `HEAD` `4e2140d`):

- Wspólna reguła: w każdym z 11 plików wskazano dokładnie wszystkie klasy
  posiadające metody (`>= 1` metody), pozostawiając w `dataclasses.py`
  wyłącznie czyste rekordy danych (DTO bez metod) oraz, w przypadku
  `compound_detection`, funkcję `build_chain_configs` zgodnie z
  aktualizacją z 2026-12-22. Łącznie **43 klasy** do wydzielenia:

| Plik źródłowy | Wydzielane klasy | Pozostaje w `dataclasses.py` | Uwagi |
| --- | --- | --- | --- |
| `pipeline/words/dataclasses.py` | `MergedWords` | `WordsOptions`, `WordsResult` | — |
| `pipeline/word_relations/dataclasses.py` | `PairAccumulator`, `WordRelationsResult`, `RunSummary` | `WordRelationsOptions`, `UnifiedWorkerChunk` | Powiązane z `REF-210`. |
| `pipeline/runner/dataclasses.py` | `PipelineResult` | `PipelineOptions` | Powiązane z `REF-203` (przeniesienie `StageSpec`). |
| `pipeline/relation_tables/data_classes.py` | `WrittenRelationTables`, `PairAnnotations` | *(pusty)* | Po wydzieleniu usunąć `data_classes.py`. Powiązane z `REF-198` i `REF-199`. |
| `pipeline/relation_partition/dataclasses.py` | `PartitionedRelations`, `QualifiedSplit` | *(pusty)* | Przenieść też pomocniczą `qualifier_bucket` (do `qualified_split.py` lub `functions.py`) i usunąć `dataclasses.py`. Powiązane z `REF-196`. |
| `pipeline/morph_stats/dataclasses.py` | 12 klas (`BaseMorphStats`, `CliticStats`, `EndingStats`, `InterfixStats`, `PrefixStats`, `RecordContext`, `SeparatorStats`, `StemStats`, `SuffixStats`, `WordRecord`, `RoleStats`, `CoverageCounters`) | `MorphPiece`, `WrittenMorphTables` (`DerivPosIndex`, `DerivationalSplits` i `TypedSpan` wydziela `REF-233`) | 7 klas `*_stats.py` dziedziczy z `BaseMorphStats` (brak cykli po wydzieleniu `base_morph_stats.py`). |
| `pipeline/morph_inventory/dataclasses.py` | `StreamAudit` | `MorphInventoryOptions` (pozostałe trzy klasy wydziela `REF-232`) | Powiązane z `REF-188` i `REF-33` (`EXAMPLE_LIMIT`). |
| `pipeline/inflectional_segmentation/dataclasses.py` | `BuildCounters`, `InflectionInputs`, `OutputTables`, `ProcessingContext`, `InflectionalSegmentationResult` | `InflectionRules`, `PairClassification`, `IdentityClassification`, `InflectionalSegmentationOptions` | Powiązane z `REF-182` i `REF-183`. |
| `pipeline/derivational_segmentation/dataclasses.py` | `Pair`, `CutSets`, `SortedOutputs`, `SortContext`, `DeferredSummaries`, `SegmentationCounts`, `SegmentationContext`, `DerivationalSegmentationResult` | `DerivationalSegmentationOptions` | — |
| `pipeline/compound_detection/dataclasses.py` | `Boundaries`, `BoundaryAcc`, `ChainConfig`, `CompoundDetectionResult`, `WordIndex`, `CompoundPaths`, `MorphologyData`, `CompoundRows` | `CompoundDetectionOptions`, `build_chain_configs` | Zgodnie z aktualizacją z 2026-12-22 pozostawić `build_chain_configs` w `dataclasses.py`, importując `ChainConfig` z nowego modułu. `pick_longer` osobno w `REF-180`, alias `Chain` w `REF-229`. |
| `sources/dataclasses.py` | `SourceFile`, `SourceManifest` | `SyncResult` | Przenieść `_parse_optional_metadata` do `source_file.py`; zachować brak cykli z `sources/manifest.py` i `sources/download.py`. |

- Związek z innymi zadaniami:
  - Wykonywać spójnie z `REF-179` (schemat zależności modułów), `REF-180`,
    `REF-182`, `REF-183`, `REF-188`, `REF-196`, `REF-198`, `REF-199`,
    `REF-203`, `REF-210`.
  - Sprawdzić `CODE_GROUPS` w `pipeline/run_manifest/constants.py` —
    wszystkie 10 pakietów `pipeline/` są już katalogami (hashowanymi
    rekurencyjnie), więc nowe pliki wewnątrz pakietów zostaną objęte
    automatycznie.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` oraz sprawdzenie braku importów cyklicznych.

Zadania z audytu A1 (wyjątki `noqa`/`type: ignore`, 2026-12-23).

### REF-239 — usunąć `noqa: PLC0415` z `processing_context.py`

- [x] Usunąć 7 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/inflectional_segmentation/processing_context.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
  - Wykonane (2026-12-23): przeniesienie importów na poziom modułu
    powoduje import cykliczny (`functions.py` importuje
    `ProcessingContext` z tego modułu na poziomie modułu, linia 92),
    więc zgodnie z regułami zadania cykl nie jest obchodzony:
    pozostawiono 7 lokalnych importów z `noqa: PLC0415` (w metodach
    `build`, `process_all`, `write_propagated`, `record_segmentation`,
    `process_pair`, `process_uninflected_identities`,
    `build_summary`; łącznie nazwy: `build_adj_stem_map`,
    `build_inflection_typed_row`, `classify_identity`, `classify_pair`,
    `description`, `discover_inflection_rules`, `iter_sorted_pairs`,
    `load_base_cuts`, `load_lemma_spans`, `render_propagated`,
    `rules_from_context`) i doprecyzowano komentarz nad każdym, że
    cykl tworzy `functions.py`. Bramki: ruff, mypy --strict, pytest
    (534 passed).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Zadania z audytu A2 (klasy i dziedziczenie, 2026-12-23). Audyt AST znalazł 239 klas; pary o dużym wspólnym zestawie pól bez wspólnej bazy to głównie `*Options`/`*Result` etapów i dwa writery plWordNet. Pozostałe pary (`RoleStats`/`MorphInventoryResult`, `Boundaries`/`BoundaryAcc`, `DeferredFormRow`/`FormHeaderRow`, `WordRecord`/`TypedSegmentRow`) mają podobne nazwy pól, ale inne znaczenie lub zmienność (frozen/mutable), więc dziedziczenie byłoby sztuczne.

### REF-258 — klasa bazowa `StageResult` dla wyników etapów (`summary_path`, `elapsed_seconds`)

- [x] Wyniki etapów powtarzają pola `summary_path: Path` i
  `elapsed_seconds: float` (oraz `sources`, `records` w trzech z nich):
  `RawSourcesResult`, `SourceWordsResult`, `ParsedSourcesResult`,
  `WordsResult`, `BaseLemmasResult`, `WordRelationsResult`,
  `DerivationalSegmentationResult`, `CompoundDetectionResult`
  (`pipeline/*/dataclasses.py` i moduły jednoklasowe).
- Wprowadzić `StageResult` (`@dataclass(frozen=True, slots=True)`) z polami
  `summary_path` i `elapsed_seconds` w nowym module
  `src/polmorfex/pipeline/stage_result.py` oraz pochodną `SourceTableResult`
  z `sources` i `records` (dla `RawSourcesResult`, `SourceWordsResult`,
  `ParsedSourcesResult`) w `source_table_result.py`.
- Klasy mają dziedziczyć po bazie i zachować pozostałe pola. Uwaga: pola
  bazowe zaczynają listę pól, więc sprawdzić wszystkie konstrukcje
  (`grep -rn "Result(" src tests`) — mają być nazwane (słowami kluczowymi);
  pozycyjne przerobić.
- Kolejność pól w `dataclass` z domyślnymi wartościami: jeśli pochodna ma
  pole z wartością domyślną (np. `deferred: int = 0`), pola bez wartości
  domyślnej muszą być przed nim — ewentualnie `kw_only=True`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Zachować nazwy pól i wartości domyślne; jedna klasa — jeden moduł.

### REF-259 — klasa bazowa `StageOptions` dla opcji etapów (`sources_dir`, `workers`)

- [x] Opcje etapów powtarzają `sources_dir: Path` i
  `workers: int | None = None`, a część także `output_dir`: `RawSourcesOptions`,
  `SourceWordsOptions`, `ParsedSourcesOptions`, `WordsOptions`,
  `WordRelationsOptions`, `DerivationalSegmentationOptions`,
  `InflectionalSegmentationOptions`, `CompoundDetectionOptions`.
- Wprowadzić `StageOptions` (`@dataclass(frozen=True, slots=True,
  kw_only=True)`) z polami `sources_dir` (domyślnie `DEFAULT_SOURCES_DIR`) i
  `workers` w nowym module `src/polmorfex/pipeline/stage_options.py`; klasy
  opcji dziedziczą po nim i usuwają zduplikowane pola. `output_dir` ma
  różne wartości domyślne, więc zostaje w klasach.
- Konstrukcje opcji muszą pozostać poprawne: sprawdzić
  `grep -rn "Options(" src tests` (pozycyjne wywołania przerobić na nazwane).
  `kw_only=True` na bazie nie zmienia kolejności pól klas pochodnych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Zachować nazwy pól i wartości domyślne; jedna klasa — jeden moduł.

### REF-260 — klasa bazowa `RunOptions` dla `PipelineOptions` i `BenchmarkOptions`

- [x] `PipelineOptions` (`pipeline/runner/dataclasses.py`) i
  `BenchmarkOptions` (`pipeline/benchmark/dataclasses.py`) mają te same pola
  `sources_dir`, `downloads_dir`, `stages_dir`, `workers`, `source_ids`.
  Wydzielić `RunOptions` (nowy moduł `src/polmorfex/pipeline/run_options.py`,
  `@dataclass(frozen=True, slots=True, kw_only=True)`) i oprzeć na nim obie
  klasy, zachowując ich pola specyficzne (`from_stage`/`to_stage`,
  `start`/`end`) i wartości domyślne. Uwzględnić `StageOptions` z poprzedniego
  zadania (REF-259): `RunOptions` może po nim dziedziczyć, jeśli to
  wykonano; w przeciwnym razie zostawić niezależnie.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Zachować nazwy pól i wartości domyślne; jedna klasa — jeden moduł.

Zadania z audytu A3 (powtórzenia kodu, 2026-12-23). Dwa skrypty AST/okienkowe (hash znormalizowanych ciał funkcji od 3 linii, okna 6–8 linii w `src` i `tests`) wykazały niewiele powtórzeń po wcześniejszych refaktoryzacjach; poniżej wszystkie, które mają sens usunąć. Pominięte celowo: listy importów w `__init__.py` (fałszywe trafienia), trójwierszowe właściwości `active` w klasach czyszczących (różne dokumenty i stan, abstrakcja byłaby sztuczna), `__len__` w dwóch klasach rejestru, protokoły w `runner/protocols.py`.

### REF-267 — testy: jedna kopia `token_node`/`analysed` i `read_pair_table`/`segmentation_read_table`

- [x] `tests/test_token_rows.py` (zagnieżdżona funkcja `analysed`, ok. l. 225)
  powiela `token_node` z `tests/test_helpers.py` (l. ok. 1395): zastąpić
  `analysed(...)` wywołaniem `token_node(...)` z `tests.test_helpers`
  (sprawdzić, jak inne testy importują z `test_helpers`).
- [x] W `tests/test_helpers.py` `segmentation_read_table` (l. ok. 1270) i
  `read_pair_table` (l. ok. 1730) są identyczne: zostawić `read_pair_table`,
  zamienić wszystkie użycia `segmentation_read_table`
  (`grep -rn "segmentation_read_table" tests`) i usunąć definicję.
- [x] W `tests/test_singleton_lists.py` dwie zagnieżdżone funkcje
  `make_sense` (ok. l. 4103 i 4208) są identyczne: wynieść do jednej
  funkcji na poziomie modułu.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Nie zmieniać zachowania: te same wyniki, te same nazwy publiczne tam, gdzie są importowane z zewnątrz (zaktualizować importy, nie dodawać aliasów „na zapas”).

Zadania z audytu A4 (gotowe rozwiązania zamiast własnego kodu, 2026-12-23). Pełna analiza, mapa obszarów, rewizja dawnych decyzji i kolejność: `agents/wiki/audyt-gotowych-rozwiazan.md`. Użytkownik zezwolił agentowi na dodawanie zależności w zadaniach REF-269–273 (to cel tych zadań): wolno zmieniać sekcje zależności w `pyproject.toml` i `uv.lock` (`uv add`/`uv lock`) oraz dodać nowy plik konfiguracyjny narzędzia i nowy hook; nadal nie wolno luzować reguł ruff/mypy/pre-commit ani dodawać `noqa`. Wybory autonomiczne: `import-linter`, `hypothesis`, `defusedxml`, `msgspec`, `typer`.

### REF-271 — A4-4: `defusedxml` zamiast `xml.etree` — usunięcie `noqa: S314`

- [x] Zależność: użytkownik zezwolił na jej dodanie (cel zadania). ``uv add defusedxml` oraz `uv add --dev types-defusedxml`` (zmiana `pyproject.toml` i `uv.lock` tylko w sekcjach zależności; nie ruszać `[tool.*]`).
  Wybór: `defusedxml` (podmiana importu `xml.etree.ElementTree` na
  `defusedxml.ElementTree`, minimalna zmiana); `lxml` odrzucone (inne
  API, gorsze typowanie).
- [x] W 12 plikach używających `xml.etree` (siedem miejsc z
  `# noqa: S314`) parsować przez `defusedxml.ElementTree`
  (`iterparse`, `fromstring`, `parse`); typy `Element` można importować
  tylko pod `TYPE_CHECKING`. Usunąć wszystkie siedem `noqa: S314` (oraz
  powiązane `S405`/`S408`, jeśli występują).
- Warunek zakończenia: wyjście etapu identyczne bajt w bajt (skróty SHA-256 plików) z wyjściem sprzed zmiany na tym samym wejściu (zob. `agents/wiki/wydajnosc.md`, metoda pomiarów).
- Bramki: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`), `uv lock --check`. Nie zmieniać konfiguracji ruff/mypy ani nie luzować hooków (nowy hook wolno dodać), nie dodawać `noqa`, `type: ignore` ani `ignore_missing_imports`; dla bibliotek bez adnotacji dodać pakiet `types-*`.
- Wykonanie: parsowanie przez `defusedxml.ElementTree` w 5 plikach
  (`xml_export`, `ccpl/functions`, `ccpl/table/functions`,
  `korba/parsers`, `plwordnet/reader`); 7 × `noqa: S314` usunięto. Typy
  `Element`/`ParseError`/`TreeBuilder` zostają z `xml.etree`
  (defusedxml ich nie eksportuje); `fromstring` nie przyjmuje `parser`,
  więc `xml_export` używa `XMLParser.feed`/`close`.

### REF-273 — A4-6: `cyclopts` zamiast `argparse` w `cli/`

- [x] Zależność: użytkownik zezwolił na jej dodanie (cel zadania). ``uv add cyclopts`` (zmiana `pyproject.toml` i `uv.lock` tylko w sekcjach zależności; nie ruszać `[tool.*]`).
  Wybór: `cyclopts` (decyzja użytkownika 2026-12-23; `typer` odpadł, bo nie przyjmuje opcji w jednym obiekcie).
- [x] Przepisać `cli/` (973 linie) na `typer`; zachować nazwy
  podpoleceń, opcji, wartości domyślne i kody wyjścia; testy CLI bez
  zmian zachowania (dostosować tylko sposób wywołania, jeśli konieczne).
  Wejście `polmorfex = "polmorfex.cli:main"` w `pyproject.toml` ma dalej
  działać (tu wolno zmienić tylko jeśli konieczne, i tylko tę linię).
- Bramki: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`), `uv lock --check`. Nie zmieniać konfiguracji ruff/mypy ani nie luzować hooków (nowy hook wolno dodać), nie dodawać `noqa`, `type: ignore` ani `ignore_missing_imports`; dla bibliotek bez adnotacji dodać pakiet `types-*`.
- Historia: pierwsza próba na `typer` (łatka `agents/narzedzia/ref-273-typer.patch`) działała, ale 11 funkcji poleceń miało więcej niż 5 parametrów (`PLR0913`/`PLR0917`), a zadanie zabrania `noqa` i zmian konfiguracji. Użytkownik wybrał `cyclopts` (2026-12-23).
- Wykonanie (ręcznie, orkiestrator): `cli/options.py` — klasy danych opcji (`DataDirArgs`, `ConfigSelection`, `SourceSelection`, jedna klasa na etap) spłaszczane do flag przez `Parameter(name="*")`; `cli/commands.py` — każdy handler bierze 1–3 obiekty opcji; `cli/app.py` — tabela poleceń z aliasami `stage*` (nazwy opcji `--stage*-dir` zachowane); `cli/functions.py` — `main` (kod 2 dla błędów użycia, 1 dla błędów wykonania); usunięto `arguments.py`, `subcommands.py`, `types.py`. Walidacja `--workers >= 1` i wzajemne wykluczanie `--config`/`--all-sources` robi `cyclopts`; komunikaty błędów użycia mają teraz format `cyclopts` (testy dostosowane). Bez `noqa` i bez zmian `[tool.*]`; 557 testów, `mypy --strict`, `ruff`, `lint-imports` zielone.

### REF-274 — A4-7: pilot `doit` zamiast własnego `runner`/`run_manifest` (zadanie ręczne, poza kolejką Qwena)

- [ ] Na osobnej gałęzi `pilot-doit` odwzorować DAG etapów
  (`pipeline/runner/`, 655 linii) i walidację zależności po skrótach
  (`pipeline/run_manifest/`, 477 linii) jako `dodo.py` (`file_dep`,
  `targets`, `uptodate`, `calc_dep`), funkcje etapów jako akcje Pythona;
  porównać skróty wszystkich wyjść i czas pełnego przebiegu; wynik zapisać
  w `agents/wiki/audyt-gotowych-rozwiazan.md`. Nie zastępować
  produkcyjnego runnera przed decyzją użytkownika. Realizuje orkiestrator,
  nie agent Qwen (zbyt duża zmiana architektury).
- Warunek zakończenia: wyjście etapu identyczne bajt w bajt (skróty SHA-256 plików) z wyjściem sprzed zmiany na tym samym wejściu (zob. `agents/wiki/wydajnosc.md`, metoda pomiarów).
- Stan (2026-12-23): nie wykonano w ramach A4 — wymaga pełnego przebiegu potoku (godziny CPU) i osobnej decyzji; zostaje otwarte.

Zadania z audytu A5 (inspekcja kodu PyCharm 2026.3, 2026-12-23). Inspekcja uruchomiona offline (`inspect.sh`, profil ze wszystkimi inspekcjami Pythona, YAML, Markdown, JSON, RegExp i ogólnymi) na stanie `bede9db`; surowe wyniki JSON (bez szumu): `agents/narzedzia/pycharm-inspect/wyniki-bede9db.tar.gz`, procedura w `agents/wiki/narzedzia-i-jakosc.md` (numery linii poniżej pochodzą ze stanu `bede9db` i mogły się przesunąć, szukać po treści). Pominięte jako szum (nie są zadaniami): `IncorrectFormatting` (4076; formatowanie rządzi `ruff format`), `LongLine` (1268; limit IDE 120 wobec 79 w ruff, głównie `.tsv`/`.lock`), `PyCompatibility` (3822; IDE nie miało ustawionego poziomu języka 3.14 i uznało kod za 2.7), `PyPackageRequirements` (4; IDE nie rozpoznaje `graphlib`/`contextvars` i grupy `dependency-groups` z `hypothesis` — ustawienie IDE), `EmptyDirectory` i `ProblematicWhitespace` (pliki lokalne IDE/danych). Z pierwotnie pominiętych ostrzeżeń naprawialnych w repo powstały REF-289 (`PyPep8Naming`), REF-290 (`PyProtectedMember`), REF-291 (`RegExpAnonymousGroup`) i REF-292 (`GrazieStyle`). Ostrzeżenia, których nie da się usunąć bez konfliktu z bramkami projektu: formatowanie IDE w `.py` (3010) wobec `ruff format`, w `.pre-commit-config.yaml` (26; `[a, b]` bez spacji wymusza `yamllint`), w `pyproject.toml` (5; wyrównane komentarze) i w `.md` (1035; styl tabel IDE), `LongLine` w `.md` (209; `MD013: false` w `.markdownlint-cli2.yaml` to świadoma decyzja) — wymagają zmiany ustawień IDE (formatter Ruff, poziom języka 3.14), nie kodu. Zadania z duplikatów (REF-275..280) wolno wykonywać dopiero po REF-273.

### REF-275 — A5-1: duplikaty `form_cleanup.py` ↔ `form_headers.py` i wewnątrz `form_cleanup.py`

- [x] Inspekcja `DuplicatedCode` (rozpoznaje powielenia mimo zmiany nazw) wskazała pary: `pipeline/form_cleanup.py` l. 858–865 ↔ `pipeline/form_headers.py` l. 267–274; `form_cleanup.py` l. 884–894 ↔ `form_headers.py` l. 341–351; `form_cleanup.py` l. 1094–1103 ↔ `form_cleanup.py` l. 1222–1231.
- [x] Dla każdej pary: porównać oba fragmenty, wynieść wspólną funkcję (do istniejącego modułu `functions`/`constants` właściwego pakietu, bez cyklu importów — sprawdzić `uv run lint-imports`) i wywołać ją z obu miejsc. Jeśli fragmenty różnią się istotnie (inna reguła, tylko podobny kształt), zostawić i dopisać w `issues.md` jednozdaniowe uzasadnienie.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

- Wykonanie (ręcznie, orkiestrator; Qwen czytał kod 28 min bez edycji): `write_kept_forms` (para 1) i `merge_deferred_forms` z protokołem `FormItem` (para 2) w `form_cleanup.py`, używane także przez `form_headers.py`; para 3 — klasa bazowa `_ExceptionStreamRestorer` (`active`, `_take_exception`) dla obu restorerów. 543 testy, ruff, mypy, lint-imports zielone.

### REF-276 — A5-2: duplikaty w `plwordnet_cleanup.py`

- [x] Pary w `pipeline/plwordnet_cleanup.py`: l. 204–210 ↔ 435–441; 222–228 ↔ 456–462; 640–655 ↔ 757–772; 679–689 ↔ 802–812. Wygląda na dwie niemal identyczne ścieżki (np. dla dwóch rodzajów tabel).
- [x] Wynieść wspólne funkcje (jedna implementacja, dwa wywołania z parametrem różniącym ścieżki) albo uzasadnić pozostawienie. Pamiętać, że `plwordnet_cleanup.py` należy do etapu 00b; po zmianie uruchomić tylko testy tego etapu i `tests/test_golden.py`.

> Wykonano 2026-12-23 (commit w tym repo): usunięto duplikaty iteratorów
> `_iter_synset_relations`/`_iter_synset_examples` (teraz wywołania
> `_iter_keyed_relations`/`_iter_keyed_examples` z odpowiednimi kolumnami);
> wspólne pisanie tabel towarzyszących i metadane SUMMARY wyniesiono do
> `PlWordNetWriterBase` (`_stream_relations`, `_stream_examples`,
> `_companion_entries`, `open_sampled_tsv`, `PLWN_SOURCE`; nazwy plików i
> kolumn jako `ClassVar` w podklasach). Bramki: ruff, mypy --strict,
> lint-imports i `pytest` (543 testy) zielone; wynik działania bez zmian.

- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-277 — A5-3: duplikaty w `source_words/table_writers.py` (część 1)

- [x] Plik `pipeline/source_words/table_writers.py` ma ok. 2600 linii. Pary: l. 1129–1143 ↔ 1154–1168 oraz l. 1444–1459 ↔ 2578–2593.
- [x] Wynieść wspólne metody do klasy bazowej lub funkcji modułu; nie zmieniać nazw publicznych klas ani kolejności kolumn wyjściowych (`tests/test_golden.py`).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

> Wykonano 2026-12-23 (commit w tym repo): wspólne otwieranie/pobieranie
> pisarza tabeli towarzyszącej i wyliczanie klucza wiersza wyniesiono do
> `TableWriters._companion_writer` i `_companion_row_key` (dwa wywołania
> w `_write_companions`); wyliczanie kolumn widocznych dla filtrowania
> deduplikacji do `_dedup_available_cols` (wywołania z
> `_deduplicate_lists` i `_apply_collection_metadata`). Bramki: ruff,
> mypy --strict, lint-imports i `pytest` (557 testów) zielone; nazwy
> klas i kolejność kolumn bez zmian.

### REF-278 — A5-4: duplikaty w `source_words/table_writers.py` (część 2)

- [x] Pary: l. 1575–1598 ↔ 1854–1877 (ok. 850 znaków) oraz trójka l. 1621–1631 ↔ 1677–1689 ↔ 1807–1817.
- [x] Wynieść wspólne fragmenty; trójkę zastąpić jedną funkcją z trzema wywołaniami. Wykonać po REF-277 (ten sam plik).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie (ręcznie, orkiestrator; Qwen czytał kod 30 min bez edycji): `TableWriters._write_row` (zapis wiersza + próbka) zastępuje 15 powtórzeń `write_public(...)`, a `_sidecar_writer` (otwarcie raz writera pomocniczej tabeli części) 7 powtórzeń `if part not in ...: open_writer(...)` w `forms.source`/`forms.sense_index`, `related`, kolokacjach, etymologii PL i nagłówkach form. 557 testów (w tym golden), ruff, mypy, lint-imports zielone.

### REF-279 — A5-5: pozostałe duplikaty w `src/`

- [x] `pipeline/inflectional_segmentation/dataclasses.py` l. 71–87 ↔ `pipeline/word_relations/dataclasses.py` l. 24–40 (ok. 850 znaków): wspólna klasa bazowa lub mixin (patrz REF-258..260, tam już wspólne bazy opcji/wyników).
  - 2026-12-23 (REF-279a): pozostawiono bez zmian — pola mają różne nazwy (7 i 11 różnych `*_sample_modulus`), wspólny jest tylko kształt; wyniesienie do bazy wymagałoby identycznych nazw pól i pogorszyłoby czytelność.
- [x] `pipeline/morph_stats/morph_recorder.py` l. 100–107 ↔ 115–122; `pipeline/sense_id.py` l. 359–362 ↔ 421–424; `pipeline/word_relations/functions.py` l. 223–227 ↔ 549–553.
  - 2026-12-23 (REF-279b): `morph_recorder.py` — wyniesiono wspólne wyliczanie sąsiednich morfemów do `_neighbour_morphs` (interfix/separator); `sense_id.py` — fragment 4 linii pozostawiono, bo wyniesienie czterech heterogenicznych wartości do jednej funkcji zasłoniłoby ich znaczenie w sygnaturze zwrotu i pogorszyło czytelność wywołań.
  - 2026-12-23 (REF-279c): `word_relations/functions.py` — 5-liniowy fragment inicjalizacji akumulatorów (`dict[Pair, int]` ×4, `dict[Pair, str]` ×1) w `collect_inflections` i `merge_inflection_chunks` pozostawiono: wyniesienie do helpera zwracającego niejednorodną 5-tuple zasłoniłoby typy akumulatorów w obu miejscach, a pętle konsolidujące są strukturalnie różne (łączenie słowników po wyjściach równoległych vs. budowanie par ze spilli feather).
  - Ostatnia z tych par znika po REF-351 (usuwa martwe
    `collect_inflections`).
- [x] Wynieść wspólną funkcję albo uzasadnić pozostawienie (fragmenty ≤ 5 linii mogą zostać, jeśli wyniesienie pogorszy czytelność).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-280 — A5-6: duplikaty w testach

- [x] `tests/test_base_lemmas_and_relations.py` l. 631–658 ↔ 672–693 (dwa niemal identyczne testy) — sparametryzować przez `pytest.mark.parametrize`.
- [x] `tests/test_helpers.py` l. 1924–1938 ↔ `tests/test_token_rows.py` l. 198–212 (identyczny fragment, ok. 500 znaków) — jedna kopia w `tests/test_helpers.py`, import w drugim pliku (jak w REF-267).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

- Wykonanie (2026-12-23): krok a — duplikat eksportu NKJP1M usunięty, `tests/test_token_rows.py` używa helpera (commit `bfffd9c`); krok b — testów w `tests/test_base_lemmas_and_relations.py` nie łączono, ponieważ `test_partition_relations_defers_proper_names_and_drops_conflicts` i `test_partition_relations_resolves_participle_gerund_chains` sprawdzają odmienne reguły `partition_word_relations` (odroczenie nazw własnych i konflikty NKJP/PoliMorf vs rozstrzyganie łańcuchów `participle`/`gerund`), asertują różne pola wyniku i mają różne dane wejściowe, więc `parametrize` nie zniwelowałby realnej duplikacji. Bramki zielone: ruff, mypy --strict, lint-imports, pytest (557 testów).

### REF-281 — A5-7: typowany odczyt kolumn PyArrow zamiast `cast(...)` (129 miejsc)

- [x] Inspekcja pokazała 88 × `PyInvalidCast` (np. `cast("list[str]", column.to_pylist())` gdzie IDE widzi `list[dict[str, object] | None]`) i 41 × `PyUnnecessaryCast`. Największe skupiska: `pipeline/plwordnet_cleanup.py` (17+15), `typed_segments/functions.py` (15), `form_cleanup.py` (12+5), `words/functions.py` (7), `related_cleanup.py` (6+3), `relations/functions.py` (5), `pl_cleanup.py` (5+3), `form_headers.py` (5), `etymology_cleanup.py` (4+3), `inflected_cleanup.py` (3).
- [x] Znaleźć istniejący helper odczytu kolumn (`grep -rn "to_pylist" src | head`) i wprowadzić w `core/io` jedną typowaną funkcję (np. `column_values(table, name, kind)` zwracającą `list[str]`/`list[str | None]`/`list[int]` po walidacji), a następnie zastąpić nią `cast(...)` w wymienionych plikach.
- [x] Nadmiarowe `cast` (PyUnnecessaryCast) usuwać tylko, gdy `mypy --strict` pozostaje zielony (mypy bywa bardziej restrykcyjny niż IDE).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

- Wykonanie (2026-12-24): krok d — helpery `str_column`/`bool_column`/`int_column` z `polmorfex.core.io` (kroki a–c: `d6842de`, `08b6acb`, `bef85ca`) zastąpiły 50 wywołań `cast("list[str|bool|int]", ...to_pylist())` w 10 plikach: `form_cleanup.py` (12), `form_headers.py` (5), `related_cleanup.py` (6), `etymology_cleanup.py` (3), `inflected_cleanup.py` (1, wielolinijkowy), `sense_id.py` (2), `manual_segmentations/functions.py` (2), `word_relations/functions.py` (10), `word_extraction/raw_records.py` (1), `core/io/functions.py` (8). Zostawiono celowo casty spoza wzorca `to_pylist()`: `json.loads(...)` (np. `inflected_cleanup.py`, `etymology_cleanup.py`, `form_cleanup.py` — rzutowanie wyniku `Any`), dostęp do pól struktury/przesunięć (`.field(...)`, `.offsets` w `typed_segments/functions.py`, zgodnie z krokiem c), casty do `list[dict[str, str]]`, `list[object]`, `Mapping[...]`, `dict[str, Any]`, `YamlValue` oraz `frozenset(cast("list[str]", ...))` w `runner/functions.py`. Wpisów `PyUnnecessaryCast` nie usuwano — wszystkie dotyczą dokładnie tych kategorii castów, które pozostały; usunięcie ich osłabiłoby jawne dokumentowanie typów bez korzyści dla `mypy --strict`. Bramki zielone: ruff, ruff format, mypy --strict (443 plików), lint-imports, pytest (558 testów).

### REF-282 — A5-8: martwe odwołania i numeracja w dokumentacji

- [x] `README.md` l. 157 (`singleton_lists.py`), 275 (`parsed_parquet.py`), 282 (`word_extraction.py`) i `docs/00c-audyt.md` l. 160 (`kaikki_rich.py`): ścieżki do plików po refaktoryzacjach nie istnieją — poprawić na obecne ścieżki pakietów (`grep -rn` po nazwie, `git log --diff-filter=R`).
- [x] `issues.md` l. ok. 1187: lista numerowana zaczyna się od 83 zamiast 1 (MD029) — poprawić numerację lub zamienić na punkty.
- [x] `issues.md` (kilka miejsc: l. ok. 2507, 2551, 2578) i `ROADMAP.md` l. 80: tekst w nawiasach kwadratowych (`[s]`, `[dane]`, `[źródło]`) czytany jest jako etykieta odnośnika — zmienić na zwykły tekst/ucieczki.
- [x] `docs/00b-kolumny.md` l. ok. 738: blok JSON z więcej niż jedną wartością najwyższego poziomu — rozbić na osobne bloki lub zmienić język bloku.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

- Wykonanie (2026-12-24; krok a: commit `a97e801`, krok b: niniejszy commit):
  krok a — poprawiono martwe ścieżki w `README.md` (`singleton_lists/`,
  `parsed_parquet/`, `word_extraction/`) i `docs/00c-audyt.md` (`kaikki_rich/`)
  oraz zmieniono język bloku fragmentu JSON w `docs/00b-kolumny.md` z `json`
  na `text`. Krok b, punkt 1 — lista „zaczynająca się od 83" nie istnieje już
  w `issues.md` (grep po `83.` nie znajduje takiej listy; `markdownlint-cli2`
  z włączonym MD029 przechodzi), więc nie było czego naprawiać. Krok b, punkt
  2 — ucieczki nawiasów w nagłówkach tabel `issues.md` (`Czas \[s\]`,
  `Czas własny \[s\]`, `Skumulowany \[s\]` — 3 tabele) i w szablonie wiadomości
  w `ROADMAP.md` (`\[dane\]`, `\[źródło\]`); wyświetlany tekst się nie zmieniał.
  Bramki: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `lint-imports`, `pytest -q`, `markdownlint-cli2` — zielone.

### REF-283 — A5-9: argumenty domyślne (mutowalne i jawnie równe domyślnym)

- [x] `PyDefaultArgument` (4): `pipeline/inflected_cleanup.py` l. 127, 130, 142 i `pipeline/form_headers.py` l. 159 mają jako wartość domyślną słownik-stałą (`POS_HEAD_ARGS2_DEFAULTS`, `HEAD_ARGS2_OVERRIDES`, `VERB_ASPECT_TABLE_TAGS`). Zamienić stałe na niemutowalne (`types.MappingProxyType`, krotki) przy definicji w `constants.py` albo użyć wzorca `None` + wartość wewnątrz.
- [x] `PyArgumentEqualDefault` (28): usunąć jawnie podane argumenty równe wartościom domyślnym w `core/io/functions.py` (5), `readers/base/files.py` (3), `core/sampling.py` (2), `core/io/sampled_line_writer.py` (2), `sources/local_fetchers/http.py` (2), `source_modules/korba/parsers.py` (2), `pipeline/raw_sources/xml_export.py` (2) oraz po jednym w: `etymology_cleanup.py`, `plwordnet/reader.py`, `bucket_spill.py`, `run_manifest/functions.py`, `inflectional_segmentation/processing_context.py`, `typed_segments/typed_segments_writer.py`, `typed_segments/functions.py`, `obserwatorium_uw/fetcher.py`, `tests/test_local_fetchers.py`, `tests/test_run_manifest.py`. Zachować argument, jeśli jawna wartość dokumentuje intencję (np. `strict=False` w `batched`) — wtedy pominąć i nie zmieniać.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie: kroki a (commit `2eb850d`) i b (commit `3646202`) pokryły 22 z 32 miejsc; krok c usunął jawną wartość domyślną w 8 pozostałych: `.encode("utf-8")`/`.decode("utf-8")` (`bucket_spill.py`, `run_manifest/functions.py`, `typed_segments/functions.py`, `typed_segments_writer.py`, `tests/test_local_fetchers.py`; domyślny encoding `str.encode`/`bytes.decode` to UTF-8), `convert_charrefs=True` w `super().__init__()` HTMLParser (`etymology_cleanup.py`, `obserwatorium_uw/fetcher.py`; domyślne od Pythona 3.5) oraz `"rb"` w `gzip.open` (`plwordnet/reader.py`; domyślny tryb). Zostawiono 2 z intencją dokumentującą jawność: `is_proper=False` w `processing_context.py` (bezpośredni kontrast z `is_proper=True` dla proper-citation poniżej) i `check=False` w `tests/test_run_manifest.py` (test celowo aserkuje niezerowy `returncode`). Bramki po kroku c: `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `lint-imports` i `pytest -q` (558 passed) — zielone.

### REF-284 — A5-10: drobne czyszczenie (metody statyczne, nieużywane parametry, nawiasy, redeklaracje)

- [x] `PyMethodMayBeStatic` (5): `table_writers.py` `_split_deferral` (l. ok. 595) i `_dict_key` (l. ok. 1475), `related_cleanup.py` `_row_sense_index` (l. ok. 284), `relation_tables/writer.py` `queued_inflections` (l. ok. 120) i `conflict_file` (l. ok. 148): jeśli metoda nie używa `self` i nie jest przesłaniana — `@staticmethod` (lub funkcja modułu); jeśli nadpisują ją podklasy lub jest częścią interfejsu — pominąć.
- [x] `PyUnusedParameter` (2): `tests/test_sources.py` l. 312 (`url`) i 334 (`request`) — usunąć parametr lub zmienić nazwę na `_url`/`_request`, jeśli podpis narzuca wywołujący.
- [x] `PyRedeclaration` (1): `tests/test_helpers.py` l. ok. 668 — `SOURCES_DIR` zdefiniowane dwukrotnie; usunąć pierwszą definicję.
- [x] `PyRedundantParentheses` (7): `parsed_parquet/reading.py` l. 74, `table_writers.py` l. 1480–1481, `relation_partition/partitioned_relations.py` l. 109, `readers/lexical/functions.py` l. 98, `morph_inventory/upstream_context.py` l. 158, `sense_id.py` l. 226 — usunąć zbędne nawiasy, o ile `ruff format` tego nie cofa.
- Wykonanie (2026-12-24, REF-284b): krok a — wszystkie 5 metod miało już
  `@staticmethod` w kodzie (tylko odhaczone); krok b — w
  `tests/test_sources.py` parametry `fake_download`/`fake_urlopen`
  przemianowane na `_url`/`_request` (podpisy narzuca wywołujący), w
  `tests/test_helpers.py` usunięto pierwszą, nieużywaną parę
  `REPO_ROOT`/`SOURCES_DIR` (druga definicja zostaje), w 7 miejscach
  usunięto zbędne nawiasy (`upstream_context.py`, `parsed_parquet/reading.py`,
  `partitioned_relations.py`, `sense_id.py`, `table_writers.py` ×2,
  `readers/lexical/functions.py` — `yield *pair, relation`); `ruff format`
  niczego nie cofnął, wynik programu bez zmian. Bramki zielone: ruff,
  mypy --strict, lint-imports, pytest (558 passed).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-285 — A5-11: ujednolicenie nazw (zasłanianie) i dokumentacja funkcji zagnieżdżonych

- [x] `PyShadowingNames` (41, w tym 32 w `tests/test_helpers.py`): zmienić nazwy parametrów/zmiennych lokalnych, które przesłaniają nazwy z zakresu zewnętrznego (np. `row`, `record`, `sources`, `manifest`); w `src/`: `etymology_cleanup.py` (`node`), `manual_segmentations/functions.py` (`item`), `core/io/utils.py` (`roots`), `obserwatorium_uw/fetcher.py` (`batch`, `msg`), `morph_inventory/upstream_context.py`, `compound_detection/chain_config.py`. Nazwy fixture'ów pytest zachować (pytest wstrzykuje po nazwie) — wtedy przemianować zmienną wewnętrzną, nie parametr.
- [x] `PyMissingOrEmptyDocstring` (31): dodać jednozdaniowe docstringi (po angielsku, ≤ 72 znaki w linii) do zagnieżdżonych funkcji i metod bez opisu: `nested_columns.py` (3), `core/io/decorators.py` (2), `etymology_cleanup.py`, `source_words/reshape.py`, `inflectional_segmentation/output_tables.py`, `obserwatorium_uw/fetcher.py`, `core/io/functions.py`, `core/io/sampled_tsv_writer.py`, `readers/base/functions.py`, `compound_detection/chain_config.py` oraz testy (`test_local_fetchers.py` 4, `test_sources.py` 4, `test_run_manifest.py` 2, `test_helpers.py` 2, `test_base_lemmas_and_relations.py` 2, `test_singleton_lists.py` 2, `test_ccpl_cleanup.py`, `test_words.py`). Nie dodawać docstringów do metod z `@override` (dziedziczą opis).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie (krok REF-285e, 2026-12-24): dodano 18 jednozdaniowych docstringów (ang., tryb rozkazujący, ≤ 72 znaki) do pozostałych zagnieżdżonych funkcji w testach: `test_base_lemmas_and_relations.py` (2), `test_ccpl_cleanup.py` (1), `test_helpers.py` (2), `test_local_fetchers.py` (4), `test_run_manifest.py` (2), `test_singleton_lists.py` (2), `test_sources.py` (4), `test_words.py` (1). W `test_singleton_lists.py` helper `us_rec` (czysta funkcja bez zamykania zmiennych) przeniesiono z zagnieżdżenia na poziom modułu obok `make_sense` — dodany docstring podbił liczbę instrukcji w dużym teście powyżej limitu `PLR0915` (51 > 50); przeniesienie przywraca limit bez zmiany zachowania. Nie dodano docstringów do metod z `@override`, bez `noqa`/`type: ignore`/zmian konfiguracji. Bramki zielone: ruff check, ruff format, mypy --strict (443 pliki), lint-imports (2 umowy), pytest (558 passed).

### REF-286 — A5-12: konwersja `str()` na typie `object` i wyrażenia regularne

- [x] `PyStringConversionWithoutDunderMethod` (15): `str(x)` na wartości typu `object` w `related_cleanup.py` (4), `ccpl_cleanup.py` (3), `parsed_sources/functions.py` (2), `lifted_tables/functions.py`, `sources/source_file.py`, `words/merged_words.py`, `text_cleanup.py`, `sample_words.py`, `form_cleanup.py`. Zawęzić typ (np. `str | int`) albo użyć `isinstance` — tak, by `str()` dostawało typ ze znaczącą reprezentacją.
- [x] `RegExpEscapedMetaCharacter` (21): zbędne ucieczki wewnątrz klas znaków (`[\.]` → `[.]`) m.in. w `core/filters/constants.py` (l. 6, 7, 15, 18), `readers/base/constants.py` l. 44, `readers/lexical/constants.py` l. 110, `readers/base/functions.py` l. 58, `readers/texts/constants.py` l. 6, `pipeline/pl_cleanup.py` l. 38, 40, `etymology_cleanup.py` l. 92; `RegExpUnnecessaryNonCapturingGroup` (1): `core/filters/constants.py` l. 15 `(?:missing_value)`. Zmieniać tylko tam, gdzie wyrażenie zachowuje to samo dopasowanie — dla każdego dopisać test z kilkoma przykładami przed zmianą.
- [x] `RegExpAnonymousGroup` (34): pominąć — grupy numerowane są używane po indeksie; zmiana na nazwane to osobne, opcjonalne zadanie.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie (2026-12-24): kroki a1..a5 poprawiły `str()` na wartościach `object` przez zawężenie typów, `isinstance` lub `repr` (commity 384bc8b, 28d6042, e98263f, fc9eb8b, 3b27660). Krok b (regularne wyrażenia) nie wymagał zmian w `src/`: grep `\[[^\]]*\\[.()*+?{}|$^][^\]]*\]` po `src/` nie zwraca dopasowań (brak zbędnych ukośników w klasach znaków — `RegExpEscapedMetaCharacter` był nieaktualny lub fałszywy alarm; ukośniki w `www\.`, `\.(?:pl|com)`, `\(wym`, `\*?`, `\w\*\w` są potrzebne), a wzorzec `(?:missing_value)` w ogóle nie istnieje (`grep -rn missing_value src` puste). `RegExpAnonymousGroup` pominięty zgodnie z wpisem. Bramki: ruff, mypy --strict, lint-imports, pytest zielone.

### REF-287 — A5-13: literówki i gramatyka z `Grazie` oraz adresy `http://`

- [x] `GrazieInspection` (24): przejrzeć wszystkie (np. brakujący rodzajnik w `core/source_flags/functions.py` l. 34, podwójna kropka w `pipeline/benchmark/functions.py` l. 81, `morph_inventory_result.py` l. 56, niesparowany apostrof w `inflectional_segmentation/__init__.py` l. 40, możliwa literówka w `tests/test_stage_contracts.py` l. 39) i poprawić tylko rzeczywiste błędy w komentarzach/docstringach. Uwagi o wielkich literach w nazwach typów plików („File types are usually capitalized”) pominąć.
- [x] `HttpUrlsUsage` (14): adresy `http://` w `data/sources/lexical/{ccpl,nkjp1m,unisegments_metamorphosis}/SOURCE.yaml` (l. 6, 7, 21, 23), `readers/lexical/constants.py` l. 121, `pipeline/lifted_tables/constants.py` l. 21, `pipeline/inflectional_segmentation/__init__.py` l. 37 oraz testy. Dla adresów źródeł sprawdzić `curl -sI https://…` (przekierowanie 2xx/3xx); jeśli HTTPS działa — zamienić; jeśli nie — zostawić i dopisać komentarz. Przestrzenie nazw XML (np. `http://www.tei-c.org/ns/1.0`) to identyfikatory, nie adresy — nie zmieniać. Jeśli adres wchodzi do `sha256` lub `SOURCE.yaml` weryfikowanej sumy — nie zmieniać bez ponownej weryfikacji pliku.
- Wykonanie (krok b, 2026-12-24): w `SOURCE.yaml` źródeł `ccpl`, `nkjp1m` i `unisegments_metamorphosis` zamieniono `http://` na `https://` w 6 miejscach (`hdl.handle.net/11321/637` ×2, `hdl.handle.net/11234/1-6130` ×2, `clip.ipipan.waw.pl/NationalCorpusOfPolish`, `nkjp.pl/settings/papers/NKJP_ksiazka.pdf`); wszystkie adresy działają po `curl -sI` (302/302/200/200), a pola `sha256` dotyczą innych, już bezpiecznych adresów URL pobierania plików. Pozostałe trafienia `HttpUrlsUsage` to przestrzenie nazw XML (`NKJP_NS`, `TEI_NS`, `xmlns=`, `{http://www.w3.org/...}`) i dane testowe (`http://example.org`, przykład w docstringu `inflectional_segmentation/__init__.py`) — nie zmieniono ich. Bramki (ruff, mypy, lint-imports) zielone, 558 testów przeszło.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-288 — A5-14: przegląd ostrzeżeń typów IDE (krokami a, b, c)

- [ ] `PyTypeChecker` (49), `PyUnresolvedReferences` (49), `PyCallingNonCallable` (2), `PyArgumentList` (5), `PyDataclass` (5). Wstępny przegląd próbek (`polish_wfn/functions.py` l. 165–169, `form_headers.py` l. 85–88, `table_writers.py` l. 2381, `parsed_sources/functions.py` l. 100, `runner/stage_tasks.py` l. 105–191 `functools.partial` wobec `StageTask`, `manual_segmentations/annotation.py` l. 100–112, `run_manifest/functions.py` l. 79, `core/io/utils.py`): to w większości zawężanie typów (walrus, `partial`, wartownik `None`) niewidoczne dla IDE, przy zielonym `mypy --strict`.
- [ ] Zadanie dzielone na kroki, bo wpisów jest ok. 110: `REF-288a` (`PyUnresolvedReferences`), `REF-288b` (`PyTypeChecker`), `REF-288c` (reszta, kończy zadanie). Listy wpisów: `agents/narzedzia/pycharm-inspect/ostrzezenia-*.txt` (wyciąg z `wyniki-bede9db.tar.gz`). Dla każdego wpisu: ocenić, czy to usterka (naprawić), czy ograniczenie IDE; jeśli kod da się prosto, bez zmiany zachowania, uczynić zrozumiałym dla IDE (zmienna lokalna po zawężeniu, jawna adnotacja, `isinstance` zamiast `cast`) — zrobić to; w przeciwnym razie nie zmieniać kodu i dopisać wpis do `agents/narzedzia/pycharm-inspect/falszywe-alarmy-typow.md` (plik:fragment — powód w jednym zdaniu). Prawdziwa usterka wymagająca większej zmiany: dopisać do wpisu notkę, orkiestrator założy osobne zadanie REF.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`, nie osłabiać typów (`Any`, `cast` tylko pod IDE); wynik działania programu nie może się zmienić.

### REF-289 — A5-15: bez aliasu `ET` dla `xml.etree.ElementTree` (`PyPep8Naming`, 12)

- [x] Inspekcja zgłasza `import xml.etree.ElementTree as ET` / `from xml.etree import ElementTree as ET` jako „CamelCase variable imported as constant” w 12 plikach: `pipeline/types.py`, `pipeline/normalized_words/functions.py`, `pipeline/raw_sources/xml_export.py`, `readers/lexical/source_input/source_input.py`, `source_modules/plwordnet/{sense_params,normalizer,functions}.py`, `source_modules/ccpl/functions.py`, `source_modules/ccpl/table/functions.py`, `source_modules/korba/{parsers,adapter}.py` (po REF-271 niektóre mają już tylko import do adnotacji).
- [x] Zamienić na importy nazw: `from xml.etree.ElementTree import Element, ParseError, SubElement, TreeBuilder, Comment` (tylko używane), a odwołania `ET.Element` → `Element` itd. Importy używane wyłącznie w adnotacjach zostawić pod `TYPE_CHECKING`. Parsowanie nadal przez `defusedxml` (REF-271). Uwaga: w `xml_export.py` istnieje alias `DefusedET` — nazwa jest już zgodna z regułą.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

- Wykonanie (REF-289b, 2026-12-24): w 5 plikach z drugiej połowy listy
  (`korba/adapter.py`,
  `korba/parsers.py`, `plwordnet/{functions,normalizer,sense_params}.py`) alias
  `ET` zastąpiony importami nazw (`from xml.etree.ElementTree import Element`
  albo `Element, SubElement` — tylko używane); importy pozostały pod
  `TYPE_CHECKING` tam, gdzie używane wyłącznie w adnotacjach.
  `plwordnet/reader.py` nie wymagał zmian (ma już tylko `DefusedET`), alias
  `DefusedET` zostawiono (nazwa zgodna z regułą, parsowanie przez `defusedxml`
  bez zmian). Wariant `from xml.etree import ElementTree` bez aliasu
  odpartiony: ruff `ICN001` wymaga aliasu `ET` dla importu modułowego, a
  importy nazw spełniają jednocześnie ruff i inspekcję IDE. Bramki zielone:
  ruff, mypy --strict, lint-imports, pytest (558).

### REF-290 — A5-16: `_fields` bez dostępu do składowej chronionej (`PyProtectedMember`, 3)

- [x] `pipeline/nested_columns.py` l. ok. 67 (`kind._fields`), 81 i 109 (`record._fields`) używają pola krotki nazwanej. Wszędzie obok jest już `hints = get_type_hints(...)`, a `get_type_hints` zachowuje kolejność deklaracji pól — zastąpić `X._fields` przez `tuple(hints)` (lub przez publiczny helper `record_fields(kind)` w tym samym module, jeśli użyć trzeba w kilku miejscach).
- Po REF-354 `to_arrow` (l. ok. 81) jest w `core/nested_values.py`;
  poprawić ją tam, bez importu z `pipeline`.
- [x] Test: istniejące `tests/test_nested_columns.py` (w tym round-trip Arrow) musi przejść bez zmian oczekiwań; kolejność kolumn struktury nie może się zmienić.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie (2026-12-24): usunięto 3 dostępy do `_fields` w `pipeline/nested_columns.py` (`arrow_type`, `to_arrow`, dekoder rekordu) na rzecz `get_type_hints(...)`; usunięto atrybut `_fields` z protokołów `RecordType`/`RecordValue` (został tylko `hasattr(..., "_fields")` jako string). Bramki zielone: ruff, mypy --strict, lint-imports, pytest (558 passed).

### REF-291 — A5-17: grupy numerowane w wyrażeniach regularnych (`RegExpAnonymousGroup`, 34)

- [x] Miejsca: `source_modules/ccpl/functions.py` l. 30; `pipeline/etymology_cleanup.py` l. 89 (2); `source_modules/ccpl/table/constants.py` l. 36; `pipeline/pl_cleanup.py` l. 38 (2) i 40; `sources/manifest_update.py` l. 10–11 (5); `source_modules/obserwatorium_uw/fetcher.py` l. 40 (2) oraz pozostałe z `RegExpAnonymousGroup.json` (lista w `agents/narzedzia/pycharm-inspect/wyniki-bede9db.tar.gz`).
- [x] Dla każdego wyrażenia: jeśli grupa nigdy nie jest odczytywana (`group(n)`, `groups()`, `\\1`, `sub` z `\\1`) — zamienić na niezapamiętującą `(?:...)`; jeśli jest odczytywana — nadać nazwę `(?P<nazwa>...)` i zmienić odczyt na `group("nazwa")`. Przed zmianą dopisać test z 2–3 przykładami (dopasowanie i podstawienie), bo zmiana nie może zmienić wyniku dopasowania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie (REF-291b1, 2026-12-24): w `source_modules/ccpl/table/constants.py`
  nazwano grupę wzorca `ORTH` jako `(?P<orth>...)` — jest odczytywana
  pozycyjnie `group(1)` w `table/functions.py`, więc kodu odczytującego nie
  zmieniano; przed zmianą dopisano do `tests/test_ccpl_recovery.py` test z
  dwoma dopasowaniami i podstawieniem przez `\1`. Świadomie pominięto
  wyrażenia z `re.findall` w `source_modules/ccpl/functions.py` i
  `sources/download.py`: grupy przechwytujące tam zmieniają wynik
  `findall`, a zamiana na `(?:` zmieniłaby wynik programu. Bramki: ruff,
  mypy --strict, lint-imports i pytest (561) — bez błędów.
- Wykonanie (REF-291b2, 2026-12-24): nazwano grupy wzorca w
  `source_modules/obserwatorium_uw/fetcher.py` (`DIV_TOKEN_RE` →
  `(?P<slash>...)` i `(?P<attrs>...)`, `CLASS_ATTR_RE` → `(?P<value>...)`,
  `BOLD_RE` i `STRONG_RE` → `(?P<content>...)`) oraz w
  `sources/manifest_update.py` (`PATH_LINE_RE` → `(?P<indent>...)` i
  `(?P<path>...)`, `FIELD_LINE_RE` → `(?P<indent>...)`, `(?P<key>...)` i
  `(?P<rest>...)`). Wszystkie te grupy są odczytywane pozycyjnie
  (`group(n)`, `groups()`, `finditer` + `group`), więc zgodnie z regułą
  nadano im tylko nazwy i nie zmieniano kodu odczytującego; żadnego
  wyrażenia nie zamieniano na `(?:`. Przed zmianą dopisano testy
  dopasowania i podstawienia przez `\1`/`\2` do
  `tests/source_modules/test_obserwatorium_uw.py` i
  `tests/test_local_fetchers.py`. Bramki: ruff, mypy --strict,
  lint-imports i pytest (564) — bez błędów.

### REF-292 — A5-18: pisownia amerykańska w komentarzach i docstringach (`GrazieStyle`, 29)

- [x] Projekt używa pisowni amerykańskiej (162 × `-iz-`, 10 × `license` wobec 4 × `licence`), a 29 miejsc ma wariant brytyjski: podwojone `-l-` (np. `labelling`, `modelling`: `readers/base/entry.py` l. 74, 159, `pipeline/singleton_lists/{functions,join,spread}.py`, `pipeline/lifted_tables/__init__.py` l. 21, `tests/test_singleton_lists.py` l. 1188), `-ise` (`inflectional_segmentation/dataclasses.py` l. 1, 12, `obserwatorium_uw/fetcher.py` l. 56, `sources/local_fetchers/http.py` l. 110, 141, `sources/sync.py` l. 1), `licence` (`sources/constants.py` l. 9, `raw_export.py` l. 21, `xml_export.py` l. 193, `tests/test_polish_wfn.py` l. 41, `tests/test_raw_sources.py` l. 68), `-yse` (`readers/base/entry.py` l. 28), `-our` (`tests/test_ccpl_cleanup.py` l. 281, `tests/test_ccpl_recovery.py` l. 14).
- [x] Poprawiać WYŁĄCZNIE komentarze i docstringi. Nie zmieniać identyfikatorów, nazw kolumn, kluczy JSON/YAML, wartości tekstowych w danych ani tekstów wykorzystywanych w asercjach testów; nazwy kolumn/pól w rodzaju `licence` zostawić. `_typos.toml` l. 14 (słowo `licence` na liście wyjątków) — nie zmieniać. Dwa ostrzeżenia o długich zdaniach (`pipeline/sample_words.py` l. 9, `source_modules/ccpl/table/__init__.py` l. 16, ok. 40 słów) rozbić na dwa zdania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie (REF-292b, 2026-12-24): krok a (commit `e721f43`) poprawił pisownię w `src/` i rozbił dwa długie zdania (`pipeline/sample_words.py`, `source_modules/ccpl/table/__init__.py`). Krok b poprawił wyłącznie komentarze i docstringi w testach: `sub-licences`→`sub-licenses` (`test_polish_wfn.py`), `Licences`→`Licenses` (`test_raw_sources.py`), `neighbours`→`neighbors` (`test_ccpl_cleanup.py`, `test_ccpl_recovery.py`), `labelled`→`labeled` (`test_singleton_lists.py`, tylko komentarz — nazwa funkcji `..._labelled_fields` to identyfikator, bez zmian), `outside of`→`outside` (`test_token_rows.py`). `_typos.toml` bez zmian — wpis `licence` (l. 14) to celowy wyjątek na liście. Bramki: ruff check/format, mypy --strict, lint-imports, pytest (564 passed) — zielone.

### REF-293 — uprościć typ wyniku `apply_filters`

- [ ] Zastąpić wynik `apply_filters[K]` w
  `src/polmorfex/core/filters/functions.py`, obecnie
  `tuple[list[tuple[K, int]], list[RemovedRule[K]]]`, klasą.
- Decyzja użytkownika 2026-12-23: ma to być klasa, a nie krotka ani
  sam alias typu. Dodać generyczną klasę danych `FilterResult[K]`
  (`frozen=True, slots=True`) z polami `kept: list[tuple[K, int]]`
  i `removed: list[RemovedRule[K]]` w nowym module
  `core/filters/filter_result.py`. Wykorzystać istniejące
  `RemovedRule[K]`, dodać klasę do eksportów `core/filters/__init__.py`.
- Jedynym wywołującym jest `filter_inflections` w
  `pipeline/word_relations/functions.py`: zamiast rozpakowania krotki
  odczytywać `result.kept` i `result.removed`. Klasa
  `FilteredInflections` (`word_relations/named_tuples.py`) zostaje bez
  zmian: jej `kept` to słownik po odjęciu skrótów, a nie lista.
  Po REF-351 wywołującym jest `FilteredInflections.filter`.
- Zachować kolejność zaakceptowanych elementów i reguł, puste listy
  dopasowań oraz możliwość przypisania elementu do kilku reguł naraz.
  Konsument nadal musi móc sortować dopasowania i dopisywać reguły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, w szczególności
  testy relacji, projekcji publicznej i golden.

### REF-294 — uprościć typ wyniku `write_removed_logs`

- [ ] Zastąpić wynik `write_removed_logs[K]` w
  `src/polmorfex/core/io/table_writers.py`, obecnie
  `tuple[dict[str, int], list[dict[str, object]]]`, klasą.
- Decyzja użytkownika 2026-12-23: ma to być klasa, tak jak w REF-293.
  Dodać klasę danych `RemovedLogsResult` (`frozen=True, slots=True`)
  z polami `counts: dict[str, int]` i
  `summaries: list[dict[str, object]]` w nowym module
  `core/io/removed_logs_result.py` oraz w eksportach
  `core/io/__init__.py`. Klasa nie musi być generyczna, bo `K`
  występuje tylko w argumentach funkcji.
- Jedynym wywołującym jest `build_word_relations` w
  `pipeline/word_relations/functions.py`: zamiast rozpakowania krotki
  przekazywać `result.counts` do `RunSummary.from_run`, a
  `result.summaries` do `write_relations_summary`.
- Zachować możliwość dopisania podsumowania `write_outside_log`,
  liczniki, kolejność i strukturę podsumowań YAML, pełne logi,
  publiczne próbki i usuwanie nieaktualnych plików TSV.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, w szczególności
  testy relacji, projekcji publicznej i golden.

### REF-295 — publiczne `arrow_tsv_options` zwracające klasę

- [ ] Zmienić nazwę `_arrow_tsv_options` w
  `src/polmorfex/core/io/functions.py` na `arrow_tsv_options` (jedyna
  prywatna funkcja modułowa w tym pliku) i dodać ją do eksportów
  `core/io/__init__.py`.
- [ ] Zastąpić jej wynik `tuple[pacsv.ParseOptions, pacsv.ConvertOptions]`
  klasą danych `ArrowTsvOptions` (`frozen=True, slots=True`) z polami
  `parse` i `convert`, w nowym module `core/io/arrow_tsv_options.py`,
  także eksportowaną. Decyzja użytkownika 2026-12-23.
- Zaktualizować oba wywołania: `read_tsv_batches_arrow` i
  `read_tsv_columns_arrow`. `ReadOptions` zostają poza klasą, bo oba
  wywołania celowo różnią się `use_threads`.
- Zachować walidację nagłówka TSV, deduplikację nazw kolumn, ustawienia
  parsowania PyArrow i dotychczasowe komunikaty błędów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`.

### REF-296 — klasa `SourceColumns` jako wynik `source_columns`

- [ ] Zastąpić wynik `source_columns` w
  `src/polmorfex/core/io/functions.py`, obecnie
  `tuple[tuple[int, ...], tuple[tuple[int, int], ...]]`, klasą danych
  `SourceColumns` (`frozen=True, slots=True`) w nowym module
  `core/io/source_columns.py`. Decyzja użytkownika 2026-12-23.
- Pola: `csv_indices: tuple[int, ...]` oraz `flags` jako krotka
  nazwanych par (indeks kolumny, bit źródła). Funkcję `source_columns`
  zamienić na fabrykę klasy (np. `SourceColumns.of(columns)`).
- [ ] Przenieść do metod klasy kod powtórzony w `read_source_masks`
  i `load_identity_forms` (`pipeline/inflectional_segmentation/`):
  listę nazw kolumn źródeł z nagłówka oraz obliczanie maski z ich
  wartości (`mask_from_csv` dla kolumn CSV, bit dla flag równych `1`).
- Trzeci konsument, `SampledTsvWriter`, liczy maskę inaczej (ogranicza
  ją do źródeł publicznych i zmienia wartości), więc korzysta tylko z pól.
- Zachować kolejność indeksów i par, obsługę pustych zbiorów kolumn,
  rozpoznawanie `sources` i `*_sources` oraz kolumn flag źródeł
  w starszych tabelach. Zachować maski i publiczną projekcję danych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, w szczególności
  `test_core.py`, `test_helpers.py`, `test_public_projection.py`,
  `test_inflectional_segmentation.py` i `test_golden.py`.

### REF-297 — klasa jako wynik dekoratora `atomic_stage`

- [ ] Zastąpić domknięcia `decorate` i `run` w `atomic_stage`
  (`src/polmorfex/core/io/decorators.py`) klasami, tak aby funkcja nie
  zwracała już
  `Callable[[Callable[[O | None], R]], Callable[[O | None], R]]`.
- Decyzja użytkownika 2026-12-23: wynik ma być klasą. Zastępuje to
  wcześniej wybrany wariant z protokołem `StageCallable` i aliasem
  `StageDecorator`.
- Wybrana postać:

  ```python
  @dataclass(eq=False)
  class AtomicStage[O: StageOptions, R]:
      build: Callable[[O | None], R]
      factory: Callable[[], O]
      preserve: Callable[[O], bool] | None = None

      def __post_init__(self) -> None:
          update_wrapper(self, self.build)

      def __call__(self, options: O | None = None) -> R: ...


  @dataclass(frozen=True, slots=True)
  class StageDecorator[O: StageOptions]:
      factory: Callable[[], O]
      preserve: Callable[[O], bool] | None = None

      def __call__[R](
          self, build: Callable[[O | None], R]
      ) -> AtomicStage[O, R]: ...
  ```

  `atomic_stage` zwraca `StageDecorator[O]`, a treść dzisiejszego `run`
  przechodzi do `AtomicStage.__call__`. Klasy umieścić zgodnie z
  konwencjami `core/io/`, bez cyklicznego importu `StageOptions`.
- `AtomicStage` nie może mieć `frozen=True`: `update_wrapper` ustawia
  atrybuty instancji i kończy się `FrozenInstanceError`. `eq=False`
  zachowuje porównywanie i haszowanie po tożsamości, jak dla funkcji.
- Prototyp tej postaci (kopia repozytorium, 2026-12-23): Ruff dla
  `decorators.py`, `mypy --strict src tests` (443 pliki) i `pytest`
  (557 testów) przeszły. Mypy przyjmuje `stage()`, `stage(None)`,
  `stage(opts)` i `stage(options=opts)` (dziś odrzuca pierwszą
  i ostatnią postać), a odrzuca `stage("wrong")`.
- Znana różnica: punktu wejścia etapu nie da się już serializować
  przez `pickle`, co działa dla obecnej funkcji. Testy tego nie
  wykrywają. Dodać `__reduce__` zwracające nazwę globalną albo
  potwierdzić, że żaden etap nie trafia do puli procesów.
- Dodać testy wywołań z opcjami i bez nich oraz zachowania `__name__`
  i `__doc__`. Sprawdzić dziesięć punktów wejścia 00a–04 oraz wariant
  `preserve` w `source_words`. Zachować blokady, atomową publikację,
  finalizator i relokację ścieżek wyniku.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_run_manifest.py`, `test_stage_boundaries.py` i `test_golden.py`.

### REF-298 — dodać `__all__` do modułów `constants.py` i `core/paths.py`

- [ ] Dodać lub uzupełnić `__all__` we wszystkich modułach
  `src/**/constants.py` (rekurencyjnie, również dla `source_modules/`).
  Każdy moduł ma jawnie eksportować wszystkie zdefiniowane w nim
  stałe, także stałe z adnotacją typu i nazwą zaczynającą się od `_`.
- Stan 2026-12-23: 33 moduły, z których tylko
  `pipeline/runner/constants.py` ma już `__all__` (`STAGES`, celowy
  reeksport). Pozostałe 32 wymagają dodania listy. Uwzględnić m.in.
  `_GROUP_FILES` w `pipeline/run_manifest/constants.py` i wszystkie
  dziesięć stałych `core/io/constants.py`, w tym `LEMMA_INDEX_SCHEMA`.
- REF-366 (polecenie z 2026-12-24) usuwa reeksport `STAGES`
  z `runner/constants.py`; jego `__all__` ma po nim zawierać tylko
  aliasy zakresu etapów.
- [ ] Dodać `__all__` także do `src/polmorfex/core/paths.py`
  (polecenie użytkownika 2026-12-23): wszystkie 48 zdefiniowane tam
  stałe, bez importowanego `Path`.
- Zachować alfabetyczną kolejność nazw w `__all__`, istniejące celowe
  reeksporty oraz wartości stałych. Nie eksportować importów używanych
  wyłącznie do konstrukcji stałych, takich jak moduły `re` i `pa`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`.

### REF-299 — przenieść `LicenseRef-plWordNet` do modułu `plwordnet`

- [ ] Usunąć `LicenseRef-plWordNet` ze wspólnego `PUBLIC_LICENSES`
  w `src/polmorfex/core/source_flags/constants.py` i deklarować
  akceptację tej niestandardowej licencji w
  `src/polmorfex/source_modules/plwordnet/`.
- Wykorzystać istniejący rejestr `SPECS_BY_ID` i `SourceSpec`, np.
  dodając pole dodatkowych licencji akceptowanych dla danego źródła
  z domyślną pustą kolekcją. Zadeklarować wartość w rejestracji
  `plwordnet` i uwzględnić ją w `load_public_manifest` (po REF-313:
  w zbiorze licencji przekazywanym do `SourceManifest.load_public`) na
  podstawie `source_id` i `license_spdx`. Rdzeń ma zachować
  wspólną listę standardowych licencji i ogólną logikę kwalifikacji.
- Zachować dostępność publicznych próbek plWordNet i ograniczenia
  `sampled=False`. Sprawdzić, że inny identyfikator źródła z licencją
  `LicenseRef-plWordNet` nie uzyskuje automatycznie zgody na próbkowanie.
  Nie wprowadzać bezpośredniego importu modułu źródła przez rdzeń.
- Zadanie uzupełnia SRC-11. Zaktualizować wiki dotyczącą źródeł
  oraz licencji i próbek.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_sources.py`, `test_source_registry.py`,
  `test_public_projection.py` i `test_golden.py`.

### REF-300 — podzielić `core/source_registry.py` na pakiet

- [ ] Zastąpić `src/polmorfex/core/source_registry.py` pakietem
  `src/polmorfex/core/source_registry/` o strukturze:
  - `constants.py` — `SOURCE_MODULES_PACKAGE` (z `Final` i `__all__`,
    zgodnie z REF-298),
  - `functions.py` — `ensure_loaded` i współdzielony stan `STATE`,
  - `source_registry.py` — klasa `SourceRegistry[T]`,
  - `source_set.py` — klasa `SourceSet`,
  - `__init__.py` — publiczne eksporty z powyższych modułów.
- [ ] Zmienić przy tym nazwę prywatnego `_STATE` na publiczne `STATE`
  (decyzja użytkownika 2026-12-23) i zaktualizować wszystkie użycia
  w `ensure_loaded`. Nie zostawiać aliasu. Stan pozostaje jednym
  współdzielonym słownikiem, zmienianym tylko przez `ensure_loaded`.
- Zachować dotychczasowe ścieżki importów `SourceRegistry`, `SourceSet`
  i `ensure_loaded`. Obie klasy mają korzystać z jednej funkcji
  `ensure_loaded` oraz jednego stanu ładowania. Uniknąć cykli importów
  podczas rejestrowania pakietów źródłowych.
- Zachować leniwe ładowanie, obsługę odczytów podczas importu, reset
  flagi `loading` po błędzie, walidację podwójnej rejestracji, kolejność
  iteracji i zachowanie operacji na zbiorach oraz mapowaniu.
- Sprawdzić odcisk kodu etapów w `run_manifest` i zaktualizować
  odnośniki do modułu w dokumentacji. Zadanie uzupełnia SRC-00.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_source_modules.py`, `test_source_registry.py`,
  `test_run_manifest.py` i `test_golden.py`.

### REF-301 — przenieść stałe specyficzne dla źródeł z `core/constants.py`

- [ ] Przenieść stałe związane z konkretnymi źródłami danych z
  `src/polmorfex/core/constants.py` do odpowiednich modułów w
  `src/polmorfex/source_modules/`:
  - `UNISEGMENTS_COLUMNS` → `unisegments_metamorphosis/constants.py`;
  - `OBSERVATORIUM_SEE_ALSO_LABEL` i `OBSERVATORIUM_VARIANT_LABEL` →
    `obserwatorium_uw/constants.py`;
  - `MORFEUSZ_COLUMNS` → wspólny moduł `_families/morfeusz/constants.py`
    dla SGJP i PoliMorf zgodnie z SRC-00, SRC-03 i SRC-12.
- Zaktualizować konsumentów i eksporty, w tym rejestracje źródeł,
  adapter UniSegments, czytniki i adapter Morfeusza oraz
  `lifted_tables/constants.py`. Przenieść wraz z etykietami zależne
  stałe konfiguracyjne `OBSERVATORIUM_*` używane tylko przez moduł
  Obserwatorium UW, aby uniknąć importu pakietu źródła przez rdzeń.
  Dostosować wspólny kod czytnika i adaptera Morfeusza zgodnie z SRC-03
  i SRC-12, wykorzystując istniejące mechanizmy rejestracji.
- Decyzja użytkownika 2026-12-23 potwierdza cele przeniesienia.
  Pakiet `_families/morfeusz/` jeszcze nie istnieje i trzeba go utworzyć;
  `source_modules/__init__.py` pomija pakiety z `_` na początku nazwy,
  więc nie zostanie potraktowany jako źródło.
- Uwaga na cykl: `MORFEUSZ_COLUMNS` importują dziś także
  `readers/base/constants.py` (`TAB_TAG_COL`, `TAB_SEMANTIC_COL`,
  `TAB_QUALIFIER_COL`), `pipeline/normalized_words/adapters.py`
  i `pipeline/raw_sources/__init__.py` (reeksport). Import czegokolwiek
  z `source_modules` uruchamia rejestrację wszystkich źródeł, a te
  importują `readers` i `pipeline`. Razem ze stałą przenieść więc do
  rodziny stałe `TAB_*`, czytający je kod z `readers/base/tags.py`
  i `readers/lexical/parsers.py`, `TabReader` oraz adapter `morfeusz`,
  a reeksport z `raw_sources` usunąć.
- Podobnie `lifted_tables/constants.py` nie może importować etykiet
  Obserwatorium z modułu źródła: stałe `OBSERVATORIUM_*` i ich eksport
  z `lifted_tables/__init__.py` przechodzą tam w całości (REF-344,
  wykonać najpierw).
- W `core/constants.py` pozostawić wspólne stałe formatu tabel,
  próbkowania, semantyki relacji i standardu XML (`XML_NS`, `XML_ID`).
  Zachować wartości, kolejność kolumn, mapowanie relacji i kompatybilność
  wyników etapów. Uwzględnić REF-298 (`__all__`).
- Zadanie doprecyzowuje wspólny zakres SRC-02, SRC-03, SRC-10 i SRC-12.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  testy czytników, rejestru źródeł, `test_raw_sources.py`,
  `test_source_words.py` i `test_golden.py`.

### REF-302 — uprościć `BoundaryAcc.expand` i przechodzenie po granicach słowa

- [ ] Uprościć argumenty, typ wyniku i działanie metody `expand` w
  `src/polmorfex/pipeline/compound_detection/boundary_acc.py`.
  Obecnie przyjmuje `state: tuple[str, int, int]` oraz `WordIndex`,
  modyfikuje cztery kolekcje akumulatora i zwraca listę kolejnych
  nieopisanych stanów `list[tuple[str, int, int]]`.
- Ocenić uproszczenie reprezentacji stanu `(cur, off, end)`.
  `end` jest przekazywany do kolejnych stanów prefiksowych i stanowi
  część klucza `visited`, lecz nie uczestniczy w obliczaniu cięć.
  Jeśli można wykazać równoważność przeszukiwania, usunąć zbędne pole;
  w pozostałym przypadku zastosować nazwany typ stanu. Rozważyć
  przekazanie indeksu raz do kontekstu przechodzenia po granicach.
- Usunąć powtórzenia aktualizacji `pref_ends`/`pref_cuts` oraz
  `suf_starts`/`suf_at` w gałęziach cięć z 03b i relacji z 02.
  Ocenić podział na małe metody obsługujące prefiksy, sufiksy i
  poprawność relacji, wykorzystując istniejące `split_prefix` i
  `split_suffix`. Uprościć również budowę kolejnych stanów oraz
  rozważyć, czy można uprościć listę wyników i pętlę w `WordIndex`.
- Zaktualizować `WordIndex.boundaries_for` (kolejka, `visited`,
  wynik `Boundaries`) oraz delegujące publiczne `expand_boundary_state`
  w `functions.py` i jego eksport.
- Zachować rozróżnienie bezpośrednich cięć i relacji rodzica,
  warunek `head in index.known` dla bezpośredniego sufiksu, walidację
  `SplitReason`, pozycje cięć w oryginalnym słowie, zbiory sufiksów
  i ochronę przed cyklami. Sprawdzić również relacje sufiksowe, w których
  długość bazy różni się od pozycji cięcia.
- Zadanie rozwija REF-35 i REF-62. Weryfikacja: `uv run ruff check src tests`,
  `uv run ruff format`, `uv run mypy --strict src tests`,
  `uv run pytest -q`, zwłaszcza `test_compound_detection.py` i
  `test_golden.py`; porównać granice i wyniki etapu 03c przed i po.

### REF-303 — uprościć typ wyniku `write_morph_tables` etapu 03b

- [ ] Uprościć typ zwracany przez metodę `SortContext.write_morph_tables`
  w `src/polmorfex/pipeline/derivational_segmentation/sort_context.py`,
  obecnie `dict[str, dict[str, object]]`. Nieużywaną funkcję
  delegującą o tej samej nazwie w `functions.py` usuwa REF-328,
  dlatego wykonać to zadanie po nim.
- Rozważyć nazwany typ podsumowań (np. `MorphTableSummaries`) zgodny
  z `DeferredSummaries` z tego samego pakietu. Standardowy przebieg
  zapisuje trzy tabele z `MORPH_LISTS`: `prefixes`, `suffixes`, `stems`.
  Ocenić nazwane pola dla tych tabel lub alias mapowania.
- Zaktualizować metodę, `segment_derivations` oraz pole
  `SegmentationContext.morph_summaries` i jego użycie w `summary()`.
  Zachować `write_count_table`, kolejność zapisu tabel, liczniki,
  maski źródeł, metadane pełnych tabel i próbek, a także dotychczasową
  strukturę `SUMMARY.yaml` i jej publiczną projekcję.
- Zakres dotyczy etapu 03b; REF-87 dotyczy innego writera w etapie 04.
  Uwzględnić wzorzec z REF-56 i REF-58.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_derivational_segmentation.py`, `test_public_projection.py`
  i `test_golden.py`; porównać TSV i podsumowania 03b przed i po.

### REF-304 — uprościć typy wyników metod `OutputTables.summary_*`

- [ ] Uprościć typy zwracane przez `summary_tables`, `summary_deferred`
  i `summary_linguistic` w klasie `OutputTables` w
  `src/polmorfex/pipeline/inflectional_segmentation/output_tables.py`.
  Wszystkie obecnie zwracają `dict[str, dict[str, object]]`.
- Rozważyć wspólny nazwany typ mapowania podsumowań tabel
  (np. `TableSummaries`) w `core/io/types.py`, skoordynowany z REF-303.
  Metody przekazują podsumowania bezpośrednio do YAML, więc ocenić,
  czy alias wystarcza zamiast wprowadzania trzech osobnych klas.
  W przypadku metod z jedną tabelą rozważyć zwracanie bezpośredniego
  podsumowania i nadanie klucza dopiero przy składaniu YAML, jeśli
  upraszcza to kod i zachowuje kontrakt konsumentów.
- Zaktualizować `ProcessingContext.build_summary`, który składa sekcje
  `tables`, `deferred` i `linguistic`. Zachować nazwy i kolejność pięciu
  aktywnych tabel, `non_alphabetic_endings`, `alternations`, metadane
  tabel i publicznych próbek oraz format obu podsumowań YAML.
- Zadanie rozwija REF-31 i jest analogiczne do REF-303.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_inflectional_segmentation.py`, `test_public_projection.py`
  i `test_golden.py`; porównać podsumowania etapu 03d przed i po.

### REF-305 — uprościć typ wyniku `discover_clitics`

- [ ] Zastąpić anonimowy wynik `tuple[tuple[str, ...], tuple[str, ...]]`
  funkcji `discover_clitics` w
  `src/polmorfex/pipeline/inflectional_segmentation/functions.py`
  nazwanym typem (np. `DiscoveredClitics` z polami `conditional`
  i `personal`, zgodnie z konwencją istniejących named tuples).
- Funkcję zamienić na metodę klasową tego typu, np.
  `DiscoveredClitics.discover(verb_buckets, min_lemmas)`
  (polecenie użytkownika 2026-12-23).
- Zaktualizować `discover_inflection_rules`, który przekazuje obie
  kolekcje do `InflectionRules`, oraz publiczny eksport. Zachować
  zliczanie wystąpień raz na lemat, próg `min_lemmas`, niezmienność
  kolekcji i kolejność klityk według malejącej długości i nazwy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_inflectional_segmentation.py` i `test_golden.py`.

### REF-306 — uprościć typ wyniku `load_lemma_spans`

- [ ] Zastąpić anonimowy wynik `tuple[dict[str, tuple[TypedSpan, ...]],
  set[str]]` funkcji `load_lemma_spans` w
  `src/polmorfex/pipeline/inflectional_segmentation/functions.py`
  nazwanym typem (np. `LemmaSpans` z polami `spans` i `compounds`).
  Wykorzystać istniejące `TypedSpan` i `DerivationalSplits`.
- Funkcję zamienić na metodę klasową tego typu:
  `LemmaSpans.load(derivations_seg_dir, compounds_dir)`
  (polecenie użytkownika 2026-12-23).
- Zaktualizować `ProcessingContext.build` oraz odpowiednie adnotacje
  i dostęp do danych w `ProcessingContext`. Zachować obsługę brakujących
  plików 03b/03c, komplet słów z różnych typów segmentacji, kolejność
  przedziałów oraz rozpoznawanie złożeń niezależnie od innych cięć.
- Powiązanie z REF-239: uniknąć wprowadzania nowych cykli importów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_inflectional_segmentation.py`, `test_morph_inventory.py`
  i `test_golden.py`.

### REF-307 — uprościć typ wyniku `BuildCounters.write_count_tables`

- [ ] Uprościć typ wyniku metody `write_count_tables` w klasie
  `BuildCounters` w
  `src/polmorfex/pipeline/inflectional_segmentation/build_counters.py`,
  obecnie `dict[str, dict[str, object]]`.
- Wykorzystać rozwiązanie ustalone w REF-303 i REF-304, np. wspólny
  typ `TableSummaries`. Ponieważ metoda zawsze zapisuje cztery tabele
  (`prefixes`, `clitics`, `endings`, `stems`), rozważyć też nazwany typ
  wyniku z polami odpowiadającymi tym tabelom, jeśli poprawi czytelność
  i bezpieczeństwo dostępu do danych.
- Zaktualizować `segment_inflections` i parametr `count_summaries`
  metody `ProcessingContext.build_summary`.
- Zachować `write_count_table`, kolejność zapisu czterech tabel,
  maski źródeł, `uninflected_sample_modulus`, wartości liczników
  i kolejność oraz strukturę sekcji `tables` w `SUMMARY.yaml`.
- Zadanie rozwija REF-51. Weryfikacja: `uv run ruff check src tests`,
  `uv run ruff format`, `uv run mypy --strict src tests`,
  `uv run pytest -q`, zwłaszcza `test_inflectional_segmentation.py`,
  `test_public_projection.py` i `test_golden.py`.

### REF-308 — publiczne nazwy `SELECTION` i `sync` oraz usunięcie `_COMMANDS` w `cli/`

- [ ] Zmienić nazwę stałej `_SELECTION` na `SELECTION` w
  `src/polmorfex/cli/options.py` i zaktualizować oba użycia
  (`group=_SELECTION`) w tym samym pliku.
- [ ] Usunąć tabelę `_COMMANDS` i pętlę po niej w
  `src/polmorfex/cli/app.py` razem ze starymi aliasami poleceń
  (`stage00a`…`stage04`, `stage00`, `stage0`, `parse-sources`).
  Tabela rejestruje dziś wszystkie 13 poleceń, a stare są w niej tylko
  aliasy, więc każde polecenie zarejestrować bezpośrednio przez
  `app.command(...)` z obecną nazwą główną, opisem i `PATHS_NOTE`.
- [ ] W `tests/test_cli.py` usunąć przypadki sprawdzające aliasy,
  a testy, które tylko ich używają (np. `stage01 --workers -3`),
  przepisać na nazwy główne. Dodać test, że stary alias kończy się
  kodem 2.
- [ ] Usunąć wzmianki o aliasach z `README.md` (opisy etapów
  „alias `stage…`” oraz przykład `uv run polmorfex stage00b`,
  który zamienić na `source-words`).
- [ ] Zmienić nazwę funkcji `_sync` na `sync` w
  `src/polmorfex/cli/commands.py` i zaktualizować oba wywołania
  (pobieranie i weryfikacja źródeł) w tym samym pliku.
- Stan 2026-12-23: żadna z tych trzech nazw nie jest używana poza
  swoim plikiem, a nowe nazwy nie kolidują z innymi w `cli/`. Funkcja
  `sync` to nie to samo co moduł `polmorfex.sources.sync`, z którego
  pochodzi importowane w `commands.py` `sync_sources`.
- Aliasy opcji `--stage*-dir` w `cli/options.py` są poza zakresem
  i mają dalej działać.
- Zachować główne nazwy i kolejność poleceń, nazwę grupy w `--help`,
  wzajemne wykluczanie `--config` i `--all-sources` oraz komunikaty.
  `sync` nie staje się nowym poleceniem CLI. Nie dodawać aliasów
  starych nazw.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_cli.py`.

### REF-309 — usunąć funkcję `table_info` na rzecz `TableInfo.from_file`

- [ ] Usunąć funkcję `table_info` z `src/polmorfex/core/io/functions.py`
  oraz jej import i wpis w `__all__` w `core/io/__init__.py`.
- Stan 2026-12-23: metoda klasy `TableInfo.from_file` już istnieje i ma
  pięć bezpośrednich wywołań w `pipeline/relation_tables/`. Funkcja
  tylko do niej deleguje i nikt jej nie wywołuje w `src` ani `tests`.
- Nie usuwać modułu `core/io/table_info.py` ani klasy `TableInfo`.
  Usunąć import `TableInfo` z `functions.py`, jeśli stanie się zbędny.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-310 — przenieść `open_tsv` z `src` do testów

- [ ] Przenieść funkcję `open_tsv` z `src/polmorfex/core/io/functions.py`
  do `tests/test_helpers.py` i usunąć jej import oraz wpis w `__all__`
  w `core/io/__init__.py`.
- Stan 2026-12-23: używa jej tylko `write_tsv` w `tests/test_helpers.py`;
  kod w `src` jej nie wywołuje. Ocenić wbudowanie jej treści wprost
  w `write_tsv`, skoro to jedyne wywołanie.
- Zachować tworzenie katalogu nadrzędnego, UTF-8, końce linii `\n`
  i nagłówek. Usunąć z `functions.py` importy, które staną się zbędne
  (np. `TextIO`, `ExitStack`).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`.

### REF-311 — uprościć klucz wyniku `read_source_masks`

- [ ] Zmienić `read_source_masks` w `src/polmorfex/core/io/functions.py`
  tak, aby przyjmowała nazwę jednej kolumny klucza (`key: str`)
  i zwracała `dict[str, int]` zamiast `dict[tuple[str, ...], int]`.
- [ ] Zaktualizować jedyne wywołanie, w
  `pipeline/compound_detection/morphology_data.py`: przekazać `"word"`
  zamiast `("word",)` i usunąć rozpakowanie `(word,)` w pętli.
- Zachować pusty wynik dla brakującego pliku i tabeli bez kolumn źródeł,
  sumowanie masek powtórzonych kluczy oraz obsługę starszych tabel
  z kolumnami flag.
- Wykonać po REF-296, które przenosi obliczanie maski do
  `SourceColumns`. Funkcja nie ma dziś bezpośredniego testu, więc
  dodać krótki test dla obu formatów kolumn źródeł.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_compound_detection.py` i `test_golden.py`.

### REF-312 — klasa `PairsByWord` jako wynik `group_pairs_by_word`

- [ ] Zastąpić wynik `group_pairs_by_word` w
  `src/polmorfex/core/morphology/functions.py`, obecnie
  `defaultdict[str, list[tuple[Pair, V]]]`, klasą. Decyzja użytkownika
  2026-12-23.
- Dodać klasę danych `PairsByWord` (`frozen=True, slots=True`) w nowym
  module `core/morphology/pairs_by_word.py` i wyeksportować ją z
  `core/morphology/__init__.py`. Klasa przechowuje grupy według słowa,
  a `__iter__` zwraca kolejno listy `(para, maska)` każdego słowa.
  Funkcję zamienić na fabrykę klasy (np. `PairsByWord.of(pairs)`).
- Stan 2026-12-23: wszystkie trzy wywołania są w
  `pipeline/relation_partition/` (`QualifiedSplit.resolve`,
  `resolve_source_conflicts`, `resolve_participle_gerund_chains`)
  i każde używa tylko `by_word.values()`. Zamienić je na
  `for entries in PairsByWord.of(...)`.
- Wartością jest wszędzie maska `int`, więc parametr typu `V` można
  usunąć. Nie udostępniać `defaultdict`, w którym odczyt brakującego
  słowa dodaje pustą grupę.
- Nie tworzyć osobnego obiektu dla każdego słowa: etap 02 grupuje
  miliony par, więc zwiększyłoby to czas i pamięć.
- Zachować kolejność słów według pierwszego wystąpienia i kolejność
  par w grupie, bo wpływają na kolejność wyników podziału.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_base_lemmas_and_relations.py` i `test_golden.py`.

### REF-313 — `load_public_manifest` jako metoda `SourceManifest`

- [ ] Zamienić funkcję `load_public_manifest` z
  `src/polmorfex/core/source_flags/functions.py` na metodę klasową
  `SourceManifest.load_public` w
  `src/polmorfex/sources/source_manifest.py`, obok istniejącej `load`.
- [ ] Usunąć starą funkcję oraz jej import i wpis w `__all__`
  w `core/source_flags/__init__.py`. Nie zostawiać aliasu.
- Lista `PUBLIC_LICENSES` leży w `core/source_flags/constants.py`,
  a `core/source_flags` importuje `polmorfex.sources`. Import tej listy
  w `source_manifest.py` utworzyłby cykl, dlatego przekazywać dozwolone
  licencje argumentem:

  ```python
  @classmethod
  def load_public(
      cls, manifest_path: Path, licenses: Collection[str]
  ) -> SourceManifest | None: ...
  ```

- Zaktualizować oba wywołania w tym samym `functions.py`:
  `public_source_mask` i `public_source_ids` mają przekazywać
  `PUBLIC_LICENSES`. Poza nimi nikt tej funkcji nie używa.
- Zachować wynik `None` dla manifestu bez licencji lub z licencją spoza
  listy oraz `SourceError` dla błędnego manifestu. Sygnatura ma
  pozwalać na licencje zależne od źródła (REF-299).
- Dodać test metody dla licencji dozwolonej, niedozwolonej i jej braku.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_sources.py`,
  `test_source_registry.py` i `test_public_projection.py`.

### REF-314 — `spec_of` jako metoda klasowa `SourceSpec`

- [ ] Zamienić funkcję `spec_of` z
  `src/polmorfex/core/source_flags/functions.py` na metodę klasową
  `SourceSpec.by_id` w `core/source_flags/source_spec.py`. Decyzja
  użytkownika 2026-12-23.
- [ ] Usunąć starą funkcję oraz jej import i wpis w `__all__`
  w `core/source_flags/__init__.py`. Nie zostawiać aliasu.
- `constants.py` importuje `SourceSpec`, żeby zbudować `SPECS_BY_ID`,
  więc import tego rejestru w `source_spec.py` utworzyłby cykl.
  Rejestr ma należeć do klasy:

  ```python
  registry: ClassVar[SourceRegistry[SourceSpec]] = SourceRegistry("SPECS_BY_ID")
  ```

  W `constants.py` ustawić `SPECS_BY_ID = SourceSpec.registry`
  i dodać siedem obecnych wpisów przez `register`, w tej samej
  kolejności. Nazwa `SPECS_BY_ID` i jej eksport zostają, bo używają
  jej moduły źródeł.
- Zaktualizować wywołania: `manual_segmentations/annotation.py`
  i `functions.py`, `tests/test_manual_segmentations.py`,
  `tests/test_source_registry.py` i `tests/test_helpers.py`.
- Zachować `SourceError` z obecną treścią dla nieznanego źródła, leniwe
  ładowanie pakietów źródeł i kolejność iteracji rejestru.
- Prototyp tej postaci (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i `pytest` (557 testów)
  przeszły; import głównych pakietów osobno nie ujawnił cyklu.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_registry.py`,
  `test_source_modules.py` i `test_manual_segmentations.py`.

### REF-315 — `collect_base_lemmas` jako metoda klasy `BaseLemmas`

- [ ] Zmienić nazwę klasy wyniku etapu 03a `BaseLemmasResult` na
  `BaseLemmas` i zamienić funkcję `collect_base_lemmas` na jej metodę
  `BaseLemmas.collect`. Decyzja użytkownika 2026-12-23.
- [ ] Klasę z metodą przenieść z `dataclasses.py` do nowego modułu
  `src/polmorfex/pipeline/base_lemmas/base_lemmas.py`, a pusty już
  `functions.py` usunąć. `BaseLemmasOptions` zostaje w `dataclasses.py`.
- Metoda ma być statyczna, bo `atomic_stage` obsługuje wyłącznie
  sygnaturę z jednym argumentem `options`, bez `cls`:

  ```python
  @staticmethod
  @atomic_stage(BaseLemmasOptions)
  def collect(options: BaseLemmasOptions | None = None) -> BaseLemmas: ...
  ```

- Zaktualizować eksporty `base_lemmas/__init__.py`
  i `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` oraz
  `tests/test_base_lemmas_and_relations.py` i `tests/test_golden.py`.
  Nie zostawiać aliasów starych nazw.
- Zachować bazę `StageResult`, pola wyniku, atomową publikację,
  `lemmas.tsv`, próbkę i `SUMMARY.yaml`. Zmiana kodu etapu zmienia jego
  odcisk w `run_manifest`, więc 03a wykona się ponownie.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i `pytest` (557 testów)
  przeszły zarówno z obecnym `atomic_stage`, jak i z klasą z REF-297,
  więc kolejność obu zadań jest dowolna.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_base_lemmas_and_relations.py`,
  `test_cli.py` i `test_golden.py`.

Zadania REF-316–324 stosują układ z REF-315 do pozostałych etapów
(decyzja użytkownika 2026-12-23). Wykonywać je po kolei, po jednym na
commit, bo zmieniają te same pliki wspólne. Prototyp wszystkich dziewięciu
naraz (kopia repozytorium, 2026-12-23) przeszedł `mypy --strict`,
`lint-imports` i `pytest` (557 testów).

### REF-316 — `export_raw_sources` jako metoda klasy `RawSources` (etap 00a)

- [ ] W `src/polmorfex/pipeline/raw_sources/` zmienić nazwę klasy
  `RawSourcesResult` na `RawSources` i zamienić funkcję
  `export_raw_sources` na jej metodę `RawSources.export`.
- [ ] Przenieść klasę z `dataclasses.py` do nowego modułu
  `raw_sources/raw_sources.py`. `RawSourcesOptions` zostaje w
  `dataclasses.py`, a funkcje pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zaktualizować eksporty `raw_sources/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `source_modules/test_ccpl.py`,
  `source_modules/test_korba.py`, `source_modules/test_nkjp1m.py`,
  `source_modules/test_polish_wfn.py`, `test_golden.py`,
  `test_helpers.py`, `test_raw_sources.py`. Nie zostawiać aliasów
  starych nazw.
- Zachować pola i bazę klasy, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-317 — `export_source_words` jako metoda klasy `SourceWords` (etap 00b)

- [ ] W `src/polmorfex/pipeline/source_words/` zmienić nazwę klasy
  `SourceWordsResult` na `SourceWords` i zamienić funkcję
  `export_source_words` na jej metodę `SourceWords.export`.
- [ ] Przenieść klasę z `dataclasses.py` do nowego modułu
  `source_words/source_words.py`. `SourceWordsOptions` zostaje w
  `dataclasses.py`, a funkcje pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zachować wariant `preserve=lambda opts: bool(opts.sources)`
  dekoratora.
- Użytkownik powtórzył to polecenie 2026-12-24. `export_source`
  staje się metodą `RawSource` (REF-372), więc
  `tests/test_run_manifest.py` ma po nim podmieniać
  `RawSource.export_source`.
- Zaktualizować eksporty `source_words/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `source_modules/test_sgjp.py`,
  `test_ccpl_cleanup.py`, `test_golden.py`, `test_helpers.py`,
  `test_run_manifest.py`, `test_singleton_lists.py`,
  `test_source_words.py`, `test_token_rows.py`. Nie zostawiać aliasów
  starych nazw.
- Zachować pola i bazę klasy, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-318 — `parse_sources` jako metoda klasy `ParsedSources` (etap 00c)

- [ ] W `src/polmorfex/pipeline/parsed_sources/` zmienić nazwę klasy
  `ParsedSourcesResult` na `ParsedSources` i zamienić funkcję
  `parse_sources` na jej metodę `ParsedSources.parse`.
- [ ] Przenieść klasę z `dataclasses.py` do nowego modułu
  `parsed_sources/parsed_sources.py`. `ParsedSourcesOptions` zostaje w
  `dataclasses.py`, a funkcje pomocnicze w `functions.py`.
  REF-354 przenosi te funkcje do klas; po obu zadaniach
  `functions.py` znika.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zaktualizować eksporty `parsed_sources/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `test_golden.py`, `test_helpers.py`,
  `test_parsed_sources.py`. Nie zostawiać aliasów starych nazw.
- Zachować pola i bazę klasy, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-319 — `collect_words` jako metoda klasy `Words` (etap 01)

- [ ] W `src/polmorfex/pipeline/words/` zmienić nazwę klasy
  `WordsResult` na `Words` i zamienić funkcję `collect_words` na jej
  metodę `Words.collect`.
- [ ] Przenieść klasę z `dataclasses.py` do nowego modułu
  `words/words.py`. `WordsOptions` zostaje w `dataclasses.py`, a funkcje
  pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zaktualizować eksporty `words/__init__.py` i `pipeline/__init__.py`,
  `runner/stage_tasks.py`, `runner/pipeline_result.py`,
  `cli/commands.py` (tam, gdzie używają starych nazw) oraz testy:
  `test_base_lemmas_and_relations.py`, `test_golden.py`,
  `test_relations.py`, `test_words.py`. Nie zostawiać aliasów starych
  nazw.
- Zachować pola i bazę klasy, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-320 — `build_word_relations` jako metoda klasy `WordRelations` (etap 02)

- [ ] W `src/polmorfex/pipeline/word_relations/` zmienić nazwę klasy
  `WordRelationsResult` na `WordRelations` i zamienić funkcję
  `build_word_relations` na jej metodę `WordRelations.build`.
- [ ] Przenieść klasę z `word_relations_result.py` do
  `word_relations/word_relations.py` (zmiana nazwy pliku).
  `WordRelationsOptions` zostaje w `dataclasses.py`, a funkcje
  pomocnicze w `functions.py`.
  REF-351 przenosi te funkcje do klas; po obu zadaniach
  `functions.py` znika.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zaktualizować eksporty `word_relations/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `test_base_lemmas_and_relations.py`,
  `test_golden.py`, `test_relations.py`. Nie zostawiać aliasów starych
  nazw.
- Zachować pola i bazę klasy, `from_run`, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-321 — `segment_derivations` jako metoda klasy `DerivationalSegmentation` (etap 03b)

- [ ] W `src/polmorfex/pipeline/derivational_segmentation/` zmienić
  nazwę klasy `DerivationalSegmentationResult` na
  `DerivationalSegmentation` i zamienić funkcję `segment_derivations` na
  jej metodę `DerivationalSegmentation.segment`.
- [ ] Przenieść klasę z `derivational_segmentation_result.py` do
  `derivational_segmentation/derivational_segmentation.py` (zmiana nazwy
  pliku). `DerivationalSegmentationOptions` zostaje w `dataclasses.py`,
  a funkcje pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Usunąć funkcję `segmentation_result` z `functions.py` i jej eksport: tylko
  deleguje do `from_run`, nikt jej nie wywołuje, a zostawiona
  utworzyłaby cykl importów z nowym modułem klasy.
- Zaktualizować eksporty `derivational_segmentation/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `test_derivational_segmentation.py`,
  `test_golden.py`, `test_polish_wfn.py`. Nie zostawiać aliasów starych
  nazw.
- Zachować pola i bazę klasy, `from_run`, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-322 — `detect_compounds` jako metoda klasy `CompoundDetection` (etap 03c)

- [ ] W `src/polmorfex/pipeline/compound_detection/` zmienić nazwę klasy
  `CompoundDetectionResult` na `CompoundDetection` i zamienić funkcję
  `detect_compounds` na jej metodę `CompoundDetection.detect`.
- [ ] Przenieść klasę z `compound_detection_result.py` do
  `compound_detection/compound_detection.py` (zmiana nazwy pliku).
  `CompoundDetectionOptions` zostaje w `dataclasses.py`, a funkcje
  pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Funkcja `compound_detection_result` też ma być metodą klasy (polecenie
  użytkownika 2026-12-23). Tę rolę pełni już `from_run`: funkcja tylko do
  niej deleguje, licząc czas z `t0`, i nikt jej nie wywołuje. Usunąć ją
  z `functions.py` razem z eksportem, bez drugiej metody o tej samej
  treści. Zostawiona utworzyłaby cykl importów z modułem klasy.
- Zaktualizować eksporty `compound_detection/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `test_compound_detection.py`,
  `test_golden.py`. Nie zostawiać aliasów starych nazw.
- Zachować pola i bazę klasy, `from_run`, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-323 — `segment_inflections` jako metoda klasy `InflectionalSegmentation` (etap 03d)

- [ ] W `src/polmorfex/pipeline/inflectional_segmentation/` zmienić
  nazwę klasy `InflectionalSegmentationResult` na
  `InflectionalSegmentation` i zamienić funkcję `segment_inflections` na
  jej metodę `InflectionalSegmentation.segment`.
- [ ] Przenieść klasę z `inflectional_segmentation_result.py` do
  `inflectional_segmentation/inflectional_segmentation.py` (zmiana nazwy
  pliku). `InflectionalSegmentationOptions` zostaje w `dataclasses.py`,
  a funkcje pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Usunąć funkcję `inflection_result` z `functions.py` i jej eksport: tylko
  deleguje do `from_run`, nikt jej nie wywołuje, a zostawiona
  utworzyłaby cykl importów z nowym modułem klasy.
- REF-183 grupuje pola tej samej klasy; drugie wykonywane z tych zadań
  ma użyć nazw i plików po pierwszym.
- Zaktualizować eksporty `inflectional_segmentation/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `test_golden.py`,
  `test_inflectional_segmentation.py`. Nie zostawiać aliasów starych
  nazw.
- Zachować pola i bazę klasy, `from_run`, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-324 — `build_morph_inventory` jako metoda klasy `MorphInventory` (etap 04)

- [ ] W `src/polmorfex/pipeline/morph_inventory/` zmienić nazwę klasy
  `MorphInventoryResult` na `MorphInventory` i zamienić funkcję
  `build_morph_inventory` na jej metodę `MorphInventory.build`.
  Zmianę nazwy klasy użytkownik potwierdził osobnym poleceniem
  2026-12-23.
- [ ] Przenieść klasę z `morph_inventory_result.py` do
  `morph_inventory/morph_inventory.py` (zmiana nazwy pliku).
  `MorphInventoryOptions` zostaje w `dataclasses.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- `morph_inventory/functions.py` zawiera tylko punkt wejścia, więc
  po przeniesieniu usunąć ten plik.
- Zaktualizować eksporty `morph_inventory/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py`,
  `runner/pipeline_result.py`, `cli/commands.py` (tam, gdzie używają
  starych nazw) oraz testy: `test_golden.py`, `test_helpers.py`,
  `test_morph_inventory.py`, `test_stage_boundaries.py`. Nie zostawiać
  aliasów starych nazw.
- Zachować pola i bazę klasy, `from_run`, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`. Wzorzec: REF-315.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (w tym `test_golden.py`).

### REF-325 — `run_benchmark` i `write_benchmark_report` jako metody `Benchmark`

- [ ] Zmienić nazwę klasy `BenchmarkReport` na `Benchmark` i przenieść ją
  z `dataclasses.py` do nowego modułu
  `src/polmorfex/pipeline/benchmark/benchmark.py`. Decyzja użytkownika
  2026-12-23. `BenchmarkOptions` i `StageMeasurement` zostają
  w `dataclasses.py`.
- [ ] Zamienić funkcje z `benchmark/functions.py` na metody klasy:
  `run_benchmark` na metodę klasową `Benchmark.run(options=None)`,
  a `write_benchmark_report(report, path)` na metodę instancji
  `Benchmark.write(path)`.
- [ ] Serializację `json.dumps(asdict(...), indent=2,
  ensure_ascii=False)` z końcem linii, powtórzoną w zapisie raportu
  i w `main`, wydzielić do jednej metody `to_json`.
- Uwaga na cykl: `Benchmark.run` korzysta z funkcji pomocniczych
  w `functions.py`, a `main` z tego samego pliku korzysta z `Benchmark`.
  Przenieść `main` do osobnego modułu (np. `benchmark/cli.py`),
  zachowując jego eksport i uruchamianie przez
  `python -m polmorfex.pipeline.benchmark`.
- Zaktualizować `benchmark/__init__.py`, `__main__.py`
  i `tests/test_benchmark.py`. Poza pakietem i tym testem nikt nie używa
  tych nazw. Nie zostawiać aliasów.
- Zachować `ValueError` dla odwróconego zakresu etapów, pola i format
  JSON, tworzenie katalogu docelowego, zwracanie ścieżki zapisu oraz
  argumenty wiersza poleceń.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_benchmark.py`, oraz
  `uv run python -m polmorfex.pipeline.benchmark --help`.

### REF-326 — `read_splits` jako metoda klasy `MorphSplits`

- [ ] Zamienić alias `MorphSplits` (`dict[str, tuple[str, str]]`,
  `src/polmorfex/pipeline/types.py`) na klasę w nowym module
  `pipeline/compound_detection/morph_splits.py`. Używa go tylko pakiet
  `compound_detection`. Decyzja użytkownika 2026-12-23.
- [ ] Zamienić funkcję `read_splits` z `compound_detection/functions.py`
  na metodę klasową `MorphSplits.read(path)`. Usunąć starą funkcję
  i alias wraz z eksportami.
- Wybrana postać: podklasa słownika, dzięki czemu odczyt, `len`,
  przypisanie i zbiory kluczy działają w obecnym kodzie bez zmian:

  ```python
  class MorphSplits(dict[str, tuple[str, str]]):
      @classmethod
      def read(cls, path: Path) -> MorphSplits: ...
  ```

- Zaktualizować importy typu w `boundaries.py`, `chain_config.py`,
  `functions.py`, `morphology_data.py` i `word_index.py` oraz wywołania
  w `MorphologyData._load_splits`. Miejsca, które przekazują zwykły
  słownik (także w testach), opakować w `MorphSplits(...)`.
- `read_prefix_suffix_splits` uzupełnia dwa obiekty naraz, więc zostaje
  funkcją i dalej przyjmuje oba jako argumenty.
- Zachować `ValueError` dla wiersza, który nie ma dokładnie dwóch
  morfów, oraz wyniki etapu 03c.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_compound_detection.py`
  i `test_golden.py`.

### REF-327 — `Chain` jako klasa z metodami `pick_longer`, `find` i `format_row`

- [ ] Zamienić alias `Chain` (`tuple[int, int, tuple[str, ...]]`,
  `src/polmorfex/pipeline/compound_detection/types.py`) na klasę w nowym
  module `compound_detection/chain.py`. Decyzja użytkownika 2026-12-23.
- [ ] Zamienić funkcję `pick_longer` z `compound_detection/chains.py`
  na metodę tej klasy i usunąć pliki `chains.py` oraz `types.py`, które
  nie zawierają nic więcej.
- [ ] Przenieść metodę `ChainConfig.find_chain` do `Chain` jako metodę
  klasową `Chain.find` (polecenie użytkownika 2026-12-23). Konfigurację
  przekazywać argumentem, a odwołania `self.<pole>` do rdzeni,
  interfiksów i minimalnej długości zamienić na `config.<pole>`.
  `ChainConfig` zostaje klasą danych z fabrykami `for_o`
  i `for_other_interfixes`.
- [ ] Zamienić funkcję `format_compound_row(word, match)` z
  `compound_detection/functions.py` na metodę `Chain.format_row(word)`
  (polecenie użytkownika 2026-12-23). Zaktualizować oba wywołania
  w `process_word_for_compounds` i usunąć stary eksport. Zachować
  kolejność kolumn, `MORPH_SEPARATOR` i liczbę rdzeni
  `(len(parts) + 1) // 2`.
- Wybrana postać:

  ```python
  class Chain(NamedTuple):
      start: int
      end: int
      parts: tuple[str, ...]

      def pick_longer(self, best: Chain | None) -> Chain: ...

      @classmethod
      def find(
          cls,
          word: str,
          boundaries: Boundaries,
          config: ChainConfig,
          suf_splits: MorphSplits,
      ) -> Chain | None: ...

      def format_row(self, word: str) -> str: ...
  ```

  Metodę wywołuje się na kandydacie, bo dotychczasowy najlepszy łańcuch
  może być `None`: `best = candidate.pick_longer(best)`.
  `NamedTuple` zachowuje porównywanie z krotką i rozpakowanie.
- W `Chain.find` tworzyć `cls(...)` i używać nazw pól zamiast indeksów.
  Moduł `chain_config.py` nie importuje już `Chain`, a `chain.py`
  importuje `ChainConfig` tylko do adnotacji, więc cykl nie powstaje.
- Zaktualizować oba wywołania `find_chain`
  w `process_word_for_compounds` i import w
  `compound_detection/functions.py`, eksport `Chain`
  w `pipeline/__init__.py` oraz `compound_detection/__init__.py`
  (dodać `Chain`, usunąć `pick_longer`). Nie zostawiać aliasów.
- Dostosować testy `pick_longer` i `find_chain`
  w `tests/test_compound_detection.py`.
- Zachować regułę remisu: przy równej długości wygrywa dotychczasowy
  najlepszy łańcuch. Zachować wynik `None` bez interfiksów i kolejność
  przeszukiwania. Wyniki etapu 03c mają być identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_compound_detection.py`
  i `test_golden.py`.

### REF-328 — funkcje etapu 03b na rzecz istniejących metod klas

- [ ] Usunąć z `src/polmorfex/pipeline/derivational_segmentation/functions.py`
  osiem funkcji, które tylko delegują do istniejących metod klas
  (polecenie użytkownika 2026-12-23):

  | Funkcja | Istniejąca metoda |
  | --- | --- |
  | `affixed_pairs` | `Pair.from_table` |
  | `write_deferred_tables` | `DeferredSummaries.write` |
  | `sort_words` | `SortContext.sort_words` (zwraca `SortedOutputs`) |
  | `segmentation_summary` | `SegmentationContext.summary` |
  | `classify_direct_word` | `SortContext.classify_direct_word` |
  | `write_morph_tables` | `SortContext.write_morph_tables` |
  | `record_cuts` | `CutSets.record` |
  | `collect_cuts` | `CutSets.collect` |

- Stan 2026-12-23: żadna z tych funkcji nie jest wywoływana w `src` ani
  `tests`, a `segment_derivations` korzysta wprost z metod. Nie dodawać
  drugich metod o tej samej treści.
- `sort_words` zostaje w `SortContext`, a nie w `SortedOutputs`:
  zapisuje do tabel i liczników kontekstu, a `SortedOutputs`
  to tylko jego wynik. `sort_context.py` importuje `SortedOutputs`,
  więc odwrotna zależność utworzyłaby cykl.
- Usunąć eksporty z `derivational_segmentation/__init__.py` i importy,
  które staną się zbędne w `functions.py`. Nie zostawiać aliasów.
- W `functions.py` zostają `open_segmentation_tables`
  i `write_interfix_table`, używane przez punkt wejścia etapu.
  `segmentation_result` i `segment_derivations` obejmuje REF-321.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_derivational_segmentation.py`
  i `test_golden.py`.

Zadania REF-329–332 to wynik przeglądu 32 funkcji z
`src/polmorfex/pipeline/inflectional_segmentation/functions.py`
(polecenie użytkownika 2026-12-23). Wykonywać je po kolei, po REF-323,
REF-305 i REF-306. Czyste funkcje działające na napisach i słownikach
(m.in. `base_stem`, `split_inflection`, `peel_clitics`,
`render_propagated`, `iter_sorted_pairs`) zostają funkcjami, bo nie mają
klasy, do której by należały.

### REF-329 — usunąć nieużywane funkcje etapu 03d

- [ ] Usunąć z `inflectional_segmentation/functions.py` funkcje
  `load_identity_pos` i `load_tagged_pairs` oraz ich eksporty.
  Nikt ich nie wywołuje w `src` ani `tests`: mapę POS zwraca
  `load_identity_forms`, a pary `load_tagged_pairs_with_meta`.
- [ ] Usunąć klasę `TaggedPairs` z `named_tuples.py`, bo tworzy ją
  tylko `load_tagged_pairs`.
- [ ] Zamienić bezargumentową funkcję `description` na stałą
  `STAGE_DESCRIPTION` w `constants.py`, tak jak w etapie 03b.
  Zachować treść w `SUMMARY.yaml` znak w znak.
- Nieużywaną `inflection_result` usuwa REF-323.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_inflectional_segmentation.py`,
  `test_srp_boundaries.py` i `test_golden.py`.

### REF-330 — wczytywanie danych 03d jako metody klas

- [ ] Zamienić funkcje na metody klasowe typów, które zwracają:
  - `load_identity_forms` → `IdentityForms.load(word_relations_dir)`;
  - `load_tagged_pairs_with_meta` →
    `TaggedPairsWithMeta.load(path, include_tags=...)`.
- Zaktualizować `InflectionInputs.load` i eksporty, usunąć stare funkcje
  bez aliasów. Klasy z metodami przenieść do osobnych modułów pakietu.
- Zachować puste wyniki dla brakujących plików, obsługę starszych tabel
  bez `tags` i `nkjp1m_freq` oraz maski źródeł. Odczyt masek
  w `IdentityForms.load` uprościć przez `SourceColumns` (REF-296),
  jeśli to zadanie jest już wykonane.
- `load_base_cuts` i `load_active_deriv_words` zostają funkcjami, bo
  zwracają zwykły słownik i zbiór.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_inflectional_segmentation.py`,
  `test_srp_boundaries.py` i `test_golden.py`.

### REF-331 — reguły i klasyfikacja 03d jako metody klas

- [ ] Zamienić funkcje na metody klas:

  | Funkcja | Metoda |
  | --- | --- |
  | `discover_inflection_rules` | `InflectionRules.discover` (klasowa) |
  | `classify_pair` | `PairClassification.classify` (klasowa) |
  | `classify_identity` | `IdentityClassification.classify` (klasowa) |
  | `rules_from_context` | `ProcessingContext.rules` |
  | `build_inflection_typed_row` | `ProcessingContext.inflection_typed_row` |

- `InflectionRules.discover` nadal zwraca dwa zestawy reguł: dla słów
  pospolitych i nazw własnych. Trzy klasy przenieść z `dataclasses.py`
  do osobnych modułów; funkcje pomocnicze zostają w `functions.py`.
- Dwie ostatnie funkcje przyjmują cały `ProcessingContext` i czytają
  tylko jego pola oraz argumenty, więc stają się metodami instancji.
- Klasyfikacja ma pozostać bez operacji wejścia i wyjścia, co sprawdza
  `test_srp_boundaries.py`; dostosować w nim wywołania.
- `process_pair` działa dla milionów par, więc nie tworzyć w nim reguł
  od nowa, gdy zostały przekazane argumentem.
- Zaktualizować wywołania w `ProcessingContext` i eksporty. Nie zostawiać
  aliasów. Zachować wyniki etapu 03d.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_inflectional_segmentation.py`,
  `test_srp_boundaries.py` i `test_golden.py`.

### REF-332 — usunąć lokalne importy z klas etapu 03d

- [ ] Przenieść na poziom modułu osiem importów z `functions.py`
  oznaczonych `# noqa: PLC0415`: jeden w `inflection_inputs.py` i siedem
  w `processing_context.py`. Usunąć też komentarze o cyklu.
- Cykl powstawał, bo `functions.py` importował `InflectionInputs`,
  `ProcessingContext`, `OutputTables`, `BuildCounters` i klasy reguł.
  Po REF-323 i REF-329–331 plik zawiera tylko funkcje, które tych klas
  nie potrzebują; usunąć z niego pozostałe takie importy.
- Zadanie zamyka wyjątki opisane w REF-239. Jeśli któryś import nadal
  tworzy cykl, zostawić go i opisać przyczynę we wpisie.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_inflectional_segmentation.py`,
  `test_srp_boundaries.py` i `test_golden.py`.

### REF-333 — klasa jako wynik `ProcessingContext._adverb_segments`

- [ ] Zastąpić wynik metody `_adverb_segments` w
  `src/polmorfex/pipeline/inflectional_segmentation/processing_context.py`,
  obecnie `tuple[tuple[MorphPiece, ...], str]`, klasą. Decyzja
  użytkownika 2026-12-23.
- Dodać klasę danych `AnalyzedSegments` (`frozen=True, slots=True`)
  z polami `pieces: tuple[MorphPiece, ...]` i `analysis_source: str`
  w nowym module `pipeline/morph_stats/analyzed_segments.py`
  i wyeksportować ją z pakietu `morph_stats`, bo użyje jej też etap 04
  (REF-337).
- Jedynym wywołującym jest `_record_adverb`: zamiast rozpakowania krotki
  odczytywać pola przy budowie `TypedSegmentRow`.
- Tę samą parę (segmenty i źródło analizy) wylicza lokalnie
  `build_inflection_typed_row`, po REF-331 metoda
  `ProcessingContext.inflection_typed_row`. Przejście na tę klasę
  opisuje REF-337.
- Zachować kolejność segmentów (prefiks, temat, sufiks), wartości
  `03d_adverb` i `03d_adverb_propagated` oraz zawartość
  `typed_segments.parquet`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_inflectional_segmentation.py` i `test_golden.py`.

Zadania REF-334–336 to wynik przeglądu 17 funkcji z
`src/polmorfex/pipeline/morph_inventory/` (polecenie użytkownika
2026-12-23). Punkt wejścia `build_morph_inventory` obejmuje REF-324.
Funkcjami zostają: `iter_relation_infl_meta` (zwraca iterator),
`clean_tags` (czysta funkcja pomocnicza) oraz
`stream_word_morphs` (łączy opcje, kontekst, kolektor i zapis, więc nie
należy do jednej klasy). Funkcje wczytujące, które przegląd też
zostawiał, użytkownik przeniósł do `StreamAudit` (REF-335), a
`upstream_digests` do `MorphInventoryOptions` (REF-349).

### REF-334 — usunąć nieużywane funkcje etapu 04

- [ ] Usunąć z `morph_inventory/loading.py` funkcję
  `find_seen_deriv_in_infl` i jej eksport z `__init__.py`. Nikt jej nie
  wywołuje w `src` ani `tests`. Słowa bez wpisu fleksyjnego wykrywa
  `iter_with_deriv_fallback` podczas scalania strumieni.
- Drugą nieużywaną funkcję, `read_split_map`, usuwa REF-335.
- Usunąć importy, które przestaną być potrzebne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_morph_inventory.py`,
  `test_stage_boundaries.py`, `test_srp_boundaries.py`
  i `test_golden.py`.

### REF-335 — wczytywanie danych etapu 04 jako metody `StreamAudit` i `DerivationMetadata`

- [ ] Zamienić funkcje z `morph_inventory/loading.py` na metody.
  Decyzja użytkownika 2026-12-23. Zastępuje wcześniejszą wersję, która
  przenosiła scalone wczytywanie do `LoadedSegmentations`, a trzy
  funkcje zostawiała.

  | Funkcja | Metoda |
  | --- | --- |
  | `put_once` | `StreamAudit.put_once(target, key, value, label)` |
  | `load_base_lemma_masks` | `StreamAudit.load_base_lemma_masks(base_lemmas_dir)` |
  | `load_identity_meta` | `StreamAudit.load_identity_meta(word_relations_dir)` |
  | `read_splits_and_masks` | `StreamAudit.read_splits_and_masks(path, cut_masks)` |
  | `load_derivations_compounds_and_masks` | `StreamAudit.load_derivations_compounds_and_masks(derivations_seg_dir, compounds_dir)` |
  | `load_deriv_meta` | `DerivationMetadata.load(word_relations_dir)` (klasowa) |

- [ ] Usunąć `read_split_map` i jej eksport zamiast przenosić: nie ma
  wywołań w `src` ani `tests` (decyzja użytkownika 2026-12-24).
- Parametr `audit` znika razem z domyślnym `None`
  i `audit or StreamAudit()`. Jedyny wywołujący,
  `UpstreamContext.load`, zawsze go przekazuje.
- `DerivationMetadata` przenieść do
  `morph_inventory/derivation_metadata.py`. `LoadedSegmentations`
  zostaje w `named_tuples.py`.
- W `loading.py` zostają `clean_tags` i `iter_relation_infl_meta`
  (oraz `find_seen_deriv_in_infl` do REF-334). `stream_audit.py`
  importuje `clean_tags` z `loading.py`, więc `loading.py` nie może
  importować `StreamAudit`.
- Zaktualizować docstring `StreamAudit`: klasa będzie też wczytywać
  dane, nie tylko liczyć niezgodności (po zmianie około 190 linii).
- `put_once` ma pozostać generyczna i nadal zapisywać ostatnią wartość
  powtórzonego klucza oraz notować go jako `duplicate_key:<etykieta>`.
- Zaktualizować `UpstreamContext.load` i eksporty, bez aliasów. Zachować
  puste wyniki dla brakujących plików i obsługę tabel bez `sources`.
- Prototyp 2026-12-23 przeszedł `ruff check`, `mypy --strict`,
  `lint-imports` i 557 testów, sam i razem z REF-336 i REF-348. Po
  wcięciu dwa docstringi trzeba było skrócić.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_morph_inventory.py`,
  `test_stage_boundaries.py`, `test_srp_boundaries.py`
  i `test_golden.py`.

### REF-336 — strumienie rekordów etapu 04 jako metody `WordRecord`

- [ ] Zamienić funkcje z `morph_inventory/streaming.py` na metody
  `WordRecord` (`pipeline/morph_stats/word_record.py`). Decyzja
  użytkownika 2026-12-23. Zastępuje wcześniejszą wersję zadania, która
  przenosiła trzy z nich do `UpstreamContext`, a `merge_word_streams`
  zostawiała jako funkcję.

  | Funkcja | Metoda |
  | --- | --- |
  | `merge_word_streams` | `merge(streams)` (klasowa) |
  | `iter_typed_segment_records` | `iter_typed(typed_path, ctx)` (klasowa) |
  | `iter_with_deriv_fallback` | `iter_with_deriv_fallback(primary, ctx)` (statyczna) |
  | `iter_merged_word_records` | `iter_merged(opts, ctx)` (klasowa) |

- Metody klasowe tworzą rekordy przez `cls(...)`.
- Dodać metodę `sort_key()` zwracającą `(word, base_lemma,
  analysis_source)`. Zastępuje trzy takie same wyrażenia `lambda`.
- Usunąć parametr `deriv_compound_only` ze `stream_word_morphs`
  i przenoszonych funkcji oraz zmienną o tej nazwie
  z `build_morph_inventory`. Wartość zawsze pochodzi
  z `ctx.deriv_compound_words()`, a po drodze jest sortowana, zamieniana
  na zbiór i sortowana ponownie. `iter_with_deriv_fallback` ma wywołać
  tę metodę raz i raz posortować wynik.
- `stream_word_morphs` zostaje w `streaming.py`. Usunąć eksporty
  `iter_merged_word_records` i `merge_word_streams`, bez aliasów;
  w `test_srp_boundaries.py` użyć `WordRecord.merge`.
- Klasa zostaje w `morph_stats`. `UpstreamContext`
  i `MorphInventoryOptions` importować tylko pod `TYPE_CHECKING`.
  Moduł importuje w czasie działania `iter_typed_segments`,
  a `typed_segments` importuje `MorphPiece` z `morph_stats` (po
  REF-348 ten import to `TypedSegmentRow`). Działa to,
  bo `morph_stats/__init__.py` ładuje `dataclasses` przed
  `word_record`; tej kolejności nie zmieniać.
- Prototyp 2026-12-23 (bez zmiany innych zadań) przeszedł `ruff check`,
  `mypy --strict`, `lint-imports` i 557 testów. Docstringi po wcięciu
  trzeba było skrócić do 72 znaków.
- Zachować leniwe przetwarzanie, kontrolę kolejności, notatki audytu
  i kolejność rekordów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_morph_inventory.py`,
  `test_stage_boundaries.py`, `test_srp_boundaries.py`
  i `test_golden.py`.

### REF-337 — wspólna klasyfikacja i `AnalyzedSegments` w etapach 03d i 04

- [ ] Zastąpić powtórzony kod składania segmentów w etapach 03d i 04
  jedną implementacją w `src/polmorfex/pipeline/morph_stats/`. Decyzja
  użytkownika 2026-12-23. Wykonać po REF-331 i REF-333.

| Wspólny kod | Zastępuje w 03d | Zastępuje w 04 |
| --- | --- | --- |
| funkcja `classify_propagated(clipped, *, is_compound)` | `classify_propagated_source` | `UpstreamContext.classify_propagated` |
| `AnalyzedSegments.from_inflection(parts, spans, *, is_compound, proper)` | składanie w `inflection_typed_row` | `InflSegRow.assemble_pieces` |
| `AnalyzedSegments.from_adverb(prefix, stem, suffix, spans)` | `ProcessingContext._adverb_segments` | składanie w `UpstreamContext.iter_adverbs` |

- `parts` to krotka `(prefix, stem, separator, ending, clitics)`, której
  03d już używa. `spans` to przedziały lematu albo `None`, gdy lemat nie
  ma podziału. `is_compound` oznacza, że lemat jest w `compounds`.
  Dzięki temu `morph_stats` nie zależy od kontekstów obu etapów.
- Klityki etapu 04 pochodzą z kolumny tekstowej: rozdzielić je przez
  `MORPH_SEPARATOR` i pominąć puste przed przekazaniem.
- Zamiast napisów używać stałych `ANALYSIS_*` z `pipeline/constants.py`.
  Dodać brakujące `ANALYSIS_ADVERB`, `ANALYSIS_ADVERB_PROPAGATED`
  i `ANALYSIS_UNINFLECTED` oraz użyć ich także w `streaming.py` (po
  REF-336 `morph_stats/word_record.py`),
  `upstream_context.py`, `processing_context.py`
  i `morph_stats/record_context.py`. Wartości się nie zmieniają.
- Usunąć zastąpione funkcje i metody bez aliasów. Jeśli któraś metoda
  ma zostać, nie może tylko delegować do wspólnego kodu.
- Etap 04 składa segmenty sam tylko wtedy, gdy brakuje
  `typed_segments.parquet`; zachować tę ścieżkę. Dodać testy
  jednostkowe wspólnego kodu: nazwa własna, lemat bez podziału, każda
  etykieta propagacji, separator, klityki i przysłówek w obu wariantach.
- Zachować kolejność i pola `MorphPiece` oraz wyniki obu etapów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_inflectional_segmentation.py`,
  `test_morph_inventory.py` i `test_golden.py`.

Zadania REF-338–339 to wynik przeglądu 7 funkcji z
`src/polmorfex/pipeline/morph_stats/` (polecenie użytkownika
2026-12-23). Wszystkie są używane. Funkcjami zostają `format_counter`,
`add_pos` i `add_gram_classes`, bo działają na dowolnym liczniku
`Counter[str]`, oraz `clip_spans`, bo działa na krotce przedziałów,
a przycinanie pojedynczego przedziału jest już metodą
`TypedSpan.clip_to`.

### REF-338 — klasa `RoleSets` zamiast słownika ról morfów

- [ ] Dodać w `src/polmorfex/pipeline/morph_stats/role_sets.py`
  zamrożoną klasę danych `RoleSets` z polem
  `by_role: dict[str, set[str]]` i metodami:

  | Metoda | Zastępuje |
  | --- | --- |
  | `others(morph, own_role)` | funkcję `other_roles` z `functions.py` |
  | `roles_of(morph)` | wybór ról morfu w `_write_morph_roles` i ich liczenie w `inventory_summary` |
  | `all_morphs()` | sumę zbiorów powtórzoną w tych samych dwóch miejscach |

- `RoleStats.role_sets()` ma zwracać `RoleSets`. Zbiory nadal budować
  raz na zapis tabel i przekazywać gotowy obiekt, a nie liczyć ich przy
  każdym morfie.
- Zaktualizować typ parametru `role_sets` w `RoleStats.inventory_summary`
  i metodach `MorphTableWriter` oraz eksporty; usunąć `other_roles` bez
  aliasu.
- Zachować kolejność `ROLE_ORDER`, pominięcie końcówki zerowej
  i separatorów, pustą komórkę dla morfu bez innych ról i wyniki tabel.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_morph_inventory.py` i `test_golden.py`.

### REF-339 — `format_examples` jako metoda `BaseMorphStats`

- [ ] Zamienić `format_examples(examples)` z `morph_stats/counters.py`
  na metodę `BaseMorphStats.format_examples(public_sources=None)`.
  `add_example`, wcześniej też tutaj, przechodzi do `ExampleKey`
  (REF-345, polecenie użytkownika 2026-12-23).
- `format_examples` wywołuje osiem razy `MorphTableWriter`: siedem razy
  dla wszystkich przykładów i raz, w `_write_role_table`, dla próbki.
  Podana maska `public_sources` ma zostawiać tylko przykłady
  z publicznych źródeł, co zastąpi filtr w `_write_role_table`.
- Próbka nie może ujawnić przykładu z zamkniętego źródła. Maska `0` to
  brak publicznych źródeł, a nie brak filtra, więc sprawdzać
  `is None`, nie prawdziwość.
- Zachować kolejność przykładów. Zaktualizować eksporty, nie zostawiać
  aliasów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_morph_inventory.py` i `test_golden.py`.

### REF-340 — `lift_of` jako metoda klasowa `Lift`, bez `splitter`

- [ ] Zamienić funkcję `lift_of` z
  `src/polmorfex/pipeline/lifted_tables/registry.py` na metodę klasową
  `Lift.of(source, path="")` w `lifted_tables/lift.py`. Decyzja
  użytkownika 2026-12-23.
- [ ] Usunąć także funkcję `splitter` z `registry.py`. Byłaby tylko
  skrótem do `Lift.of(source, path).split_cells`; wpisać to wyrażenie
  w miejscach wywołań. Decyzja użytkownika 2026-12-23.
- [ ] Usunąć importy obu funkcji i ich wpisy w `__all__`
  w `lifted_tables/__init__.py`. Nie zostawiać aliasów.
- Rejestr ma należeć do klasy, jak w REF-314, żeby `lift.py` nie
  importował `registry.py`:

  ```python
  registry: ClassVar[SourceRegistry[Lift]] = SourceRegistry("LIFTS", {})
  ```

  W `registry.py` ustawić `LIFTS = Lift.registry`. Nazwa `LIFTS` i jej
  eksport zostają, bo używają jej moduły źródeł.
- Zaktualizować wywołania w `source_words/reshape.py` oraz
  w `test_korba.py`, `test_kaikki_enwiktionary.py`
  i `test_plwordnet.py` z `tests/source_modules/`.
- Pole `Reshape.splitter` i typ `Splitter` zostają: pole wybiera funkcję
  podziału dla tabeli i używa go `source_words/functions.py`.
- Zachować wybór ustawień tabeli po nazwie pliku bez rozszerzenia
  i powrót do ustawień źródła, gdy tabela nie ma własnych.
- Prototyp tej postaci, już bez `splitter` (kopia repozytorium,
  2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i `pytest` (557 testów)
  przeszły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_plwordnet.py`
  i `test_source_words.py`.

### REF-341 — przenieść `kaikki_keys.py` do pakietów źródeł Kaikki

- [ ] Przenieść stałe z
  `src/polmorfex/pipeline/lifted_tables/kaikki_keys.py` do
  `src/polmorfex/source_modules/` i usunąć stary plik. Decyzja
  użytkownika 2026-12-23. Plik zawiera 21 stałych i żadna nie jest
  wspólna dla obu źródeł, więc rozdzielić go według przedrostka:
  - `KAIKKI_EN_*` (13) → `kaikki_enwiktionary/constants.py`;
  - `KAIKKI_PL_*` (8) → `kaikki_plwiktionary/constants.py`.
- Nie tworzyć dla nich `_families/kaikki/`. Zmienia to ustalenie z SRC-07
  i SRC-08, które zaliczały ten plik do kodu wspólnego.
- Zaktualizować importy w `__init__.py` obu pakietów
  i w `tests/test_singleton_lists.py`. Nie zostawiać reeksportu
  w `lifted_tables`. Zachować nazwy, wartości, kolejność i komentarze.
- Zmiana plików w `source_modules/` zmienia odcisk kodu wszystkich
  etapów (`run_manifest.code_fingerprint`), więc następny przebieg uzna
  je za nieaktualne. Dane się nie zmieniają.
- Prototyp (kopia repozytorium, 2026-12-23): wartości wszystkich stałych
  identyczne; Ruff, `mypy --strict src tests`, `lint-imports` i `pytest`
  (557 testów) przeszły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_kaikki_enwiktionary.py`,
  `test_singleton_lists.py` i `test_source_modules.py`.

### REF-342 — klasa `Row` z metodami składania i odczytu kolumn

- [ ] Zamienić alias `type Row = dict[str, str]` z
  `src/polmorfex/pipeline/types.py` na klasę `Row(dict[str, str])` w
  `src/polmorfex/pipeline/lifted_tables/row.py`. Decyzja użytkownika
  2026-12-23.
- [ ] Zamienić funkcje z `lifted_tables/join.py` na metody `Row`:
  `join_cells`, `join_column`, `join_labelled`, `join_features`,
  `join_list` i `join_object`. Argument `cells` staje się `self`,
  a `join_cells` zwraca `Row`.
- [ ] Zamienić funkcje z `normalized_words/functions.py` na metody `Row`
  (polecenie użytkownika 2026-12-23):

  | Funkcja | Metoda |
  | --- | --- |
  | `text(row, name)` | `row.text(name)` |
  | `json_fields(row)` | `row.json_fields()` |
  | `tabular(row, columns, parser)` | `row.tabular(columns, parser)` |
  | `records(rows)` | statyczna `Row.records(rows)` |
  | `adapt(rows, adapter, …)` | klasowa `Row.adapt(rows, adapter, …)` |

  Rejestracje adapterów używają `partial(Row.adapt, adapter=…)`.
  W `functions.py` zostaje tylko `element`, którego polecenie nie
  obejmuje.
- Wykonać po REF-352 i zmienić jego sygnaturę na
  `Normalized.normalize_words(source, rows)`. TSV ma czytać nowa metoda
  klasowa `Row.read(path)`. Powód: `Row.adapt` tworzy `Normalized`, więc
  `normalized.py` nie może importować `Row` w czasie działania.
- W `join.py` zostają `original_columns`, `lifted_columns` i `build`,
  które nie działają na wierszu. `row.py` importuje z niego `build`, więc
  `join.py` nie może importować `Row`.
- `row.py` zostaje w `lifted_tables`. W `pipeline/row.py` powstaje cykl
  importów, gdy `lift.py` importuje `Row` w czasie działania (sprawdzone
  na prototypie).
- Dziedziczenie po `dict` zachowuje odczyt i zapis komórek w całym kodzie.
  Uwaga: `row | inne` i `{**row, …}` zwracają zwykły `dict`, więc
  adaptery i `Row.adapt` muszą z nich tworzyć `Row(...)`.
- W `read_tsv_records` (`word_extraction/raw_records.py`; po REF-373
  `Record.read_tsv`) wiersz powstaje jako `dict(...)`, a `_restore_cells`
  (po REF-373 `restore_cells`) i `expand_mapped_cells` zwracają
  `dict`; bez zmiany na `Row` metoda `join_cells` nie istnieje w czasie
  działania. `join_unwrapped_objects` w `singleton_lists/functions.py`
  też ma używać `Row`.
- Testy, które wywołują adaptery ze zwykłym słownikiem
  (`test_rich_sources.py`, `source_modules/test_obserwatorium_uw.py`),
  mają tworzyć `Row`.
- Po zmianie aliasu i metod z `normalized_words` `mypy` zgłasza 96 błędów
  w 39 plikach: zwykły słownik trafia do parametru `Row`. Funkcje, które
  tylko czytają komórki i nie wołają metod `Row`, powinny przyjmować
  `Mapping[str, str]`; pozostałe miejsca mają tworzyć `Row`. Nie używać
  `cast` ani `type: ignore`.
- Zaktualizować importy i eksporty, usunąć stare funkcje bez aliasów.
- Prototyp (kopia repozytorium, 2026-12-23): dla metod z
  `normalized_words` 557 testów i `lint-imports` przeszły po opakowaniu
  słowników w testach; dla metod z `join.py` `pytest` przeszedł
  w osobnym prototypie. Błędów `mypy` nie poprawiano. Pomiar dla
  12 kolumn: utworzenie 341 ns zamiast 319, odczyt 191 zamiast 182,
  `pickle` w obie strony 2,1 µs zamiast 1,0. Przed zakończeniem porównać
  czas etapów 00b i 00c na próbce.
- Wykonać przed REF-340 albo po nim, nie równolegle: oba zmieniają
  `lift.py`.
- REF-377: `types.py` nie może importować `Row`; aliasy, które się
  do niej odwołują, przenieść zgodnie z REF-377.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`,
  `test_singleton_lists.py`, `test_parsed_sources.py`
  i `test_golden.py`.

### REF-343 — klasa `Keys` z metodą `kept_keys`

- [ ] Zamienić alias `Keys` z `src/polmorfex/pipeline/types.py` na klasę
  `Keys(dict[str, tuple[str, ...]])` w `lifted_tables/keys.py`,
  a funkcję `kept_keys` z `lifted_tables/functions.py` na jej metodę
  `kept_keys(skip, drop)`, która zwraca `Keys`. Decyzja użytkownika
  2026-12-23.
- Klasą mają być tylko `KAIKKI_EN_LISTS` i `KAIKKI_PL_LISTS`, bo tylko dla
  nich wywołuje się tę metodę, np.
  `KAIKKI_EN_LISTS.kept_keys(KAIKKI_EN_SKIP, KAIKKI_EN_DROP)`.
- Pola `Lift` (`lists`, `objects`, `skip`, `features`, `labelled`) i stałe
  `KAIKKI_*_SKIP` opisać typem `Mapping[str, tuple[str, ...]]`. Moduły
  źródeł mogą wtedy nadal podawać zwykłe słowniki.
- Zaktualizować eksporty `lifted_tables/__init__.py` i rejestracje obu
  źródeł Kaikki. Usunąć starą funkcję i alias typu. Zachować kolejność
  kolumn i kluczy.
- REF-341 przenosi te same stałe; po nim zmieniać je w pakietach źródeł.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i `pytest` (557 testów)
  przeszły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_kaikki_enwiktionary.py`
  i `test_source_words.py`.

### REF-344 — przenieść stałe źródeł z `lifted_tables/constants.py`

- [ ] Przenieść z `src/polmorfex/pipeline/lifted_tables/constants.py`
  stałe pojedynczych źródeł do `constants.py` w pakietach
  `src/polmorfex/source_modules/<id>/`. Decyzja użytkownika 2026-12-23.

  | Stałe | Pakiet źródła |
  | --- | --- |
  | `NKJP_NS`, `KORBA_ATTRIBUTES`, `KORBA_CHILDREN` | `korba` (nowy plik) |
  | `PLWN_SENSE_ATTRIBUTES`, `PLWN_RELATION_ATTRIBUTES` | `plwordnet` |
  | `OBSERVATORIUM_LABELS`, `OBSERVATORIUM_SENSE_LABELS`, `OBSERVATORIUM_DROPPED_LABELS`, `OBSERVATORIUM_SKIP` | `obserwatorium_uw` |
  | `UD_FEATURES` | `unisegments_metamorphosis` (nowy plik) |

- `PLWN_DC` przenieść do `pipeline/plwordnet_cleanup.py`, a nie do pakietu
  źródła. Używa jej ten moduł rdzenia, a import z `source_modules`
  uruchamia rejestrację wszystkich źródeł i grozi cyklem. Pakiet
  `plwordnet` ma ją stamtąd importować i użyć jej w `PLWN_DC_TYPE`
  i `PLWN_DC_DESCRIPTION`, które dziś powtarzają cały adres.
- W `lifted_tables/constants.py` zostają separatory, klucze podsumowania
  (`*_KEY`) i `LABEL_VALUES`. Usunąć eksporty przeniesionych stałych
  z `lifted_tables/__init__.py`, bez aliasów.
- Etykiety `OBSERVATORIUM_SEE_ALSO_LABEL` i `OBSERVATORIUM_VARIANT_LABEL`
  przenosi z `core/constants.py` REF-301. Do tego czasu importować je
  z `core`.
- Zachować wartości i kolejność, bo wyznaczają kolejność kolumn 00b.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i `pytest` (557 testów)
  przeszły; bez uproszczenia `PLWN_DC_TYPE` i `PLWN_DC_DESCRIPTION`.
- REF-379 przenosi `plwordnet_cleanup` do pakietu źródła; wtedy
  `PLWN_DC` trafia do `source_modules/plwordnet/constants.py`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`,
  `test_source_words.py` i `test_golden.py`.

### REF-345 — `ExampleKey` jako klasa z metodą `add_to`

- [ ] Zamienić alias `ExampleKey` z `src/polmorfex/pipeline/types.py` na
  klasę w nowym pliku `morph_stats/example_key.py`, a funkcję
  `add_example` z `morph_stats/counters.py` na jej metodę (polecenia
  użytkownika 2026-12-23). Klasa jest `NamedTuple`, bo kolejność pól
  wyznacza ranking. Używa jej tylko `morph_stats`.

  ```python
  class ExampleKey(NamedTuple):
      """An example word; the field order is the ranking order."""

      outside_nkjp: bool
      negated_freq: int
      word_len: int
      morphs: str
      shown_mask: int

      def add_to(self, examples: list[ExampleKey], limit: int) -> None:
          """Add this example to ``examples``, up to ``limit``."""
  ```

- Metoda `candidate.add_to(examples, limit)` zastępuje
  `add_example(examples, candidate, limit)`. Nazwa `add_to`, bo
  `example.add_example(examples)` czyta się na odwrót. Jedynym
  wywołującym jest `BaseMorphStats.record_common`.
- Nie zmieniać kolejności pól: sortowanie i porównanie krotek wybiera
  przykłady, najpierw z NKJP, potem częstsze i krótsze.
- Zastąpić odczyty po numerach nazwami pól: `[3]` to `morphs`, a `[4]` to
  `shown_mask`. Są w `add_example`, `format_examples`,
  `BaseMorphStats.record_common` i `MorphTableWriter._write_role_table`.
- W `add_to` łączyć źródła powtórzonego przykładu przez `_replace`,
  a w `RecordContext.from_record` tworzyć `ExampleKey` z
  `outside_nkjp=not in_nkjp`.
- Usunąć alias z `pipeline/types.py` i eksport `add_example`,
  a wyeksportować `ExampleKey` z `morph_stats`. REF-339 przenosi
  `format_examples`; zadanie wykonane jako drugie ma uwzględnić
  pierwsze.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i `pytest` (557 testów)
  przeszły, a dla 20 000 sztucznych kandydatów lista przykładów była
  taka sama. Jedno wywołanie trwa 234 ns zamiast 179 ns (odczyt po
  nazwach i `_replace`); utworzenie klucza 121 ns zamiast 23 ns.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_morph_inventory.py`
  i `test_golden.py`.

### REF-346 — `manual_segmentations`: klasy zamiast krotek i metody klas

Zmiany dotyczą funkcji z
`src/polmorfex/pipeline/manual_segmentations/functions.py`. Decyzja
użytkownika 2026-12-23.

- [ ] Zastąpić zagnieżdżone krotki i parę słowników zamrożonymi klasami
  danych (`frozen=True, slots=True`), każda w osobnym module pakietu:

  | Funkcja | Zmiana | Pola klasy |
  | --- | --- | --- |
  | `intervals` | wynikiem jest `Intervals` | `runs: tuple[tuple[int, int], ...]` |
  | `format_spans` | argumentem jest `SegmentSpans` | `segments: tuple[Intervals, ...] = ()` |
  | `write_manual_segmentations` | zwraca `ManualSegmentations` | `table`, `coverage`: `dict[str, object]` |

- [ ] Pole `Annotation.spans` opisać typem `SegmentSpans`
  z `field(default_factory=SegmentSpans)`; samo `SegmentSpans()` jako
  wartość domyślną odrzuca Ruff (RUF009).
- [ ] Zamienić na metody nowych klas (decyzja użytkownika 2026-12-23):

  | Funkcja | Metoda |
  | --- | --- |
  | `intervals(indexes)` | klasowa `Intervals.from_indexes(indexes)` |
  | `format_spans(spans)` | `SegmentSpans.format()` |

- [ ] Przenieść funkcje do klasy `Annotation`:

  | Funkcja | Metoda |
  | --- | --- |
  | `annotation_of(source, rows)` | istniejąca `Annotation.from_row`; funkcja tylko do niej deleguje |
  | `batch_annotation_rows(batch)` | statyczna `Annotation.rows_of(batch)` |
  | `read_annotations(parsed_sources_dir)` | klasowa `Annotation.read(parsed_sources_dir)` |

- [ ] Usunąć stare funkcje i ich eksporty z `__init__.py`, bez aliasów.
  Wyeksportować trzy nowe klasy.
- `functions.py` nie będzie już tworzyć `Annotation`, więc ma importować
  ją tylko pod `TYPE_CHECKING`. Dzięki temu znika cykl: w `annotation.py`
  usunąć oba lokalne importy z `noqa: PLC0415`, a `partition`
  importować na początku pliku.
- Zaktualizować `morph_inventory/functions.py` (`Annotation.read` oraz
  `result.table` i `result.coverage` zamiast rozpakowania),
  `tests/test_manual_segmentations.py` i `annotation` w
  `tests/test_helpers.py`.
- Zachować zapis przedziałów (`0:2,3:4+2:3`), grupowanie wierszy rekordu,
  tabelę, próbkę publiczną i podsumowanie YAML.
- REF-314 zmienia `spec_of`, a REF-324 punkt wejścia etapu 04 w tych
  samych plikach; użyć nazw obowiązujących w chwili wykonania.
- Prototyp tej postaci (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i `pytest` (557 testów)
  przeszły; import modułów pakietu osobno nie ujawnił cyklu.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_manual_segmentations.py`,
  `test_morph_inventory.py` i `test_golden.py`.

### REF-347 — pozostałe funkcje `manual_segmentations` jako metody klas

Wynik przeglądu pozostałych 7 funkcji z
`src/polmorfex/pipeline/manual_segmentations/functions.py` (polecenie
użytkownika 2026-12-23). Wszystkie są używane, ale żadna nie musi zostać
funkcją. Wykonać po REF-346.

| Funkcja | Zmiana |
| --- | --- |
| `partition` | klasowa `SegmentSpans.partition(word, spans)` |
| `boundary_tables` | usunąć; powtarza `parsed_table_paths` z etapu 00c |
| `find`, `lemma_families`, `split_of` | nowa klasa `LemmaFamilies` |
| `write_manual_segmentations` | klasowa `ManualSegmentations.write(...)` |
| `coverage_of` | nowa klasa `SourceCoverage` |

- [ ] `SegmentSpans.partition(word, spans)` ma przyjmować
  `Sequence[Sequence[int]]`, czyli wprost `morph.span`, i zwracać
  `SegmentSpans | None`. Usunąć opakowywanie w `{"span": [...]}`
  i sprawdzanie typów surowego JSON-a: dane pochodzą z typowanej tabeli
  00c. Pusty przedział nadal daje `None`. Tekst segmentu ma zwracać
  nowa metoda `Intervals.cut(word)`.
- [ ] Zamiast `boundary_tables` przekazywać
  `sources_with(Capability.BOUNDARIES)` do `parsed_word_batch_inputs`
  w `Annotation.read` i do `parsed_table_paths`
  w `morph_inventory/digests.py` (po REF-349 w
  `MorphInventoryOptions.upstream_digests`). `SUMMARY.yaml` etapu 00c będzie
  czytany w `Annotation.read` raz, a nie dwa razy. Czytelny
  `ValueError` o braku tego pliku przenieść do `parsed_table_paths`.
- [ ] Dodać `LemmaFamilies` (`lemma_families.py`) z polem
  `parents: dict[str, str]`, metodą klasową `from_groups(groups)`
  i metodami `find(lemma)`, `split_of(lemma)` oraz `count()`.
  `split_of` przyjmuje lemat i sama znajduje jego rodzinę. `find` nie
  dodaje nieznanych lematów, tylko zgłasza `KeyError`.
- [ ] Dodać `SourceCoverage` (`source_coverage.py`) z licznikami
  `status`, `reasons` i `split`, metodą `add(status, reason, split)`
  i `summary()`. Zastępuje jeden licznik z kluczami `status:…`,
  `reason:…` i `split:…`. `counts_with_prefix` zostaje, bo używa go
  etap 01.
- [ ] W `ManualSegmentations.write` otwierać pliki przez
  `with ExitStack() as stack`, jak w innych etapach. Dziś
  `stack.close()` nie wykona się po wyjątku.
- [ ] Naprawić kontrolę `lemmas_in_both_splits`. Dziś zawsze daje 0, bo
  porównuje wartość ze słownika lematów z nią samą. Dla każdego lematu
  adnotacji zbierać podział przypisany całej adnotacji, czyli ten, który
  trafia do tabeli. Poprawny wynik nadal wynosi 0.
- [ ] Usunąć `functions.py`, bo zostanie pusty, oraz eksporty
  i wywołania starych nazw, bez aliasów. Zaktualizować
  `morph_inventory/functions.py`, `morph_inventory/digests.py`
  i `tests/test_manual_segmentations.py`.
- Zachować tabelę, próbkę publiczną, kolejność i strukturę
  `SUMMARY.yaml`.
- Prototyp tej postaci razem z REF-346 (kopia repozytorium,
  2026-12-23): Ruff, `mypy --strict src tests`, `lint-imports`
  i `pytest` (557 testów) przeszły. Dla 181 adnotacji z obecnego 00c
  i sztucznych podziałów heurystycznych tabela, próbka i podsumowanie
  były identyczne jak przed zmianą.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_manual_segmentations.py`,
  `test_morph_inventory.py`, `test_parsed_sources.py`
  i `test_golden.py`.

### REF-348 — odczyt `typed_segments.parquet` jako metody `TypedSegmentRow`

Wynik przeglądu 2 funkcji z `src/polmorfex/pipeline/typed_segments/`
(polecenie użytkownika 2026-12-23). Obie są używane, żadna nie musi
zostać funkcją.

- [ ] Zamienić funkcje z `typed_segments/functions.py` na metody klasowe:

  | Funkcja | Metoda | Uzasadnienie |
  | --- | --- | --- |
  | `iter_typed_segments` | `TypedSegmentRow.read(path)` | tworzy wiersze tej klasy, jak `Annotation.read` |
  | `iter_row_groups` | `TypedSegmentRow.read_row_groups(path, row_groups)` | wywołuje ją tylko powyższa; eksport nie ma użytkowników |

- Dekodowanie kolumny `segments` wydzielić do statycznej
  `_decode_segments(column)`.
- Przenieść klasę z `named_tuples.py` do
  `typed_segments/typed_segment_row.py`; usunąć `named_tuples.py`
  i `functions.py`. Usunąć eksporty obu funkcji, bez aliasów.
- Uprościć dekodowanie: czytać kolumny w kolejności
  `cls._fields[:-1]` i budować wiersze przez `cls._make`. Liczba `cast`
  spada z 18 do 3. `segments` musi zostać ostatnim polem, a nazwy
  i kolejność pól muszą zgadzać się z `TYPED_SEGMENTS_SCHEMA`; dodać
  test porównujący `TYPED_SEGMENTS_SCHEMA.names` z
  `TypedSegmentRow._fields`.
- Zaktualizować wywołanie w `morph_inventory/streaming.py` (po REF-336
  w `morph_stats/word_record.py`) i `test_morph_inventory.py`.
- Pomiar 2026-12-23 na `data/stages/03d_inflections`: wszystkie
  4 385 820 wierszy identyczne jak w obecnym kodzie; odczyt 322 588
  wierszy z sześciu grup trwa 0,62 s zamiast 0,70 s (mediana z 5 prób).
- Prototyp przeszedł `ruff check`, `mypy --strict`, `lint-imports`
  i 557 testów, sam i razem z REF-336.
- Zadanie usuwa plik `typed_segments/functions.py`, więc dotyczące go
  pozycje REF-281 i REF-283 sprawdzić w nowym module.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_morph_inventory.py`
  i `test_golden.py`.

### REF-349 — `upstream_digests` jako metoda `MorphInventoryOptions`

- [ ] Przenieść funkcję `upstream_digests(opts)` z
  `pipeline/morph_inventory/digests.py` do klasy
  `MorphInventoryOptions` w `dataclasses.py` jako metodę
  `upstream_digests(self)` (polecenie użytkownika 2026-12-23).
  Zastępuje to wcześniejszy werdykt z przeglądu REF-334–336, że zostaje
  funkcją.
- Usunąć `digests.py` (nie ma w nim nic więcej) i eksport
  `upstream_digests` z `morph_inventory/__init__.py`, bez aliasu.
- W `morph_inventory/functions.py` (po REF-324 w
  `MorphInventory.build`) wywoływać `opts.upstream_digests()`.
- `dataclasses.py` będzie importować w czasie działania
  `manifest_sha256`, nazwy plików z `core.paths` oraz
  `boundary_tables` z `pipeline.manual_segmentations`. Jeśli najpierw
  zostanie wykonane REF-347, w miejsce `boundary_tables` użyć jego
  `parsed_table_paths`.
- Zachować kolejność, etykiety i skróty w `upstream_inputs`.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły, bez
  cyklu importów. `dataclasses.py` ma po zmianie 146 linii. Po
  przesunięciu kodu do klasy trzeba zawinąć jedną ścieżkę
  (`PREFIX_SUFFIX_SEGMENTATIONS_FILENAME`) i skrócić docstring do
  „Return digests of the upstream tables the inventory used.”.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_morph_inventory.py`
  i `test_golden.py`.

### REF-350 — uprościć `TypedSegmentsWriter` (etap 03d)

Wynik przeglądu `typed_segments/typed_segments_writer.py` (polecenie
użytkownika 2026-12-23). Plik nie ma funkcji poza klasą, a wszystkie
pięć metod jest używanych i zostaje.

- [ ] Usunąć atrybuty `path` i `rows` (z inkrementacją w `write`). Nikt
  ich nie czyta w `src` ani `tests`.
- [ ] W `_flush` zamiast jedenastu list kolumn zbudować słownik
  z `zip(TypedSegmentRow._fields, zip(*self._buffer, strict=True),
  strict=True)`, a tylko kolumnę `segments` złożyć osobno, z krotkami
  `(morph, role, origin, canonical)` w miejsce słowników. To
  odpowiednik dekodowania z REF-348.
- [ ] W `close` zastąpić pętlę wyrażeniem listowym:
  `[[a, b] for a, b in pairwise(starts) if a < b]`.
- `TypedSegmentRow` importować w czasie działania (potrzebne `_fields`),
  po REF-348 z `typed_segment_row.py`.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły. Dla
  393 216 wierszy z obecnego `typed_segments.parquet` plik wynikowy był
  identyczny bajt w bajt, zapis trwał 0,76 s zamiast 1,34 s (mediana
  z 5 przebiegów), a moduł skrócił się z 99 do 76 linii.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_morph_inventory.py`
  i `test_inflectional_segmentation.py`.

### REF-351 — `word_relations`: usunąć martwy kod i przenieść funkcje do klas

Wynik przeglądu funkcji z `src/polmorfex/pipeline/word_relations/`
(polecenie użytkownika 2026-12-23), uzupełniony poleceniami
z 2026-12-24. AUD-11 (commit `4a6e70a`) zastąpił osobne skany jednym,
ale nie usunął starych funkcji.

- [ ] Usunąć siedem funkcji, których produkcja nie wywołuje:

  | Funkcja | Kto ją jeszcze woła |
  | --- | --- |
  | `collect_inflections` | nikt |
  | `load_derivations` | nikt |
  | `partition_removed_rules` | nikt; tylko deleguje |
  | `rich_records` | `collect_inflections` |
  | `collect_pairs` | `collect_inflections`, dwie pomoce testowe |
  | `parsed_morphynet_rows` | `load_derivations` |
  | `parsed_wfn_links` | `load_derivations`, jeden test |

  Razem z nimi usunąć `PairAccumulator.collect` i `worker_output`, typ
  `WorkerOutput` z `pipeline/types.py`, `WORKER_STATE` i eksporty.
  Polecenie z 2026-12-24 przypisywało martwe funkcje do klas i pakietów
  (m.in. `rich_records` do `EntryReader`); zamiast tego zostają
  usunięte. `PartitionedRelations.removed_rules` już istnieje.
- [ ] Pozostałe funkcje zamienić na metody:

  | Funkcja | Metoda |
  | --- | --- |
  | `record_inflection_row` | `Inflection.record_into` (REF-375) |
  | `write_inflection_spill` | `PairAccumulator.write_spill(path, flag)` |
  | `init_allowed_lemmas` | `UnifiedWorkerChunk.init_worker` |
  | `columns_for_source` | `UnifiedWorkerChunk.columns_for_source` |
  | `unified_stage02_inputs` | `UnifiedWorkerChunk.inputs` |
  | `scan_unified_chunk` | `UnifiedWorkerChunk.scan` |
  | `record_batch_derivations` | `UnifiedWorkerChunk.record_batch` |
  | `merge_inflection_chunks` | `CollectedInflections.from_spills` |
  | `merge_tag_strings` | `CollectedInflections._merge_tags` |
  | `split_abbreviations` | `SplitAbbreviations.split` |
  | `filter_inflections` | `FilteredInflections.filter` |
  | `run_unified_scan` | `UnifiedScanResult.run` |
  | `merge_rejected` | `UnifiedScanResult.merged_rejected` |

- [ ] Kod źródeł przenieść do ich pakietów:

  | Kod | Nowe miejsce w `source_modules/` |
  | --- | --- |
  | `load_morphynet_derivations` | `morphynet/derivations.py` |
  | gałąź `morphynet` z `record_batch_derivations` | tamże, jako `parsed_morphynet_rows` |
  | gałąź `polish_wfn` | `polish_wfn/links.py`, jako `parsed_wfn_links` |

  `pipeline` nie importuje pakietów źródeł, więc dodać
  `word_relations/hooks.py` z rejestrami `DERIVATION_ROWS`,
  `DERIVATION_LINKS` i `DERIVATION_LOADERS`. Bez pakietu `morphynet`
  pochodne z niego są puste.
- `stage02_sources` z `constants.py` wstawić do
  `UnifiedWorkerChunk.inputs`. Ma jedno wywołanie na przebieg, więc
  `@cache` nie jest potrzebny.
- `PairAccumulator.record` zostaje jako prywatne `_record`.
- `UnifiedWorkerChunk.allowed` (`ClassVar`) zastępuje słownik
  `WORKER_STATE`.
- Klasy z metodami przenieść do własnych modułów:
  `unified_worker_chunk.py`, `unified_scan_result.py`,
  `collected_inflections.py`, `filtered_inflections.py`
  i `split_abbreviations.py`. W `named_tuples.py` zostają
  `LoadedDerivations` i `MorphyNetDerivations`.
- `build_word_relations` obejmuje REF-320. Po obu zadaniach usunąć
  `functions.py`.
- Testy: `keys_of_entries` i `pairs_of` w `test_helpers.py` mają używać
  `Inflection.record_into`, a `load_morphynet_derivations` importować
  z pakietu źródła. Test linków WFN w `test_canonical_word.py` ma
  wołać `parsed_wfn_links` na partii z `parquet_row` i `arrow_table`.
- SRC-01 i SRC-02 wskazują linie `word_relations/functions.py`; po tym
  zadaniu ten kod jest w `unified_worker_chunk.py`.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły.
  Dla danych testowych i dwóch procesów 48 plików TSV i logów etapu 02
  było identycznych. Pakiet skrócił się z 1140 do 948 linii. Trzeba
  zawinąć opis reguły `abbreviation` i skrócić dwa docstringi.
- Prototyp przeniesienia do pakietów razem z REF-375 (kopia
  repozytorium, 2026-12-24): Ruff, `mypy --strict src tests`,
  `lint-imports` i 557 testów przeszły, 182 pliki były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_base_lemmas_and_relations.py`,
  `test_relations.py`, `test_canonical_word.py` i `test_golden.py`.

### REF-352 — `Normalized` jako klasa z metodą `normalize_words` (etap 00c)

- [ ] Zamienić alias `type Normalized = tuple[Entry, Row]` z
  `pipeline/types.py` na klasę w nowym pliku
  `normalized_words/normalized.py`, a funkcję `normalize_words` z
  `normalized_words/registry.py` na jej metodę klasową (polecenie
  użytkownika 2026-12-23).

  ```python
  class Normalized(NamedTuple):
      """A normalized entry with the provenance of its record."""

      entry: Entry
      origin: Row

      @classmethod
      def normalize_words(
          cls, source: str, path: Path
      ) -> Iterator[Normalized]: ...
  ```

- `NamedTuple` zachowuje rozpakowanie `entry, origin = item`.
  W `sample_rows` zamiast `item[0]` użyć `item.entry` (REF-354
  przenosi tę funkcję do `LineSampler`).
- W `registry.py` zostaje tylko `ADAPTERS`. Zaktualizować eksporty
  `normalized_words`, bez aliasu `normalize_words`.
- Adaptery mają tworzyć `Normalized(...)` zamiast krotek: `adapt`
  w `normalized_words/functions.py`, `kaikki` i `affixes`
  w `adapters.py`, `morphynet`, `ccpl` oraz `entry_of`
  i `plwn_relations` w `plwordnet/normalizer.py`.
- Testy: `test_source_registry.py` i `test_helpers.py` wywołują metodę,
  a `test_parsed_sources.py`, `test_nested_columns.py`,
  `test_kaikki_rich_00c.py` i `source_modules/test_obserwatorium_uw.py`
  tworzą `Normalized` zamiast krotek.
- REF-342 wykonać po tym zadaniu: zmieni `Row` na klasę, a argument
  `path` metody na wiersze (`Row.read(path)`).
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły, bez
  cyklu importów. Utworzenie obiektu trwa 87 ns zamiast 12 ns; przy
  ok. 20 mln rekordów w obecnym 00c to szacunkowo 1,5 s czasu
  procesora na cały etap. Samego etapu nie mierzono.
- REF-377: `types.py` nie może importować `Normalized`; alias
  `Adapter` przenieść do `normalized_words/types.py`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_parsed_sources.py`,
  `test_source_registry.py` i `tests/source_modules/`.

### REF-353 — adaptery 00c rodzin źródeł do `source_modules/_families`

- [ ] Przenieść z `pipeline/normalized_words/adapters.py` do pakietów
  rodzin (polecenie użytkownika 2026-12-23; rodziny według SRC-00):

  | Funkcja | Moduł w `source_modules/_families/` | Źródła |
  | --- | --- | --- |
  | `morfeusz` | `morfeusz/adapter.py` | SGJP, PoliMorf |
  | `kaikki` | `kaikki/adapter.py` | Kaikki EN i PL |
  | `affixes`, `listed` | `wiktionary_affixes/adapter.py` | dwie listy afiksów |
  | `slang` | `slang_dictionaries/adapter.py` | `ojikm_slownik` |
  | `token` | `token_corpora/adapter.py` | `ban_pl`, `8tags` |

  `listed` służy tylko `affixes`, więc idzie razem z nią.
- `slang` ma na `master` jednego użytkownika, ale trafia do rodziny, bo
  SRC-22 wskazuje ją jako wspólną ze źródłem `slangu_pl` z gałęzi.
- Katalog `_families/` jeszcze nie istnieje. `source_modules/__init__.py`
  pomija nazwy zaczynające się od `_`, więc nie wymaga zmian.
- Parametr `reader` funkcji `kaikki` typować jako `type[KaikkiReader]`
  z `readers/lexical` zamiast dwóch klas z pakietów źródeł, żeby rodzina
  od nich nie zależała.
- Po przeniesieniu `adapters.py` jest pusty, więc go usunąć.
  Przeniesienie `token` użytkownik zlecił osobno (2026-12-23).
- Zaktualizować importy w pakietach źródeł i `test_rich_sources.py`,
  bez reeksportów.
- Gałęzie `source/*` importują te funkcje z `adapters.py`; przy
  ponownym włączaniu źródła trzeba poprawić import.
- Po wykonaniu zaktualizować `agents/wiki/moduly-zrodel.md`, które mówi,
  że te adaptery zostają w rdzeniu.
- Powiązane: REF-352 (adaptery tworzą `Normalized`), REF-342 (`text` i
  `records` stają się metodami `Row`); zadanie wykonane później ma
  uwzględnić wcześniejsze. REF-301 przenosi `MORFEUSZ_COLUMNS` do tej
  samej rodziny `morfeusz`; wymienia też `adapters.py`, a ten kod
  będzie już w `_families/morfeusz/adapter.py`.
- Zmiana plików w `source_modules/` zmienia odcisk kodu wszystkich
  etapów (`run_manifest.code_fingerprint`); dane się nie zmieniają.
- Prototyp (kopia repozytorium, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`,
  `test_rich_sources.py` i `test_source_modules.py`.

### REF-354 — funkcje `parsed_sources` jako metody klas

Wynik przeglądu `pipeline/parsed_sources/functions.py` i polecenie
użytkownika o miejscu metod (2026-12-23/24). Wykonać po REF-351
i REF-352. Zastępuje wcześniejszą wersję z klasą `ParsedSampler`.

| Funkcja | Werdykt |
| --- | --- |
| `parse_sources` | REF-318: `ParsedSources.parse` |
| `export` | klasowa `ExportedTable.export` |
| `encode` | `Entry.encode(source)` |
| `encode_field` | `Entry._encode_field` |
| `sample_key` | `Entry.sample_key()` |
| `sample_line` | `Normalized.sample_line(source)` |
| `sample_rows` | `LineSampler.sample_items` |
| `keep_sample_columns` | `LineSampler.keep_columns(kept)` |
| `parsed_table_paths` | `ParsedTables.paths(source_ids)` |
| `parsed_word_batch_inputs` | `ParsedTables.batch_inputs(workers, …)` |
| `parsed_word_inputs` | usunąć |

- [ ] `export` ma zwracać klasę zamiast krotki `(źródło, słownik)`:
  `ExportedTable(NamedTuple)` w `parsed_sources/exported_table.py`
  z polami `source`, `path`, `rows`, `size`, `sha256`, `columns`
  i `sample_file` oraz metodą `summary()`. Metoda zwraca wpis do
  `SUMMARY.yaml` z tymi samymi kluczami co dziś (w tym `bytes`
  i `storage: local`).
- `export` staje się metodą klasową
  `ExportedTable.export(output, public, native, *, threaded)`, jak
  `write_parquet` w `Written`. Zamiast `item: tuple[str, RawSource]`
  bierze `native: RawSource`, bo nazwa źródła jest w `native.source`.
  `parsed_sources.py` z REF-318 przekazuje ją do `parallel_map`.
- [ ] Dodać `Entry.encode`, `Entry.sample_key` i prywatne
  `Entry._encode_field` w `readers/base/entry.py`. Funkcja
  `sample_words.sample_key(words, fallback)` to coś innego i zostaje.
- `readers` nie mogą importować `pipeline`, więc przenieść też:
  `to_arrow`, `pruned` i `render_json` z `pipeline/nested_columns.py`
  do nowego `core/nested_values.py`, a `NESTED`
  z `parsed_parquet/constants.py` do `readers/base/entry.py` (pod
  klasę). Importować je z nowych miejsc, bez reeksportów.
- [ ] Dodać `Normalized.sample_line`.
- [ ] Dodać do `LineSampler` metody
  `sample_items(items, word_of, line_of)` i `keep_columns(kept)`.
  `core` nie zna `Normalized`, więc `sample_items` jest generyczna
  i dostaje dwie funkcje: słowo decydujące o próbce i wiersz próbki.
- Metody nie można nazwać `sample_rows`: `LineSampler` ma już atrybut
  o tej nazwie (licznik), który by ją przesłonił.
- `keep_columns` bierze dotychczasowe kolumny z `self.sample_columns`.
  `invalidate_sample_hash` traci wtedy jedynego użytkownika, więc ją
  usunąć i ustawiać flagę wprost.
- [ ] Dodać `ParsedTables` (`parsed_tables.py`, pole `directory`):
  odczyt katalogu wyjściowego 00c. Używają go etapy 01 i 02,
  `manual_segmentations` i (po REF-347) `upstream_digests`.
- [ ] Usunąć `parsed_word_inputs`. W produkcji wywołują ją tylko dwie
  martwe funkcje z `word_relations` (REF-351). Testy
  (`test_helpers.py`, `test_parsed_sources.py`) mają czytać przez
  `ParsedTables.paths` i `parquet_readers`.
- Testy: `test_parsed_sources.py` i `test_canonical_word.py` wołają
  `entry.encode(…)`, a `test_nested_columns.py` importuje `to_arrow`
  i `render_json` z `core.nested_values`.
- Usunąć eksporty starych nazw, bez aliasów, a po REF-318 także
  `functions.py`.
- `parquet_readers` i `read_parquet`, używane potem tylko w testach,
  usuwa REF-355.
- Powiązane: REF-347 i REF-349 (`parsed_table_paths` to odtąd
  `ParsedTables.paths`), REF-355 i REF-356 (`NESTED` i `to_arrow`
  z nowych miejsc), REF-290 (`to_arrow` zmienia moduł). Zadanie
  wykonane później ma uwzględnić wcześniejsze.
- Prototyp (kopia repozytorium z wykonanym REF-352, 2026-12-24):
  przeniesienia, `ExportedTable.export` i `ParsedTables` razem. Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły, bez
  cyklu importów. Dla danych testowych i czterech procesów 182 pliki
  TSV, Parquet i logów z etapów 00b–04 były identyczne. Usunięcie
  `parsed_word_inputs` razem z jej martwymi użytkownikami sprawdzono
  osobno (z REF-351, 2026-12-23).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_parsed_sources.py`,
  `test_canonical_word.py`, `test_nested_columns.py`
  i `test_golden.py`.

### REF-355 — `parsed_parquet/reading.py`: klasy `ParsedBatch` i `ParquetRanges`

Polecenie użytkownika 2026-12-23 (klasa jako wynik `parquet_ranges`)
i przegląd funkcji `parsed_parquet` z tego samego dnia. Wykonać po
REF-354.

| Funkcja | Werdykt |
| --- | --- |
| `decode_links` | `ParsedBatch.links()` |
| `decode_inflection` | `ParsedBatch.inflections()` |
| `decode_nested` | `analyses()`, `relations()`, `morphs()` i `_nested` |
| `batch_entries` | `ParsedBatch.entries()` |
| `grouped_values` | `ParsedBatch._grouped` |
| `parquet_ranges` | klasowa `ParquetRanges.load(path, workers, columns)` |
| `parquet_batch_readers` | `ParquetRanges.batch_readers()` |
| `read_parquet_batches` | statyczna `ParquetRanges.read_batches` |
| `check_schema` | `ParquetRanges._check_schema` |
| `parquet_readers`, `read_parquet` | usunąć |

- [ ] Dodać `ParsedBatch` (`parsed_batch.py`, pole
  `batch: pa.RecordBatch`). Wywołania w etapach 01 i 02 oraz
  `manual_segmentations` to np. `ParsedBatch(batch).analyses()`. Znika
  przy tym 10 `cast` w miejscach wywołań.
- [ ] Dodać `ParquetRanges(NamedTuple)` (`parquet_ranges.py`) z polami
  `path`, `columns` i `groups`. Zastępuje krotkę zwracaną przez
  `parquet_ranges`.
- `parquet_readers` i `read_parquet` po REF-354 są używane tylko
  w testach. Testy dostają małą funkcję pomocniczą w `tests/`, która
  buduje czytniki z `batch_readers()` i `ParsedBatch.entries()`.
- Usunąć `reading.py` i eksporty starych nazw, bez aliasów.
- Powiązane: REF-351 (`record_batch` używa `ParsedBatch`), REF-354
  (`ParsedTables.batch_inputs` woła
  `ParquetRanges.load(…).batch_readers()`).
- Prototyp (kopia repozytorium z wykonanymi REF-351 i REF-354,
  2026-12-23): Ruff, `mypy --strict src tests`, `lint-imports`
  i 557 testów przeszły. Dla danych testowych i czterech procesów
  182 pliki TSV, Parquet i logów z etapów 00b–04 były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_parsed_sources.py`,
  `test_nested_columns.py` i `test_golden.py`.

### REF-356 — `parsed_parquet/functions.py`: metody klas i prostsze typy

Polecenia użytkownika 2026-12-23 i przegląd funkcji `parsed_parquet`
z tego samego dnia. Wykonać po REF-352, które tworzy klasę
`Normalized`.

| Funkcja | Werdykt |
| --- | --- |
| `parquet_row` | `Normalized.parquet_row(source)` |
| `write_parquet` | klasowa `Written.write_parquet` |
| `arrow_table` | statyczna `Written.arrow_table` |
| `has_values` | `Written._has_values` |
| `keep_columns` | `Written._keep_columns` |
| `encode_batches` | usunąć; jedno `pool.map` w `write_parquet` |

- [ ] `Written` przenieść z `named_tuples.py` do
  `parsed_parquet/written.py` razem z metodami i stałą `COMPUTE`.
  Potrzebne tylko tam. Usunąć `functions.py`, a po REF-355 także
  `named_tuples.py`.
- [ ] Uprościć typy argumentów. W `pipeline/types.py` dodać
  `type ParquetRow = tuple[object, ...]` i
  `type ParquetBatch = Sequence[ParquetRow]`, a w sygnaturze użyć
  `arrow_table(batch: ParquetBatch)`. `encode_batches` znika, więc jego
  typu nie trzeba upraszczać.
- `arrow_table` zostaje publiczna, bo test z REF-351 buduje nią partię.
- Usunąć eksporty starych nazw, bez aliasów.
- Testy wołają `Written.write_parquet`. `test_parsed_sources.py`
  podmienia `ROW_GROUP_SIZE` w module `functions`; po zmianie ma to
  robić w `written`, inaczej test się nie powiedzie.
- Powiązane: REF-354 (`ExportedTable.export` woła `write_parquet`)
  i REF-351
  (test linków WFN używa `parquet_row`). Zadanie wykonane później ma
  uwzględnić wcześniejsze.
- Prototyp (kopia repozytorium z wykonanym REF-352, 2026-12-23): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły, bez
  cyklu importów. Dla danych testowych i czterech procesów 182 pliki
  TSV, Parquet i logów z etapów 00b–04 były identyczne. Trzeba skrócić
  docstring `write_parquet`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_parsed_sources.py`,
  `test_nested_columns.py` i `test_golden.py`.

### REF-357 — `polish_wfn`: usunąć ścieżki zapasowe, kod do źródła

Polecenia użytkownika 2026-12-24 dla `pipeline/polish_wfn/`. Dla
przenoszonych funkcji zastępują decyzję z SRC-00, że logika WFN
w etapie 02 zostaje w rdzeniu.

- [ ] Usunąć `read_affixes`, `read_links` i obie ścieżki zapasowe
  w `merge_polish_wfn`. Produkcja zawsze podaje `links` i `affixes`.
- [ ] W `MergeInputs` zostawić cztery wymagane pola: `derivations`,
  `allowed`, `links` i `affixes`. Usunąć `sources_dir`,
  `downloads_dir`, `source_ids`, dwie zmienne lokalne `source_ids`
  w `word_relations` oraz nieużywaną odtąd stałą `COLUMNS`.
- [ ] `parsed_affixes` ma zwracać `Affixes(NamedTuple)` z polami
  `trusted` i `untrusted` (`pipeline/polish_wfn/affixes.py`).
- [ ] Przenieść do `source_modules/polish_wfn/`:
  - `merge_polish_wfn` do `links.py`, razem z `affix_of`,
  - `write_wfn_deferred` do `deferred.py`,
  - `WFN_MEMBER`, `WFN_PARENT` (polecone osobno), `NEGATION`
    i `UNKNOWN_POS` do `constants.py`. `AFFIX_LISTS`
    i `MIN_PL_ONLY_LENGTH` zostają.
- [ ] `pipeline` nie importuje pakietów źródeł, więc dodać rejestr
  `LINK_HOOKS` w `pipeline/polish_wfn/hooks.py` z wpisem
  `LinkHooks(merge, write_deferred)`. Rejestruje go pakiet
  `polish_wfn`, a `word_relations` wywołuje przez
  `LINK_HOOKS.get(…)`.
- Bez pakietu `polish_wfn` nie ma odłożonych linków, pliku
  `deferred/polish_wfn.tsv` ani wpisu w `SUMMARY.yaml`, więc
  `deferred_queues_section` musi przyjmować `None`.
- Testy:
  - `test_polish_wfn.py` buduje `links` z `NODES`, a afiksy przez
    `parsed_affixes` z czterech wierszy `AffixInfo`. Dziś
    `parsed_affixes` nie ma bezpośredniego testu.
  - Usunąć pomoc `sources` z `test_helpers.py` i test
    `test_affix_lists_are_read_only_from_chosen_sources`; wybór źródeł
    wynika teraz z tego, co jest w 00c.
  - `source_modules/test_polish_wfn.py` importuje `WFN_MEMBER`
    z nowego miejsca.
- Bez aliasów i reeksportów. Po wykonaniu poprawić
  w `agents/wiki/moduly-zrodel.md` zdanie o logice WFN.
- [ ] Usunąć `WordRelationsOptions.downloads_dir` i opcję
  `word-relations --downloads-dir` (decyzja użytkownika 2026-12-24):
  po usunięciu ścieżek zapasowych nic ich nie czyta.
- [ ] Usunąć też `WordsOptions.downloads_dir` i `words --downloads-dir`:
  etap 01 ich nie czyta (reguła o martwym kodzie; niezależne od
  reszty zadania). `WordsArgs` i `WordRelationsArgs` mają dziedziczyć
  po `SourcesDirArgs`; poprawić `runner` i wywołania w testach.
- [ ] Każdy etap ma zawsze odmawiać publikacji wyniku, który nachodzi
  na domyślny katalog pobrań `DEFAULT_DOWNLOADS_DIR`: sam katalog,
  jego podkatalog lub katalog nadrzędny (decyzja użytkownika
  2026-12-24). Dodać to w `roots()` w `core/io/utils.py`, po pętli po
  polach, żeby dotychczasowe komunikaty się nie zmieniły. Test
  w `tests/test_downloads_guard.py`: trzy takie ścieżki, plik
  w pobraniach zostaje.
  - Powód: bez powyższych pól `words` i `word-relations`
    z `--output-dir data/downloads` skasowałyby pobrane pliki
    (sprawdzone na danych testowych).
  - Ścieżka jest względna wobec katalogu roboczego, tak jak wartość
    domyślna. Katalog pobrań w innym miejscu chronią tylko etapy, które
    mają pole `downloads_dir`.
  - Prototyp (2026-12-24, razem z usunięciem opcji): Ruff,
    `mypy --strict src tests`, `lint-imports` i testy (z trzema nowymi)
    przeszły, a 182 pliki były identyczne. Bez nowego warunku trzy
    nowe testy padają.
- Powiązane: REF-351 (`UnifiedScanResult.run` woła `merge`), REF-320
  (`build_word_relations` woła `write_deferred`), SRC-13 (reszta kodu
  WFN). Zadanie wykonane później ma uwzględnić wcześniejsze.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 556 testów przeszły (o
  jeden mniej przez usunięty test). Dla danych testowych i czterech
  procesów 182 pliki TSV, Parquet i logów z etapów 00b–04 były
  identyczne. Po wyrejestrowaniu pakietu etap 02 przechodzi bez
  kolejki WFN (sprawdzone na wersji przed usunięciem ścieżek).
  Po usunięciu opcji pobrań te same bramki i 556 testów przeszły,
  a 182 pliki pozostały identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_polish_wfn.py`,
  `test_source_registry.py` i `test_golden.py`.

### REF-358 — eksport 00a jako metody `Tables` i `ExportedJob`

Polecenia użytkownika 2026-12-24 dla modułów `pipeline/raw_sources/`:
`xml_export.py`, `text_export.py`, `tabular.py`, `parquet_export.py`,
`json_export.py` i `functions.py`.

| Funkcja | Metoda |
| --- | --- |
| `export_xml_archive` | `Tables.export_xml_archive(archive)` |
| `export_wordnet` | `Tables.export_wordnet(path)` |
| `export_xml_zip` | `Tables.export_xml_zip(path, archive)` |
| `text_lines` | `Tables.text_lines(lines)` |
| `export_text` | `Tables.export_text(path)` |
| `tabular` | `Tables.tabular(lines, columns)` |
| `export_parquet` | `Tables.export_parquet(path)` |
| `json_table` | `Tables.json_table(records, columns)` |
| `export_json` | `Tables.export_json(path)` |
| `write_json_paragraphs` | `Tables.write_json_paragraphs(…)` |
| `export_zip` | `Tables.export_zip(path)` |
| `export_file` | `Tables.export_file(path)` |
| `export` | klasowa `ExportedJob.export(root, public, flat, items)` |

- [ ] Przenieść funkcje do `tables.py`. `ExportedJob` z metodą `export`
  przenieść do `raw_sources/exported_job.py`.
- [ ] Usunąć `text_export.py`, `tabular.py`, `parquet_export.py`
  i `named_tuples.py`. W `xml_export.py` zostają `xml_name`,
  `tag_name` i `xml_data`, a w `json_export.py` tylko `json_records`.
  W `functions.py` zostaje `export_raw_sources`, więc po REF-316
  usunąć też ten plik.
- [ ] Pakiety `ccpl`, `korba` i `plwordnet` rejestrują
  `Tables.export_xml_zip` i `Tables.export_wordnet`, a
  `polish_wfn/raw_export.py` woła `tables.tabular(…)`.
- `tables.py` zacznie importować `hooks.py`, więc `hooks.py` ma
  importować `Tables` tylko pod `TYPE_CHECKING`, inaczej powstanie
  cykl.
- `export_xml_zip` tylko pomija `path`, ale zgodnie z poleceniem
  zostaje osobną metodą.
- [ ] Dodać testy trzech ścieżek, których dziś nie pokrywa żaden:
  eksport Parquet, akapity JSON (`PARAGRAPH_ONLY`, gałąź
  `source/psychatog_mtg_slang`) i eksporter z `TEXT_EXPORTERS`
  (gałąź `source/mtg_sociolect_wojcik`). Po celowym zepsuciu
  wszystkich trzech nadal przeszło 557 testów.
- Usunąć eksporty starych nazw, bez aliasów.
- `tables.py` rośnie przy tym z 72 do ok. 420 linii i obejmuje cały
  eksport 00a.
- Zmienia plan SRC-00, SRC-06, SRC-11 i SRC-19: eksport XML, także
  właściwy tylko dla plWordNet, zostaje w rdzeniu jako metody
  `Tables`, a nie przechodzi do `_families/xml/` ani do pakietów
  źródeł.
- Powiązane: REF-289 (alias `ET` będzie też w `tables.py`), REF-316
  (`RawSources.export`). Zadania SRC wskazują linie `tabular.py`
  i `functions.py`; po tym zadaniu ten kod jest w `tables.py`.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły.
  139 plików JSONL z testów źródeł, `raw_sources`, `source_words`
  i `golden` było identycznych jak przed zmianą, tak samo wyniki
  sześciu ścieżek eksportu na danych próbnych, w tym trzech bez testu.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_raw_sources.py`
  i `tests/source_modules/`.

### REF-359 — `relation_partition`: podział par bez wiedzy o źródłach

Polecenie użytkownika 2026-12-24:
`relation_partition/partitioned_relations.py` nie powinien zależeć od
źródeł. Dziś woła `split_korba_archaic` i `resolve_source_conflicts`
z nazwami KORBA, NKJP1M, PoliMorf i SGJP, ma pola
`removed_nkjp_conflicts` i `deferred_polimorf_conflicts` oraz opis
reguły NKJP1M.

- [ ] Dodać `relation_partition/hooks.py`:
  - `ConflictRule(order, source, yields_to, name, removed_because)`
    i rejestr `CONFLICT_RULES`: para tylko ze źródła `source` przegrywa,
    gdy słowo ma parę ze źródła z maski `yields_to`,
  - rejestr `ARCHAIC_SPLITS`: funkcja źródła dzieląca pary na
    współczesne i dawne; reguły konfliktów pomijają bity źródeł
    z tego rejestru.
- [ ] Zarejestrować reguły w pakietach źródeł:
  - `korba` w `ARCHAIC_SPLITS`: `KorbaArchaicSplit.split`,
  - `nkjp1m`: `order=1`, ustępuje źródłom z `Capability.DICTIONARY`,
    z `removed_because`, czyli trafia do logu usuniętych,
  - `polimorf`: `order=2`, ustępuje SGJP, bez `removed_because`, czyli
    trafia do kolejki.
- [ ] Przenieść `KorbaArchaicSplit` z
  `relation_partition/named_tuples.py` do
  `source_modules/korba/archaic_split.py`, a `split_korba_archaic`
  zamienić na jego metodę klasową `split` (polecenie użytkownika
  2026-12-24).
- [ ] `resolve_source_conflicts` ma stosować reguły z rejestru.
  Usunąć `NON_DICT_SOURCES`; zastępuje je `Capability.DICTIONARY`.
- [ ] W `PartitionedRelations` zastąpić oba pola przez
  `removed_conflicts` (lista `RemovedRule`) i `deferred_conflicts`
  (słownik według nazwy reguły).
- `order` jest jawny, żeby kolejność reguł nie zależała od kolejności
  importu pakietów.
- Bez pakietu `nkjp1m` nie ma logu `nkjp1m_only_conflict` (dziś byłby
  pusty).
- `writer.py` czyta
  `deferred_conflicts.get("polimorf_only_conflict", {})`. Ta nazwa
  oraz PoliMorf w `relation_tables/`, `WordRelationsResult`, CLI
  i opcji próbkowania zostają do SRC-12.
- Testy: `test_base_lemmas_and_relations.py` czyta nowe pola.
- Po wykonaniu poprawić `agents/wiki/moduly-zrodel.md`.
- Powiązane: REF-312 (`group_pairs_by_word` → `PairsByWord`), SRC-09,
  SRC-12, SRC-19. Zadanie wykonane później ma uwzględnić wcześniejsze.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  a 182 pliki z etapów 00b–04 były identyczne. Na 339 401 parach
  z obecnych wyników etapu 02, także z losowo przemieszanymi maskami,
  wynik podziału był identyczny, razem z kolejnością. Czas (najlepszy
  z trzech): 1,10 → 1,07 s na parach prawdziwych i 0,92 → 1,00 s na
  przemieszanych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_base_lemmas_and_relations.py`,
  `test_core.py` i `test_golden.py`.

### REF-360 — `relation_partition`: funkcje jako metody klas wyników

Polecenie użytkownika 2026-12-24. Po REF-359, które przenosi
`split_korba_archaic` do `KorbaArchaicSplit.split` w pakiecie `korba`.

- [ ] Zamienić funkcje z `relation_partition/functions.py`:

  | Funkcja | Metoda |
  | --- | --- |
  | `resolve_source_conflicts` | `SourceConflictResolution.resolve` |
  | `partition_derivations` | `DerivationPartition.build` |
  | `resolve_participle_gerund_chains` | `ParticipleChainResolution.resolve` |
  | `split_contemporary_infl` | `ContemporaryInflSplit.split` |
  | `split_by_lemma_count` | `LemmaCountSplit.split` |
  | `promote_multi_lemma_infl` | `MultiLemmaPromotion.promote` |
  | `split_proper_names` | `ProperNameSplit.split` |

- [ ] Usunąć trzy delegacje do istniejących metod:
  `resolve_qualified_multi_lemma` (`QualifiedSplit.resolve`),
  `partition_word_relations` (`PartitionedRelations.build`)
  i `collect_related_words` (`PartitionedRelations.related_words`).
  Testy w `test_core.py` i `test_base_lemmas_and_relations.py` mają
  wołać `PartitionedRelations.build`.
- [ ] Każdą klasę z metodą przenieść z `named_tuples.py` do własnego
  modułu, jak `QualifiedSplit`; w `named_tuples.py` zostają
  `DeferredRow` i `DerivMeta`. Bez tego `named_tuples.py`
  i `functions.py` importowałyby się nawzajem.
- [ ] Usunąć lokalny import w `PartitionedRelations.build` razem z jego
  `noqa: PLC0415` (REF-236); cykl znika.
- [ ] W `functions.py` zostają funkcje pomocnicze (morfemy, części
  mowy, maski `meta`, `participle_shortcuts_for_word`); polecenie ich
  nie obejmuje.
- Ciała funkcji przenieść bez zmian, z zachowaniem kolejności par.
- Powiązane: REF-312 (wywołania `group_pairs_by_word` trafiają do
  `SourceConflictResolution.resolve`
  i `ParticipleChainResolution.resolve`), REF-351
  (`partition_removed_rules`).
- Prototyp REF-359 i REF-360 razem (kopia repozytorium, 2026-12-24):
  Ruff, `mypy --strict src tests`, `lint-imports` i 557 testów
  przeszły, 182 pliki z etapów 00b–04 były identyczne, a podział
  339 401 par (prawdziwych i z przemieszanymi maskami) identyczny,
  razem z kolejnością. Po usunięciu rejestracji `korba` pary tylko
  z KORBA zostają wśród aktywnych, bez błędu. `functions.py` skrócił
  się z 587 do 267 linii.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_base_lemmas_and_relations.py`,
  `test_core.py` i `test_golden.py`.

### REF-361 — `relation_tables`: klasa `Derivations` i `TsvSampling`

Polecenie użytkownika 2026-12-24 dotyczące
`pipeline/relation_tables/functions.py`: `write_derivations_table` jako
metoda `Derivations`, `pair_sampling` jako metoda `TsvSampling`.

- [ ] `Derivations` to dziś alias słownika w `pipeline/types.py`.
  Zamienić go na klasę `Derivations(dict[...])` w
  `relation_partition/derivations.py`, obok `DerivMeta`. Moduł
  w `pipeline/` tworzyłby cykl importów.
- [ ] `write_derivations_table` przenieść do metody
  `Derivations.write(output_dir, sampling)`; przyjmuje gotowe
  `TsvSampling` zamiast `modulus` i `public_sources`.
- [ ] Tworzyć `Derivations()` zamiast `{}` w
  `load_morphynet_derivations` i podziale pochodnych.
- [ ] Usunąć `pair_sampling`: woła tylko `TsvSampling(public_sources,
  modulus)`, więc tą metodą jest już konstruktor. W `writer.py` wołać
  go bezpośrednio. Docstring funkcji („by its word and lemma”) był
  błędny: `key_columns` ma wartość 1.
- [ ] Usunąć obie nazwy z `relation_tables/__init__.py`, a w testach
  (`test_base_lemmas_and_relations.py`, `test_polish_wfn.py`) budować
  `Derivations`.
- [ ] Usunąć `write_linguistic_queues`, `write_deferred_queues`
  i `write_active_tables` z `relation_tables/functions.py` i ich
  eksporty (decyzja użytkownika 2026-12-24). Nikt ich nie woła;
  delegują do `RelationTablesWriter`, a każda ma lokalny import
  z `noqa: PLC0415`. Po usunięciu zbędne są też importy typów, których
  używały.
- `write_ambiguous_table` i `format_deriv_meta` zostają funkcjami;
  polecenie ich nie obejmuje.
- Niezależne od REF-359 i REF-360, ale zmienia te same miejsca
  w podziale pochodnych. REF-357 (scalanie WFN) zmienia ten sam obiekt
  w miejscu i nie może go kopiować.
- Prototyp (kopia repozytorium z REF-359 i REF-360, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  a 182 pliki z etapów 00b–04 były identyczne. Po usunięciu trzech
  funkcji `write_*` te same bramki i testy przeszły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_base_lemmas_and_relations.py`,
  `test_polish_wfn.py` i `test_golden.py`.

### REF-362 — `relations`: funkcje jako metody `Entry` i `Relations`

Polecenie użytkownika 2026-12-24 dotyczące
`pipeline/relations/functions.py`.

- [ ] Przenieść do `Entry` (`readers/base/entry.py`):

  | Funkcja | Metoda |
  | --- | --- |
  | `analysis_relations(entry, word)` | `Entry.analysis_relations(word)` |
  | `entry_relations` | `Entry.relation_keys()` |
  | `entry_details` | `Entry.relation_details()` |

  Nazwa `relations` jest już polem `Entry`.
- [ ] Przenieść typ `Detail` z `pipeline/types.py` do `core/types.py`,
  bo `readers` nie może importować `pipeline`. Metody używają
  `SYMMETRIC_RELATIONS` z `core/constants.py`.
- [ ] Przenieść `merge_relation_buckets` do `relations/relations.py`
  jako `Relations.merge_buckets`; `word_relations` ma ją wołać.
- [ ] Usunąć `build_relations`, `spill_batches` i `spill` oraz ich
  eksporty i zbędne importy (decyzja użytkownika 2026-12-24, zastępuje
  `Relations.build`). `build_relations` i `spill` nie mają wywołań od
  AUD-11 (commit `4a6e70a`), a `spill_batches` woła tylko
  `build_relations`.
- [ ] Usunąć alias `rows = read_part_rows`; używać `read_part_rows`.
- [ ] Zaktualizować eksporty i testy (`test_relations.py`,
  `test_helpers.py`, `source_modules/test_obserwatorium_uw.py`).
- Po usunięciu `spill` metody `Entry` wołają już tylko testy; etap 02
  liczy relacje funkcjami `record_batch_*` na tabelach Arrow.
- Powiązane: REF-354 dodaje do `Entry` `encode` i `sample_key`.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  a 182 pliki z etapów 00b–04 były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_relations.py`,
  `source_modules/test_obserwatorium_uw.py` i `test_golden.py`.

### REF-363 — `run_manifest` i `runner`: publiczne nazwy

Polecenie użytkownika 2026-12-24.

- [ ] Zmienić `_GROUP_FILES` na `GROUP_FILES`, `_missing` na `missing`
  i `_extra` na `extra`. Bez aliasów.
- [ ] W `runner/registry.py` zmienić `_spec_names` na `spec_names`.
- Zadanie o `__all__` w modułach stałych wymienia `_GROUP_FILES`; po
  zmianie obowiązują nowe nazwy.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_run_manifest.py`.

### REF-364 — `runner`: budowanie etapów jako metody

Polecenie użytkownika 2026-12-24 dotyczące
`pipeline/runner/stage_tasks.py`.

- [ ] Zamienić na metody `StagePaths`:

  | Funkcja | Metoda |
  | --- | --- |
  | `_stage_paths` | `StagePaths.of` (klasowa) |
  | `_build_raw_sources` | `raw_sources_task` |
  | `_build_source_words` | `source_words_task` |
  | `_build_parsed_sources` | `parsed_sources_task` |
  | `_build_words` | `words_task` |
  | `_build_word_relations` | `word_relations_task` |
  | `_build_base_lemmas` | `base_lemmas_task` |
  | `_build_derivations` | `derivations_task` |
  | `_build_compounds` | `compounds_task` |
  | `_build_inflections` | `inflections_task` |
  | `_build_inventory` | `inventory_task` |

  Końcówka `_task` zamiast przedrostka `build_`, żeby metody nie
  myliły się z funkcjami etapów (`build_word_relations`).
- [ ] Metody mają sygnaturę `(self, opts)`; poprawić `StageBuilder`.
- [ ] Zamienić `stage_tasks(opts)` na
  `PipelineOptions.stage_tasks()` w `runner/dataclasses.py`
  i usunąć eksport funkcji z `runner/__init__.py`.
- [ ] `_BUILDERS` zmienić na `BUILDERS`, bo czyta je drugi moduł.
- [ ] Usunąć funkcję `stage_range` z `runner/functions.py` i jej
  eksport; tylko woła `PipelineOptions.stage_range()` (decyzja
  użytkownika 2026-12-24).
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  182 pliki z etapów 00b–04 były identyczne, a `stage_tasks()` zwraca
  dziesięć zadań we właściwej kolejności i z właściwymi katalogami.
  Importy nie tworzą cyklu.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_stage_contracts.py`
  i `test_golden.py`.

### REF-365 — `runner`: klasa `Pipeline`

Polecenie użytkownika 2026-12-24 dotyczące
`pipeline/runner/functions.py`. Po REF-364.

- [ ] Zmienić nazwę `PipelineResult` na `Pipeline`, a moduł
  `runner/pipeline_result.py` na `runner/pipeline.py`. Bez aliasu.
- [ ] Przenieść do klasy: `execute` jako `Pipeline.execute`,
  `run_pipeline` jako `Pipeline.run`, obie jako metody klasowe.
  `run` wywołuje `opts.stage_range()`.
- [ ] W `functions.py` zostają `load_source_config`
  i `validate_stage_specs`.
- [ ] Zaktualizować eksporty w `runner/__init__.py`
  i `pipeline/__init__.py` oraz wywołania w `cli/commands.py`,
  `benchmark/functions.py` i testach.
- Powiązane: zadania o wydzielaniu klas, które wymieniają
  `PipelineResult`, mają używać nowej nazwy.
- Prototyp (kopia repozytorium z REF-364, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  a 182 pliki z etapów 00b–04 były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_run_manifest.py`
  i `test_morph_inventory.py`.

### REF-366 — `runner/constants.py`: aliasy zakresu zamiast reeksportu

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `_RANGE_START_ALIASES` i `_RANGE_END_ALIASES`
  z `runner/dataclasses.py` do `runner/constants.py` jako
  `RANGE_START_ALIASES` i `RANGE_END_ALIASES`, bo czyta je inny moduł.
- [ ] Usunąć z `runner/constants.py` import i reeksport `STAGES`;
  `__all__` ma zawierać obie nowe stałe.
- [ ] Wszystkie moduły `runner/`, które brały stamtąd `STAGES`, mają
  importować je z `pipeline/constants.py`. Pakiet `runner` nadal
  eksportuje `STAGES`; polecenie tego nie obejmuje.
- Zmienia stan opisany w REF-298 (nowsze polecenie ma pierwszeństwo).
- Prototyp (kopia repozytorium z REF-364 i REF-365, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  a 182 pliki z etapów 00b–04 były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_stage_boundaries.py`.

### REF-367 — `singleton_lists`: metody, klasy w osobnych modułach

Polecenia użytkownika 2026-12-24 dotyczące
`pipeline/singleton_lists/functions.py` i `dataclasses.py`.

- [ ] `compact_sense_index_cell(cell, spec)` zamienić na
  `CompactSenseIndexSpec.compact_cell(cell)`.
- [ ] Usunąć `table_split_for` i jej eksport: nie ma wywołań
  (zastępuje wcześniejszą prośbę o metodę `TableSplit`).
  `table_splits_for` zostaje funkcją.
- [ ] Zmienić nazwy `_fill_shape`, `_sibling_list_length`,
  `_strip_values`, `_has_non_null`, `_has_value`,
  `_spread_labelled_group` i `_has_non_empty_sibling` na publiczne
  (bez podkreślenia) i dodać je do eksportów pakietu. Bez aliasów.
- [ ] `unwrap_row` ma zwracać `UnwrappedRow(cells, multi_columns)`
  (`NamedTuple` w `unwrapped_row.py`). Rozpakowanie u wywołujących
  działa bez zmian.
- [ ] Przenieść `TableSplit` z `dataclasses.py` do `table_split.py`
  i poprawić importy w `registry.py` oraz pakietach `kaikki_enwiktionary`,
  `obserwatorium_uw` i `wiktionary_suffixes`.
  Lokalny import z `noqa: PLC0415` w `matches` przechodzi razem
  z klasą, bo `functions.py` nadal importuje `TableSplit`.
- [ ] Usunąć `ListColumnStats` zamiast przenosić do osobnego pliku:
  to martwy kod (używa go tylko własny test; reguła domyślna
  użytkownika z 2026-12-24). Razem z nim usunąć
  `SINGLETON_THRESHOLD`, test
  `test_list_column_stats_strict_one_percent_threshold`, eksporty
  i nazwę stałej z docstringa `functions.py`. Był to jedyny
  wykonywalny zapis reguły „poniżej 1%”; listy `SINGLETON_LISTS`
  są wpisane ręcznie.
- `_is_excluded` zostaje; polecenia go nie obejmują.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 556 testów przeszły
  (jeden mniej przez usunięty test), a 182 pliki z etapów 00b–04 były
  identyczne. `unwrap_row` (najlepszy z 7 pomiarów): 3,01 → 3,09 µs
  na wiersz bez odroczenia i 2,47 → 2,64 µs z odroczeniem.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_singleton_lists.py`
  i `test_source_words.py`.

### REF-368 — `UNISEGMENTS_SPARSE` do pakietu źródła

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `UNISEGMENTS_SPARSE` z
  `pipeline/singleton_lists/constants.py` do nowego
  `source_modules/unisegments_metamorphosis/constants.py` (z `__all__`,
  jak w REF-298) i usunąć eksport z pakietu `singleton_lists`. Bez
  aliasu.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 556 testów przeszły,
  a 182 pliki z etapów 00b–04 były identyczne.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_singleton_lists.py` i `test_golden.py`.

### REF-369 — `source_registry`: nowy układ modułów

Polecenia użytkownika 2026-12-24: `SOURCE_BINDINGS` do `types.py`,
`binding_for` jako metoda `SourceBinding`, a `dataclasses.py` na
`source_bindings.py`. Zastępuje wcześniejszą wersję, która usuwała
`SourceBinding` jako nieużywany.

- [ ] Zmienić nazwę `source_registry/dataclasses.py` na
  `source_bindings.py`.
- [ ] Przenieść `SOURCE_BINDINGS` do nowego `source_registry/types.py`
  jako pusty słownik (import `SourceBinding` tylko pod
  `TYPE_CHECKING`), a w `__init__.py` wypełnić go:
  `SOURCE_BINDINGS.update(build_source_bindings())`. Budowa w
  `types.py` dałaby cykl importów.
- [ ] `binding_for` zamienić na metodę klasową
  `SourceBinding.binding_for`.
- [ ] Usunąć `registry.py`, a w nim `bindings_with`, oraz
  `SourceBinding.has` i `source_id`, które służyły tylko jej (martwy
  kod). Poprawić eksporty `source_registry` i `pipeline`.
- [ ] Zaktualizować `test_source_registry.py` i wzmianki
  w `agents/wiki/`.
- Stan 2026-12-24: `SourceBinding` i `SOURCE_BINDINGS` czyta tylko
  test; produkcja korzysta z walidacji przy ich budowie.
- Prototyp (kopia repozytorium, 2026-12-24, razem z REF-370): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  182 pliki były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_registry.py`.

### REF-370 — `table_writers.py`: funkcje jako metody pisarza tabel

Polecenia użytkownika 2026-12-24 dla
`pipeline/source_words/table_writers.py`.

- [ ] `_prune_lifted_mappings` → `prune_lifted_mappings`.
- [ ] `open_writer` → metoda klasowa `SampledTsvWriter.open` w
  `core/io/sampled_tsv_writer.py`.
- [ ] Siedem funkcji `*_summary` jako metody nowej klasy
  `TableTsvWriter(SampledTsvWriter)` w
  `source_words/table_tsv_writer.py`. Nie mogą trafić wprost do
  `SampledTsvWriter`, bo potrzebują stałych kolumn z `pipeline`, a
  `core` nie może go importować (kontrakt `lint-imports`).
  `companion_summary` i `form_headers_summary` są statyczne, bo
  dostają też `writer=None`.
- [ ] `TableWriters` otwiera i przechowuje `TableTsvWriter`. Usunąć
  eksporty `open_writer` i `deferred_summary` z `source_words`.
  Bez aliasów.
- Prototyp (kopia repozytorium, 2026-12-24, razem z REF-369): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  182 pliki były identyczne, a `SUMMARY.yaml` różniły się tylko
  ścieżkami tymczasowymi i skrótami archiwów testowych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`
  i `test_golden.py`.

### REF-371 — podzielić `TableWriters` na mniejsze klasy

Polecenie użytkownika 2026-12-24: `TableWriters` to god object (92
pola, 70 metod, ok. 2100 linii). Przenieść do osobnego pliku i
podzielić na części o mniejszej odpowiedzialności. Po REF-370.

Pakiet `source_words/table_writers/`, po jednej klasie na moduł.
`TableWriters` w `table_writers.py` zostaje koordynatorem. Każda część
ma własny stan, zapis i fragment streszczenia. Liczniki i słowniki
pisarzy dostają `field(default_factory=dict)`, więc znika ponad 50
pustych argumentów w `export_table`.

| Klasa | Zakres (dzisiejsze pola i metody) |
| --- | --- |
| `ColumnLayout` | układ kolumn i podziały: `_matching_split`, `_sidecar_name`, `_part_has_col`, `_columns_for`, `_omitted_for`, `_companions_for`, `_constants_for`, `_dict_specs_for`, `_derived_head_cols_for`, `_dedup_available_cols` |
| `TableFiles` | `root`, `source`, `public`: `_public_row`, `_write_row`, `_sidecar_writer`, ścieżki `deferred/` |
| `RowChecks` | decyzja o odłożeniu: `_prepare_row`, `_deferral_trigger`, `_split_deferral`, `_check_post_prepare_deferral`, `_check_etymology`, `_validate_derived_prefixes`, `_check_mapped_for_row`, `_record_mapped` |
| `DeferredRows` | `deferred*`: zapis z `_write_deferred` |
| `DeferredForms` | `deferred_forms*`: `_deferred_forms_writer`, `_write_deferred_forms` |
| `FormHeaders` | `form_header*`: `_extract_form_headers`, `_write_form_headers` |
| `FormExceptions` | `forms_source*`, `forms_si*`: `_extract_forms_source`, `_extract_forms_sense_index`, `_apply_forms_*_metadata` |
| `DerivedHeads` | `head_*`: `_extract_derived_heads`, `_apply_head_metadata` |
| `EtymologySidecars` | `etymology_*`: węzły, linki, `_clean_etymology_active`, `finalize_etymology_nodes` |
| `RelatedSidecars` | `related_*`: `_write_related`, `_intern_related_tags`, `_apply_related_metadata` |
| `RelatedCollocations` | `related_colloc*`: `_write_related_collocations` i ich część streszczenia |
| `PlCleanup` | `pl_*`: `_clean_pl_forms`, `_write_pl_etymology`, `_apply_pl_etymology_metadata` |
| `ListCleanup` | `template_filters`, `tmpl_filtered_*`, `dedup_*`, `uniform_lists`, `seen_rows`, `dropped_dup_rows`: `_filter_templates`, `_deduplicate_lists`, `_is_duplicate_row` |
| `CellCleanup` | `compact_*`, `unquoted_json`, `text_cleanup*`: `_compact_scalars`, `_clear_null_cells`, `_compact_sense_index_cell`, `_apply_text_cleanup`, `_count_placeholders` |
| `Dictionaries` | `dict_*`: `_dict_key`, `_intern_dict_value`, `_encode_dictionaries` |
| `Companions` | `companion_*`: `_write_companions`, `_write_long_field_companion`, `_companion_writer`, `_companion_row_key` |

Kroki, każdy osobnym commitem z zielonymi bramkami:

- [ ] 1. Utworzyć pakiet i przenieść `TableWriters` bez zmian.
- [ ] 2. `ColumnLayout` i `TableFiles` (używają ich pozostałe części).
- [ ] 3. `RowChecks` i `DeferredRows`.
- [ ] 4. `CellCleanup` i `ListCleanup`.
- [ ] 5. `Dictionaries` i `Companions`.
- [ ] 6. `DeferredForms`, `FormHeaders`, `FormExceptions`,
  `DerivedHeads`.
- [ ] 7. `EtymologySidecars`, `RelatedSidecars`,
  `RelatedCollocations`, `PlCleanup`.

Zasady:

- Kolejność kroków w `_transform_active_row` bez zmian.
- Kolejność kluczy w `SUMMARY.yaml` bez zmian. Fragmenty różnych części
  się przeplatają, więc części dają małe metody, a koordynator woła je
  w dzisiejszej kolejności.
- Po każdym kroku porównać wyniki etapu 00b na danych testowych
  i rzeczywistych: tabele bajt w bajt, `SUMMARY.yaml` bez czasów.
- Bez aliasów, nowych `noqa` i `type: ignore`.
- Powiązane: REF-367 (`CompactSenseIndexSpec.compact_cell`), REF-284
  (metody statyczne `_split_deferral`, `_dict_key`), REF-317.
- Podział nie był prototypowany. Tabela pochodzi z analizy pól
  używanych przez metody (stan 2026-12-24); przydział można
  skorygować, jeśli zmniejszy to zależności między częściami.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`,
  `test_token_rows.py` i `test_golden.py`.

### REF-372 — `source_words/functions.py`: metody i kod źródeł w pakietach

Polecenia użytkownika 2026-12-24.
`export_source_words` → `SourceWords.export` jest w REF-317.

- [ ] `table_rows`, `export_table`, `export_source` jako metody
  `RawSource`. Przenieść przy tym klasę z `word_extraction/` do
  `source_words/raw_source.py`: w starym miejscu import kodu etapu 00b
  daje cykl (sprawdzone). Bez reeksportu; poprawić importy w
  `parsed_sources`, `types.py`, ekstraktorach i testach.
- [ ] Zamiast krotek zwracać klasy `SourceRow(key, row, context)`
  (`table_rows` i wiersze CCPL) oraz
  `ExportedSource(source, tables, rows, deferred)` (`export_source`),
  w osobnych modułach. `export_table` nadal zwraca słownik tabel.
- [ ] `_make_plwn_writer` → `make_plwn_writer`.
- [ ] `_write_table_rows` → `TableWriters.write_rows`,
  `_collect_table_summaries` → `TableWriters.collect_summaries`
  (bez parametrów `root`, `public` i pisarza, które są polami klasy).
- [ ] `_iter_ccpl_rows` → `iter_ccpl_rows` w
  `source_modules/ccpl/rows.py`, `_attach_plwn_relation_types` →
  `attach_plwn_relation_types` w
  `source_modules/plwordnet/relation_types.py`. `pipeline` nie importuje
  pakietów źródeł, więc dodać `source_words/hooks.py` z rejestrami
  `ROW_ITERATORS` i `AFTER_EXPORT`, wypełnianymi przez oba pakiety.
- [ ] Dopisać `source_words` do grupy `00c` w `CODE_GROUPS`, żeby
  odcisk kodu etapu 00c obejmował `RawSource`.
- [ ] Dodać test eksportu `relation_types.tsv` plWordNet (relacje
  z atrybutami `dc:type`): dziś usunięcie tego kroku przechodzi
  wszystkie testy.
- Powiązane: REF-317, REF-370, REF-371 (`write_rows`
  i `collect_summaries` zostają w koordynatorze). Zadanie wykonane
  później ma uwzględnić wcześniejsze.
- Prototyp całości z REF-317 (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  182 pliki były identyczne. Te dane nie obejmują CCPL ani plWordNet:
  brak haka CCPL wykrywa `test_ccpl_cleanup.py`, a eksport plWordNet
  porównano osobno i był identyczny.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`,
  `test_ccpl_cleanup.py`, `test_run_manifest.py` i `test_golden.py`.

### REF-373 — `word_extraction/raw_records.py`: metody `Record`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść odczyt do `word_extraction/record.py` jako metody
  klasowe:

  | Funkcja | Metoda |
  | --- | --- |
  | `read_raw_records` | `Record.read` (istnieje, przejmuje treść) |
  | `read_jsonl_records` | `Record.read_jsonl` |
  | `read_tsv_records` | `Record.read_tsv` |

- [ ] Usunąć z `Record.read` import lokalny i `# noqa: PLC0415`: po
  przeniesieniu cykl znika.
- [ ] Usunąć eksporty trzech funkcji, bez aliasów. Testy i docstringi
  w `token_rows/__init__.py` i `source_words/__init__.py` przestawić na
  `Record.read`.
- [ ] Upublicznić w `raw_records.py`: `restore_derived_prefixes`,
  `restore_scalar_cells`, `restore_cells`, `needs_restore_cells`.
- [ ] `_RESTORE_CELL_KEYS` → `RESTORE_CELL_KEYS` w
  `word_extraction/constants.py`.
- W `read_tsv` zmienną lokalną `needs_restore_cells` nazwać
  `restoring`. Pod nazwą funkcji dałaby `UnboundLocalError`.
- W `raw_records.py` zostają przywracanie komórek i `native_columns`;
  dostosować docstring modułu.
- Powiązane: REF-342 (`join_cells` w `read_tsv`), REF-372 (`RawSource`
  woła `Record.read`).
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  182 pliki były identyczne, nie powstał cykl importów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`,
  `test_singleton_lists.py`, `test_token_rows.py` i `test_golden.py`.

### REF-374 — ekstraktory 00b: metody `RawSource`, kod w pakietach

Polecenia użytkownika 2026-12-24.

- [ ] `native_words`, `token_words` i `extract_words` jako metody
  `RawSource`. Pakiety źródeł rejestrują
  `partial(RawSource.native_words, …)` i
  `partial(RawSource.token_words, …)`, a `parsed_sources` i testy wołają
  `raw.extract_words(directory)`.
- [ ] Usunąć `word_extraction/functions.py`. W `native.py` zostaje tylko
  `native_names`, której polecenie nie obejmuje (używają jej też
  ekstraktory Kaikki, `polish_wfn` i `nkjp1m`); zmienić docstring.
- [ ] Przenieść `word_extraction/kaikki.py` do
  `source_modules/_families/kaikki/extractor.py`, bo używają go oba
  źródła Kaikki. To rodzina, do której REF-353 przenosi adapter 00c.
  Katalog `_families/` jeszcze nie istnieje.
- [ ] `KORBA_MORPHOLOGY` i `KORBA_SEGMENTATION` →
  `source_modules/korba/constants.py` (ten sam nowy plik co w REF-344).
- [ ] Usunąć eksporty przeniesionych nazw z
  `word_extraction/__init__.py`, bez aliasów.
- Metody trafiają tam, gdzie jest `RawSource`: po REF-372 do
  `source_words/raw_source.py`.
- Po wcięciu w klasie dwa docstringi przekraczają 72 znaki; skrócić.
- Prototyp (kopia repozytorium, 2026-12-24) na obecnym kodzie oraz po
  REF-372 i REF-373: Ruff, `mypy --strict src tests`, `lint-imports`
  i 557 testów przeszły, 182 pliki były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`,
  `test_source_words.py`, `test_token_rows.py`,
  `test_source_modules.py` i `test_golden.py`.

### REF-375 — `Inflection` jako klasa z metodą `record_into`

Polecenie użytkownika 2026-12-24 (`record_inflection_row` →
`Inflection`).

- [ ] Alias `Inflection` w `core/types.py` zamienić w tym samym pliku na
  `NamedTuple` z polami `lemmas`, `meta` i `tag`. Osobny moduł wymagałby
  nowego `# noqa: TC001` w `readers/base/entry.py`, bo
  `get_type_hints(Entry)` potrzebuje importu w czasie działania.
- [ ] `record_inflection_row(form, inflection, acc, allowed)` →
  `Inflection.record_into(form, acc, allowed)`; sprawdzenie `None`
  przechodzi do wywołującego.
- [ ] `core` nie importuje `pipeline`, więc `acc` typować protokołem
  `PairRecorder` obok klasy.
- [ ] Zamiast krotek tworzyć `Inflection`: czytniki `nkjp1m`, `korba`
  (czytnik i adapter) i `unisegments_metamorphosis`, `tab_reader.py`,
  `decode_inflection` (`Inflection._make`, znika `cast`) oraz testy.
- Koszt: utworzenie obiektu trwa 93–96 ns zamiast 14 ns, czyli ok. 0,8 s
  więcej na 10 mln wierszy z fleksją.
- Powiązane: REF-351 (`UnifiedWorkerChunk.scan` woła `record_into`).
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  182 pliki były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_canonical_word.py`,
  `test_parsed_sources.py`, `test_manual_segmentations.py`
  i `test_golden.py`.

### REF-376 — `words/functions.py`: martwy kod, `MergedWords` i `Removed`

Polecenie użytkownika 2026-12-24.
`collect_words` → `Words.collect` jest w REF-319.

- [ ] Usunąć funkcje, których produkcja nie wywołuje od czasu odczytu
  partiami Arrow:

  | Funkcja | Kto ją jeszcze woła |
  | --- | --- |
  | `record` | `spill`, testy (`test_words.py`, `test_helpers.py`) |
  | `record_analyses` | `record` |
  | `spill` | `merge_sources` |
  | `merge_sources` | nikt |
  | `write_removed_tables` | nikt; tylko deleguje |
  | `words_summary` | nikt |
  | `word_of` | nikt |

  Polecenie przypisywało `record` i `record_analyses` do `Entry`, a
  `merge_sources` do `MergedWords`; jako martwe zostają usunięte.
  Działający odpowiednik (`record_batch`, `record_analysis_items`)
  czyta kolumny Arrow bez `Entry` i zostaje w `functions.py`.
- [ ] Testy `record` przestawić na `record_batch`: pomoc
  `batch_facts(entry, source)` w `test_helpers.py` buduje partię przez
  `parquet_row` i `arrow_table`.
- [ ] Zamienić na metody klasowe `MergedWords`:
  `merge_source_batches` → `from_batches`,
  `merge_buckets_and_write` → `from_buckets`. Usunąć
  `MergedWords.build`, które po zmianie tylko wywołuje podany builder.
- [ ] Alias `Removed` z `pipeline/types.py` zamienić na klasę
  `Removed(dict[...])` w `words/removed.py` z metodami `empty()`
  i `write_tables(opts)`. Ta druga przejmuje treść
  `MergedWords.write_removed_tables`, która znika.
- Wykonać razem z REF-319: dopóki `collect_words` jest w
  `functions.py`, `merged_words.py` i `functions.py` importują się
  nawzajem.
- `test_base_lemmas_and_relations.py` podmienia `write_table` w
  `words.functions`; po zmianie podmieniać w `words.merged_words`.
- Po wcięciu i zmianie nazw skrócić dwa docstringi powyżej 72 znaków.
- Prototyp całości z REF-319 (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  182 pliki były identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_words.py`,
  `test_base_lemmas_and_relations.py` i `test_golden.py`.

### REF-377 — `pipeline/types.py` bez importów z modułów `pipeline/`

Polecenie użytkownika 2026-12-24.

- [ ] `src/polmorfex/pipeline/types.py` nie może importować niczego
  z `polmorfex.pipeline`, także pod `TYPE_CHECKING`. Dziś importuje
  `DerivMeta`, `RawSource` i `WordTable` (wszystkie pod
  `TYPE_CHECKING`). Importy z `core` i `readers` zostają.
- [ ] Przenieść dwa aliasy, które z nich korzystają, do pakietów, do
  których należą te typy:

  | Alias | Nowy moduł w `pipeline/` | Użytkownicy |
  | --- | --- | --- |
  | `Derivations` | `relation_partition/types.py` | `relation_partition`, `relation_tables`, `word_relations`, `polish_wfn` |
  | `Extractor` | `word_extraction/types.py` | `word_extraction/registry.py`, `source_registry` |

- [ ] Zaktualizować importy, bez reeksportu w `types.py`.
- [ ] Dodać do `.importlinter` kontrakt, który pilnuje tej reguły:

  ```ini
  [importlinter:contract:types-bez-pipeline]
  name = Aliasy potoku nie importuja modulow potoku
  type = forbidden
  source_modules =
      polmorfex.pipeline.types
  forbidden_modules =
      polmorfex.pipeline.*
  allow_indirect_imports = True
  ```

- Reguła obowiązuje też zadania, które zmieniają typy z `types.py`:
  - REF-361 zamienia `Derivations` na klasę w
    `relation_partition/derivations.py`; wykonane wcześniej załatwia tę
    część, wykonane później zastępuje `relation_partition/types.py`.
  - REF-352 (`Normalized`): alias `Adapter` odwołuje się do tej klasy,
    więc ma przejść razem z nią do `normalized_words/types.py`.
  - REF-342 (`Row`): `RowAdapter`, `SenseRelation` i `Splitter`
    odwołują się do `Row`, więc nie mogą zostać w `types.py`.
    `RowAdapter` → `normalized_words/types.py`, `Splitter` →
    `lifted_tables/types.py`, `SenseRelation` →
    `source_modules/plwordnet` (jedyny użytkownik).
  - REF-372 i REF-374 przenoszą `RawSource` do `source_words`; import
    w `word_extraction/types.py` ma iść za nim.
  - REF-369 zmienia nazwę `source_registry/dataclasses.py`.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` (z nowym kontraktem) i 557
  testów przeszły. Po dodaniu z powrotem importu `DerivMeta` kontrakt
  zgłasza naruszenie.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-378 — podzielić 10 modułów `pipeline/` na pakiety

Polecenie użytkownika 2026-12-24.

- [ ] Zamienić każdy z poniższych modułów w pakiet o tej samej nazwie,
  z układem: `constants.py`, `functions.py`, `types.py`, `errors.py`
  (tylko gdy jest co w nich umieścić) i po jednym module na klasę.

  | Moduł w `pipeline/` | Linie | Klasy | Poza `constants`/`functions` |
  | --- | ---: | ---: | --- |
  | `form_cleanup` | 1277 | 14 | — |
  | `etymology_cleanup` | 847 | 6 | `errors.py` (`EtymologyParseError`) |
  | `sense_id` | 502 | 2 | — |
  | `form_headers` | 434 | 3 | — |
  | `related_cleanup` | 319 | 4 | — |
  | `pl_cleanup` | 314 | 2 | — |
  | `inflected_cleanup` | 289 | 2 | — |
  | `text_cleanup` | 267 | 2 | — |
  | `nested_columns` | 156 | 2 | bez `constants.py` |
  | `sample_words` | 96 | 0 | `types.py` (`RecordWords`) |

- `__init__.py` każdego pakietu eksportuje publiczne nazwy, więc importy
  `from polmorfex.pipeline.<nazwa> import …` działają bez zmian
  (w prototypie nie zmienił się żaden import poza pakietami ani test).
- Nazwy prywatne używane po podziale przez inny moduł stają się
  publiczne, bez aliasów (jak w REF-363 i REF-367), m.in. klasy
  `_ExceptionStreamRestorer`, `_SectionState` i `_HtmlTextStripper`
  oraz wyrażenia regularne i funkcje pomocnicze. `HtmlTextStripper`
  potrzebuje wtedy docstringa `__init__` (D107).
- `RecordType` i `RecordValue` są dziś protokołami zdefiniowanymi pod
  `TYPE_CHECKING` w `nested_columns.py`. We własnych modułach mają być
  zwykłymi klasami (`Protocol` importowany w czasie działania).
- Nowe `constants.py` mają mieć `__all__` (REF-298).
- [ ] W `run_manifest/constants.py` zmienić `"sample_words.py"`
  i `"nested_columns.py"` na nazwy pakietów.
- [ ] Dopisać do `CODE_GROUPS` brakujące pakiety. To istniejąca luka:
  etapy je importują, ale zmiana w nich nie unieważnia wyników.

  | Etapy | Brakuje |
  | --- | --- |
  | 00b | `etymology_cleanup`, `form_cleanup`, `form_headers`, `inflected_cleanup`, `pl_cleanup`, `related_cleanup`, `sense_id`, `text_cleanup` |
  | 00c, 01, 02, 04 | to samo bez `text_cleanup` |

  `ccpl_cleanup` i oba moduły plWordNet też tam brakuje; REF-379
  i REF-380 przenoszą je do `source_modules`, objętego odciskiem
  wszystkich etapów. Jeśli to zadanie będzie pierwsze, dopisać je także.
- [ ] Poprawić odnośniki w `README.md`, `docs/00c-audyt.md`, wiki
  i komentarz w `pipeline/constants.py`.
- `form_cleanup/functions.py` (ok. 770 linii)
  i `etymology_cleanup/functions.py` (ok. 610) pozostaną duże; polecenie
  nie obejmuje ich dalszego podziału.
- Powiązane: REF-354 przenosi `to_arrow`, `pruned` i `render_json`
  z `nested_columns` do `core/`, a REF-290 poprawia `to_arrow`. REF-281,
  REF-283–286 i REF-291 wskazują linie w tych plikach; po podziale
  szukać po treści. Zadanie wykonane później ma uwzględnić wcześniejsze.
- Prototyp (kopia repozytorium, 2026-12-24, podział skryptem): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły, każdy
  nowy moduł importuje się osobno, bez cykli i nowych `noqa`. Wszystkie
  5671 plików TSV, Parquet i JSONL z testów było identycznych jak przed
  zmianą (`SUMMARY.yaml` nie porównywano poza testami golden).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_singleton_lists.py`,
  `test_nested_columns.py`, `test_source_words.py` i `test_golden.py`.

### REF-379 — kod plWordNet z `pipeline/` do pakietu źródła

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `pipeline/plwordnet_cleanup.py`
  i `pipeline/plwordnet_writer_base.py` do
  `source_modules/plwordnet/`, bez reeksportów. Proponowany układ, jak
  w REF-378: podpakiet `cleanup/` z `constants.py`, `functions.py`
  i modułem na każdą z pięciu klas.
- [ ] `pipeline` nie importuje pakietów źródeł, więc dodać rejestry:
  - `source_words/hooks.py`: `TABLE_EXPORTS` — fabryka kodera tabeli
    (protokół `TableEncoder`: `columns`, `summary_key`, `rel_types`,
    `write_row`, `summary`), zapis `relation_types.tsv` i klucze
    streszczenia, do których dopisać jego metadane,
  - `word_extraction/hooks.py`: `ROW_RESTORES` — klasy scalające tabele
    towarzyszące w 00c i nazwy kolumn natywnych.
- [ ] W rdzeniu nazwy `plwn_*` zastąpić ogólnymi (np. `plwn_writer` →
  `encoder`, `_plwn_columns` → `_encoded_columns`, `_plwn_summary` →
  `_encoded_summary`), a `_make_plwn_writer` przenieść do pakietu jako
  `make_plwn_writer`.
- W `read_tsv_records` pętla po klasach scalających przekracza limit
  złożoności (C901); wydzielić ją do funkcji (`merge_companions`).
- Bez pakietu `plwordnet` etap 00b zapisuje tabele bez normalizacji.
- Zachować kolejność kluczy w `SUMMARY.yaml`, nazwy plików i kolumn.
- [ ] Dodać test `relation_types.tsv` (opisany też w REF-372).
- Powiązane: REF-372 (ta sama `source_words/hooks.py`; dołączanie
  `relation_types.tsv` przez `AFTER_EXPORT`), REF-371 (`TableWriters`),
  REF-373 (`Record.read_tsv`), REF-344 (`PLWN_DC` ma trafić do
  `source_modules/plwordnet/constants.py`, nie do usuwanego modułu),
  SRC-11. Zadanie wykonane później ma uwzględnić wcześniejsze.
- Prototyp (kopia repozytorium, 2026-12-24, razem z REF-380, moduły
  przeniesione w całości): po wydzieleniu `merge_companions` Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  a 5671 plików TSV, Parquet i JSONL z testów było identycznych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `source_modules/test_plwordnet.py`,
  `test_source_words.py` i `test_golden.py`.

### REF-380 — kod CCPL z `pipeline/` do pakietu źródła

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `pipeline/ccpl_cleanup.py` do `source_modules/ccpl/`,
  bez reeksportu. Proponowany układ, jak w REF-378: podpakiet
  `cleanup/` z `constants.py`, `functions.py` i `token_context.py`
  (`CcplTokenContext`).
- [ ] Dodać w `source_words/hooks.py` rejestry:
  - `ROW_ITERATORS` — wiersze tabeli z kontekstem kontroli; tu trafia
    `_iter_ccpl_rows` jako `iter_ccpl_rows` w
    `source_modules/ccpl/rows.py` (także w REF-372),
  - `DEFERRAL_CHECKS` — zależne od źródła powody odłożenia wiersza.
- [ ] `TableWriters.ccpl_context` zastąpić przez
  `row_context: object`. `ccpl_deferral_hit` ma przyjmować
  `context: object` i zawężać go przez `isinstance`; węższy typ
  parametru odrzuca `mypy`.
- [ ] Zmienić import w `tests/test_ccpl_cleanup.py`.
- Powiązane: REF-372, REF-371, SRC-06. Zadanie wykonane później ma
  uwzględnić wcześniejsze.
- Prototyp: jak w REF-379 (wykonany razem).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_ccpl_cleanup.py`,
  `source_modules/test_ccpl.py` i `test_golden.py`.

### REF-381 — flagi z `readers/base/tags.py` jako metody `InflectionMeta`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść do `InflectionMeta`
  (`readers/base/inflection_meta.py`) jako metody klasowe
  i usunąć funkcje:

  | Funkcja | Metoda |
  | --- | --- |
  | `common_lemma_pos_flag(pos)` | `InflectionMeta.from_lemma_pos(pos)` |
  | `qualifier_meta(raw_qual)` | `InflectionMeta.from_qualifiers(raw_qual)` |

- [ ] Zaktualizować wywołania w `coarse_pos` i `tab_meta` (jedyni
  użytkownicy) oraz usunąć eksporty z `readers/base/__init__.py`, bez
  aliasów.
- `InflectionMeta` to `IntEnum`; metody klasowe nie stają się elementami
  wyliczenia. Stałe `COARSE_*` i `*_QUALIFIERS` importować
  z `readers/base/constants.py`, które nie importuje `inflection_meta`,
  więc cykl nie powstaje.
- Zachować kolejność sprawdzania: części mowy (`N`, `J`, `R`, `V`)
  i kwalifikatory (dawne, gwarowe, rzadkie, bez kwalifikatora).
- Powiązane: REF-301 przenosi `tab_meta` i stałe `TAB_*` do rodziny
  Morfeusz; zadanie wykonane później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-382 — usunąć `declared_files` na rzecz metody `SourceManifest`

Polecenie użytkownika 2026-12-24.

- [ ] Usunąć funkcję `declared_files` z `readers/base/files.py`. Metoda
  `SourceManifest.declared_files(downloads_dir, suffix)` już istnieje,
  a funkcja tylko do niej deleguje.
- [ ] Zamienić wywołania na `manifest.declared_files(...)`:
  `readers/base/reader.py`, `readers/lexical/source_input_reader.py`
  i dwa w `pipeline/polish_wfn/functions.py`.
- [ ] Usunąć eksporty z `readers/__init__.py`
  i `readers/base/__init__.py` oraz zbędny import `SourceManifest`
  w `files.py`, bez aliasów.
- Zachować `ValueError` dla źródła bez pliku o danym rozszerzeniu.
- Powiązane: REF-357 usuwa oba wywołania z `polish_wfn`.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-383 — czytniki i funkcje Kaikki oraz list afiksów do rodzin źródeł

Polecenie użytkownika 2026-12-24. Każdy kod obsługuje dwa źródła, więc
trafia do `source_modules/_families/` (SRC-00), a nie do pakietu jednego
źródła.

- [ ] Przenieść, bez reeksportów w `readers`:

  | Dziś w `readers/lexical/` | Nowe miejsce w `source_modules/_families/` |
  | --- | --- |
  | `kaikki_reader.py` | `kaikki/reader.py` |
  | `kaikki_rich/` | `kaikki/rich/` |
  | z `functions.py`: `_kaikki_holder_links`, `kaikki_links`, `kaikki_tags`, `kaikki_affix_entry`, `kaikki_entries`, `kaikki_entry` | `kaikki/entries.py` |
  | `wiktionary_affix_reader.py` | `wiktionary_affixes/reader.py` |
  | z `functions.py`: `wiktionary_affix_entries` | `wiktionary_affixes/entries.py` |

- [ ] `qualifiers`, `affix_kind` i `etymology` z `functions.py` służą
  tylko przenoszonemu kodowi Kaikki, więc idą razem z nim; po tym
  `readers/lexical/functions.py` jest pusty i należy go usunąć.
- [ ] Stałe `KAIKKI_*` i `PL_LISTS` z `readers/lexical/constants.py`
  przenieść do `_families/kaikki/constants.py`; nic poza tym kodem,
  pakietami Kaikki i testem ich nie używa.
  Wyjątek: `KAIKKI_NOT_FORMS` nie ma żadnego użytkownika — usunąć
  zamiast przenosić (razem z eksportem).
- [ ] Zaktualizować importy w pakietach `kaikki_enwiktionary`,
  `kaikki_plwiktionary`, `wiktionary_prefixes`, `wiktionary_suffixes`
  i w testach (`test_rich_sources.py`, `test_kaikki_rich_00c.py`),
  usunąć eksporty z `readers/__init__.py` i `readers/lexical/__init__.py`.
- [ ] Poprawić odnośniki w `docs/00c-audyt.md` i wiki.
- **Najpierw REF-353** (albo w tym samym zadaniu):
  `pipeline/normalized_words/adapters.py` importuje w czasie działania
  `kaikki_entries` i `wiktionary_affix_entries`, a `pipeline` nie może
  importować pakietów źródeł.
- `readers` też nie mogą importować `source_modules`. `lint-imports`
  tego nie wykryje, bo kontrakt warstw pomija `source_modules`, więc
  sprawdzić `grep -rn "source_modules" src/polmorfex/readers`.
- `source_modules/__init__.py` pomija nazwy zaczynające się od `_`;
  katalog `_families/` jeszcze nie istnieje.
- Powiązane: REF-374 (`_families/kaikki/extractor.py`, ta sama rodzina),
  REF-341 i REF-343 (klucze Kaikki), SRC-04, SRC-05, SRC-07, SRC-08.
  Zadanie wykonane później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_rich_sources.py`,
  `test_kaikki_rich_00c.py`, `tests/source_modules/`
  i `test_source_modules.py`.

### REF-384 — `KORBA_MORPH_SUFFIX` do pakietu `korba`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `KORBA_MORPH_SUFFIX` z `readers/lexical/constants.py` do
  nowego `source_modules/korba/constants.py` (z `__all__`) i usunąć
  eksport z `readers/lexical/__init__.py`, bez aliasu.
- [ ] Stałej używa dziś wspólne `SourceInput.from_zip_members`,
  a `readers` nie mogą importować `source_modules`. Przekazać końcówkę
  z czytnika:
  - `SourceInputReader` deklaruje `member_suffix: ClassVar[str]`,
  - `KorbaReader` ustawia `member_suffix = KORBA_MORPH_SUFFIX`,
  - `from_manifest` przekazuje ją przez `split_zip_members` do
    `from_zip_members`, który filtruje i opisuje błąd tą wartością.
- `KorbaReader` to jedyny `SourceInputReader` z archiwum `.zip`
  (`PolishWfnReader` dziedziczy wprost po `Reader`).
- [ ] Przy okazji usunąć z ogólnego kodu nazwy KORBA: docstringi
  `split_zip_members` i `from_zip_members`, komunikat w `_iter_korba_zip`
  i samą nazwę metody (np. `_iter_members`).
- Powiązane: SRC-19 (kod tylko dla `korba`; wymienia `source_input.py`),
  REF-344. Zadanie wykonane później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `source_modules/test_korba.py`
  i `test_core.py`; `grep -rn KORBA src/polmorfex/readers` nie pokazuje
  stałej.

### REF-385 — usunąć `readers/texts/`; kod do pakietów źródeł

Polecenie użytkownika 2026-12-24 (`readers/texts/constants.py` →
`source_modules`).

Na `master` kodu pakietu `readers/texts/` nie używa żadne źródło ani
test (są tylko reeksporty). Używają go wyłącznie pakiety źródeł
wyłączonych, które są na branchach:

| Nazwa | Źródło | Branch |
| --- | --- | --- |
| `MTG_ENTRY`, `MTG_METADATA` | `mtg_sociolect_wojcik` | `source/mtg_sociolect_wojcik` |
| `wordpress_tokens` | `psychatog_mtg_slang` | `source/psychatog_mtg_slang` |

- [ ] Na branchach źródeł przenieść ten kod do pakietu źródła
  (`source_modules/mtg_sociolect_wojcik/constants.py`,
  `source_modules/psychatog_mtg_slang/functions.py`) i poprawić importy
  w `reader.py`, `adapter.py`, `raw_export.py` i `extractor.py`. Commit
  na każdym z dwóch branchy, bez pushu.
- [ ] Na `master` usunąć cały pakiet `readers/texts/` (także
  `functions.py`, martwy tak samo jak stałe) oraz eksport `MTG_ENTRY`
  z `readers/__init__.py`.
- Cel: ponowne włączenie źródła (SRC-00) nie może wymagać kodu
  usuniętego z rdzenia. Sprawdzić to próbnym merge'em brancha do kopii
  `master`: pakiet źródła ma się importować, bez przywracania
  `readers/texts/`.
- Pozostałe branche `source/*` też mają kopie obu pakietów (powstały
  później z `master`). Nie są branchami tych źródeł — nie zmieniać.
- `tokens`, `TOKEN` i `NOT_TEXT` z `readers/base` zostają (używa ich
  `ban_pl`).
- Punkt inspekcji PyCharm o zbędnych ucieczkach wskazuje
  `readers/texts/constants.py` l. 6; po usunięciu pominąć go na `master`.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`; `grep -rn "readers.texts\|MTG_" src tests` na
  `master` nic nie zwraca.

### REF-386 — podzielić `obserwatorium_uw/fetcher.py` na pakiet

Polecenie użytkownika 2026-12-24.

- [ ] Zamienić `source_modules/obserwatorium_uw/fetcher.py` (390 linii)
  w podpakiet `fetcher/`, z układem jak w REF-378:

  | Moduł w `fetcher/` | Zawartość |
  | --- | --- |
  | `constants.py` | stałe `UW_*` i wyrażenia regularne `*_RE`, z `__all__` (REF-298) |
  | `tag_icon_parser.py` | klasa `TagIconParser` |
  | `functions.py` | wszystkie funkcje, od `_extract_tags` po `fetch_obserwatorium_uw` |
  | `__init__.py` | eksport `fetch_obserwatorium_uw` i `parse_uw_entry_page` |

- `errors.py` nie jest potrzebny: moduł nie definiuje wyjątków, a
  `SourceError` pochodzi z `sources/`.
- Importy w `obserwatorium_uw/__init__.py`
  i `tests/source_modules/test_obserwatorium_uw.py` zostają bez zmian.
  Test nie podmienia żadnej nazwy z modułu (`monkeypatch`).
- Nie łączyć z istniejącymi `constants.py` i `functions.py` pakietu
  `obserwatorium_uw`, które obsługują czytnik i adapter.
- Wszystkie funkcje prywatne trafiają do jednego modułu, więc ich nazwy
  zostają bez zmian.
- Powiązane: punkty inspekcji PyCharm (`PyArgumentEqualDefault`,
  `PyShadowingNames`, `PyMissingOrEmptyDocstring`, grupy regex,
  pisownia) wskazują `fetcher.py` i jego linie; po podziale szukać po
  treści. Zadanie wykonane później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza
  `source_modules/test_obserwatorium_uw.py`; każdy nowy moduł ma się
  importować osobno w świeżym interpreterze.

### REF-387 — `__init__.py` pakietów źródeł tylko z importem i eksportem

Polecenie użytkownika 2026-12-24: najpierw dla `obserwatorium_uw`, potem
rozszerzone na wszystkie pakiety w `source_modules/`.

17 pakietów wykonuje rejestracje wprost w `__init__.py`:

| Pakiet | `register(...)` | Pakiet | `register(...)` |
| --- | ---: | --- | ---: |
| `kaikki_enwiktionary` | 29 | `unisegments_metamorphosis` | 9 + 1 |
| `kaikki_plwiktionary` | 25 | `korba` | 8 + 2 |
| `obserwatorium_uw` | 17 | `ojikm_slownik`, `sgjp` | 7 |
| `nkjp1m` | 14 + 1 | `ban_pl`, `polimorf`, `polish_wfn` | 6 |
| `ccpl`, `plwordnet` | 11 | `eight_tags`, `morphynet` | 5 |
| `wiktionary_suffixes` | 10 | `wiktionary_prefixes` | 9 |

„+ 1”, „+ 2” to przypisania do `RICH_PARSERS`
i `ARCHIVE_MEMBER_PARSERS`.

- [ ] W każdym z tych pakietów przenieść rejestracje i przypisania,
  z ich danymi i potrzebnymi importami, do nowego `registrations.py`.
  Zachować kolejność i argumenty.
- [ ] W `__init__.py` zostawić tylko docstring, import i eksport:

  ```python
  from polmorfex.source_modules.<id> import registrations

  __all__ = ["registrations"]
  ```

- Rejestracja musi nadal następować przy imporcie pakietu, bo
  `source_modules/__init__.py` importuje tylko pakiety. Bez funkcji
  `register()` wywoływanej z `__init__.py`.
- `ccpl/table/__init__.py` ma już tylko import i eksport.
  `source_modules/__init__.py` nie jest pakietem źródła: jego pętla
  odkrywająca pakiety zostaje.
- Nikt spoza pakietów nie importuje nazw wprost z ich `__init__.py`,
  więc inne importy zostają.
- Reguła obejmuje też nowe pakiety (np. `_families/` z REF-383). Gdzie
  inne zadania każą dopisać rejestrację w pakiecie źródła, trafia ona do
  `registrations.py`.
- [ ] Opisać układ na stronie wiki „Moduły źródeł”.
- Na branchach `source/*` pakiety źródeł wyłączonych mają stary układ;
  po ich ponownym włączeniu przenieść rejestracje tak samo (zapisać to
  na tej samej stronie wiki).
- Powiązane: REF-386 (podział `fetcher.py`; importy rejestracji działają
  po nim bez zmian), REF-379, REF-380, REF-383, REF-384. Zadanie
  wykonane później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_modules.py`,
  `test_source_registry.py`, `tests/source_modules/` i `test_golden.py`;
  zawartość rejestrów przed i po ma być taka sama.

### REF-388 — `OJIKM_SLOWNIK_API` do `constants.py`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `OJIKM_SLOWNIK_API` z
  `source_modules/ojikm_slownik/fetcher.py` do nowego
  `source_modules/ojikm_slownik/constants.py` (z `__all__`, REF-298)
  i importować ją w `fetcher.py`. Wartość bez zmian.
- Powiązane: REF-387 (`registrations.py` w tym samym pakiecie), SRC-22.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-389 — `WFN_RAW_COLUMNS` do `constants.py`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `WFN_RAW_COLUMNS` z
  `source_modules/polish_wfn/raw_export.py` do
  `source_modules/polish_wfn/constants.py` (z `__all__`, REF-298)
  i importować ją w `raw_export.py`. Wartość i kolejność kolumn bez
  zmian.
- Powiązane: REF-357 przenosi do tego samego `constants.py` stałe `WFN_*`
  z `pipeline/polish_wfn/`. Jeśli plik już istnieje, dopisać do niego.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `source_modules/test_polish_wfn.py`
  i `test_raw_sources.py`.

### REF-390 — `EXAMPLES_HEADING_RE` do `ojikm_slownik`; usunąć `ojikm.py`

Polecenie użytkownika 2026-12-24.

`sources/local_fetchers/ojikm.py` ma dwa wyrażenia.
`EXAMPLES_HEADING_RE` używa tylko `ojikm_slownik`. `MULTI_SPACE_RE` to
kopia wyrażenia z `local_fetchers/http.py`, na `master` bez
użytkowników.

- [ ] Przenieść `EXAMPLES_HEADING_RE` do
  `source_modules/ojikm_slownik/constants.py` (z `__all__`, REF-298)
  i poprawić import w `fetcher.py`. Wyrażenie bez zmian.
- [ ] Na branchu `source/ojikm_korpus` zmienić w
  `source_modules/ojikm_korpus/fetcher.py` import `MULTI_SPACE_RE` na
  `polmorfex.sources.local_fetchers.http`. Commit na branchu, bez pushu.
  Po REF-391 właściwym modułem jest
  `polmorfex.sources.local_fetchers.constants`.
  Inne branche `source/*` mają kopie tego pakietu, ale nie są branchami
  tego źródła — nie zmieniać.
- [ ] Usunąć `sources/local_fetchers/ojikm.py` na `master`.
- Powiązane: REF-388 (ten sam `constants.py`), REF-385 (podobne
  porządkowanie branchy), SRC-22.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`; `grep -rn "local_fetchers.ojikm" src tests` nic
  nie zwraca. Próbny merge `source/ojikm_korpus` do kopii `master`:
  pakiet źródła ma się importować.

### REF-391 — stałe z `local_fetchers/http.py` do `constants.py`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `DEFAULT_RETRIES`, `RETRY_BACKOFF_SECONDS`,
  `RETRYABLE_HTTP_CODES`, `BLOCK_TAGS` i `MULTI_SPACE_RE` z
  `sources/local_fetchers/http.py` do nowego
  `sources/local_fetchers/constants.py` (z `__all__`, REF-298).
  Wartości bez zmian.
- [ ] Zaimportować je w `http.py` i usunąć zbędny `import re`. Poza tym
  plikiem nikt ich dziś nie importuje; bez reeksportów.
- Istniejące `sources/constants.py` zostaje bez zmian.
- Powiązane: REF-390 (branch `source/ojikm_korpus` ma importować
  `MULTI_SPACE_RE`; po tym zadaniu z `local_fetchers/constants.py`).
  Zadanie wykonane później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_local_fetchers.py`.

### REF-392 — stałe `manifest_update.py` do `sources/constants.py`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `PATH_LINE_RE`, `FIELD_LINE_RE` i `MIN_QUOTED_LEN`
  (dopisana osobnym poleceniem) z `sources/manifest_update.py` do
  istniejącego `sources/constants.py`. Wartości bez zmian.
- [ ] Zaimportować je w `manifest_update.py` i usunąć zbędny
  `import re`. Poza tym plikiem nikt ich nie używa; bez reeksportów.
- Powiązane: punkt inspekcji PyCharm o anonimowych grupach w wyrażeniach
  wskazuje `manifest_update.py` l. 10–11; po przeniesieniu dotyczy
  `sources/constants.py`. Zadanie wykonane później ma uwzględnić
  wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_sources.py`
  i `test_local_fetchers.py`.

### REF-393 — funkcje z `sources/manifest.py` do `SourceManifest`

Polecenie użytkownika 2026-12-24.

- [ ] Usunąć z `sources/manifest.py` i z eksportów `sources/__init__.py`
  trzy funkcje, bez aliasów:

  | Funkcja | Zamiast niej | Wywołania |
  | --- | --- | --- |
  | `load_manifest(path)` | istniejąca `SourceManifest.load(path)` | `core/source_flags/functions.py`, `discover_manifests`, `test_sources.py` |
  | `resolve_file_path(manifest, item, downloads_dir)` | istniejąca `manifest.resolve_file(item, downloads_dir)` | `readers/base/reader.py`, `pipeline/raw_sources/functions.py` |
  | `find_manifest(sources_dir, source_id)` | nowa metoda klasowa `SourceManifest.find` | `pipeline/polish_wfn/functions.py`, `test_sources.py`, `test_helpers.py`, `test_local_fetchers.py` |

- Dwie pierwsze funkcje tylko delegują do metod. `find_manifest` ma
  własną logikę: przenieść ją do `find` wraz z `SourceError`, gdy
  manifestów jest zero lub więcej niż jeden.
- `is_reference_file`, `discover_manifests` i `raw_source_path` zostają
  w `manifest.py`.
- Powiązane: REF-382 (tak samo `declared_files`), REF-357 (usuwa ścieżki
  zapasowe `polish_wfn`, w tym prawdopodobnie te wywołania). Zadanie
  wykonane później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_sources.py`,
  `test_local_fetchers.py`, `test_raw_sources.py`
  i `test_source_registry.py`;
  `grep -rnwE "load_manifest|find_manifest|resolve_file_path" src tests`
  nic nie zwraca.

### REF-394 — usunąć `tests/test_word_readers.py`

Polecenie użytkownika 2026-12-24.

- [ ] Usunąć `tests/test_word_readers.py`. Plik zawiera tylko docstring,
  nie ma w nim żadnego testu ani pomocnika, więc pokrycie się nie
  zmienia.
- Zadania SRC wymieniają ten plik wśród „testów do przeniesienia lub
  rozdzielenia”. Nie ma w nim czego przenosić — te wzmianki pominąć.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów przed i po);
  `grep -rn "test_word_readers" tests` nic nie zwraca.

### REF-395 — rozdzielić `tests/test_singleton_lists.py`

Polecenie użytkownika 2026-12-24.

Plik ma 6459 linii i 56 testów. Tylko kilka
testuje sam `pipeline/singleton_lists`; reszta sprawdza etap 00b
konkretnych źródeł, więc trafia obok ich testów.

- [ ] Rozłożyć testy na poniższe pliki (liczby linii bez importów). Ciał
  testów i nazw nie zmieniać; każdy nowy plik dostaje docstring modułu
  i tylko potrzebne importy.

| Plik w `tests/` | Testów | Ok. linii |
| --- | ---: | ---: |
| `test_singleton_lists.py` | 8 | 100 |
| `test_singleton_lists_sources.py` | 3 | 460 |
| `source_modules/test_ccpl_stage00b.py` | 3 | 210 |
| `source_modules/test_unisegments_metamorphosis_stage00b.py` | 1 | 150 |
| `source_modules/test_plwordnet_stage00b.py` | 1 | 130 |
| `source_modules/test_wiktionary_affixes_stage00b.py` | 1 | 130 |
| `source_modules/test_obserwatorium_uw_stage00b.py` | 6 | 640 |
| `source_modules/test_kaikki_plwiktionary_forms.py` | 7 | 790 |
| `source_modules/test_kaikki_plwiktionary_rounds.py` | 4 | 460 |
| `source_modules/test_kaikki_enwiktionary_deferral.py` | 6 | 870 |
| `source_modules/test_kaikki_enwiktionary_forms.py` | 6 | 700 |
| `source_modules/test_kaikki_enwiktionary_etymology.py` | 5 | 740 |
| `source_modules/test_kaikki_enwiktionary_inflection.py` | 5 | 840 |

- [ ] Funkcję pomocniczą `make_sense` przenieść do
  `test_kaikki_enwiktionary_etymology.py` (korzystają z niej tylko dwa
  testy z tej grupy).
- Istniejących plików w `tests/source_modules/` nie rozbudowywać; nowe
  testy mają osobne pliki, żeby żaden nie urósł ponownie.
- Powiązane: zadania SRC (testy źródeł idą razem z pakietem źródła).
  Inne zadania wymieniają `test_singleton_lists.py` w zakresie zmian lub
  weryfikacji — po podziale szukać testów po nazwie. Zadanie wykonane
  później ma uwzględnić wcześniejsze.
- Weryfikacja: nazwy testów z `uv run pytest --collect-only -q` są przed
  i po te same (porównać bez ścieżek plików), `uv run pytest -q`,
  `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`.

Przydział testów:

`test_singleton_lists.py`:

- `test_list_column_stats_strict_one_percent_threshold`
- `test_unwrap_and_rewrap_cell_preserves_types`
- `test_unwrap_and_rewrap_cell_nested_depth`
- `test_unwrap_cell_flags_multi_element_and_rejects_non_list`
- `test_unwrap_row_preserves_all_original_columns_when_deferred`
- `test_cell_has_non_null_and_sparse_hits`
- `test_collapse_and_expand_uniform_lists`
- `test_fill_json_shape_preserves_nesting_and_nulls`

`test_singleton_lists_sources.py`:

- `test_stage00b_nested_objects_roundtrip_all_sources`
- `test_stage00b_sparse_deferral_for_uw_and_plwordnet`
- `test_stage00b_unwraps_new_singleton_lists_and_defers_multi`

`source_modules/test_ccpl_stage00b.py`:

- `test_ccpl_build_token_accepts_unwrapped_lex_cells`
- `test_stage00b_ccpl_unwraps_and_defers_multi_lex`
- `test_stage00b_ccpl_defers_merged_tokens`

`source_modules/test_unisegments_metamorphosis_stage00b.py`:

- `test_stage00b_unisegments_defers_and_drops_sparse_ud_feats`

`source_modules/test_plwordnet_stage00b.py`:

- `test_stage00b_plwordnet_stage4_constants_id_and_strip`

`source_modules/test_wiktionary_affixes_stage00b.py`:

- `test_stage00b_wiktionary_affixes_cleanup_and_split`

`source_modules/test_obserwatorium_uw_stage00b.py`:

- `test_stage00b_uw_defers_sparse_and_missing_required`
- `test_stage00b_uw_deduplicates_rows_and_drops_constant_dataset`
- `test_stage00b_uw_unwraps_senses_and_spreads_labelled_fields`
- `test_stage00b_uw_splits_html_into_companion_table`
- `test_stage00b_uw_normalizes_tags_label_dictionary`
- `test_stage00b_uw_redirects_and_noise_cleanup`

`source_modules/test_kaikki_plwiktionary_forms.py`:

- `test_stage00b_sparse_deferral_for_kaikki_pl`
- `test_stage00b_kaikki_pl_drops_redundant_columns_losslessly`
- `test_stage00b_kaikki_pl_unwraps_senses_and_glosses`
- `test_stage00b_kaikki_pl_collapses_uniform_forms_sense_index`
- `test_stage00b_kaikki_pl_deduplicates_forms_and_related`
- `test_stage00b_kaikki_pl_strips_technical_categories`
- `test_stage00b_kaikki_pl_normalizes_forms_tags_dictionary`

`source_modules/test_kaikki_plwiktionary_rounds.py`:

- `test_stage00b_kaikki_pl_stage1_round_trip`
- `test_stage00b_kaikki_pl_stage2_round_trip`
- `test_stage00b_kaikki_pl_stage3_related_round_trip`
- `test_stage00b_kaikki_pl_stage4_round_trip`

`source_modules/test_kaikki_enwiktionary_deferral.py`:

- `test_stage00b_kaikki_en_unwraps_and_deduplicates_deferred`
- `test_stage00b_sparse_deferral_for_kaikki`
- `test_stage00b_kaikki_en_defers_missing_required_columns`
- `test_stage00b_kaikki_en_unwraps_singleton_senses`
- `test_stage00b_kaikki_en_splits_inflected_forms`
- `test_stage00b_kaikki_en_declinable_forms_deferral`

`source_modules/test_kaikki_enwiktionary_forms.py`:

- `test_stage00b_kaikki_en_collapses_uniform_forms_source`
- `test_split_deferred_forms_handles_headers_and_roundtrips`
- `test_stage00b_kaikki_en_defers_error_forms_to_separate_table`
- `test_stage00b_kaikki_en_normalizes_forms_tags_dictionary`
- `test_stage00b_kaikki_en_stage3_categories_and_forms_source`
- `test_stage00b_kaikki_en_stage5_declinable_forms_split`

`source_modules/test_kaikki_enwiktionary_etymology.py`:

- `test_stage00b_kaikki_en_strips_admin_categories`
- `test_stage00b_kaikki_en_filters_and_deduplicates_etymology`
- `test_stage00b_kaikki_en_cleans_etymology_args_and_extracts_nodes`
- `test_stage00b_kaikki_en_stage4_etymology_nodes_and_links`
- `test_stage00b_kaikki_en_defers_etymology_node_modifiers`

`source_modules/test_kaikki_enwiktionary_inflection.py`:

- `test_stage00b_kaikki_en_extracts_form_table_headers`
- `test_stage00b_kaikki_en_self_links_and_inflected_categories`
- `test_stage00b_kaikki_en_normalizes_inflected_forms_schema`
- `test_stage00b_kaikki_en_conjugation_headers_and_stage2_cleanup`
- `test_stage00b_kaikki_en_splits_inflection_template_name`

### REF-396 — `VulgarWordsReader` i `json_values` do `tests/helpers/`

Polecenie użytkownika 2026-12-24.

Katalog `tests/helpers/` jeszcze nie istnieje.

- [ ] Utworzyć pakiet `tests/helpers/`: `vulgar_words_reader.py`
  z klasą `VulgarWordsReader` (jeden moduł na klasę) i `__init__.py`
  z eksportem.
- [ ] W `tests/test_readers_package.py` zaimportować klasę
  z `tests.helpers`, usunąć jej definicję i zbędne importy (`ClassVar`,
  `override`, `text_lines`, `Iterator`).
- Klasa musi zostać zdefiniowana na poziomie modułu, bo test ją
  serializuje przez `pickle`.
- [ ] Przenieść strategię `json_values` z `tests/test_properties.py` do
  `tests/helpers/strategies.py`, a używaną przez nią stałą `TEXT` do
  `tests/helpers/constants.py`; test importuje obie z `tests.helpers`.
- `polmorfex.readers.base.json_values` to inna funkcja (czyta plik) —
  nie łączyć ich.
- `tests/test_helpers.py` przenosi REF-397.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów),
  `uv run ruff check src tests`, `uv run mypy --strict src tests`.

### REF-397 — `tests/test_helpers.py` do pakietu `tests/helpers/`

Polecenie użytkownika 2026-12-24.

Plik ma 2047 linii, żadnego testu i
112 definicji na poziomie modułu.

- [ ] Rozłożyć go na moduły pakietu `tests/helpers/` i usunąć
  `tests/test_helpers.py`. Ciał funkcji i nazw nie zmieniać.

- `constants.py`: `NKJP_COLUMNS`, `INFLECTIONS`, `RELATIONS`,
  `REPO_ROOT`, `SOURCES_DIR`, `DC`, `ENTRY`, `SYNSET`, `KORBA_RECORD`,
  `FULL_TOKEN`, `SENTENCE`, `TWO`, `CANARY_WORD`, `CANARY_BASE`,
  `CANARY_CUT`, `NODES`, `ORIGIN`, `SOURCE`, `TOLERANCE`, `FILE`,
  `LAYERS`, `EXPECTED_DEFAULT_OPTIONS`, `GOLDEN`, `EXPECTED_LCP`,
  `EXPECTED_SAMPLE_ROWS`, `USAGE_ERROR`, `PRAET`, `AGLT`, `Token`,
  `JSON_COLUMNS`, `CASES`, `UNCHANGED`
- `tables.py`: `write_tsv`, `write_test_tsv`, `read_tsv`, `read_jsonl`,
  `read_table`, `read_rows`, `read_single_table`, `read_pair_table`,
  `read_by_key`, `snapshot`
- `manifests.py`: `write_manifest`, `load_yaml_mapping`, `manifest`,
  `write_external_manifest`, `sources_write_manifest`,
  `singleton_lists_write_manifest`, `write_unsupported_source`
- `fixtures.py`: `create_fixture_sources`, `stage_fixture`,
  `get_reader`, `reader_inputs`, `data_kinds`, `parse_tab_annotated`,
  `assert_staged`, `read`
- `raw_exports.py`: `write_files`, `write_raw`, `write_raw_jsonl`,
  `export`, `export_files`, `write_reference_source`,
  `export_wordnet_xml`
- `stages.py`: `setup_fixture_stages`, `run_to_relations`,
  `_build_full_fixture`, `options`, `morphynet`, `collect_00c_facts`,
  `assert_relations_contract`, `assert_morph_and_public_contract`,
  `integrity`, `edit`, `digest`, `set_compression`
- `relations.py`: `assert_deferred_rows`, `assert_stage02_summary`,
  `keys_of_entries`, `pairs_of`, `full_entry`, `sources`,
  `run_with_closed_link`, `heuristic_of`
- `ccpl.py`: `token`, `ccpl_record`, `sentence`, `error_record`,
  `extract`, `write_ccpl`, `token_node`, `ccpl_merge_sentence`, `merge`,
  `ccpl_merge_forms`, `tok`, `ccpl_recovery_forms`
- `nkjp.py`: `write_nkjp`, `export_nkjp`
- `korba.py`: `row`, `ROWS`, `korba_cells`, `korba_export`
- `cells.py`: `uw_cells`, `unisegments_cells`, `kaikki_cells`
- `manual_segmentations.py`: `record`, `annotation`
- `sampling.py`: `sample_words`, `sample_after`, `sample_words_sentence`
- `cli.py`: `parse_cli`

- [ ] `tests/helpers/__init__.py`: tylko importy i `__all__`. Testy
  zmieniają jedynie `tests.test_helpers` na `tests.helpers`.
- [ ] **Uwaga na ścieżki z `__file__`:** w `tests/helpers/constants.py`
  `REPO_ROOT` to `parents[2]`, a `GOLDEN` ma nadal wskazywać
  `tests/golden.json`.
- `REPO_ROOT` i `SOURCES_DIR` są dziś zdefiniowane dwa razy — zostawić po
  jednej definicji. `THREE` nie ma użytkowników — usunąć.
- `ROWS` zostaje w `korba.py`, bo wywołuje `row`; w `constants.py`
  powodowałoby cykl importów. Dla przydziału powyżej cykli nie ma
  (sprawdzone na zależnościach nazw).
- Powiązane: REF-396 (ten sam pakiet), REF-357 (usuwa `sources`), REF-395.
  Inne zadania i punkty inspekcji PyCharm wskazują `test_helpers.py`
  i jego linie — po przeniesieniu szukać po nazwie. Zadanie wykonane
  później ma uwzględnić wcześniejsze.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów, także
  `test_golden.py`), `uv run ruff check src tests`,
  `uv run ruff format`, `uv run mypy --strict src tests`;
  `grep -rn "test_helpers" tests` nic nie zwraca.

### REF-398 — pomoce z `test_local_fetchers.py` do `tests/helpers/`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść z `tests/test_local_fetchers.py`:

  | Dziś | Nowa nazwa | Moduł w `tests/helpers/` |
  | --- | --- | --- |
  | `_write_local_manifest` | `write_local_manifest` | `manifests.py` |
  | `_jsonl_bytes` | `jsonl_bytes` | `tables.py` |

- Nazwy stają się publiczne, bo używa ich inny moduł; bez aliasów. Ciał
  funkcji nie zmieniać.
- [ ] W teście zaimportować obie z `tests.helpers`, dodać je do
  `__all__` pakietu i usunąć zbędny `import json`.
- Powiązane: REF-397 (te same moduły). Jeśli jeszcze nie istnieją, to
  zadanie tworzy je tylko z tymi funkcjami.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów),
  `uv run ruff check src tests`, `uv run mypy --strict src tests`.

### REF-399 — `STRINGS` z `test_escaping.py` do `tests/helpers/`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `STRINGS` z `tests/test_escaping.py` do
  `tests/helpers/constants.py`, bez zmiany nazwy i wartości; dodać do
  `__all__` i importować w teście z `tests.helpers`.
- Powiązane: REF-397 (`constants.py` pakietu). Jeśli plik jeszcze nie
  istnieje, to zadanie go tworzy.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów),
  `uv run ruff check src tests`, `uv run mypy --strict src tests`.

### REF-400 — `_tok` z `test_ccpl_cleanup.py` do `tests/helpers/`

Polecenie użytkownika 2026-12-24.

- [ ] Przenieść `_tok` z `tests/test_ccpl_cleanup.py` do
  `tests/helpers/ccpl.py` pod nazwą `ccpl_token_row`, dodać do `__all__`
  i zaktualizować wszystkie wywołania w teście. Ciała nie zmieniać.
- Nie nazywać go `tok`: w pomocnikach jest już `tok` (dziś
  w `test_helpers.py`), który zwraca XML tokenu.
- `import json` w teście zostaje tylko, jeśli coś innego go używa.
- Powiązane: REF-397 (moduł `ccpl.py`; jeśli jeszcze nie istnieje, to
  zadanie go tworzy), REF-380 (zmienia import w tym samym teście).
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów),
  `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`.

## Zadania refaktoryzacyjne dla innego agenta (2026-12-19)

Zadania zlecone przez użytkownika, jeszcze niewykonane. Każde ma analizę
zakresu i ryzyka, żeby wykonawca nie musiał jej powtarzać. Obowiązują
zasady z `AGENTS.md` (`ruff`, `mypy --strict`, hooki bez `--no-verify`,
commit po spójnym etapie, bez `git push`).

### REF-26 — SQL z `words/facts.py` poza kodem Pythona (WSTRZYMANE)

Aktualizacja 2026-12-20: `44860b1` usunął `words/facts.py`, opcję silnika
DuckDB i jego zależność. Zadanie pozostaje wstrzymane do ewentualnego
ponownego wyboru silnika SQL w AUD-10/AUD-23. Poniższe ustalenia dotyczą
historycznego prototypu i przyszłego rozmieszczenia zapytań.

Zgłoszone przez użytkownika 2026-12-19. **Na razie nie wykonywać:** zadanie
nie wchodzi do bieżącej serii REF-03..REF-24. Decyzja (2026-12-19):
wybrana **opcja 1** (osobne pliki `.sql`); opcje 2 i 3 zostają jako plan na
przyszłość (sekcja „Gdy zapytań przybędzie” niżej).

- [ ] Wyjąć SQL z `src/polmorfex/pipeline/words/facts.py` do osobnych
  plików `.sql` (opcja 1 poniżej).
- [ ] Gdy zapytań DuckDB przybędzie, wrócić do tematu i ponownie ocenić
  opcje 2 i 3 (kryteria w sekcji „Gdy zapytań przybędzie”). Zadanie
  przeglądowe, nie do wykonania razem z poprzednim.

Analiza (stan `HEAD` po `6756770`):

- Plik ma dwie stałe z wielolinijkowym SQL w literałach Pythona (nie w
  komentarzach): `FIELDS_QUERY` (ok. 75 linii: `WITH`, `PIVOT`, `FILTER`,
  `string_agg`, `unnest`) i `POS_MACRO` (`CREATE TEMP MACRO` z lambdami
  DuckDB). Używa ich jedna funkcja, `grouped_words` (`:145-165`), która
  łączy się z DuckDB, wykonuje makro i zapytanie, a wynik czyta
  strumieniowo przez `to_arrow_reader`. Poza `facts.py` nikt ich nie
  importuje; `facts.py` jest wołany tylko z `words/functions.py` przy
  `--aggregation-engine duckdb`.
- Problemy dzisiejszego układu: brak podświetlania i lintowania SQL w
  literale, zapytania nie da się uruchomić ani sprawdzić bez Pythona,
  parametry są pozycyjne (`?`, w tym dwie pary map POS powtórzone w
  kolejności `[public, paths, *pos_map, *pos_map]`), a lista pól
  (`'sources'`, `'lemma_in'`, ... `'freq'`) i kolejność kolumn wyniku są
  powtórzone w SQL, w `WordFacts` i w kodzie, który je czyta.
- Opcje do rozważenia:
  1. Osobne pliki `.sql` w pakiecie (np. `pipeline/words/sql/fields.sql`,
     `pos_macro.sql`), ładowane przez `importlib.resources.files`, z
     nazwanymi parametrami DuckDB (`$public`, `$paths`, `$pos_tags`,
     `$pos_coarse`) zamiast `?`. Najmniejsza zmiana; zachowuje `PIVOT`,
     lambdy i `to_arrow_reader`. Trzeba sprawdzić, że `uv_build` dołącza
     pliki `.sql` do pakietu, i dodać test uruchamiający zapytanie na
     małym zestawie plików Parquet.
  2. SQLAlchemy (z `duckdb_engine`): Core zbudowałby część zapytania,
     ale `PIVOT`, lambdy, `CREATE TEMP MACRO` i `FILTER` są specyficzne
     dla DuckDB i trzeba by je wpisywać jako `text()`, więc zysk jest mały.
     Dochodzą zależności, a strumieniowanie Arrow przez DBAPI jest
     wolniejsze niż `to_arrow_reader`. ORM jest tu zbędny.
  3. Relacyjne API DuckDB, Ibis (backend DuckDB) albo SQLGlot: zapytanie
     składane z kodu, bez surowego SQL. Warto rozważyć dopiero wtedy, gdy
     zapytań DuckDB przybędzie; jedno zapytanie nie uzasadnia nowej
     warstwy.
  **Wybrano opcję 1.** Opcje 2 i 3 nie są odrzucone, tylko odłożone.
- Gdy zapytań przybędzie (plan na przyszłość, stan 2026-12-19: jest
  jedno zapytanie i jedno makro, w jednym pliku):
  - Sygnały do powrotu do tematu: więcej niż ok. 3 zapytania DuckDB w
    pakiecie, to samo zapytanie składane warunkowo z fragmentów (np. listę
    pól i kolumn `PIVOT` trzeba generować), zapytania zależne od
    konfiguracji, albo potrzeba uruchamiania ich na innym silniku niż
    DuckDB.
  - Do tego czasu pliki `.sql` powinny być małe i jednofunkcyjne (jedno
    zapytanie na plik, parametry nazwane, krótki komentarz o kolumnach
    wejścia i wyjścia), żeby późniejsza migracja była mechaniczna.
  - Najbliższa naturalna ewolucja to opcja 3 (relacyjne API DuckDB albo
    SQLGlot do składania zapytań z kodu), bo zachowuje DuckDB i strumień
    Arrow. SQLAlchemy (opcja 2) ma sens tylko przy realnej potrzebie
    przenośności między bazami; przy samym DuckDB niczego nie dodaje.
  - Przy wyborze sprawdzić: zachowanie `PIVOT` i lambd, strumieniowanie
    wyniku (`to_arrow_reader`), koszt zależności w `uv.lock` oraz czy
    zapytania da się nadal uruchomić samodzielnie (np. z CLI DuckDB).
- Do zachowania: wynik musi być identyczny z obecnym (kolejność kolumn,
  `ORDER BY word`, wartości `public` i `full`, `-` dla pustych pól).
  Porównać wyjście etapu `03c`/słów z `--aggregation-engine duckdb` przed
  i po zmianie przez `cmp`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
  tests`, `pytest`; sprawdzić też, czy reguły `ruff` nie dotykają plików
  `.sql`.
- Wiki: opisać nowe położenie zapytań w `agents/wiki/architektura.md`
  (silnik DuckDB) i zatwierdzić osobno przez `git -C agents`.

### Globalny audyt klas danych — rozszerzenie REF-30 i REF-31 (2026-12-20)

Zakres audytu: wszystkie 190 plików Pythona w `src/` na commicie
`3a50362`, w tym 84 definicje oznaczone `@dataclass`. Sprawdzono drzewo
AST (definicje, pola, metody, adnotacje argumentów i wyników, wywołania
konstruktorów), użycie pól i funkcji w kodzie oraz miejsca importu w
`src/` i `tests/`. Przejrzano również klasy już posiadające metody,
ponieważ część ich zachowania nadal realizują funkcje lub inne klasy.
W `tests/` nie ma własnych dataclassów.

Wspólne ustalenia dla REF-30, REF-31 i REF-35..REF-94.

- Fabryki tworzące obiekt z plików lub innych danych umieszczać w jego
  klasie jako `@classmethod`. Operacje na stanie obiektu umieszczać
  w metodach instancji. Zachować `@dataclass`, w tym dotychczasowe
  `frozen`, `slots`, wartości domyślne i typy pól, chyba że osobno
  uzgodniono zmianę reprezentacji.
- Przypisać metodę właścicielowi danych. Funkcje działające na całej
  kolekcji obiektów, generyczne algorytmy i operacje I/O wspólne dla
  różnych typów mogą zostać funkcjami. Funkcje wejściowe etapów z
  `@atomic_stage` nadal są punktami wejścia potoku.
- Przed migracją sprawdzić importy z `__init__.py`, wywołania spoza
  pakietu i cele `monkeypatch` w testach. Aktualizować wywołania w tym
  samym commicie. Zachować dotychczasowe publiczne API (w razie
  potrzeby delegująca funkcja), także dla trybu użycia bez runnera.
- W przypadku cyklu importów oddzielić rzeczywiście wspólne funkcje
  pomocnicze lub rozdzielić klasy na pliki zgodnie z konwencją
  REF-17..REF-24. Nie przenosić importów do ciał metod wyłącznie celem
  ukrycia cyklu. Unikać przenoszenia całej funkcji do klasy, jeśli
  większość operacji dotyczy kilku niezależnych obiektów.
- Do zachowania: kolejność i bajty TSV/Parquet/JSONL, próbek oraz
  `SUMMARY.yaml` (w tym wersji publicznej), komunikaty CLI, pola
  wyników, domyślne konfiguracje, strumieniowanie, bezpieczeństwo
  ścieżek, maski źródeł i kolejność operacji atomowych. Manifesty
  przebiegu zawierają odcisk kodu, więc po refaktoryzacji odcisk sam
  w sobie będzie inny.
- Każde zadanie realizować osobno, a większe zadania etapami.
  Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` oraz porównanie odpowiedniego etapu w tymczasowych
  katalogach przed i po zmianie (pełne wejście, jeśli dostępne).
  Przy wspólnym kodzie `core/`, źródłach lub runnerze sprawdzić także
  pełny przebieg lub odpowiednie zależne etapy. Commit kodu i wiki
  zgodnie z `AGENTS.md`.

Decyzja użytkownika z 2026-12-20 — każda klasa ma własny numer,
niezależny zakres, zależności i weryfikację. Rozdzielono wszystkie
60 klas z audytu oraz dwa wcześniej rozważane nowe obiekty (zadania
warunkowe). Dotychczasowe numery REF-30, REF-31 i REF-35–49 pozostają
przy jednej klasie z dawnej grupy; dodatkowe zadania to REF-50–94.
Wcześniejszy pełny opis decyzji i analizy jest w historii Git
(`94d354f`). Numery linii odnoszą się do kodu z tamtego audytu.

Kolejność zalecana, z uwzględnieniem zależności

- 03d po REF-32 — REF-31 → REF-50 → REF-51 → REF-52 → REF-53.
- 03b — REF-54 → REF-36 → REF-55 (warunkowo) → REF-56 → REF-57 → REF-58 → REF-59 → REF-30 → REF-60.
- 03c — REF-35 → REF-61 → REF-62 → REF-63 → REF-64 → REF-65 → REF-66 → REF-67.
- 02 — REF-68 → REF-37 → REF-38 → REF-69 → REF-70 (warunkowo) → REF-71 → REF-72 → REF-73.
- 04 po REF-34 — REF-40 → REF-84 → REF-74 → REF-75 → REF-76 → REF-77 → REF-78 → REF-79 → REF-80 → REF-81 → REF-82 → REF-83 → REF-85 → REF-86 → REF-39 → REF-87 (warunkowo) → REF-88.
- 01 — REF-42 → REF-89 (warunkowo).
- Źródła i 00b/00c — REF-43 → REF-90 → REF-44 → REF-91 → REF-45 → REF-92.
- Niezależne mniejsze zadania — REF-41 → REF-46 (warunkowo) → REF-47 → REF-93 → REF-48 → REF-49 → REF-94.
  Adnotacja wymaga wcześniejszego REF-33. W obrębie grupy można
  zmieniać kolejność prac o niezależnych zależnościach.

Mapa dawnych zadań na pojedyncze klasy (stan przed podziałem `94d354f`)

| Dawne issue | Issue po podziale |
| --- | --- |
| REF-30 | REF-59 (`SegmentationCounts`), REF-30 (`SegmentationContext`), REF-60 (`DerivationalSegmentationResult`) |
| REF-31 | REF-31 (`OutputTables`), REF-50 (`InflectionInputs`), REF-51 (`BuildCounters`), REF-52 (`ProcessingContext`), REF-53 (`InflectionalSegmentationResult`) |
| REF-35 | REF-35 (`BoundaryAcc`), REF-61 (`Boundaries`), REF-62 (`WordIndex`), REF-63 (`ChainConfig`), REF-64 (`CompoundPaths`), REF-65 (`CompoundRows`), REF-66 (`MorphologyData`), REF-67 (`CompoundDetectionResult`) |
| REF-36 | REF-54 (`Pair`), REF-36 (`CutSets`), REF-55 (`SegmentationTables`), REF-56 (`SortContext`), REF-57 (`SortedOutputs`), REF-58 (`DeferredSummaries`) |
| REF-37 | REF-68 (`QualifiedSplit`), REF-37 (`PartitionedRelations`) |
| REF-38 | REF-38 (`PairAccumulator`), REF-69 (`PairAnnotations`), REF-70 (`CollectedInflections`), REF-71 (`WrittenRelationTables`), REF-72 (`RunSummary`), REF-73 (`WordRelationsResult`) |
| REF-39 | REF-86 (`InflSegRow`), REF-39 (`UpstreamContext`), REF-87 (`WrittenMorphTables`), REF-88 (`MorphInventoryResult`) |
| REF-40 | REF-40 (`RecordContext`), REF-74 (`PrefixStats`), REF-75 (`SuffixStats`), REF-76 (`InterfixStats`), REF-77 (`SeparatorStats`), REF-78 (`CliticStats`), REF-79 (`EndingStats`), REF-80 (`StemStats`), REF-81 (`DerivPosIndex`), REF-82 (`DerivationalSplits`), REF-83 (`TypedSpan`), REF-84 (`WordRecord`), REF-85 (`RoleStats`) |
| REF-41 | REF-41 (`Annotation`) |
| REF-42 | REF-42 (`MergedWords`), REF-89 (`WordsResult`) |
| REF-43 | REF-43 (`SourceFile`), REF-90 (`SourceManifest`) |
| REF-44 | REF-44 (`SourceInput`) |
| REF-45 | REF-91 (`Record`), REF-45 (`RawSource`), REF-92 (`Reshape`) |
| REF-46 | REF-46 (`Input`) |
| REF-47 | REF-47 (`TableInfo`), REF-93 (`TsvSampling`) |
| REF-48 | REF-48 (`FilterRule`) |
| REF-49 | REF-49 (`PipelineOptions`), REF-94 (`StageSpec`) |

### REF-36 — `CutSets`

- [x] Rozszerzyć klasę `CutSets` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`d36a2d1`: `CutSets.record`, `CutSets.collect` z licznikami
  `segmented`/`linguistic` oraz `wfn_only_bases`.)

Zależności — REF-54.

- `record_cuts` (`functions.py:313`) → `CutSets.record`,
  aktualizuje osiem kolekcji cięć i masek.
- `collect_cuts` (334) → fabryka `CutSets.collect` korzystająca
  z fabryki `Pair`. Przechowywać liczniki `segmented` i
  `linguistic` razem ze stanem zbierania zamiast zwracać
  trzy niezależne wartości. Zaktualizować miejsca użycia.
- Zachować pierwszeństwo bezpośrednich cięć i wyjątkowe bazy WFN,
  kody alternacji, maski źródeł i sampling.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-38 — `PairAccumulator`

- [x] Rozszerzyć klasę `PairAccumulator` w
  `src/polmorfex/pipeline/word_relations/dataclasses.py`.
  (`PairAccumulator.collect` i `worker_output`; `collect_pairs`
  deleguje w workerze multiprocessing.)

- `collect_pairs` (`functions.py:85`) oblicza stan przez
  `acc.record`, pakuje tagi i wyciąga cztery pola.
  Wydzielić `PairAccumulator.collect(reader, allowed)`
  i `worker_output(source)`.
- Funkcja workera pozostaje wejściem multiprocessing i
  deleguje do metod. Zachować serializację, internowanie
  tagów, normalizację i odrzucone pary.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

### REF-42 — `MergedWords`

- [x] Rozszerzyć klasę `MergedWords` w
  `src/polmorfex/pipeline/words/dataclasses.py`.
  (`c07ccc3`: `MergedWords.build`, `write_removed_tables`, `summary`,
  `total_words`, `total_removed`.)

- `merge_sources` (`functions.py:270`) i `merge_columnar`
  (358) tworzą ten sam obiekt. Fabryka `MergedWords.build`
  z osobnymi krokami Python/DuckDB, bez zmiany mechanizmów
  spill i merge.
- `write_removed_tables` (387) → metoda korzystająca
  z `removed`; `words_summary` (420) → metoda korzystająca
  z tabeli, próbki i liczników. Liczby `total_words` i
  `total_removed` wyprowadzić z własnego stanu.
- Zachować sortowanie, projekcję i liczbę materializowanych
  wierszy, domyślny silnik i SQL (REF-26).
  `counts_with_prefix` pozostaje funkcją pomocniczą.

Weryfikacja — `test_words.py`, `test_public_projection.py`, oba silniki agregacji, `test_golden.py` (01).

### REF-46 — `Input` (warunkowo)

- [ ] Rozszerzyć klasę `Input` w
  `src/polmorfex/pipeline/raw_sources/dataclasses.py`.

- W `functions.py:116`, w pętli `export`, dla
  pojedynczego wejścia ustawia się `tables.split`,
  rozwiązuje `raw_source_path(item.path)`, wykonuje
  eksport i zapisuje opis hash/bytes/declared_sha256.
- Rozważyć metodę `Input.export_into` zwracającą ten
  opis, jeśli upraszcza pętlę bez cyklu importów.
  Zachować wspólny kontekst `Tables`, grupowanie
  SPLIT_SOURCES, wybór katalogu oraz parsery formatów
  w funkcjach I/O.

Weryfikacja — `test_raw_sources.py`, bajtowe porównanie 00a.

### REF-55 — `SegmentationTables` (warunkowo)

- [ ] Rozważyć wprowadzenie klasy `SegmentationTables` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.

Zależności — REF-36.

- Kandydat na nową klasę writerów 03b (nazwa robocza).
  `open_segmentation_tables` (`functions.py:239`) zwraca
  słownik tabel i osobnego writera alternacji. Rozważyć
  `SegmentationTables.open` i przechowywanie obu w jednym
  obiekcie, analogicznie do `OutputTables` (REF-31).
- Wprowadzić wspólny obiekt tylko jeśli upraszcza przekazywanie
  tabel do kontekstów. Zachować `ExitStack`, zakres życia
  writerów, kolejność i nazwy plików. Zmiana innych klas tylko
  w zakresie podłączenia nowego obiektu.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-69 — `PairAnnotations`

- [x] Rozszerzyć klasę `PairAnnotations` w
  `src/polmorfex/pipeline/relation_tables/data_classes.py`.

- `relation_tables/functions.py:78,160`,
  `write_inflection_files` oraz `write_identity_forms_table`
  powtarzają odczyt częstości i tagu pary.
- Dodać `PairAnnotations.cells_for(pair)`, użyć w obu
  miejscach, także dla pary `(word, word)`, zachowując
  domyślną częstość 0 i `EMPTY_CELL`.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

### REF-70 — `CollectedInflections` (warunkowo)

- [ ] Rozważyć wprowadzenie klasy `CollectedInflections` w
  `src/polmorfex/pipeline/word_relations/dataclasses.py`.

Zależności — REF-38, REF-69.

- Kandydat na nową klasę (nazwa robocza).
  Klasa już istnieje; fabrykę scalającą dodaje REF-351
  (`CollectedInflections.from_spills`).
  `collect_inflections` (`word_relations/functions.py:185`)
  scala wyniki workerów, buduje `PairAnnotations` i zwraca
  krotkę z czterech wartości.
- Rozważyć jeden obiekt z fabryką scalającą wyniki i polami
  par, metadanych, adnotacji i odrzuceń. Wprowadzić tylko
  jeżeli upraszcza przekazywanie danych w etapie 02.
  Zachować różnicę między typami masek/tagów tego wyniku
  i stanem pojedynczego workera `PairAccumulator`,
  kolejność agregacji i publiczne API.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

### REF-85 — `RoleStats`

- [x] Rozszerzyć klasę `RoleStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (metoda `inventory_summary(role_sets, base_lemmas)` liczy
  podsumowanie inwentarza; `MorphTableWriter._build_inventory`
  usunięty, writer przepięty na metodę).

Zależności — REF-74, REF-75, REF-76, REF-77, REF-78, REF-79, REF-80.

- `MorphTableWriter._build_inventory`
  (`morph_table_writer.py:425`) liczy role, rodzaje
  prefiksów/sufiksów oraz role współdzielone.
  Przenieść obliczanie podsumowania własnych statystyk do
  `RoleStats.inventory_summary`.
- Korzystać z istniejących `role_sets` i `by_role`.
  Przepiąć writer, zachowując kolejność kluczy, zbiory
  i wszystkie liczniki.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-87 — `WrittenMorphTables` (warunkowo)

- [ ] Rozszerzyć klasę `WrittenMorphTables` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`.

Zależności — REF-85.

- `MorphTableWriter.write_morph_tables` tworzy obiekt
  `WrittenMorphTables` z tabel, inwentarza i liczby
  wieloról. W `build_morph_inventory` jego pola są
  przekazywane wprost do kilku sekcji podsumowania.
- Dodać metodę sekcji tabel łączącą własne podsumowania
  z `word_morphs` i dodatkowymi tabelami w istniejącej
  kolejności, jeżeli uprości składanie końcowego YAML.
  Zachować `inventory` i `multi_role_morphs` oraz API
  istniejącego writera.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł, `test_manual_segmentations.py`.

### REF-89 — `WordsResult` (warunkowo)

- [ ] Rozszerzyć klasę `WordsResult` w
  `src/polmorfex/pipeline/words/dataclasses.py`.

Zależności — REF-42.

- W `collect_words` (`functions.py:447`) ośmiopolowy
  wynik nadal może powtarzać dane podsumowania. Rozważyć
  `WordsResult.from_merge` korzystającą z gotowych
  liczników i ścieżek `MergedWords`.
- Zrealizować jeśli po REF-42 fabryka rzeczywiście
  upraszcza składanie wyniku; zachować wszystkie pola,
  ścieżki, czas i liczbę workerów.

Weryfikacja — `test_words.py`, `test_public_projection.py`, oba silniki agregacji, `test_golden.py` (01).

### Pokrycie audytu klas danych

Poniższy spis grupuje wszystkie 84 dataclassy według modułów.
60 klas (włącznie z REF-30/31 oraz drobnymi kandydatami warunkowymi)
objęto zadaniami, 24 pozostawiono jako konfiguracje, proste wartości
lub klasy o spójnych metodach. W nawiasach podano liczbę klas
w module. Każda z 60 klas ma własne issue. Dwa dodatkowe zadania są warunkowe i dotyczą nowych klas
`SegmentationTables` oraz `CollectedInflections` (nie wliczają się
do 84 zastanych dataclassów).

| Moduł | Objęte zadaniem | Pozostałe i powód |
| --- | --- | --- |
| `core/filters/rules.py` (1) | `FilterRule` (REF-48) | — |
| `core/io/table_info.py`, `tsv_sampling.py` (2) | `TableInfo` (REF-47), `TsvSampling` (REF-93) | — |
| `core/source_flags/source_spec.py` (1) | — | `SourceSpec` ma fabrykę `of`; wyszukiwania w rejestrze dotyczą zbioru źródeł. |
| `pipeline/base_lemmas/dataclasses.py` (2) | — | `BaseLemmasOptions`, `BaseLemmasResult`: konfiguracja i prosty wynik, jedna funkcja etapu. |
| `pipeline/compound_detection/dataclasses.py` (9) | `BoundaryAcc` (REF-35), `Boundaries` (REF-61), `ChainConfig` (REF-63), `CompoundPaths` (REF-64), `CompoundRows` (REF-65), `MorphologyData` (REF-66), `WordIndex` (REF-62), `CompoundDetectionResult` (REF-67) | `CompoundDetectionOptions`: konfiguracja. |
| `pipeline/derivational_segmentation/dataclasses.py` (9) | `CutSets` (REF-36), `Pair` (REF-54), `SortContext` (REF-56), `SortedOutputs` (REF-57), `DeferredSummaries` (REF-58), `SegmentationCounts` (REF-59), `SegmentationContext` (REF-30), `DerivationalSegmentationResult` (REF-60) | `DerivationalSegmentationOptions`: konfiguracja. |
| `pipeline/inflectional_segmentation/dataclasses.py` (6) | `BuildCounters` (REF-51), `InflectionInputs` (REF-50), `OutputTables` (REF-31), `ProcessingContext` (REF-52), `InflectionalSegmentationResult` (REF-53) | `InflectionalSegmentationOptions`: konfiguracja, REF-32 dla stałych. |
| `pipeline/lifted_tables.py` (1) | — | `Lift` już ma metody schematu, kolumn, opisu i rozkładu pól; funkcje XML/JSON są generyczne. |
| `pipeline/manual_segmentations/annotation.py` (1) | `Annotation` (REF-41) | — |
| `pipeline/morph_inventory/dataclasses.py` (5) | `InflSegRow` (REF-86), `UpstreamContext` (REF-39), `MorphInventoryResult` (REF-88) | `StreamAudit` ma metody; `MorphInventoryOptions` to konfiguracja. |
| `pipeline/morph_stats/dataclasses.py` (17) | `PrefixStats` (REF-74), `SuffixStats` (REF-75), `InterfixStats` (REF-76), `SeparatorStats` (REF-77), `CliticStats` (REF-78), `EndingStats` (REF-79), `StemStats` (REF-80), `RecordContext` (REF-40), `DerivPosIndex` (REF-81), `DerivationalSplits` (REF-82), `TypedSpan` (REF-83), `WordRecord` (REF-84), `RoleStats` (REF-85), `WrittenMorphTables` (REF-87) | `BaseMorphStats`, `CoverageCounters` mają metody; `MorphPiece` to pojedynczy segment. |
| `pipeline/parsed_sources/dataclasses.py` (2) | — | `ParsedSourcesOptions`, `ParsedSourcesResult`: konfiguracja i prosty wynik. |
| `pipeline/raw_sources/dataclasses.py` (3) | `Input` (REF-46) | `RawSourcesOptions`, `RawSourcesResult`: konfiguracja i prosty wynik. |
| `pipeline/relation_partition/dataclasses.py` (2) | `PartitionedRelations` (REF-37), `QualifiedSplit` (REF-68) | — |
| `pipeline/relation_tables/data_classes.py` (2) | `WrittenRelationTables` (REF-71), `PairAnnotations` (REF-69) | — |
| `pipeline/run_manifest/dataclasses.py`, `run_ledger.py` (2) | `StageSpec` (REF-94) | `RunLedger` posiada metody walidacji i publikowania. |
| `pipeline/runner/dataclasses.py` (2) | `PipelineOptions` (REF-49) | `PipelineResult` ma akcesory wyników. |
| `pipeline/source_words.py` (3) | `Reshape` (REF-92) | `SourceWordsOptions`, `SourceWordsResult`: konfiguracja i prosty wynik. |
| `pipeline/token_rows.py` (1) | — | `TokenRows` posiada fabrykę, rozbijanie tokenów, metody opisu kolumn. |
| `pipeline/word_extraction.py` (2) | `Record` (REF-91), `RawSource` (REF-45) | — |
| `pipeline/word_relations/dataclasses.py` (4) | `PairAccumulator` (REF-38), `WordRelationsResult` (REF-73), `RunSummary` (REF-72) | `WordRelationsOptions`: konfiguracja. |
| `pipeline/words/dataclasses.py` (3) | `MergedWords` (REF-42), `WordsResult` (REF-89) | `WordsOptions`: konfiguracja. |
| `readers/lexical/source_input.py` (1) | `SourceInput` (REF-44) | — |
| `sources/dataclasses.py` (3) | `SourceFile` (REF-43), `SourceManifest` (REF-90) | `SyncResult`: mała wartość wyniku synchronizacji. |

Poza dataclassami sprawdzono istniejące klasy czytników, writerów,
kolektorów (`Tables`, `WordTable`, `Sampled*Writer`, `Reader`,
`MorphCollector` itd.). Mają już metody związane ze swoim stanem.
`Entry`, `Relations`, `RemovedRule`, `DeferredRow`, `DerivMeta`
są `NamedTuple`, a `Pair` z `core/types.py` to alias krotki.
Są to odrębne przypadki od dataclassów. Ewentualna metoda budowania
wiersza lub wyniku na nich wymaga osobnego uzasadnienia; nie przewiduje
się migracji reprezentacji tych typów w powyższych zadaniach.

## Moduły źródeł (2026-12-20)

Stan po `9c57d84`. Kod każdego z 26 źródeł jest dziś rozproszony po
czytnikach (`readers/`), ekstraktorach 00b (`word_extraction`), adapterach
00c (`normalized_words`), konfiguracji tabel (`raw_sources`, `lifted_tables`,
`singleton_lists`, `source_words`, `sample_words`), etapach 01–04 oraz
testach i dokumentacji. AUD-18 dodał `SourceBinding`
(`pipeline/source_registry.py`), który łączy te elementy w jednym
miejscu, ale tylko jako walidację rejestrów; kod nadal leży w modułach
rdzenia, a rdzeń zawiera rozgałęzienia `if source == "…"`. Poniższe zadania
wydzielają kod każdego źródła do osobnego modułu. Dla źródeł obecnie
wyłączonych (13 pozycji `DISABLED_BY_DEFAULT`) moduł ma żyć na osobnym
branchu, a na `master` nie ma go być.

### SRC-00 — wspólny mechanizm i reguły (P1, warunek wstępny SRC-01…26)

- [x] Zaprojektować pakiet źródła `src/polmorfex/source_modules/<id>/`
  (nazwa robocza; `polmorfex.sources` zajmuje obsługa manifestów) i
  sposób rejestracji, tak aby rdzeń nie zawierał identyfikatorów źródeł.
- Pakiet źródła zawiera: czytnik, ekstraktor 00b, adapter 00c, opcjonalną
  konfigurację tabel (kolumny bez nagłówka, `Lift`, listy jednoelementowe,
  obiekty rozpakowywane, kolumny próbki, partycje, rozdzielanie wejść
  `SPLIT_SOURCES`), kod specyficzny dla etapów 01–04 (np. WFN, MorphyNet,
  UniSegments, NKJP1M, PoliMorf, KORBA), swoje testy i fragment
  dokumentacji kolumn. Całość składa się w `SourceBinding` (AUD-18), a
  rejestry `READERS_BY_ID`, `SOURCE_READERS`, `ADAPTERS`, `HEADERLESS`,
  `LIFTS`, `SINGLETON_LISTS`, `UNWRAPPED_OBJECTS` powstają ze
  zarejestrowanych pakietów. `validate_source_registry` ma tolerować
  nieobecność pakietu wyłączonego źródła (dziś żąda zgodności z
  `SPECS_BY_ID`), a manifest bez zainstalowanego modułu ma być pomijany z
  ostrzeżeniem, nie odrzucany ("A manifest without an entry here is
  refused" w `core/source_flags/constants.py`).
- Rozgałęzienia `if source == "…"` w rdzeniu zastąpić haczykami z
  `SourceBinding` (m.in. `raw_sources/functions.py`, `xml_export.py`,
  `json_export.py`, `text_export.py`, `tabular.py`, `source_words.py`,
  `sample_words.py`, `word_relations/functions.py`).
- Kod wspólny kilku źródeł zostaje w pakiecie rodziny
  `source_modules/_families/<rodzina>/`: Morfeusz (SGJP, PoliMorf),
  Kaikki (EN, PL), listy afiksów Wiktionary (przedrostki, przyrostki),
  korpusy tokenów (8tags, ban_pl, ojikm_korpus), słowniki slangu
  (ojikm_słownik, slangu_pl), XML (CCPL, KORBA: `xml_export.py`,
  `parsers.py`). Rodzina, której użytkownikami są wyłącznie źródła
  wyłączone, przechodzi razem z nimi na branch; pierwszy branch rodziny
  jest bazą pozostałych (`source/<id2>` powstaje z `source/<id1>`).
- Źródła wyłączone: każde ma branch `source/<id>` utworzony z `master`
  po wydzieleniu modułu. Na `master` zostaje wyłącznie interfejs
  rejestracji. Z `master` usuwa się: pakiet źródła, wpis w `SOURCES`
  i w `DISABLED_BY_DEFAULT`, manifest `data/sources/<grupa>/<id>/`
  (z licencją i README), testy, sekcje `docs/00b-kolumny.md`,
  `docs/00c-audyt.md`, wiki i listy w README. Branch ma zawierać
  komplet potrzebny do ponownego włączenia (merge bez edycji rdzenia) i
  instrukcję w opisie commita. Dane lokalne (`data/downloads/…`) pozostają
  poza Gitem.
- Wspólne kryteria każdego zadania SRC: wyniki 00a–04 dla źródeł
  włączonych są bajt w bajt identyczne (skróty tabel jak w `golden.json`,
  porównanie przed i po), `ruff`, `mypy --strict` i `pytest` przechodzą,
  `CODE_GROUPS` w `run_manifest/constants.py` obejmuje nowe pakiety
  (odcisk kodu etapów), a opisy w README, `docs/` i `agents/wiki/` są
  zaktualizowane. Zmiany wykonywać po jednym źródle na commit; przed
  startem zamrozić scalane gałęzie (`opencode`, `Antigravity`) na
  ustalonych commitach i nie przebudowywać danych w trakcie pomiarów
  AUD-07.
- Przypadki szczególne do rozstrzygnięcia w SRC-00: (1) `SourceFlag`
  ma bity tylko dla siedmiu źródeł (MorphyNet, UniSegments, SGJP,
  PoliMorf, NKJP1M, WFN, KORBA), a kolumny `in_<źródło>` są w tabelach
  02, 03d i 04 — flagi i kolumny mają wynikać z zarejestrowanych modułów;
  (2) wyłączenie KORBA z `master` usuwa kolumnę `in_korba`, regułę
  `split_korba_archaic` i `NON_DICT_SOURCES`, czyli zmienia schemat
  tabel i `golden.json`; (3) WFN zależy od list afiksów Wiktionary
  (`polish_wfn/constants.py::AFFIX_LISTS`), więc zależność między
  modułami źródeł musi być jawna.

Wykonanie (2026-12-23, `opencode`, commity SRC-00a…h): mechanizm jest
gotowy — rejestry `SourceRegistry`/`SourceSet` w `core/source_registry.py`,
pakiety `source_modules/<id>/` (`eight_tags` dla `8tags`) z rejestracjami
26 źródeł, haczyki `raw_sources/hooks.py`, `RECORD_WORDS`,
`EXTRA_SPLIT_IDS`, tolerancja braku pakietu. Pełny potok z tego kodu daje
tabele bajt w bajt takie same jak `master`. Decyzje (wiki
`moduly-zrodel.md`): siedem źródeł z bitem `SourceFlag` zachowuje flagę,
kolumnę `in_<źródło>` i `SourceSpec` w rdzeniu; logika etapu 02 dla
MorphyNet i WFN zostaje w `word_relations`. Fizyczne przeniesienie
czytników, adapterów, ekstraktorów, testów i dokumentacji — w SRC-01…26.

Kryterium ukończenia — jest jeden udokumentowany sposób dodania i
usunięcia źródła bez edycji rdzenia, rdzeń nie zawiera identyfikatorów
źródeł, a `SourceBinding` jest budowany z pakietów.

### SRC-01 — `morphynet` (domyślne)

- [ ] Wydzielić cały kod dotyczący wyłącznie `morphynet` do pakietu `src/polmorfex/source_modules/morphynet/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/morphynet_reader.py` (`MorphyNetReader`) i jego parser w `src/polmorfex/readers/lexical/parsers.py`
  - ekstraktor 00b: `native_words(source_word, target_word)` w `word_extraction/functions.py`
  - adapter 00c `adapters.morphynet` (src/polmorfex/pipeline/normalized_words/adapters.py)
  - kolumny bez nagłówka w `src/polmorfex/pipeline/raw_sources/constants.py` i kolumny próbki w `src/polmorfex/pipeline/sample_words.py`
  - szczególne ścieżki w `src/polmorfex/pipeline/word_relations/functions.py` (wybór źródła derywacji, odczyt `links`; ok. linii 98, 305–309, 432, 475)
  - bit `SourceFlag.MORPHYNET` i kolumna `in_morphynet`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): bit i kolumny `in_*` — wspólny mechanizm flag (SRC-00).
- Testy do przeniesienia lub rozdzielenia: `tests/test_derivational_segmentation.py`, `tests/test_base_lemmas_and_relations.py`, `tests/test_parsed_sources.py`, fragmenty `tests/test_polish_wfn.py`.
- Dokumentacja: sekcja MorphyNet w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/morphynet/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `morphynet` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-02 — `unisegments_metamorphosis` (domyślne)

- [ ] Wydzielić cały kod dotyczący wyłącznie `unisegments_metamorphosis` do pakietu `src/polmorfex/source_modules/unisegments_metamorphosis/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/unisegments_metamorphosis_reader.py` (`UnisegmentsMetamorphosisReader`)
  - ekstraktor 00b `native_words(form)`; wpis `Lift` w `lifted_tables/registry.py` (kolumny `annotation_json`, `UD_feats.*`)
  - adapter 00c `adapters.unisegments` z `morph_of` (ręczne granice morfów i cechy UD)
  - obsługa tabeli w `src/polmorfex/pipeline/raw_sources/tabular.py` (ok. linii 28) i kolumny w `src/polmorfex/pipeline/raw_sources/constants.py`
  - czytanie granic w `src/polmorfex/pipeline/manual_segmentations/` (etap 04: `manual_segmentations.tsv`, cechy UD)
  - bit `SourceFlag.UNISEGMENTS_METAMORPHOSIS` (kolumna `in_metamorphosis`)
- Kod wspólny (zostaje w rdzeniu lub rodzinie): interfejs `Morph` i `Analysis` w `readers/base` (wspólne dla wielu źródeł).
- Testy do przeniesienia lub rozdzielenia: `tests/test_manual_segmentations.py`, `tests/test_source_words.py`, fragmenty `tests/test_stage_contracts.py`.
- Dokumentacja: sekcje UniSegments w `docs/00b-kolumny.md` i `docs/00c-audyt.md`.
- Manifest: `data/sources/lexical/unisegments_metamorphosis/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `unisegments_metamorphosis` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-03 — `sgjp` (domyślne)

- [ ] Wydzielić cały kod dotyczący wyłącznie `sgjp` do pakietu `src/polmorfex/source_modules/sgjp/`.
- Kod do wydzielenia:
  - czytnik `SgjpReader` w `src/polmorfex/readers/lexical/tab_reader.py` (wspólny plik z PoliMorf — rodzina Morfeusz)
  - ekstraktor 00b `native_words(form)`
  - adapter 00c `adapters.morfeusz` przez `adapt(..., once=False)` (wspólny z PoliMorf)
  - kolumny Morfeusza w `src/polmorfex/pipeline/raw_sources/constants.py` (`MORFEUSZ_COLUMNS`), warunki w `raw_sources/tabular.py` (ok. linii 37–46), kolumny próbki w `sample_words.py`
  - bit `SourceFlag.SGJP`, kolumna `in_sgjp`; rola słownika fleksyjnego w 01/02/03d (źródło tagów i homonimów)
- Kod wspólny (zostaje w rdzeniu lub rodzinie): `tab_reader.py`, `morfeusz`, `MORFEUSZ_COLUMNS` — rodzina Morfeusz `_families/morfeusz/` wspólna z `polimorf`.
- Testy do przeniesienia lub rozdzielenia: `tests/test_base_lemmas_and_relations.py`, `tests/test_inflectional_segmentation.py`, `tests/test_morph_inventory.py`, `tests/test_words.py`, `tests/test_golden.py`.
- Dokumentacja: sekcja SGJP w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/sgjp/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `sgjp` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-04 — `wiktionary_prefixes` (domyślne)

- [ ] Wydzielić cały kod dotyczący wyłącznie `wiktionary_prefixes` do pakietu `src/polmorfex/source_modules/wiktionary_prefixes/`.
- Kod do wydzielenia:
  - czytnik `WiktionaryPrefixesReader` w `src/polmorfex/readers/lexical/wiktionary_affix_reader.py` (wspólny plik z przyrostkami)
  - ekstraktor 00b `native_words(prefix, variants, examples)` oraz wpis `Lift` (`revid_en`, `revid_pl`)
  - adapter 00c `adapters.affixes(kind="prefix")` (wspólny z przyrostkami)
  - `AFFIX_LISTS` w `src/polmorfex/pipeline/polish_wfn/constants.py` i `sample_words.py` (kolumny próbki)
  - źródło wariantów afiksów dla `parsed_affixes` (zaufane warianty WFN)
- Kod wspólny (zostaje w rdzeniu lub rodzinie): czytnik, adapter i `AFFIX_LISTS` wspólne z `wiktionary_suffixes` — rodzina `_families/wiktionary_affixes/`.
- Testy do przeniesienia lub rozdzielenia: `tests/test_polish_wfn.py`, `tests/test_base_lemmas_and_relations.py`, `tests/test_stage_contracts.py`, `tests/test_word_readers.py`.
- Dokumentacja: sekcje list afiksów w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/wiktionary_prefixes/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `wiktionary_prefixes` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-05 — `wiktionary_suffixes` (domyślne)

- [ ] Wydzielić cały kod dotyczący wyłącznie `wiktionary_suffixes` do pakietu `src/polmorfex/source_modules/wiktionary_suffixes/`.
- Kod do wydzielenia:
  - czytnik `WiktionarySuffixesReader` w `src/polmorfex/readers/lexical/wiktionary_affix_reader.py`
  - ekstraktor 00b `native_words(suffix, variants, examples)`, `Lift` (`revid_en`, `revid_pl`)
  - adapter 00c `adapters.affixes(kind="suffix")`
  - `AFFIX_LISTS` w `src/polmorfex/pipeline/polish_wfn/constants.py`, kolumny próbki w `sample_words.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): jak w `wiktionary_prefixes` — rodzina `_families/wiktionary_affixes/`.
- Testy do przeniesienia lub rozdzielenia: `tests/test_polish_wfn.py`, `tests/test_base_lemmas_and_relations.py`, `tests/test_source_registry.py`, `tests/test_stage_contracts.py`.
- Dokumentacja: sekcje list afiksów w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/wiktionary_suffixes/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `wiktionary_suffixes` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-06 — `ccpl` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `ccpl` do pakietu `src/polmorfex/source_modules/ccpl/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/ccpl_reader.py` (`CcplReader`)
  - pakiet `src/polmorfex/pipeline/ccpl_table/` (`constants`, `functions`, `tokens`) — scalanie aglutynantów, odzyskiwanie tokenów, `split_record`
  - ekstraktor 00b `ccpl`, `build_token` w `word_extraction/functions.py`; `Reshape` CCPL w `src/polmorfex/pipeline/source_words.py`; `TokenRows` CCPL
  - eksport XML 00a: `src/polmorfex/pipeline/raw_sources/xml_export.py` (ok. linii 114) i `raw_sources/functions.py` (ok. linii 54)
  - wpisy CCPL w `src/polmorfex/pipeline/singleton_lists.py` (`lex.base`, `lex.ctag`) i `sample_words.py` (`TOKEN_COLUMNS`)
  - adapter 00c `adapters.ccpl`, `ccpl_analyses`, `ccpl_parts`, `element` (src/polmorfex/pipeline/normalized_words/adapters.py)
  - wpis `ccpl_table` w `CODE_GROUPS` (`run_manifest/constants.py`)
- Kod wspólny (zostaje w rdzeniu lub rodzinie): eksport XML (`xml_export.py`) wspólny z KORBA — rodzina `_families/xml/`; `token_rows` jest ogólny i zostaje w rdzeniu.
- REF-358: eksport XML zostaje w rdzeniu jako metody `Tables`, bez
  rodziny `_families/xml/`.
- Testy do przeniesienia lub rozdzielenia: `tests/test_ccpl_merge.py`, `tests/test_ccpl_recovery.py`, `tests/test_token_rows.py`, `tests/test_rich_sources.py`, `tests/test_singleton_lists.py`, `tests/test_raw_sources.py`.
- Dokumentacja: sekcja CCPL w `docs/00b-kolumny.md` i w `docs/00c-audyt.md`.
- Manifest: `data/sources/lexical/ccpl/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `ccpl` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-07 — `kaikki_enwiktionary` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `kaikki_enwiktionary` do pakietu `src/polmorfex/source_modules/kaikki_enwiktionary/`.
- Kod do wydzielenia:
  - czytnik `KaikkiEnWiktionaryReader` w `src/polmorfex/readers/lexical/kaikki_reader.py` i `src/polmorfex/readers/lexical/kaikki_rich.py` (wspólne z PL)
  - ekstraktor 00b `kaikki` oraz adapter 00c `adapters.kaikki(reader=KaikkiEnWiktionaryReader)`
  - wpisy `Lift` w `src/polmorfex/pipeline/lifted_tables/registry.py` i klucze w `src/polmorfex/pipeline/lifted_tables/kaikki_keys.py`
  - wpisy EN w `src/polmorfex/pipeline/singleton_lists.py` (`head_templates`, `inflection_templates`, obiekty rozpakowywane)
  - kolumny próbki w `sample_words.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): czytnik, `kaikki_rich.py`, adapter — rodzina `_families/kaikki/` wspólna z `kaikki_plwiktionary`. Klucze z `kaikki_keys.py` nie są wspólne; rozdziela je REF-341.
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`, `tests/test_singleton_lists.py`, `tests/test_source_words.py`, `tests/test_kaikki_rich_00c.py`.
- Dokumentacja: sekcje Kaikki EN w `docs/00b-kolumny.md` i `docs/00c-audyt.md`.
- Manifest: `data/sources/lexical/kaikki_enwiktionary/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `kaikki_enwiktionary` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-08 — `kaikki_plwiktionary` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `kaikki_plwiktionary` do pakietu `src/polmorfex/source_modules/kaikki_plwiktionary/`.
- Kod do wydzielenia:
  - czytnik `KaikkiPlWiktionaryReader` w `src/polmorfex/readers/lexical/kaikki_reader.py`
  - ekstraktor 00b `kaikki` i adapter 00c `adapters.kaikki(reader=KaikkiPlWiktionaryReader)`
  - wpisy `Lift` w `src/polmorfex/pipeline/lifted_tables/registry.py` i klucze w `lifted_tables/kaikki_keys.py`
  - kolumny próbki w `sample_words.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): jak w `kaikki_enwiktionary` — rodzina `_families/kaikki/`. Klucze z `kaikki_keys.py` rozdziela REF-341.
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`, `tests/test_singleton_lists.py`, `tests/test_kaikki_rich_00c.py`, `tests/test_sample_words.py`.
- Dokumentacja: sekcje Kaikki PL w `docs/00b-kolumny.md` i `docs/00c-audyt.md`.
- Manifest: `data/sources/lexical/kaikki_plwiktionary/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `kaikki_plwiktionary` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-09 — `nkjp1m` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `nkjp1m` do pakietu `src/polmorfex/source_modules/nkjp1m/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/nkjp1m_reader.py` (`Nkjp1mReader`)
  - ekstraktor 00b `nkjp`, adapter 00c `adapters.nkjp`; wpis `Lift` w `lifted_tables/registry.py`
  - `TokenRows` NKJP1M w `src/polmorfex/pipeline/source_words.py` (ok. linii 106), rozdzielanie wejścia `SPLIT_SOURCES` w `raw_sources/constants.py`, obsługa w `sample_words.py` (ok. linii 57 i 114)
  - frekwencje i tagi: `nkjp1m_freq` w `src/polmorfex/pipeline/relation_tables/`, `src/polmorfex/pipeline/morph_inventory/`, `src/polmorfex/pipeline/morph_stats/`, `src/polmorfex/pipeline/inflectional_segmentation/`, `src/polmorfex/pipeline/typed_segments.py`
  - `NON_DICT_SOURCES` w `src/polmorfex/pipeline/constants.py`; reguła odrzucania par tylko-NKJP1M w `relation_partition/functions.py` (ok. linii 315–347)
  - tę regułę przenosi REF-359
  - bit `SourceFlag.NKJP1M`, kolumna `in_nkjp1m`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): mechanizm masek źródeł i kolumn `in_*` (SRC-00); kolumna `nkjp1m_freq` należy do kontraktu tabel 02/04, więc jej nazwa wymaga decyzji przy wydzielaniu.
- Testy do przeniesienia lub rozdzielenia: `tests/test_raw_sources.py`, `tests/test_token_rows.py`, `tests/test_source_words.py`, `tests/test_inflectional_segmentation.py`, `tests/test_morph_inventory.py`, `tests/test_stage_contracts.py`.
- Dokumentacja: sekcja NKJP1M w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/nkjp1m/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `nkjp1m` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-10 — `obserwatorium_uw` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `obserwatorium_uw` do pakietu `src/polmorfex/source_modules/obserwatorium_uw/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/observatorium_uw_reader.py` (`ObserwatoriumUwReader`)
  - ekstraktor 00b `native_words(headword)`; wpis `Lift` w `lifted_tables/registry.py`
  - adapter 00c `adapters.uw`; kolumny próbki w `sample_words.py`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`, `tests/test_singleton_lists.py`, `tests/test_source_words.py`.
- Dokumentacja: sekcja UW w `docs/00b-kolumny.md`; uwaga: licencja `NOASSERTION`, brak próbek.
- Manifest: `data/sources/lexical/obserwatorium_uw/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `obserwatorium_uw` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-11 — `plwordnet` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `plwordnet` do pakietu `src/polmorfex/source_modules/plwordnet/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/plwordnet_reader.py` (`PlWordNetReader`)
  - ekstraktor 00b `wordnet`; wpis `Lift` z listami list i polami opcjonalnymi (`record.*`)
  - adapter 00c `src/polmorfex/pipeline/normalized_words/plwn.py` (`plwn`, odtwarzanie znacznika korzenia)
  - eksport XML `.xml.gz` w `src/polmorfex/pipeline/raw_sources/functions.py` (ok. linii 101); kolumny próbki w `sample_words.py`
  - akceptacja niestandardowej licencji `LicenseRef-plWordNet` w
    `PUBLIC_LICENSES` — osobne zadanie REF-299.
- Kod wspólny (zostaje w rdzeniu lub rodzinie): ogólne mechanizmy `Lift` (`lifted_tables`) zostają w rdzeniu; wpis rejestru przechodzi do modułu.
- Testy do przeniesienia lub rozdzielenia: `tests/test_source_words.py`, `tests/test_word_readers.py`, `tests/test_raw_sources.py`, `tests/test_sources.py`.
- Dokumentacja: sekcje plWordNet w `docs/00b-kolumny.md` i `docs/00c-audyt.md`.
- Manifest: `data/sources/lexical/plwordnet/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `plwordnet` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-12 — `polimorf` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `polimorf` do pakietu `src/polmorfex/source_modules/polimorf/`.
- Kod do wydzielenia:
  - czytnik `PolimorfReader` w `src/polmorfex/readers/lexical/tab_reader.py` (wspólny plik z SGJP)
  - ekstraktor 00b `native_words(form)`; adapter 00c `adapters.morfeusz` (wspólny z SGJP)
  - kolumny Morfeusza i warunki w `raw_sources/tabular.py`; kolumny próbki w `sample_words.py`
  - reguły PoliMorf: `resolve_source_conflicts` w `src/polmorfex/pipeline/relation_partition/functions.py` (ok. linii 315–347: pary tylko-PoliMorf na wielolematowych słowach), kolejka `deferred/polimorf_only_conflict.tsv` w `relation_tables/` i opcja `polimorf_conflict_sample_modulus` w `word_relations/`
  - samą regułę przenosi REF-359; kolejka i opcja zostają tutaj
  - komendy CLI odwołujące się do PoliMorf w `src/polmorfex/cli/commands.py`
  - bit `SourceFlag.POLIMORF`, kolumna `in_polimorf`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): rodzina Morfeusz `_families/morfeusz/` wspólna z `sgjp`.
- Testy do przeniesienia lub rozdzielenia: `tests/test_base_lemmas_and_relations.py`, `tests/test_inflectional_segmentation.py`, `tests/test_morph_inventory.py`, `tests/test_golden.py`.
- Dokumentacja: sekcja PoliMorf w `docs/00b-kolumny.md`; kolejka `deferred/polimorf_only_conflict` w wiki 02.
- Manifest: `data/sources/lexical/polimorf/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `polimorf` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-13 — `polish_wfn` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `polish_wfn` do pakietu `src/polmorfex/source_modules/polish_wfn/`.
- REF-357 przenosi `merge_polish_wfn` i `write_wfn_deferred`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/polish_wfn_reader.py` (`PolishWfnReader`)
  - ekstraktor 00b `wfn`; adapter 00c `adapters.wfn`; wpis `Lift` (`field_3`, `field_4`)
  - pakiet `src/polmorfex/pipeline/polish_wfn/` (`constants`, `functions`, `__init__`): `parsed_affixes`, wiarygodność formantu, zależność od `AFFIX_LISTS`
  - ścieżki WFN w `src/polmorfex/pipeline/word_relations/functions.py` (ok. linii 99, 305–319, 434, 486), eksport w `raw_sources/functions.py` (ok. linii 56), kolumny próbki w `sample_words.py`
  - wpis `polish_wfn` w `CODE_GROUPS` (`run_manifest/constants.py`); bit `SourceFlag.POLISH_WFN`; kolejka `deferred/polish_wfn.tsv`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): zależność od `wiktionary_prefixes` i `wiktionary_suffixes` (listy afiksów) musi być jawna w SRC-00.
- Testy do przeniesienia lub rozdzielenia: `tests/test_polish_wfn.py`, `tests/test_public_projection.py`, `tests/test_raw_sources.py`, `tests/test_words.py`, `tests/test_golden.py`.
- Dokumentacja: sekcja WFN w `docs/00b-kolumny.md`; strona `etapy/02.md` w wiki.
- Manifest: `data/sources/lexical/polish_wfn/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `polish_wfn` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

### SRC-14 — `8tags` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `8tags` do pakietu `src/polmorfex/source_modules/8tags/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/eight_tags_reader.py` (`EightTagsReader`)
  - ekstraktor 00b `token_words(field="sentence")` i adapter 00c `adapters.token` (wspólne z `ban_pl`, `ojikm_korpus`)
- Kod wspólny (zostaje w rdzeniu lub rodzinie): `token_words`, `token` — rodzina `_families/token_corpora/` wspólna z `ban_pl` i `ojikm_korpus` (branch rodziny: pierwszy z trzech, pozostałe z niego).
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`, `tests/test_source_words.py`.
- Dokumentacja: sekcja 8tags w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/8tags/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/8tags`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `8tags` poza rejestracją pakietu; branch `source/8tags` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie częściowe (2026-12-23): czytnik, adapter i ekstraktor `8tags` są w `source_modules/8tags/`, test w `tests/source_modules/`. Zostaje na master: dane `8tags` są wzorcowym źródłem JSONL w testach ogólnych (`test_source_words.py`, `test_helpers.py`); usunięcie wymaga najpierw źródła-atrapy w testach.

### SRC-15 — `ban_pl` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `ban_pl` do pakietu `src/polmorfex/source_modules/ban_pl/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/ban_pl_reader.py` (`BanPlReader`; archiwum ZIP z hasłem)
  - ekstraktor 00b `token_words(field="Text")`, adapter 00c `adapters.token`
  - obsługa archiwum w `src/polmorfex/pipeline/raw_sources/functions.py` (ok. linii 70)
- Kod wspólny (zostaje w rdzeniu lub rodzinie): rodzina `_families/token_corpora/` (zob. `8tags`).
- Testy do przeniesienia lub rozdzielenia: `tests/test_sources.py`, `tests/test_word_readers.py`, `tests/test_source_registry.py`.
- Dokumentacja: sekcja ban_pl w `docs/00b-kolumny.md`; licencja i zasady próbkowania w manifeście.
- Manifest: `data/sources/texts/ban_pl/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/ban_pl`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `ban_pl` poza rejestracją pakietu; branch `source/ban_pl` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie częściowe (2026-12-23): czytnik, adapter i ekstraktor `ban_pl` są w `source_modules/ban_pl/`, test w `tests/source_modules/`. Zostaje na master: `ban_pl` jest jedynym źródłem z `sampled=False` i wzorcem reguły `public`/`sampled` (`test_sources.py`, `test_source_registry.py`); usunięcie wymaga atrapy w testach.

### SRC-19 — `korba` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `korba` do pakietu `src/polmorfex/source_modules/korba/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/korba_reader.py` (`KorbaReader`), `korba_segment_record` w `src/polmorfex/readers/lexical/parsers.py`, `source_input.py`
  - ekstraktor 00b `korba`, `korba_document(s)` i stałe `KORBA_MORPHOLOGY`, `KORBA_SEGMENTATION` (`word_extraction/constants.py`)
  - adapter 00c `adapters.korba`; `KORBA_ATTRIBUTES`, `KORBA_CHILDREN` i wpis `Lift` w `lifted_tables/`; `PARTITIONS = {"korba": "layer"}` w `source_words.py`
  - eksport XML w `src/polmorfex/pipeline/raw_sources/xml_export.py` (ok. linii 79) i `raw_sources/functions.py` (ok. linii 54)
  - bit `SourceFlag.KORBA`, kolumna `in_korba`, `NON_DICT_SOURCES` w `src/polmorfex/pipeline/constants.py`, reguła `split_korba_archaic` w `relation_partition/` (kolejka `deferred/archaic_inflections.tsv`), opis w `relation_tables/functions.py`
  - regułę `split_korba_archaic` przenosi REF-359
- Kod wspólny (zostaje w rdzeniu lub rodzinie): eksport XML wspólny z CCPL (`_families/xml/`). **Uwaga:** usunięcie KORBA z `master` zmienia schemat tabel 02/03d/04 (kolumna `in_korba`) i `golden.json` — wymaga decyzji z SRC-00 i przeliczenia próbek.
- Testy do przeniesienia lub rozdzielenia: `tests/test_korba_layers.py`, `tests/test_source_words.py`, `tests/test_raw_sources.py`, `tests/test_base_lemmas_and_relations.py`, `tests/test_morph_inventory.py`.
- Dokumentacja: sekcja KORBA w `docs/00b-kolumny.md`; strony `etapy/02.md`, `etapy/04.md` w wiki.
- Manifest: `data/sources/lexical/korba/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/korba`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `korba` poza rejestracją pakietu; branch `source/korba` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie częściowe (2026-12-23): czytnik, adapter i ekstraktor `korba` są w `source_modules/korba/`, test w `tests/source_modules/`. Zostaje na master: ma bit `SourceFlag` i kolumnę `in_korba`; wyłączenie zmienia schemat tabel 02/03d/04 i `golden.json` (decyzja SRC-00, wymaga zgody użytkownika). Kod czytnika, parserów, adaptera i ekstraktora jest już w pakiecie.

### SRC-22 — `ojikm_slownik` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `ojikm_slownik` do pakietu `src/polmorfex/source_modules/ojikm_slownik/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/ojikm_slownik_reader.py` (`OjikmSlownikReader`)
  - ekstraktor 00b `native_words(headword)`, adapter 00c `adapters.slang` (wspólny ze `slangu_pl`)
  - kolumny próbki w `sample_words.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): `src/polmorfex/readers/base/slang_dictionary_reader.py` i `adapters.slang` — rodzina `_families/slang_dictionaries/` wspólna ze `slangu_pl`.
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`, `tests/test_raw_sources.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/ojikm_slownik/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/ojikm_slownik`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `ojikm_slownik` poza rejestracją pakietu; branch `source/ojikm_slownik` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie częściowe (2026-12-23): czytnik, adapter i ekstraktor `ojikm_slownik` są w `source_modules/ojikm_slownik/`, test w `tests/source_modules/`. Zostaje na master: `test_raw_sources.py::test_raw_export_preserves_native_fields` używa go jako drugiego źródła obok SGJP; usunięcie wymaga atrapy w teście.

## Globalny audyt potoku (2026-12-18)

Punkt odniesienia: commit `b11a1c7` (później `5cfcfc0` zachował API wyników). Przegląd obejmuje wszystkie etapy,
obsługę źródeł, wejścia i wyjścia, reguły morfologiczne, testy oraz narzędzia
zewnętrzne. Dotychczasowy rejestr z 14 grudnia znajduje się niżej jako
historia wcześniejszych prac. Zadania poniżej są uporządkowane według
priorytetu: P0 — poprawność i spójność danych, P1 — największy potencjał
redukcji kosztów, P2 — utrzymanie i dalsza optymalizacja.

### Przebieg referencyjny

```sh
uv run polmorfex run --config pipeline.yaml --workers 16 \
  --stages-dir /tmp/polmorfex-audit-stages
```

Konfiguracja obejmuje MorphyNet (jawne afiksy i relacje derywacyjne), SGJP
(paradygmaty fleksyjne i tagi), UniSegments Metamorphosis (ręczne granice)
oraz listy prefiksów i sufiksów Wiktionary. Źródła z dużą ilością tekstów
bez adnotacji pominięto. Nie pobierano i nie rozpakowywano archiwów do
nowych plików wejściowych. Wykorzystano wcześniej dostępne pliki SGJP.
Stary układ cache `data/downloads/sgjp` podłączono lokalnym dowiązaniem
`data/downloads/lexical/sgjp`. Analogicznie podłączono PoliMorf i NKJP1M.
Wyniki przebiegu zachowano w `data/stages/focused/` (lokalny, ignorowany
katalog), z kopii `/tmp/polmorfex-audit-stages` i zaktualizowanymi ścieżkami
referencyjnymi w dwóch podsumowaniach. Dzięki temu stare zbiory i próbki
pozostają dostępne do porównania. Wznowienie:

```sh
uv run polmorfex run --from-stage 03a --to-stage 04 \
  --stages-dir data/stages/focused
```

Środowisko: Linux x86_64, Python 3.14.10, 32 logiczne CPU, 125 GiB RAM.
16 workerów, pojedynczy przebieg ze stanem cache systemu plików zastanym
w chwili uruchomienia. Czas ścienny z `perf_counter` każdego etapu.
Wskazane niżej funkcje są kandydatami na wąskie gardła z analizy kodu.
Pomiar etapów nie pozwala przypisać dokładnych procentów poszczególnym
funkcjom ani oszacować przyspieszenia po migracji.

| Etap | Czas \[s\] | Udział | Skala | Katalog wyjściowy |
| --- | ---: | ---: | --- | ---: |
| 00a | 15.85 | 6.1% | 7 521 283 rekordy | 436 MiB |
| 00b | 22.04 | 8.5% | 7 581 787 rekordów | 842 MiB |
| 00c | 38.78 | 15.0% | 7 577 926 rekordów | 829 MiB |
| 01 | 23.39 | 9.1% | 4 946 533 słowa | 422 MiB |
| 02 | 68.15 | 26.4% | 4 896 978 relacji ogólnych | 539 MiB |
| 03a | 3.10 | 1.2% | 357 326 lematów | 9,1 MiB |
| 03b | 0.36 | 0.1% | 56 701 aktywnych cięć | 3,4 MiB |
| 03c | 0.56 | 0.2% | 461 złożeń `-o-`, 77 innych | 804 KiB |
| 03d | 27.15 | 10.5% | 3 496 405 czystych + 478 941 nazw własnych | 319 MiB |
| 04 | 56.38 | 21.8% | 4 007 278 rozkładów | 483 MiB |

Łącznie **258,05 s (4 min 18 s)**, kod wyjścia 0. Zapisano około 3,8 GiB
artefaktów. GNU `time` wykazał maksymalny RSS 3 968 636 KiB (~3,79 GiB)
raportowanego przez GNU `time`; nie jest to pomiar jednoczesnej
sumy RSS workerów. 04 zawiera 3 993 484 unikatowe słowa, czyli 80,73%
słów 01, z 13 794 słowami o podwójnej analizie. 02 zawiera 4 896 978
ogólnych relacji (4 838 974 fleksyjne i 58 004 derywacyjne).

Ranking kosztów: 02 (26,4%), 04 (21,8%), 00c (15,0%), 03d (10,5%),
01 (9,1%), 00b (8,5%), 00a (6,1%). 02 i 04 łącznie zajmują 48,3%
czasu. Wszystkie etapy 00 kosztują 76,67 s (29,7%); likwidacja powtórnego
odczytu źródła i zastąpienie tekstowych pośredników ma tu duży potencjał.
03b i 03c razem zajmują mniej niż sekundę, więc optymalizacja
algorytmu rozpoznawania złożeń ma obecnie niski priorytet.

Wszystkie podsumowania zawierają tę samą listę pięciu aktywnych źródeł.
W `03a` nie pojawiły się lematy z wyłączonych SGJP-alternatyw (PoliMorf,
NKJP1M, Korba), a 04 ma zerową frekwencję NKJP1M. Są to potwierdzenia
selekcji, nie pełna walidacja lingwistyczna. Wymaga ona AUD-04 i AUD-06.

### Profil funkcji najwolniejszych etapów

Dodatkowo użyto `cProfile` na tym samym zbiorze, w osobnych katalogach
wyjściowych, z kodem z commita `b11a1c7`. Czasy skumulowane obejmują funkcje
potomne, więc nie sumują się bezpośrednio. Profilowanie każdej funkcji
powoduje zauważalny narzut, dlatego do rankingu etapów użyto przebiegu
referencyjnego powyżej, a do identyfikacji gorących miejsc profilu.

**04** — 158,15 s wall time pod profilerem (bez: 56,38 s),
470,95 mln wywołań funkcji, raportowany czas profilu 145,98 s. Wszystkie
9 tabel wyjściowych mają identyczne SHA-256 z przebiegiem referencyjnym.

| Funkcja | Wywołania | Czas własny \[s\] | Skumulowany \[s\] |
| --- | ---: | ---: | ---: |
| `_stream_word_morphs` | 1 | 4,20 | 147,63 |
| `MorphCollector.record` | 4 007 278 | 5,70 | 69,38 |
| `_iter_inflection_stream` | 3 975 348 | 6,18 | 46,10 |
| `BaseMorphStats.record_common` | 10 149 601 | 7,99 | 22,76 |
| `read_columns` | 13 322 703 | 8,35 | 14,53 |
| `_build_record_context` | 4 007 278 | 5,34 | 13,95 |
| `_assemble_inflection_pieces` | 3 975 346 | 4,98 | 13,63 |
| `WordRecord.as_tsv_tuple` | 4 007 278 | 3,25 | 11,37 |
| `_iter_relation_infl_meta` | 4 520 843 | 3,08 | 10,50 |
| `morphs_str` | 8 014 556 | 2,15 | 7,81 |
| `types_str` | 8 014 556 | 2,03 | 7,24 |

`morphs_str` i `types_str` wywołano dokładnie dwa razy na rekord,
a `record_common` ponad 10 mln razy. 04 jest zdominowany przez agregację,
rekonstrukcję segmentów i obsługę tekstu. To konkretne uzasadnienie dla
AUD-14/15 i AUD-08; samo przeniesienie pętli na C++ nie rozwiąże
powtórnych skanów i renderowania. Największy potencjalny zysk ma
zmiana kontraktu danych i kolumnowe grupowanie gotowych segmentów.

**02** — 137,79 s wall time pod profilerem (bez: 68,15 s),
431,21 mln wywołań funkcji, 16 workerów. Profil obejmuje proces nadrzędny
oraz oczekiwanie na pulę; wnętrze workerów wymaga osobnego profilowania.
Wszystkie 48 zarejestrowanych tabel i próbek mają identyczne SHA-256
z przebiegiem referencyjnym.

| Funkcja | Wywołania | Czas własny \[s\] | Skumulowany \[s\] |
| --- | ---: | ---: | ---: |
| `build_relations` | 1 | 7,78 | 45,63 |
| `write_relation_tables` | 1 | 0,00 | 33,06 |
| `parallel_map` | 93 | 0,00 | 28,94 |
| `_write_inflection_files` | 8 | 5,18 | 20,79 |
| `ProcessPoolExecutor.shutdown` | 3 | 0,00 | 19,11 |
| `partition_word_relations` | 1 | 5,83 | 16,73 |
| `in_pair_sample` | 9 688 711 | 2,19 | 14,93 |
| `_collect_inflections` | 1 | 0,00 | 14,02 |
| `apply_filters` | 1 | 4,30 | 13,55 |
| `in_canary_sample` | 10 126 677 | 7,09 | 13,30 |
| `read_columns` | 9 896 848 | 5,46 | 9,82 |

Ogólne relacje i przetwarzanie szczegółowych par wykonują odrębne skany.
Znaczący koszt jest także w zapisie i deterministycznym próbkowaniu,
filtrowaniu oraz obsłudze puli procesów. W profilu widać 41,8 mln
wywołań `dict.get` i 35 mln `str.split`. AUD-08/11/12/16 powinny być
priorytetem przed próbą portowania rozstrzygania relacji do języka
natywnego. Próbkowanie ma mierzalny koszt, ale jego semantyka jest
ważna dla powtarzalności i licencji; porównywać hash próbki po zmianach.

Oba dodatkowe profile ukończono z kodem wyjścia 0. Po zachowaniu pełnego
przebiegu w `data/stages/focused` sprawdzono 178 odcisków SHA-256 plików
wynikowych i próbek z 10 podsumowań; wszystkie były poprawne. Testy
regresji dla zmian runnera (`5cfcfc0`): 122 testy zaliczone, w tym
wieloprocesowość i zgodność wyników z golden hashami.

### Czy jest to rzeczywisty pipeline?

| Etap | Główne wejście | Główne wyjście | Ocena reużycia |
| --- | --- | --- | --- |
| 00a | Manifesty, lokalne archiwa, dokumenty | Natywne tabele i metadane | Pierwszy odczyt |
| 00b | 00a | Tabele słów z identyfikatorem rekordu | Tak, wyłącznie 00a |
| 00c | Archiwa i pliki źródłowe | Znormalizowane `Entry` | Powtórny odczyt z pominięciem 00a i 00b |
| 01 | 00c | `words.tsv`, odrzucone słowa | Tak, ale ponowna normalizacja |
| 02 | 00c, 01, opcjonalnie listy afiksów | Relacje, pary, kolejki konfliktów | Tak, kilka przebiegów po 00c i 01 |
| 03a | 01 | `lemmas.tsv` | Tak, powtórzenie `load_lemma_masks` z 02 |
| 03b | 02 | Cięcia derywacyjne, morfy | Tak |
| 03c | 03b, 02 | Złożenia i lista słów | Tak, ponowne indeksowanie cięć |
| 03d | 02, 03b, 03c | Cięcia fleksyjne i propagowane | Tak, grupowanie par i ponowny odczyt metadanych |
| 04 | 03a, 02, 03b, 03c, 03d | Rozkłady i statystyki morfów | Tak, ponowne składanie cięć oraz skan plików |

Etapy 01–04 tworzą DAG z rzeczywistymi zależnościami plikowymi. Największą
luką jest osobna ścieżka 00a → 00b i niezależna 00c, która utrzymuje drugi
zestaw czytników źródłowych. W ramach pełnego przebiegu 00a i 00b wykonują
pracę potrzebną do inspekcji danych, jednak żaden późniejszy etap nie
korzysta z ich wyników. 03a jest logicznie zależny wyłącznie od 01; można go
uruchamiać niezależnie od 02. Wszystkie późniejsze zależności należy ocenić
pod kątem celowego ponownego odczytu (np. strumieniowy join) i rzeczywiście
powielonych obliczeń.

### P1 — wydajność i redukcja powtórzeń

Przegląd otwartych AUD z 2026-12-20 (stan po `50f3f41`). Rozszerzony model
00c zawiera m.in. analizy, morfy, znaczenia i szczegółowe relacje oraz jest
częściowo wykorzystywany w 01, 02 i 04. Dotychczasowy profil pochodzi ze
starszego modelu. Zadania REF-30..REF-94 i REF-95..REF-153 zmieniają
strukturę kodu; uwzględniono ich planowany zakres w poniższych zadaniach.
Wyniki optymalizacji porównywać z aktualnym kontraktem danych po zmianach
merytorycznych, zachowując pochodzenie faktów i publiczną projekcję.

- [ ] **AUD-07 — Zmierzyć funkcje oraz skalowanie procesów.**
  Historyczna tabela czasów jest punktem porównania. Po ustabilizowaniu
  rozszerzonego 00c i jego konsumentów wykonać nowy przebieg 00a–04;
  zapisać osobno czasy 00c, 01, 02, 03d i 04. W powtarzalnym benchmarku
  uruchomić 1/4/8/16/32 workerów (w granicach możliwości maszyny) na tym
  samym niezmiennym zbiorze, co najmniej trzy razy. Rozdzielić zimny i
  ciepły cache, CPU, RSS całego drzewa procesów,
  odczyt/zapis, liczbę plików tymczasowych i liczbę wierszy/s. Zastosować
  `cProfile` dla sekwencyjnych faz lub `py-spy record --subprocesses`
  dla całego drzewa. Zapisać wyniki obok użytej konfiguracji i hashy
  danych, identyfikatora commita i wersji środowiska. Mierzyć koszt
  deserializacji osobno od właściwej segmentacji oraz wpływ dodatkowych
  zagnieżdżonych kolumn. Wyniki stanowią podstawę AUD-10–16, AUD-21
  i AUD-23; wspólny sposób uruchamiania benchmarku określa AUD-22.
  [py-spy](https://pypi.org/project/py-spy/).
- [x] **AUD-10 — Ocenić silnik agregacji Stage 01 po benchmarku.**
  Prototyp DuckDB z `ebced72` usunięto w `44860b1`; obecny kod w
  `words/functions.py` korzysta z Pythona. `record` gromadzi fakty,
  `dump` dzieli je na koszyki CRC32 i serializuje `pickle`,
  `merge_bucket` renderuje pełną i publiczną wersję pośrednich TSV,
  a `write_table` scala je przez `heapq.merge`. Po AUD-07, w ramach
  AUD-23, porównać obecną implementację, optymalizacje Pythona/PyArrow
  oraz ewentualny prototyp DuckDB lub Polars (`GROUP BY word, field,
  value, source`, deduplikacja, frekwencje, filtrowanie i sortowanie).
  Uwzględnić wszystkie analizy, homonimy i natywne kategorie POS z 00c,
  publiczną projekcję każdego faktu i wyjątki słownikowe. Wybór silnika
  uzależnić od zmierzonej poprawy kosztu całego etapu i identyczności
  aktywnych/removed wierszy oraz próbek. REF-26 pozostaje wstrzymane do
  ewentualnego ponownego wyboru SQL.
  [DuckDB](https://duckdb.org/docs/current/guides/performance/how_to_tune_workloads),
  [Polars](https://docs.pola.rs/user-guide/lazy/using/).
- [x] **AUD-11 — Jeden przepływ relacji w Stage 02.**
  `build_relations` buduje ogólne krawędzie z `entry_relations`, a
  `collect_inflections` odczytuje dane 00c ponownie, buduje pary
  i przesyła wiele słowników z workerów. Następnie osobny odczyt MorphyNet
  i WFN oraz list afiksów z 00c. `build_relations` odczytuje `words.tsv`, a
  `build_word_relations` ponownie ładuje z niego maski lematów.
  Wykorzystać rozszerzone `Entry.analyses`, `Entry.relations` i
  `Entry.affix_info` jako dane wejściowe wspólnego przepływu. Ustalić
  reprezentację typowanych faktów relacji z powiązanymi lematami, tagami,
  identyfikatorami, kierunkiem, natywnymi typami i pochodzeniem; w razie
  potrzeby zmaterializować je w 00c/01. Z tych samych faktów generować
  `relations.tsv`, szczegółowe relacje, fleksję i derywację, zachowując
  różne warunki kwalifikowania relacji ogólnej i aktywnej oraz liczenie
  frekwencji raz na właściwe wystąpienie tokenu. Uwzględnić REF-37, REF-38,
  REF-69, REF-70 i REF-146..REF-148 bez powielania ich refaktoryzacji.
  Testować grupy wielolematowe, homonimy, alternatywne analizy i frekwencje.
  Uniknąć transportu milionów Pythonowych krotek w `ProcessPoolExecutor`.
- [x] **AUD-12 — Wspólny indeks lematów i relacji.**
  `load_lemma_masks` uruchamia się w 02 i 03a; `partition_word_relations`
  tworzy kolejne mapy, zbiory par i liczniki, a `relation_tables` sortuje
  po partycjonowaniu. Wygenerować wspólny indeks zaakceptowanych lematów
  jako artefakt 01; 02 korzysta z niego przy kwalifikowaniu relacji,
  a 03a może publikować jego widok. Zachować maski źródeł i rozróżnienia
  homonimów dostępne po rozszerzeniu 00c. Powiązać indeks z przepływem
  relacji AUD-11. Wybrać reprezentację i operacje na podstawie AUD-07
  oraz AUD-23 (np. Parquet/PyArrow lub prosty indeks Pythona).
  Przed zmianą reguł zmierzyć rozmiar danych pośrednich i profil funkcji
  rozstrzygających konflikty źródeł, derywacje i łańcuchy imiesłowowe.
- [x] **AUD-13 — Metadane i indeksy w 03d.**
  `load_inflection_inputs` i `build_contexts` przechowują `pairs`,
  `tags_by_pair`, osobne
  `proper_pairs`, `paradigms`, `proper_paradigms`, `verb_buckets` i
  `stems_by_lemma` jednocześnie; `process_all` sortuje złączone listy par
  z cytatami i wykonuje `process_pair` sekwencyjnie. `identity_forms.tsv`
  odczytuje dwa razy dla POS i pochodzenia. Grupować raz po lemacie ze
  współdzielonymi metadanymi, rozważyć trwały indeks `(lemma, word)` i
  operacje na partycjach lematów korzystające z AUD-11/12. Uwzględnić
  REF-31 i REF-50..REF-53, które reorganizują klasy obsługujące ten przepływ;
  właściwym zakresem AUD jest liczba skanów, rozmiar indeksów i koszt
  przetwarzania. Odkrywanie klityk i prefiksów wymaga
  globalnych statystyk; po ich ustaleniu samo cięcie jest kandydatem do
  równoległości. Zachować uporządkowaną emisję i zliczanie cytatów.
- [x] **AUD-14 — Przenieść gotowe, typowane segmenty z 03d do 04.**
  `morph_inventory.load_upstream_context`, `find_seen_deriv_in_infl`,
  `iter_inflection_stream` i `upstream_digests` wykonują wielokrotne
  skany 02/03b/03c/03d. `assemble_inflection_pieces` rekonstruuje
  informacje o cięciach, które częściowo wyznacza już 03d w
  `render_propagated` i `write_propagated`. REF-39, REF-82, REF-83 i REF-86
  porządkują modele i konteksty, a zadanie AUD zmienia granicę danych.
  Przechowywać finalne
  segmenty jako przedziały z typami i kanonicznym morfem; przenieść
  maski faktów, tagi i frekwencje wierszy 02 do 03d. Zachować dokładne
  granice i pochodzenie ręcznych anotacji z rozszerzonego 00c. W 04
  agregować i łączyć gotowe analizy, także derywacyjne bez fleksji, oraz
  porównywać je z adnotacjami ręcznymi. Sprawdzić przypadki
  klityk, prefiksów, złożeń, końcówki zerowej i homografów. Zmniejszyć
  liczbę skanów bez gubienia metadanych i odmiennych analiz.
- [x] **AUD-15 — Agregacje Stage 04 z gotowej tabeli segmentów.**
  `MorphCollector`, `MorphRecorder` i klasy statystyk aktualizują odrębne
  liczniki i rankingi; budowa `RecordContext`, `WordRecord.as_tsv_tuple`
  i liczniki wzorców powtarzają renderowanie `morphs_str` i `types_str`.
  Po REF-40, REF-74..REF-88 i REF-142 sprawdzić, które powtórzenia obliczeń
  pozostały. Wykonywać renderowanie raz na rekord, współdzielić kontekst
  i po AUD-14 agregować gotowe typowane segmenty po `(morph, role)`,
  z sąsiednimi segmentami i rankingiem przykładów. Porównać implementację
  Python/PyArrow oraz ewentualną agregację kolumnową w AUD-23.
  Najpierw porównać dokładne liczniki, unikatowe lematy, przykłady,
  częstości i kanoniczne role z aktualnym 04. W Pythonie bez zmiany formatu
  można już uniknąć powtórnego renderowania i wspólnych wyliczeń kontekstu.
- [x] **AUD-16 — Hashowanie i próbki podczas emisji.**
  `SampledLineWriter.summary` ponownie czyta plik i próbkę dla SHA-256,
  `upstream_digests` 04 ponownie haszuje wejścia (również tabele 00c
  z anotacjami granic), a podsumowanie 03d ponownie haszuje pary.
  `RunLedger` pamięta zweryfikowane zależności w obrębie przebiegu, lecz
  `output_hashes` ponownie czyta artefakty przy publikacji lub weryfikacji.
  Uwzględnić REF-47, REF-50 i REF-93, które zmieniają kod podsumowań.
  Liczyć hash z dokładnych emitowanych bajtów lub korzystać z manifestu
  niezmiennego artefaktu, weryfikując przy imporcie/wznowieniu wg AUD-02.
  Sprawdzić koszt hash vs I/O w profilu; zachować dokładne SHA-256 i
  deterministyczne próbki. Dla unikatowych kluczy próbkować po stałym
  identyfikatorze, dla wielokrotnych wierszy zachować dotychczasowy kontrakt.

### Gotowe rozwiązania i wybór technologii

| Rozwiązanie | Właściwe zastosowanie w projekcie | Ograniczenia i decyzja |
| --- | --- | --- |
| [Apache Arrow / Parquet](https://arrow.apache.org/docs/python/generated/pyarrow.dataset.Dataset.html) | Typowane kolumny, listy i struktury, skan batchy, projekcja i filtrowanie, partycje 00c–04 | Pierwszy wybór formatu, PyArrow już w zależnościach. Sprawdzić stabilną kolejność i koszt konwersji tekstu. |
| [DuckDB](https://duckdb.org/docs/current/guides/performance/how_to_tune_workloads) | 01: DISTINCT, GROUP BY, listy/sortowanie; 02: joiny lematów i krawędzi; 04: agregacja morfów | Lokalny silnik wektorowy, równoległy, spill na dysk dla wielu operatorów; niektóre złożone agregaty nie spillują. Zmierzyć plan, RAM i zgodność semantyki. |
| [Polars lazy](https://docs.pola.rs/user-guide/lazy/sources_sinks/) | Przetwarzanie tabel w naturalnej składni Pythona, pushdown, streaming, zapisywanie Parquet | Rust pod spodem; sprawdzić, które operacje rzeczywiście uruchamiają się streamingowo. Unikać Python UDF dla każdego wiersza. |
| [Snakemake](https://snakemake.readthedocs.io/en/stable/executing/cli.html) | DAG etapów i źródeł, ponowne wykonanie po zmianie wejść, kodu lub parametrów | Alternatywa dla rozwoju własnego runnera i cache; ocenić jeden prototyp przed migracją. Koszt dodatkowej zależności i konwencji. |
| [Dask DataFrame](https://docs.dask.org/en/latest/dataframe-best-practices.html) | Większe zbiory partycjonowane lub wiele maszyn | Shuffle i zarządzanie partycjami; projekt obecnie działa na jednej maszynie z dużym RAM. Odłożyć do potrzeby skalowania horyzontalnego. |
| [Apache Spark SQL](https://spark.apache.org/docs/latest/sql-performance-tuning) | Dystrybucja zadań, wielowęzłowa analiza korpusów, adaptacja planu | Koszt JVM, klastra i shuffle. Obecne rozmiary uzasadniają najpierw rozwiązania lokalne. |

Arrow i Parquet rozwiązują problem reprezentacji oraz odczytu;
DuckDB i Polars są kandydatami na silnik wykonujący transformacje.
Porównywać je na tej samej reprezentacji i tych samych operacjach,
np. `word → DISTINCT(source, tag)` oraz `(word, lemma) → flagi i tagi`.
Nie zakładać, że dowolny SQL szybciej obsłuży regułę językową niż Python.

#### Kiedy Cython, C++ lub Rust?

- Python wystarczy do orkiestracji, adapterów niestandardowych źródeł,
  heurystyk językowych, operacji na małych indeksach i przygotowania
  zapytań do wydajnego silnika. Strumieniowanie, współdzielone indeksy,
  unikanie obiektów per wiersz i usunięcie powtórzeń mają pierwszeństwo.
- [Cython](https://cython.readthedocs.io/en/latest/src/tutorial/profiling_tutorial.html)
  jest opcją dla profilowanego, stabilnego jądra `_process_pair` lub
  dopasowania granic, które można reprezentować przez typowane liczby
  i tablice. Wywoływanie Pythonowych słowników/Unicode w pętli ogranicza
  potencjalny zysk. Porównać wersję z czystym Pythonem po optymalizacji.
- [Rust/PyO3](https://pyo3.rs/v0.30.1/parallelism) nadaje się do
  niezależnego algorytmu segmentacji batchy, indeksu trie lub grafu.
  Operacje na natywnych danych mogą pracować poza GIL. Koszt to granica
  FFI, kompilacja i dystrybucja wheels dla Python 3.14. Przekazywać
  tablice/partycje zamiast milionów wywołań pojedynczej funkcji.
- [C++/pybind11](https://pybind11.readthedocs.io/en/stable/advanced/misc.html)
  jest uzasadniony dla gotowej biblioteki natywnej lub jądra ściśle
  współpracującego z Arrow. Wymaga jawnego zarządzania GIL, pamięcią,
  opakowaniem i testami ABI. Arrow, DuckDB i Polars już wykorzystują
  natywne implementacje dla operacji tabelarycznych.

- [ ] **AUD-23 — Benchmark technologii przed zmianą języka.**
  Na tym samym SGJP oraz pełnej wybranej konfiguracji porównać obecną
  implementację z Arrow + DuckDB i Arrow + Polars w operacjach 01/02/04.
  Raportować wall time, CPU, peak RSS całego procesu, I/O, rozmiar
  artefaktów, zgodność kluczy, masek, tagów i próbki. Ustalić zysk
  end-to-end przed wyborem silnika. Dopiero gdy profil wykaże znaczący
  udział czysto algorytmicznej pętli po tych zmianach, porównać ją z
  Cythonem lub Rustem/C++. Wymagać identycznych wyników i co najmniej
  20% poprawy całego kosztownego etapu przy akceptowalnym koszcie utrzymania.

#### Sugerowana kolejność realizacji

1. Ustabilizować rozszerzone 00c i jego konsumentów; uwzględnić właściwe
   zadania REF w pakietach, które będą podlegać optymalizacji.
2. AUD-07 i AUD-22 — aktualny benchmark i testy kontraktów.
3. AUD-11, AUD-12 i AUD-16 — ograniczenie powtórnych odczytów, wspólne
   fakty i indeksy oraz haszowanie w granicach zweryfikowanych artefaktów.
4. AUD-13–15 — indeksy segmentacji i agregacja gotowych rozkładów.
5. AUD-10, AUD-21 i AUD-23 — prototypy technologiczne według pomiarów
   AUD-07, z ponownym pomiarem po zmianie przepływu danych.
6. AUD-17–20 — końcowy przegląd pozostałych problemów architektury po
   właściwych REF i zmianach kontraktu danych.

## `src/polmorfex/sources.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`.

### Reużywalność i podział (`sources.py`)

- [ ] Opcjonalnie, gdy moduł urośnie: podział na `manifest.py` (model
  i parsowanie) oraz `fetch.py` (sieć i weryfikacja).
  Odłożone: `sources.py` ma 305 linii, podział nic teraz nie daje.

### Drobne (`sources.py`)

- [ ] `if item.url is None` (`:234`) to w praktyce martwy kod, służy tylko
  zawężeniu typu.
  Odłożone: warunek zawęża typ dla `mypy`; bez niego trzeba
  rozbić `SourceFile` na dwie klasy.

### Czego nie dodawać (`sources.py`)

Pydantic, `Protocol` dla downloadera, hierarchii klas. Ręczna walidacja
wystarczy po dokręceniu.

## `src/polmorfex/__init__.py` — przegląd kodu (2026-12-14)

### Czego nie dodawać (`__init__.py`)

`click`, `typer`, klas komend, rejestru pluginów. `argparse` wystarczy.

## `stages/stage02_word_relations.py` — przegląd kodu (2026-12-14)

### Czego nie dodawać (`stages/stage02_word_relations.py`)

pandas, polars, klas bazowych czytników ani rejestru pluginów.

## `stages/stage02_graphs.py` — przegląd kodu (2026-12-14)

### Ograniczenia (`stages/stage02_graphs.py`)

- [ ] HTML pobiera `require.js` i `html-manager@^1.0.1` (wersja nieprzypięta)
  z CDN, więc wymaga internetu. Rozważyć serwowanie ich lokalnie, jak
  `ipysigma.js`.
  Odłożone: wymaga dołączenia cudzych plików JS do repozytorium, czyli
  decyzji o licencjach i rozmiarze.

### Reużywalność i podział (`stages/stage02_graphs.py`)

- [ ] `graphs/` leży w katalogu wyjściowym etapu 02. Podmiana całego
  katalogu (propozycja atomowego zapisu) by go usunęła.
  Odłożone: nie dotyczy, dopóki nie ma podmiany całego katalogu.

### Czego nie dodawać (`stages/stage02_graphs.py`)

Własnej abstrakcji nad bibliotekami grafów, zmiany biblioteki wizualizacji,
budowania JS.

## `stages/stage01_base_lemmas.py` — przegląd kodu (2026-12-14)

### Czego nie dodawać (`stages/stage01_base_lemmas.py`)

Klasy bazowej etapu ani rejestru etapów.

## `stages/common.py` — przegląd kodu (2026-12-14)

### Czego nie dodawać (`stages/common.py`)

pandas, klas bazowych, rejestru filtrów. `FilterRule` z funkcją wystarczy.

## Stan po wdrożeniu (2026-12-14)

Częściowo zrobione, mimo odhaczenia:

- `--serve-only` nadal importuje `networkx` i `rustworkx`, bo `cli.py`
  importuje etapy na starcie. Leniwy import wymagałby przeniesienia stałych.
- Etap 01 scala wyniki z procesów na bieżąco, ale `exact_seen` nadal trzyma
  wszystkie formy, bo potrzebuje ich licznik wariantów wielkości liter.
- Przerwany przebieg etapów 01 i 02 nie zostawia `SUMMARY.yaml`, ale tabele
  mogą być wymieszane.
