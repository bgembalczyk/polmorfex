# Otwarte sprawy

## Zadania refaktoryzacyjne (2026-12-21)

### REF-179 — schemat zależności i kierunki importów dla modułów i submodułów `polmorfex`

- [x] Zbudować kompletny schemat zależności między pakietami, modułami i
  submodułami całego `src/polmorfex/`, ustalić dozwolone i zakazane
  kierunki importów oraz zweryfikować istniejące naruszenia (w tym
  `ccpl_table/constants.py` importujący `TokenRows` z `token_rows`).

Analiza (stan `HEAD` po `cb726d8`):

- Bezpośredni impuls: `src/polmorfex/pipeline/ccpl_table/constants.py`
  importuje klasę `TokenRows` z `polmorfex.pipeline.token_rows` i tworzy
  jej instancję (`TOKEN_ROWS = TokenRows(...)`) w module stałych. Dziś brak
  jawnej, weryfikowalnej specyfikacji:
  1. zależności między pakietami najwyższego poziomu (`core`, `sources`,
     `readers`, `pipeline`, `cli`, a docelowo `source_modules` z `SRC-00`),
  2. zależności między pakietami wewnątrz `pipeline/` (etapy 00a–04 i
     moduły współdzielone — kierunek zgodny z DAG-iem potoku, bez importów
     wstecznych),
  3. warstw wewnątrz pojedynczego pakietu (`types`, `enums`, `constants`,
     `named_tuples`, `dataclasses`, klasy z logiką, `functions`, `registry`,
     `__init__` — np. czy `constants.py` wolno importować klasy z innego
     pakietu, czy takie obiekty należą do `registry.py` lub osobnego modułu).
- Zakres prac:
  1. Wygenerować aktualny graf importów (z rozróżnieniem importów
     uruchomieniowych i `TYPE_CHECKING` oraz lokalnych `# noqa: PLC0415`)
     dla całego `src/polmorfex/`.
  2. Zdefiniować docelowy schemat warstw i dozwolonych kierunków importów
     (zarówno między pakietami, jak i między submodułami wewnątrz pakietu)
     oraz udokumentować go w `agents/wiki/architektura.md`.
  3. Wskazać wszystkie obecne odchylenia (w tym przypadek
     `ccpl_table/constants.py` → `token_rows`, lokalne importy łamiące
     cykle jak `ccpl_table/functions.py` ↔ `tokens.py` czy importy wsteczne
     między etapami) i rozstrzygnąć, które wymagają refaktoryzacji.
  4. Rozważyć automatyczną bramkę weryfikującą kierunki importów (np.
     `import-linter`, `tach` albo lekki test AST w `tests/`), zgodnie z
     zasadą preferowania gotowych rozwiązań z `AGENTS.md`.
- Związek z innymi zadaniami: spójność z `REF-134`–`REF-153` (wspólne stałe
  i typy w `core/`/`pipeline/`) oraz `SRC-00` (docelowa warstwa
  `source_modules/`).

### REF-180 — wydzielić `pick_longer` z `compound_detection/dataclasses.py`

- [x] Przenieść funkcję `pick_longer` z
  `src/polmorfex/pipeline/compound_detection/dataclasses.py` do osobnego
  modułu w pakiecie `compound_detection/` (poza `dataclasses.py`).

Analiza (stan `HEAD` po `cb726d8`):

- `pick_longer(best: Chain | None, candidate: Chain) -> Chain` jest luźną
  funkcją pomocniczą w `dataclasses.py`, używaną przez
  `ChainConfig.find_chain` (przeniesioną tam w `REF-63`) oraz testowaną w
  `tests/test_compound_detection.py` (import przez
  `polmorfex.pipeline.compound_detection`).
- Nie można jej przenieść bezpośrednio do `compound_detection/functions.py`,
  bo `functions.py` importuje klasy z `dataclasses.py` (powstałby cykl
  `dataclasses.py` ↔ `functions.py`).
- Docelowo umieścić ją w bezcyklicznym module liściowym pakietu (np.
  `src/polmorfex/pipeline/compound_detection/helpers.py` lub `chains.py`),
  importującym `Chain` z `polmorfex.pipeline.types` w bloku `TYPE_CHECKING`:
  1. Utworzyć moduł z `pick_longer`.
  2. W `compound_detection/dataclasses.py` usunąć definicję `pick_longer` i
     zaimportować ją z nowego modułu.
  3. W `compound_detection/__init__.py` przepiąć import `pick_longer` z
     `.dataclasses` na nowy moduł (publiczne `__all__` i import w
     `tests/test_compound_detection.py` bez zmian).
- Uwaga: jeśli w przyszłości klasy z metodami (`Boundaries`, `ChainConfig`
  itd.) zostaną wydzielone z `dataclasses.py` do osobnych plików, ten sam
  moduł może naturalnie współistnieć bez cyklu (zob. też `REF-144` dla
  lokalnych aliasów `ParentRel`/`Chain` w `dataclasses.py` oraz `REF-179`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_compound_detection.py`). Zmiana nie dotyka zachowania
  potoku.

### REF-182 — podział `ProcessingContext.process_uninflected_identities`

- [x] Podzielić metodę `ProcessingContext.process_uninflected_identities` w
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py` na
  mniejsze, prostsze metody pomocnicze.

Analiza (stan `HEAD` po `cb726d8`):

- Metoda `process_uninflected_identities` (`dataclasses.py:670-790`, ok.
  120 linii, zagnieżdżenie do 5 poziomów) łączy w jednej pętli:
  1. filtrowanie form tożsamościowych i klasyfikację (`classify_identity`),
  2. obsługę gałęzi przysłówków (`decision.kind == "adverb"`): zapis do
     `tables.adverbs`, składanie listy `MorphPiece` (prefiks, przycięcie
     `lemma_spans` przez `clip_spans` lub goły temat, sufiks przysłówkowy),
     wyznaczenie `analysis_source` (`03d_adverb` / `03d_adverb_propagated`)
     oraz zapis `TypedSegmentRow` do `tables.typed_segments`,
  3. obsługę gałęzi nieodmiennych: zapis do `tables.uninflected` oraz
     zapis `TypedSegmentRow` (`03d_uninflected`).
- Proponowany podział bez zmiany kolejności zapisów ani logiki:
  1. `_record_adverb(word, pos, decision, sources)` — zapis wiersza do
     `tables.adverbs` i (jeśli włączone) wywołanie zapisu segmentów;
  2. `_adverb_segments(decision)` — budowa `(adv_pieces, adv_source)` z
     `lemma_spans` / `clip_spans`;
  3. `_record_uninflected(word, decision, sources)` — zapis wiersza do
     `tables.uninflected` i `TypedSegmentRow`.
  `process_uninflected_identities` zostaje krótką pętlą po
  `sorted(identities.items())` z wywołaniem `classify_identity` i wyborem
  jednej z dwóch metod.
- Jedynym wywołującym jest `ProcessingContext.process_all` w tym samym
  pliku (`dataclasses.py:532`); brak zewnętrznych wywołań.
- Do zachowania: kolejność wierszy (`sorted(identities.items())`), próbki
  (`adverb_sample_modulus`, `uninflected_sample_modulus`), wartości
  `pos`/`EMPTY_CELL` oraz dokładna zawartość `TypedSegmentRow`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_inflectional_segmentation.py`, `tests/test_golden.py`,
  `tests/test_public_projection.py`). Zmiana nie dotyka zachowania potoku.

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
  Decyzja jest wiążąca dla `REF-188` i innych zadań odwołujących się do
  `REF-183`. Bramki: `ruff check --fix`, `ruff format`,
  `mypy --strict src tests`, `pytest` — bez błędów (brak zmian w kodzie).

Aktualizacja 2026-12-23: użytkownik ponownie zgłosił, że 28 pól
`InflectionalSegmentationResult` to zdecydowanie za dużo. Wznawiamy
zadanie w zakresie klasy wyniku, uchylając wcześniejszą decyzję o jej
płaskiej strukturze. Ustalenie dotyczące opcji etapu pozostaje aktualne.

- [ ] Zmniejszyć liczbę bezpośrednich pól klasy
  `src/polmorfex/pipeline/inflectional_segmentation/inflectional_segmentation_result.py`
  poprzez pogrupowanie danych w spójne zamrożone podobiekty.
- Rozważyć wspólną bazę `StageResult` (REF-258) dla `summary_path`
  i `elapsed_seconds`, grupę informacji o tabelach (ścieżki i liczby
  wierszy), liczniki cech fleksyjnych oraz statystyki morfów i kolejki
  lingwistycznej. Wykorzystać istniejące `OutputTables` i `BuildCounters`
  w `from_run`, ale zwracać dane wynikowe bez utrzymywania writerów
  ani dodatkowego obliczania hashy tylko na potrzeby konstruktora.
- Zaktualizować CLI `cmd_segment_inflections`, fabrykę `from_run`,
  delegujące `inflection_result`, konsumentów `PipelineResult.inflections`
  i testy. Zachować wszystkie potrzebne informacje i komunikaty CLI.
  Sprawdzić relokację zagnieżdżonych ścieżek przez `atomic_stage`;
  `relocate` obsługuje rekurencyjnie pola dataclassów.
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

### REF-196 — ocena i grupowanie pól `PartitionedRelations`

- [x] Ocenić liczbę pól w `PartitionedRelations` (16 pól) w
  `src/polmorfex/pipeline/relation_partition/dataclasses.py` i rozważyć ich
  pogrupowanie w spójne podobiekty (analogicznie do `REF-183` i `REF-188`).

  Wykonano 2026-12-22: ocena wykonana — zdecydowano zachować płaską
  strukturę klasy (bez pogrupowania w podobiekty i bez usuwania pól).
  Uzasadnienie: (1) wszystkie 16 pól jest faktycznie czytanych —
  `relation_tables/functions.py` czyta 14 pól bezpośrednio
  (`identity_forms`/`identity_pos`, 8 kolejek `deferred_*`, `inflections`,
  `proper_name_inflections`, `derivations`, `ambiguous`), a 2 pola
  `removed_*` przez metodę `removed_rules()` w `word_relations/functions.py`;
  testy (`tests/test_core.py`, `tests/test_base_lemmas_and_relations.py`)
  czytają pola bezpośrednio w kilkunastu miejscach; (2) klasa ma dwie
  spójne metody przekraczające grupy pól (`related_words()` łączy 12 pól,
  `removed_rules()` buduje reguły usunięć), a jedynym miejscem budowy jest
  `build` (`REF-37`) — pogrupowanie wymagałoby podziału tych metod i
  przepisania ~20 miejsc dostępu bez zmiany zachowania; (3) obiekt nie jest
  serializowany do `RUN_MANIFEST.yaml` (brak `asdict`), więc pogrupowanie
  dałoby wyłącznie pośredni dostęp; zgodnie z wiążącą decyzją `REF-183`
  (stosowaną w `REF-188`) zachowano płaską strukturę. Skoordynowano z
  `REF-195` (nazwane wyniki funkcji partycjonujących — niezależne typy
  używane wewnątrz `build`) i `REF-146` (`Derivations` jako typ pola
  `derivations`); planowane usunięcie `dataclasses.py` (przeniesienie
  `qualifier_bucket`) to reorganizacja plików, nie grupowanie pól. Bramki:
  `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (449 passed) — bez błędów (brak zmian w kodzie).

Analiza (stan `HEAD` po `cb726d8`):

- Istniejące `REF-37` przenosi budowanie i pomocnicze metody na
  `PartitionedRelations`, nie zmieniając jego 16 płaskich pól.
- `PartitionedRelations` (`dataclasses.py:15-33`, 16 pól) łączy cztery
  wyraźne grupy tabel:
  1. aktywna fleksja i formy tożsamościowe (4): `inflections`,
     `proper_name_inflections`, `identity_forms`, `identity_pos`;
  2. derywacja i niejednoznaczne (2): `derivations`, `ambiguous`;
  3. kolejki odłożone `deferred` (8): `deferred_morph`, `deferred_pos`,
     `deferred_proper_name_infl`, `deferred_archaic_infl`,
     `deferred_dialect_infl`, `deferred_rare_infl`,
     `deferred_polimorf_conflicts`, `deferred_multi_lemma_infl`;
  4. usunięte konflikty i skróty `removed` (2): `removed_nkjp_conflicts`,
     `removed_participle_gerund_shortcuts`.
- Zakres:
  1. Sprawdzić konsumentów (`relation_tables/`, `word_relations/`, testy
     `tests/test_base_lemmas_and_relations.py`, `tests/test_relations.py`) i
     zaprojektować grupowanie w spójne podobiekty (np. `DeferredRelations`,
     `RemovedRelations`, `ActiveRelations`).
  2. Skoordynować z `REF-37` (`PartitionedRelations.build`), `REF-195`
     (nazwane wyniki funkcji partycjonujących) oraz `REF-146` (`Derivations`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_base_lemmas_and_relations.py`, `tests/test_relations.py`,
  `tests/test_public_projection.py`, `tests/test_golden.py`).

### REF-198 — obiektowy writer tabel relacji w `relation_tables` zamiast przekazywania stanu i słowników `WrittenTable`

- [x] Przepisać zestaw funkcji zapisu w
  `src/polmorfex/pipeline/relation_tables/functions.py`
  (`write_active_inflections_table`, `write_queued_inflections_file`,
  `write_identity_forms_table`, `write_conflict_file`,
  `write_linguistic_queues`, `write_deferred_queues`, `write_active_tables`,
  `write_relation_tables`) na spójną klasę obiektową (np.
  `RelationTablesWriter`), która utrzymuje wspólny kontekst zapisu i gromadzi
  wyniki bez zwracania pośrednich `tuple[TableInfo, dict[str, object]]` i
  `dict[str, WrittenTable]`.

Analiza (stan `HEAD` po `cb726d8`):

- Obecne sygnatury w `relation_tables/functions.py` powielają ten sam
  kontekst (`out_dir`, `opts`, `annotations`, `public_sources`) w
  argumentach i przekazują pośrednie słowniki/krotki wyników między
  kolejnymi krokami:
  - `write_active_inflections_table`, `write_queued_inflections_file`,
    `write_identity_forms_table`, `write_conflict_file` (po 5 argumentów) →
    `tuple[TableInfo, dict[str, object]]`;
  - `write_linguistic_queues`, `write_deferred_queues`,
    `write_active_tables` (3–4 argumenty) → `dict[str, WrittenTable]`;
  - `write_relation_tables` (4 argumenty) → `WrittenRelationTables` (13 pól).
- Zakres:
  1. Wprowadzić klasę (w osobnym pliku pakietu, np.
     `relation_tables/writer.py`) przechowującą kontekst zapisu
     (`out_dir`, `opts`, `annotations`, `public_sources`) oraz gromadzącą
     zapisane tabele/podsumowania jako własny stan, z metodami dla
     poszczególnych grup (aktywne tabele, kolejki odłożone, kolejki
     lingwistyczne) i metodą finalizującą `WrittenRelationTables`.
  2. Zachować dotychczasową kolejność zapisu plików, nazwy kolumn,
     projekcję publiczną i delegujące `write_relation_tables` w publicznym
     API pakietu.
- Związek z innymi zadaniami: rozszerza i w dużej części konsumuje
  `REF-71` (`WrittenRelationTables.write`) oraz `REF-145` (alias
  `WrittenTable`) — warto je skoordynować lub zrealizować łącznie; zob. też
  `REF-72` (`RunSummary`) i `REF-196` (`PartitionedRelations`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_base_lemmas_and_relations.py`, `tests/test_core.py`,
  `tests/test_relations.py`, `tests/test_public_projection.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-199 — ocena i grupowanie pól `WrittenRelationTables`

- [x] Ocenić liczbę pól w `WrittenRelationTables` (13 pól) w
  `src/polmorfex/pipeline/relation_tables/data_classes.py` i rozważyć ich
  pogrupowanie w spójne podobiekty (analogicznie do `REF-183`, `REF-188` i
  `REF-196`).

  Wykonano 2026-12-22: ocena wykonana — zdecydowano zachować płaską
  strukturę klasy (bez pogrupowania w podobiekty i bez usuwania pól).
  Uzasadnienie: (1) wszystkie 13 pól jest faktycznie czytanych —
  `WordRelationsResult.from_run` czyta wszystkie 13 pól `[0]`
  (`word_relations/dataclasses.py`), a trzy metody sekcji z `REF-71`
  (`active_tables_section`, `deferred_queues_section`,
  `linguistic_queues_section`) czytają w
  `relation_tables/functions.py` wszystkie 13 pól `[1]`, więc nie ma
  zbędnych pól; (2) obiekt nie jest serializowany — SUMMARY.yaml
  powstaje ze słowników zwracanych przez metody sekcji (brak
  `asdict`), a trzy grupy pól są już publicznym API klasy, więc
  pogrupowanie dałoby wyłącznie pośredni dostęp (np.
  `written.active.inflections[0]`) bez korzyści, przy płaskim
  `WordRelationsResult` z `REF-73`; (3) jedynym miejscem budowy jest
  `RelationTablesWriter.finish` z `REF-198` składające płaski słownik
  `self.written` (13 kluczy wypełnianych przez trzy metody zapisu) do
  dataclassy — pogrupowanie wymagałoby podziału słownika na trzy
  podobiekty bez zmiany zachowania. Zgodnie z wiążącą decyzją
  `REF-183` (stosowaną w `REF-188` i `REF-196`) zachowano płaską
  strukturę. Skoordynowano z `REF-71`, `REF-72` i `REF-73` (fabryki
  `write` i `from_run` — bez zmian), `REF-145` (pola jednolicie
  `WrittenTable`) oraz `REF-198` (obiektowy writer — bez zmian);
  planowane usunięcie `data_classes.py` to reorganizacja plików, nie
  grupowanie pól. Bramki: `ruff check --fix`, `ruff format`,
  `mypy --strict src tests`, `pytest` (449 passed) — bez błędów (brak
  zmian w kodzie).

Analiza (stan `HEAD` po `cb726d8`):

- `WrittenRelationTables` (`data_classes.py:12-27`, 13 pól typu
  `tuple[TableInfo, dict[str, object]]`, docelowo `WrittenTable` z
  `REF-145`) dzieli się naturalnie na trzy grupy:
  1. tabele aktywne (5): `inflections`, `proper_name_inflections`,
     `identity_forms`, `derivations`, `ambiguous`;
  2. kolejki lingwistyczne (3): `linguistic_morphemes`, `linguistic_pos`,
     `linguistic_multi_lemma`;
  3. kolejki odłożone `deferred` (5): `deferred_proper_names`,
     `deferred_archaic`, `deferred_dialect`, `deferred_rare`,
     `deferred_polimorf_conflicts`.
- Zakres:
  1. Sprawdzić konsumentów (`relation_tables/functions.py`,
     `word_relations/functions.py`, `word_relations/dataclasses.py` —
     `RunSummary` / `WordRelationsResult`) i rozstrzygnąć pogrupowanie w
     trzy podobiekty (lub jedną kolekcję tabel według grup).
  2. Skoordynować z `REF-71`, `REF-72`, `REF-145` oraz `REF-198` (obiektowy
     writer tabel relacji).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_base_lemmas_and_relations.py`, `tests/test_core.py`,
  `tests/test_relations.py`, `tests/test_golden.py`).

### REF-203 — oczyszczenie `runner/constants.py` z dataclass, funkcji, prywatnych stałych i wywołań przy imporcie

- [x] Usunąć z `src/polmorfex/pipeline/runner/constants.py` definicję
  dataclass (`StageSpec`), funkcję (`validate_stage_specs`), prywatną stałą
  (`_STAGE_INDEX`) oraz wywołanie funkcji przy imporcie
  (`validate_stage_specs()`), przenosząc je do właściwych modułów pakietu
  `runner/`.
  - Wykonane (2026-12-22): `StageSpec` → `StageDefinition` w
    `runner/dataclasses.py` (rozróżnienie względem `StageSpec` z
    `run_manifest/`), `validate_stage_specs` → `runner/functions.py`
    (wywoływana przy starcie `run_pipeline`, nie przy imporcie),
    `STAGE_SPECS`/`STAGE_BY_NAME`/`STAGE_DIRS`/`DEPENDENCIES` → nowy
    `runner/registry.py` (`_STAGE_INDEX` usunięty — `DEPENDENCIES` wyliczane
    przez `STAGES.index`); `constants.py` zawiera wyłącznie re-eksport
    `STAGES`. Bramki: ruff, mypy --strict, pytest (449 passed).

Analiza (stan `HEAD` po `cb726d8`):

- `runner/constants.py` (81 linii) miesza dziś cztery niepasujące elementy:
  1. `@dataclass(frozen=True, slots=True) class StageSpec` (`:20-26`) →
     przenieść do `runner/dataclasses.py` i rozróżnić nazwę względem
     `StageSpec` z `run_manifest/dataclasses.py` (zob. `REF-94`), bo klasy
     pełnią dwie różne role: statyczna definicja etapu w DAG-u (`name`,
     `dirname`, `depends_on` — np. `StageDefinition` w `runner/`) vs
     oczekiwany stan uruchomienia etapu do manifestu (`stage`, `path`,
     `parameters`, `workers`, `code` — np. `StageRunSpec` w `run_manifest/`);
  2. `def validate_stage_specs(...)` (`:47-68`) → przenieść do
     `runner/functions.py`;
  3. wywołanie przy imporcie `validate_stage_specs()` (`:71`) → usunąć z
     czasu importu (walidację DAG wywoływać w testach i/lub przy starcie
     runnera);
  4. prywatna stała `_STAGE_INDEX` (`:76-78`) → usunąć (albo wyliczać
     lokalnie / w `registry.py`); definicje `STAGE_SPECS`, `STAGE_BY_NAME`
     i wyliczane `DEPENDENCIES` przenieść do `runner/registry.py` (w
     `constants.py` zostawić wyłącznie czyste stałe bez instancjonowania
     klas i wywołań funkcji).
- Zaktualizować importy w `runner/__init__.py`, `runner/functions.py` oraz
  testach (`tests/test_runner.py` itp.), zachowując publiczne API pakietu.
- Związek z innymi zadaniami: spójne z `REF-138` (wspólne `STAGES` w
  `pipeline/constants.py`), `REF-179` (reguły warstw i `constants.py`) oraz
  `REF-202` (`stage_tasks`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_runner.py`, `tests/test_run_manifest.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-210 — ocena i grupowanie pól `WordRelationsOptions` i `WordRelationsResult`

- [x] Ocenić liczbę pól w `WordRelationsOptions` (17 pól) oraz
  `WordRelationsResult` (18 pól) w
  `src/polmorfex/pipeline/word_relations/dataclasses.py` i rozważyć ich
  pogrupowanie w spójne podobiekty (analogicznie do `REF-183`, `REF-188`,
  `REF-196` i `REF-199`).

Analiza (stan `HEAD` po `cb726d8`):

- `WordRelationsOptions` (`dataclasses.py:40-59`, 17 pól) zawiera:
  1. 5 ścieżek (`words_dir`, `sources_dir`, `downloads_dir`, `output_dir`,
     `parsed_sources_dir`),
  2. aż 11 modułów próbkowania (`inflection_sample_modulus` …
     `relation_sample_modulus`, wszystkie o domyślnej wartości
     `SAMPLE_MODULUS`),
  3. 1 parametr uruchomienia (`workers`).
- `WordRelationsResult` (`dataclasses.py:141-161`, 18 pól) zawiera:
  1. 13 pól `TableInfo` w tych samych trzech grupach co
     `WrittenRelationTables` (5 aktywnych, 3 lingwistyczne, 5 `deferred`),
  2. 5 pól podsumowania przebiegu identycznych z `RunSummary` tuż niżej
     (`summary_path`, `removed_by_rule`, `relations`, `elapsed_seconds`,
     `workers`).
- Zakres:
  1. Sprawdzić konsumentów (`cli/`, `runner/`, `run_manifest/` —
     serializacja `stage_parameters`, oraz testy) i rozstrzygnąć grupowanie
     11 modułów próbkowania w osobny obiekt (lub sprawdzenie, czy wszystkie
     11 muszą być niezależnymi polami opcji) oraz zagnieżdżenie grup tabel /
     `RunSummary` w `WordRelationsResult`.
  2. Skoordynować z `REF-72`, `REF-73`, `REF-183`, `REF-184` i `REF-199`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_base_lemmas_and_relations.py`, `tests/test_relations.py`,
  `tests/test_cli.py`, `tests/test_run_manifest.py`, `tests/test_golden.py`).

### REF-222 — wydzielić pomocniki (stałe, klasy, funkcje niebędące testami) z 27 plików `tests/` do `tests/helpers.py`

- [x] Wydzielić wszystkie pomocniki (stałe, klasy i funkcje niebędące
  testami `test_*`) z poniższych 27 plików testowych do `tests/helpers.py`
  (ewentualnie pakietu `tests/helpers/`, jeśli jeden plik okaże się zbyt
  duży):
  - `tests/test_token_rows.py`, `tests/test_stage_contracts.py`,
    `tests/test_stage_boundaries.py`, `tests/test_sources.py`,
    `tests/test_source_words.py`, `tests/test_source_registry.py`,
    `tests/test_singleton_lists.py`, `tests/test_sample_words.py`,
    `tests/test_run_manifest.py`, `tests/test_readers_package.py`,
    `tests/test_raw_sources.py`, `tests/test_public_projection.py`,
    `tests/test_polish_wfn.py`, `tests/test_nested_columns.py`,
    `tests/test_morph_inventory.py`, `tests/test_manual_segmentations.py`,
    `tests/test_korba_layers.py`, `tests/test_kaikki_rich_00c.py`,
    `tests/test_inflectional_segmentation.py`, `tests/test_helpers.py`,
    `tests/test_golden.py`, `tests/test_core.py`, `tests/test_cli.py`,
    `tests/test_ccpl_recovery.py`, `tests/test_ccpl_merge.py`,
    `tests/test_canonical_word.py`,
    `tests/test_base_lemmas_and_relations.py`.

Analiza (stan `HEAD` po `cb726d8`):

- Skala: w 27 wskazanych plikach znajduje się łącznie **39 stałych** i
  **77 funkcji pomocniczych** (0 klas pomocniczych), w tym
  `tests/test_helpers.py` zawierający 6 funkcji pomocniczych i 0 testów
  (można go w całości wchłonąć i usunąć).
- Uwagi przy realizacji:
  1. **Hook `name-tests-test` (`python tests naming`)** w
     `.pre-commit-config.yaml` wymaga nazewnictwa `test_*.py` dla plików w
     `tests/` — przed utworzeniem `tests/helpers.py` (lub pakietu
     `tests/helpers/`) sprawdzić jego konfigurację `exclude` w
     `.pre-commit-config.yaml`.
  2. Sprawdzić kolizje nazw między 27 plikami (np. powtarzające się
     helpery zapisu TSV, budowy fixture lub wpisów) — zduplikowane
     pomocniki ujednolicić, a różne rozróżnić nazwą lub podziałem na
     moduły w pakiecie `tests/helpers/`.
  3. `pytest.fixture` zostawić w `conftest.py` lub przy testach, jeśli
     nie są zwykłymi helperami; zachować importowalność w `mypy --strict
     src tests`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` oraz pełny `pre-commit run --all-files` (w tym kontrola
  `python tests naming`).

Uwaga (wykonanie): moduł pomocniczy to tests/test_helpers.py zamiast tests/helpers.py, bo hook name-tests-test wymaga nazw test_*.py w tests/ (konfiguracji nie zmieniano).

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

### REF-224 — zmienić nazwę `pipeline/word_extraction/dataclasses.py` na `record.py`

- [x] Zmienić nazwę pliku
  `src/polmorfex/pipeline/word_extraction/dataclasses.py` na
  `src/polmorfex/pipeline/word_extraction/record.py` i zaktualizować
  importy.

Analiza (stan `HEAD` `4e2140d`):

- `src/polmorfex/pipeline/word_extraction/dataclasses.py` (38 linii)
  zawiera wyłącznie jedną klasę `Record` z 2 metodami (spójne z `REF-223`,
  gdzie każda klasa z metodami ma własny plik `snake_case.py`).
- Obecni wywołujący (5 plików, wyłącznie w pakiecie `word_extraction/`):
  - `src/polmorfex/pipeline/word_extraction/__init__.py:19`,
  - `src/polmorfex/pipeline/word_extraction/korba.py:23`,
  - `src/polmorfex/pipeline/word_extraction/raw_records.py:21`,
  - `src/polmorfex/pipeline/word_extraction/raw_source.py:6`,
  - `src/polmorfex/pipeline/word_extraction/word_table.py:16`.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest`.

### REF-225 — przenieść `PATHS_NOTE` z `cli/constants.py` do `polmorfex/constants.py`

- [x] Przenieść stałą `PATHS_NOTE` z
  `src/polmorfex/cli/constants.py` do `src/polmorfex/constants.py`
  i zaktualizować importy.

Analiza (stan `HEAD` `4d91466`):

- Docelowy moduł `src/polmorfex/constants.py` jeszcze nie istnieje.
- Jedyną definicją w `cli/constants.py` jest `PATHS_NOTE`, więc po
  przeniesieniu stałej należy usunąć pusty moduł.
- Import z `polmorfex.constants` należy zastosować w
  `cli/functions.py` i `cli/subcommands.py`. Zachować dotychczasową
  wartość stałej i treść komunikatów pomocy CLI.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_cli.py`) oraz `uv run polmorfex --help`.

### REF-226 — przenieść `YAML_DUMPER` z `core/io/functions.py` do `core/io/types.py`

- [x] Przenieść definicję `YAML_DUMPER` z
  `src/polmorfex/core/io/functions.py` do nowego modułu
  `src/polmorfex/core/io/types.py`.
  - Wykonane (2026-12-23): `YAML_DUMPER` przeniesiony do nowego
    `core/io/types.py` z zachowaniem adnotacji i mechanizmu wyboru klasy;
    `functions.py` importuje stałą z nowego modułu (import `yaml`
    pozostaje). Bramki: ruff, mypy --strict, pytest (547 passed).

Analiza (stan `HEAD` `ed5d9d0`):

- Definicja wskazuje typ `yaml.CSafeDumper`, jeśli jest dostępny,
  w przeciwnym razie `yaml.SafeDumper`. Zachować adnotację i mechanizm
  wyboru klasy.
- Jedynym użytkownikiem jest `dump_yaml` w `core/io/functions.py`.
  Przepiąć import na nowy moduł. Import `yaml` pozostaje potrzebny
  w `functions.py` do ładowania i serializacji YAML.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest`, w tym testy podsumowań i manifestów YAML.

### REF-227 — przenieść `LEMMA_INDEX_SCHEMA` z `core/io/functions.py` do `core/io/constants.py`

- [x] Przenieść definicję `LEMMA_INDEX_SCHEMA` z
  `src/polmorfex/core/io/functions.py` do
  `src/polmorfex/core/io/constants.py`.

Analiza (stan `HEAD` `ed5d9d0`):

- Schemat PyArrow zawiera trzy niepuste pola: `lemma` (`string`),
  `lemma_mask` (`int64`) i `homonyms` (`string`). Zachować ich typy,
  kolejność i `nullable=False`.
- Jedynym użytkownikiem jest `write_lemma_index` w
  `core/io/functions.py`. Dodać import schematu z `core.io.constants`.
  Import `pyarrow` pozostaje potrzebny w `functions.py`.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (w tym `tests/test_golden.py`).

### REF-228 — przenieść `HELD_ROOTS` i `FINALIZER` z `core/io/constants.py` do `core/io/types.py`

- [x] Przenieść zmienne kontekstowe `HELD_ROOTS` i `FINALIZER` z
  `src/polmorfex/core/io/constants.py` do
  `src/polmorfex/core/io/types.py` (moduł przewidziany w REF-226).

Analiza (stan `HEAD` `8ca887e`):

- Obie zmienne to instancje `ContextVar`. Zachować adnotacje typów,
  nazwy kontekstowe (`held_stage_roots`, `stage_finalizer`) i wartości
  domyślne (`frozenset()` i `None`).
- Przepiąć importy w `core/io/context_managers.py` (obie zmienne)
  oraz `core/io/decorators.py` (`FINALIZER`). Przenieść związane
  z definicjami importy do `types.py`, usuwając nieużywane importy
  z `constants.py`.
- Zachować współdzielone instancje i działanie blokad oraz atomowej
  publikacji etapów, w tym ustawianie i przywracanie kontekstu.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest`, w szczególności `tests/test_stage_boundaries.py`
  i `tests/test_run_manifest.py`.

### REF-229 — przenieść `Chain` do `compound_detection/types.py`

- [x] Przenieść alias typu `Chain` z
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`
  do nowego modułu `src/polmorfex/pipeline/compound_detection/types.py`.

Analiza (stan `HEAD` `ddb7efc`):

- Lokalny alias jest zdefiniowany pod `TYPE_CHECKING`. Identyczna
  definicja `type Chain = tuple[int, int, tuple[str, ...]]` występuje
  w `pipeline/types.py`. Zachować jedną definicję w docelowym module.
- Przepiąć importy i adnotacje w `compound_detection/dataclasses.py`,
  `compound_detection/chains.py` i `compound_detection/functions.py`.
  Po wydzieleniu `ChainConfig` w REF-223 import trafi do jej modułu.
  Zachować publiczny re-eksport `Chain` z `pipeline/__init__.py`.
- Wydzielenie ośmiu klas z `compound_detection/dataclasses.py` oraz
  pozostawienie tam `build_chain_configs` obejmuje REF-223.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_compound_detection.py`, `tests/test_golden.py`).

### REF-230 — `lifted_tables/__init__.py` bez importów spoza pakietu

- [x] Usunąć importy i odpowiadające im wpisy w `__all__` pochodzące
  spoza `src/polmorfex/pipeline/lifted_tables/` z pliku
  `src/polmorfex/pipeline/lifted_tables/__init__.py`.

Analiza (stan `HEAD` `169bccc`):

- Jedynym takim importem jest `from polmorfex.core.constants import XML_NS`.
  Usunąć import oraz wpis `"XML_NS"` z `__all__`.
- W `src/` i `tests/` nie ma użytkowników tego re-eksportu. Kanoniczna
  definicja `XML_NS` pozostaje w `core/constants.py`.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_source_words.py`) i sprawdzenie importu pakietu.

### REF-231 — uprościć typy wyników `load_deriv_meta` i `load_derivations_compounds_and_masks`

- [x] Zastąpić złożone, nienazwane krotki zwracane przez
  `load_deriv_meta` i `load_derivations_compounds_and_masks` w
  `src/polmorfex/pipeline/morph_inventory/loading.py` czytelnymi
  nazwanymi typami wyników.

Analiza (stan `HEAD` `92b05e0`):

- `load_deriv_meta` zwraca krotkę trzech elementów:
  `dict[str, int]` (`deriv_sources`), `DerivPosIndex` (`deriv_pos`)
  i `dict[str, str]` (`word_target_pos`).
- `load_derivations_compounds_and_masks` zwraca krotkę pięciu elementów:
  `DerivationalSplits`, `set[str]` (`no_cut_words`),
  `dict[str, CompoundSplit]` (`compounds`),
  `dict[str, tuple[TypedSpan, ...]]` (`lemma_spans`) oraz
  `dict[str, int]` (`cut_masks`).
- Rozważyć nazwane typy wyników (np. `DerivationMetadata` i
  `LoadedSegmentations` jako `NamedTuple` w `named_tuples.py` lub
  małe klasy danych). Wykorzystać istniejące `DerivPosIndex`,
  `DerivationalSplits`, `CompoundSplit` i `TypedSpan` zamiast powtarzać
  ich reprezentacje.
- Jedynym wewnętrznym użytkownikiem obu funkcji jest
  `UpstreamContext.load` w `morph_inventory/dataclasses.py`.
  Uprościć rozpakowywanie wyników, stosując nazwane pola. Ponieważ
  `load_deriv_meta` jest re-eksportowana przez `__init__.py`, zachować
  zgodność dotychczasowego rozpakowywania krotki (np. `NamedTuple`).
- Zachować jednokrotne odczyty tabel, łączenie masek źródeł, porządek
  tagów, audyt powtórzonych kluczy oraz zachowanie dla brakujących plików.
  Unikać cykli importów; skoordynować z wydzieleniem `StreamAudit`
  w REF-223.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_morph_inventory.py`, `tests/test_golden.py`).

### REF-232 — wydzielić `InflSegRow`, `MorphInventoryResult` i `UpstreamContext` z `morph_inventory/dataclasses.py`

- [x] Przenieść każdą z klas z
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py` do osobnego
  modułu w tym samym pakiecie: `infl_seg_row.py`,
  `morph_inventory_result.py` i `upstream_context.py`. Czwartą klasę,
  `StreamAudit` (`stream_audit.py`), obejmuje już `REF-223`.

Analiza (stan `HEAD` `957997b`):

- W `dataclasses.py` pozostaje tylko `MorphInventoryOptions`.
- `UpstreamContext` potrzebuje `InflSegRow` i `StreamAudit` w czasie
  wykonania. `InflSegRow` używa `UpstreamContext` wyłącznie w adnotacji,
  więc ten import umieścić pod `TYPE_CHECKING`.
- `loading.py` importuje z `dataclasses.py` tylko `StreamAudit`. Po jego
  wydzieleniu sprawdzić, czy lokalne importy z `loading.py` w
  `UpstreamContext.load` i `iter_inflection_stream` (`noqa: PLC0415`)
  można przenieść na poziom modułu.
- Przepiąć importy w `__init__.py` (zachować re-eksporty), `functions.py`,
  `loading.py` i `streaming.py`. `pipeline/__init__.py` i
  `runner/dataclasses.py` importują z pakietu, więc nie wymagają zmian.
- Wykonać razem z częścią `REF-223` dotyczącą `StreamAudit`;
  skoordynować z `REF-231` (rozpakowywanie w `UpstreamContext.load`).
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_morph_inventory.py`, `tests/test_golden.py`) oraz
  sprawdzenie braku importów cyklicznych.

### REF-233 — wydzielić `TypedSpan`, `DerivationalSplits` i `DerivPosIndex` z `morph_stats/dataclasses.py`

- [x] Przenieść każdą z klas z
  `src/polmorfex/pipeline/morph_stats/dataclasses.py` do osobnego modułu
  w tym samym pakiecie: `typed_span.py`, `derivational_splits.py`
  i `deriv_pos_index.py`. Pozostałe 12 klas z tego pliku
  (`BaseMorphStats`, `CliticStats`, `EndingStats`, `InterfixStats`,
  `PrefixStats`, `RecordContext`, `SeparatorStats`, `StemStats`,
  `SuffixStats`, `WordRecord`, `RoleStats`, `CoverageCounters`) obejmuje
  już `REF-223`.

Analiza (stan `HEAD` `d7e5d3f`):

- Po wykonaniu razem z `REF-223` w `dataclasses.py` pozostają tylko
  `MorphPiece` i `WrittenMorphTables`.
- `DerivationalSplits` tworzy instancje `TypedSpan`, więc potrzebuje go
  w czasie wykonania. `TypedSpan.clip_to` tworzy `MorphPiece`, więc
  `typed_span.py` importuje go z `dataclasses.py`. Żadna klasa
  pozostająca w `dataclasses.py` nie używa trzech przenoszonych, więc
  cykl nie powstaje.
- Zachować re-eksporty w `morph_stats/__init__.py` i przepiąć importy
  wewnątrz pakietu. Importy z `morph_inventory` i
  `inflectional_segmentation` korzystają z pakietu, więc nie wymagają
  zmian.
- Skoordynować z `REF-231` (typy wyników w `morph_inventory/loading.py`).
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_morph_inventory.py`,
  `tests/test_inflectional_segmentation.py`, `tests/test_golden.py`)
  oraz sprawdzenie braku importów cyklicznych.

Zadania z audytu A1 (wyjątki `noqa`/`type: ignore`, 2026-12-23).

### REF-234 — usunąć `noqa: PLC0415` z `functions.py`

- [x] Usunąć 3 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/relation_tables/functions.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: import na poziom modułu tworzy cykl (`writer.py`
importuje `functions` na poziomie modułu — `ImportError: cannot import
name 'format_deriv_meta'` przy bezpośrednim imporcie pakietu), więc
zgodnie z punktem wyżej pozostawiono lokalny import
`RelationTablesWriter` z `# noqa: PLC0415` (3 wystąpienia) z komentarzem
wskazującym moduł tworzący cykl. Bramki: `ruff check`, `ruff format`,
`mypy --strict src tests`, `pytest` (534 testy) — bez błędów.

### REF-235 — usunąć `noqa: PLC0415` z `written_relation_tables.py`

- [x] Usunąć 1 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/relation_tables/written_relation_tables.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: przeniesienie importu na poziom modułu powoduje cykl
(`writer.py` w linii 31 importuje `WrittenRelationTables` z
`written_relation_tables` na poziomie modułu — każda kolejność bezpośredniego
importu kończy się `ImportError: cannot import name 'WrittenRelationTables'
from partially initialized module ...`), więc zgodnie z punktem wyżej
pozostawiono lokalny import
`from polmorfex.pipeline.relation_tables.writer import RelationTablesWriter`
z `# noqa: PLC0415` w `WrittenRelationTables.write`, a komentarz nad nim już
wskazuje `writer.py` jako moduł tworzący cykl. Bramki: `ruff check`,
`ruff format`, `mypy --strict src tests`, `pytest` (534 testy) — bez błędów.

### REF-236 — usunąć `noqa: PLC0415` z `partitioned_relations.py`

- [x] Usunąć 1 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/relation_partition/partitioned_relations.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: przeniesienie importu na poziom modułu powoduje cykl
(`functions.py` importuje `PartitionedRelations` z
`partitioned_relations` na poziomie modułu i używa go w czasie wykonywania —
obie kolejności bezpośredniego importu kończą się `ImportError: cannot import
name 'partition_derivations' from partially initialized module ...`), więc
zgodnie z punktem wyżej pozostawiono lokalny import
`from polmorfex.pipeline.relation_partition.functions import ...` (7 funkcji)
z `# noqa: PLC0415` w `PartitionedRelations.build`, a komentarz nad nim
wskazuje teraz `polmorfex.pipeline.relation_partition.functions` jako moduł
tworzący cykl. Bramki: `ruff check`, `ruff format`, `mypy --strict src
tests`, `pytest` (534 testy) — bez błędów.

### REF-237 — usunąć `noqa: PLC0415` z `morphology_data.py`

- [x] Usunąć 3 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/compound_detection/morphology_data.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: przeniesienie importów na poziom modułu powoduje cykl
(`functions.py` importuje `MorphologyData` z `morphology_data` na poziomie
modułu — bezpośredni import kończy się `ImportError: cannot import name
'load_relation_parents' from partially initialized module ...`), więc
zgodnie z punktem wyżej pozostawiono 3 lokalne importy
`from polmorfex.pipeline.compound_detection.functions import ...`
(`load_relation_parents`, `o_combining_stems`, `read_prefix_suffix_splits`,
`read_splits`, `process_word_for_compounds`) z `# noqa: PLC0415` w
`MorphologyData.load`, `_load_splits` i `scan_words`, a komentarze nad nimi
wskazują teraz `polmorfex.pipeline.compound_detection.functions` jako moduł
tworzący cykl. Bramki: `ruff check`, `ruff format`, `mypy --strict src
tests`, `pytest` (534 testy) — bez błędów.

### REF-238 — usunąć `noqa: PLC0415` z `inflection_inputs.py`

- [x] Usunąć 1 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/inflectional_segmentation/inflection_inputs.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
  - Wykonane (2026-12-23): przeniesienie importu na poziom modułu
    powoduje import cykliczny (`functions.py` importuje `InflectionInputs`
    z tego modułu na poziomie modułu), więc zgodnie z zapasową ścieżką
    zadania pozostawiono ten jeden import lokalny z `noqa: PLC0415`
    (`group_paradigms`, `load_active_deriv_words`, `load_identity_forms`,
    `load_tagged_pairs_with_meta`) i doprecyzowano komentarz nad nim, że
    cykl tworzy `functions.py`. Bramki: ruff, mypy --strict, pytest
    (534 passed).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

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

### REF-240 — usunąć `noqa: PLC0415` z `annotation.py`

- [x] Usunąć 2 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/manual_segmentations/annotation.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
  - Wykonane (2026-12-23): przeniesienie importów na poziom modułu
    powoduje import cykliczny (`functions.py` importuje `Annotation`
    z tego modułu na poziomie modułu, linia 13; import kończy się
    `ImportError` z częściowo zainicjalizowanego modułu), więc zgodnie
    z regułami zadania cykl nie jest obchodzony: pozostawiono 2 lokalne
    importy z `noqa: PLC0415` (w `from_row`: `intervals`, `partition`;
    w `as_row`: `format_spans`, wszystkie z
    `polmorfex.pipeline.manual_segmentations.functions`) i
    doprecyzowano komentarz nad każdym, że cykl tworzy `functions.py`.
    Bramki: ruff, mypy --strict, pytest (534 passed).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-241 — usunąć `noqa: PLC0415` z `parquet_export.py`

- [x] Usunąć 1 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/raw_sources/parquet_export.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-242 — usunąć `noqa: PLC0415` z `record.py`

- [x] Usunąć 1 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/word_extraction/record.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
  - Wykonane (2026-12-23): przeniesienie importu na poziom modułu
    powoduje import cykliczny (`raw_records.py` w linii 81 importuje
    `Record` z tego modułu na poziomie modułu, a bezpośredni import
    kończy się `ImportError` z częściowo zainicjalizowanego modułu),
    więc zgodnie z regułami zadania cykl nie jest obchodzony:
    pozostawiono 1 lokalny import `read_raw_records` z
    `noqa: PLC0415` (używany w czasie wykonania w `Record.read`, więc
    nie może trafić do `if TYPE_CHECKING:`) i doprecyzowano komentarz
    nad nim, że cykl tworzy `raw_records.py`. Bramki: ruff, mypy
    --strict, pytest (534 passed).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-243 — usunąć `noqa: PLC0415` z `dataclasses.py`

- [x] Usunąć 1 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/pipeline/singleton_lists/dataclasses.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
  - Wykonane (2026-12-23): przeniesienie importu `cell_has_value` na
    poziom modułu powoduje import cykliczny (`functions.py` w linii 40
    importuje `TableSplit` z tego modułu na poziomie modułu, a
    bezpośredni import kończy się `ImportError` z częściowo
    zainicjalizowanego modułu), więc zgodnie z regułami zadania cykl nie
    jest obchodzony: pozostawiono 1 lokalny import `cell_has_value` z
    `noqa: PLC0415` (używany w czasie wykonania w `TableSplit.matches`,
    więc nie może trafić do `if TYPE_CHECKING:`) i doprecyzowano
    komentarz nad nim, że cykl tworzy `functions.py`. Bramki: ruff,
    mypy --strict, pytest (534 passed).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-244 — usunąć `noqa: PLC0415` z `source_manifest.py`

- [x] Usunąć 1 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/sources/source_manifest.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: przeniesienie importów na poziom modułu powoduje cykl
(`manifest.py` importuje `SourceManifest` z `source_manifest` na poziomie
modułu — każda kolejność bezpośredniego importu kończy się `ImportError:
cannot import name 'parse_file_entry' from partially initialized module
...`), więc zgodnie z punktem wyżej pozostawiono lokalny import
`parse_file_entry, require_str` z `polmorfex.sources.manifest` z
`# noqa: PLC0415` w `SourceManifest.load`, a komentarz nad nim wskazuje
moduł tworzący cykl. Bramki: `ruff check`, `ruff format`, `mypy --strict
src tests`, `pytest` (534 testy) — bez błędów.

### REF-245 — usunąć `noqa: PLC0415` z `source_file.py`

- [x] Usunąć 3 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/sources/source_file.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-246 — usunąć `noqa: PLC0415` z `functions.py`

- [x] Usunąć 2 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `src/polmorfex/source_modules/ccpl/table/functions.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: przeniesienie importów na poziom modułu powoduje cykl
(`tokens.py` importuje `check` z `functions.py` na poziomie modułu — każda
kolejność bezpośredniego importu kończy się `ImportError: cannot import
name 'check' from partially initialized module ...`, zweryfikowane
empirycznie), więc zgodnie z punktem wyżej pozostawiono lokalne importy
`split_token` (w `recover_token`) oraz `blank, split_token` (w
`split_record`) z `polmorfex.source_modules.ccpl.table.tokens` z `# noqa:
PLC0415`, a komentarze nad nimi wskazują moduł tworzący cykl. Bramki:
`ruff check`, `ruff format`, `mypy --strict src tests`, `pytest` (534
testy) — bez błędów.

### REF-247 — usunąć `noqa: PLC0415` z `test_core.py`

- [x] Usunąć 2 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `tests/test_core.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: przeniesiono oba importy z funkcji
`test_streamed_sha256_matches_disk_bytes` na poziom modułu
(`RUN_MANIFEST_FILENAME, manifest_sha256` do istniejącego bloku
`polmorfex.core.io` oraz `compute_sha256` z `polmorfex.sources`) — bez
cyklu importów, bez `noqa`. Bramki: `ruff check`, `ruff format`, `mypy
--strict src tests`, `pytest` (534 testy) — bez błędów.

### REF-248 — usunąć `noqa: PLC0415` z `test_words.py`

- [x] Usunąć 3 komentarz(e) `# noqa: PLC0415` (import wewnątrz
  funkcji) z `tests/test_words.py`: przenieść te importy na poziom modułu (typy używane
  tylko w adnotacjach — do bloku `if TYPE_CHECKING:`).
- Jeśli przeniesienie powoduje import cykliczny (sprawdzić
  `uv run python -c "import polmorfex"` i `pytest`), NIE obchodzić cyklu
  hackami: zostawić ten jeden import lokalny z `noqa` i dopisać w
  komentarzu nad nim, który moduł tworzy cykl; w opisie commita wymienić
  pozostawione importy.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: przeniesiono trzy importy z funkcji
`test_lemma_index_roundtrip_and_fallback` na poziom modułu (`load_lemma_masks,
read_lemma_homonyms, write_lemma_index` do istniejącego bloku `polmorfex.core.io`
oraz `LEMMA_INDEX_FILENAME, WORDS_FILENAME` z `polmorfex.core.paths` i
`SourceFlag` z `polmorfex.core.source_flags`) — bez cyklu importów, bez
`noqa`. Bramki: `ruff check`, `ruff format`, `mypy --strict src tests`,
`pytest` (534 testy) — bez błędów.

### REF-249 — zastąpić liczby magiczne stałymi (PLR2004) w czterech miejscach

- [x] Usunąć `# noqa: PLR2004` z: `src/polmorfex/core/filters/functions.py`
  (próg liczby liter), `src/polmorfex/readers/lexical/kaikki_rich/functions.py`
  (długość pary), `src/polmorfex/readers/lexical/functions.py` (minimalna
  liczba numerowanych części) i `tests/test_stage_boundaries.py`
  (oczekiwana liczba). Każdą liczbę zastąpić nazwaną stałą z komentarzem
  (w module albo w najbliższym `constants.py`, a w teście — stałą w pliku
  testu).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.
  Wykonane 2026-12-21: stałe `LEET_MIN_LETTERS` (`core/filters/constants.py`), `KAIKKI_LINK_PARTS` i `KAIKKI_MIN_ETY_PARTS` (`readers/lexical/constants.py`) oraz `EXPECTED_LEMMA_GAPS` (`tests/test_stage_boundaries.py`); ruff, mypy i pytest bez błędów.

### REF-250 — `FBT001`: parametry logiczne tylko nazwane

- [x] Usunąć `# noqa: FBT001` z `src/polmorfex/core/io/sampled_tsv_writer.py`
  (parametr `sampled`) i `tests/test_golden.py` (parametr `compressed`):
  uczynić parametr logiczny tylko nazwanym (`*,`) i poprawić wszystkie
  wywołania. W teście `parametrize` nie zmienia się — sprawdzić, że
  nazwy w `parametrize` pasują.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.
  Wykonane 2026-12-23: `sampled` w `_emit` i `compressed` w
  `test_stage_outputs_match_golden_hashes` tylko nazwane, dwa wywołania
  `_emit` poprawione; ruff, mypy i pytest (534 testy) bez błędów.

### REF-251 — `ANN401` w `nested_columns.py` i `type: ignore` w tym module

- [x] W `src/polmorfex/pipeline/nested_columns.py` zastąpić `Any` w
  sygnaturach `unwrapped`, `arrow_type`, `decoder_for`, `from_arrow`
  dokładniejszym typem (`object`, `type | GenericAlias`, alias typu
  `TypeSpec`), usuwając 4 `# noqa: ANN401` oraz 4 `# type: ignore[...]` w
  tym pliku (linie ok. 62, 66, 82, 94) przez zawężanie typów
  (`isinstance`, `cast` z komentarzem, `TypeGuard`). Nie zmieniać
  zachowania — wyniki muszą być identyczne.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-252 — `ANN401` w `load_yaml` (`core/io/functions.py`)

- [x] Usunąć `# noqa: ANN401` z `load_yaml` w
  `src/polmorfex/core/io/functions.py`: zwracać `object` albo alias
  `YamlValue` (rekurencyjny alias `type` dla dict/list/skalarów) i
  poprawić wywołujących (mypy wskaże miejsca).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-253 — `PLR0913`: obiekt parametrów dla `merge_polish_wfn`

- [x] Usunąć `# noqa: PLR0913` z `merge_polish_wfn` w
  `src/polmorfex/pipeline/polish_wfn/functions.py`: pogrupować związane
  parametry w `@dataclass(frozen=True, slots=True)` (nowy moduł w pakiecie
  `polish_wfn`, np. `merge_inputs.py`, zgodnie z zasadą jedna klasa — jeden
  moduł) i poprawić wywołania w kodzie i testach.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.
  Wykonane 2026-12-23: wszystkie parametry zebrane w `MergeInputs`
  (nowy `merge_inputs.py`), poprawione dwa wywołania w
  `word_relations/functions.py` i test; ruff, mypy i pytest (534 testy)
  bez błędów.

### REF-254 — `PLR0913`/`PLR0917`: obiekt parametrów dla `collect_senses` (plWordNet)

- [x] Usunąć `# noqa: PLR0913,PLR0917` z `collect_senses` w
  `src/polmorfex/source_modules/plwordnet/normalizer.py`: pogrupować
  parametry w `@dataclass(frozen=True, slots=True)` (osobny moduł w
  pakiecie `plwordnet`) i poprawić wywołania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-255 — zastąpić `assert` w kodzie produkcyjnym (`S101`) jawnymi sprawdzeniami

- [x] Usunąć `# noqa: S101` z `src/polmorfex/pipeline/words/merged_words.py`,
  `src/polmorfex/pipeline/word_extraction/word_table.py` i
  `src/polmorfex/readers/lexical/source_input/source_input.py`: zamienić
  `assert ...` używane do zawężania typu na jawne `if ... : raise
  RuntimeError(...)` z komunikatem (albo na zawężenie przez strukturę
  kodu), bez zmiany zachowania w ścieżce poprawnej.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

### REF-256 — `TC001` w `readers/base/entry.py` i `type: ignore` w testach

- [x] Usunąć `# noqa: TC001` z `src/polmorfex/readers/base/entry.py`
  (przenieść import do `if TYPE_CHECKING:` albo uzasadnić w komentarzu,
  jeśli typ jest potrzebny w czasie wykonania dla `dataclass`) oraz dwa
  `# type: ignore[operator]` w `tests/test_stage_boundaries.py` (linia ok.
  83) i `tests/test_helpers.py` (linia ok. 364) przez zawężenie typu w
  teście (`assert isinstance(...)`/`cast`).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

- Wykonanie: dwa `type: ignore[operator]` usunięte w testach (`Callable`, `isinstance`). `noqa: TC001` w `entry.py` **zostaje**: import `Inflection`/`RelationKey` musi być dostępny w czasie wykonania (`get_type_hints(Entry)`, `Entry.__annotations__` w `test_nested_columns.py`); przeniesienie pod `TYPE_CHECKING` psuje `from_arrow` (próba agenta, wycofana).

### REF-257 — zmienić prywatną nazwę `_WIKTIONARY_PLACEHOLDER_COLS` na publiczną

- [x] Stała `_WIKTIONARY_PLACEHOLDER_COLS` jest importowana między
  modułami (m.in. przez pakiety `wiktionary_prefixes` i
  `wiktionary_suffixes`). Zmienić nazwę na `WIKTIONARY_PLACEHOLDER_COLS`
  we wszystkich miejscach (definicja, importy, testy, dokumentacja).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q`. Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać nowych `noqa`.

Wykonano 2026-12-23: zmieniono nazwę na `WIKTIONARY_PLACEHOLDER_COLS`
w definicji (`pipeline/text_cleanup.py`) oraz w importach i użyciach w
pakietach `wiktionary_prefixes` i `wiktionary_suffixes` (ruff
przeorganizował kolejność importów); brak innych wystąpień w testach
i dokumentacji. Bramki: `ruff check`, `ruff format`, `mypy --strict src
tests`, `pytest` (534 testy) — bez błędów.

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

### REF-261 — wspólna baza dla `PlWordNetSynsetWriter` i `PlWordNetEntryWriter`

- [x] W `src/polmorfex/pipeline/plwordnet_cleanup.py` obie klasy
  (`PlWordNetSynsetWriter`, `PlWordNetEntryWriter`) mają wspólne pola
  `root`, `directory`, `rel_types`, `public`, `rel_writer`, `ex_writer`,
  `_seen_types` i prawdopodobnie podobne metody zamykania/zapisu relacji i
  przykładów. Wydzielić klasę bazową `PlWordNetWriterBase` (osobny moduł w
  pakiecie, np. `src/polmorfex/pipeline/plwordnet_writer_base.py`) z polami
  i wspólnymi metodami; klasy dziedziczą po niej. Pola z wartościami
  domyślnymi muszą przejść w kolejności zgodnej z `dataclass` (użyć
  `kw_only=True` w bazie, jeśli potrzeba). Nie zmieniać plików wynikowych —
  `tests/test_golden.py` i testy plWordNet muszą przejść bez zmian.
  - Wykonane (2026-12-23): `PlWordNetWriterBase` w nowym
    `src/polmorfex/pipeline/plwordnet_writer_base.py` z polami `root`,
    `directory`, `rel_types`, `public`, `rel_writer`, `ex_writer`,
    `_seen_types` oraz methodą `_file_meta` (wspólna budowa metadanych
    SUMMARY plików towarzyszących); obie klasy dziedziczą po bazie i
    zachowują nazwy pól oraz wartości domyślne. `write_row`/`summary`
    pozostały w podklasach (różnią się polami i nazwami tabeli
    specyficznymi dla klasy). Bramki:
    ruff, mypy --strict, pytest (534 passed).
- Przed zmianą porównać metody obu klas (`grep -n "def " ...`) i do bazy
  przenieść tylko te, które są identyczne lub różnią się nazwą tabeli.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Zachować nazwy pól i wartości domyślne; jedna klasa — jeden moduł.

Zadania z audytu A3 (powtórzenia kodu, 2026-12-23). Dwa skrypty AST/okienkowe (hash znormalizowanych ciał funkcji od 3 linii, okna 6–8 linii w `src` i `tests`) wykazały niewiele powtórzeń po wcześniejszych refaktoryzacjach; poniżej wszystkie, które mają sens usunąć. Pominięte celowo: listy importów w `__init__.py` (fałszywe trafienia), trójwierszowe właściwości `active` w klasach czyszczących (różne dokumenty i stan, abstrakcja byłaby sztuczna), `__len__` w dwóch klasach rejestru, protokoły w `runner/protocols.py`.

### REF-262 — jedna funkcja `json_text` zamiast czterech kopii

- [x] Identyczne ciało `json.dumps(value, ensure_ascii=False,
  separators=(",", ":"))` jest w czterech miejscach:
  `pipeline/lifted_tables/functions.py`, `pipeline/singleton_lists/functions.py`,
  `pipeline/word_extraction/cells.py`, `source_modules/ccpl/table/functions.py`
  (piąta, `core/io/sampled_jsonl_writer.py`, ma dodatkowo `default=str` i
  `allow_nan=False` — zostaje bez zmian).
- Zostawić jedną definicję w `src/polmorfex/core/io/json_text.py` (nowy
  moduł, jedna funkcja `json_text`), wyeksportować z `polmorfex.core.io`
  (jeśli `__init__` tak eksportuje inne funkcje) i usunąć trzy pozostałe
  kopie. Zaktualizować wszystkie importy (`grep -rn "json_text" src tests`),
  w tym re-eksporty w `pipeline/lifted_tables/__init__.py` i
  `pipeline/singleton_lists/__init__.py` (usunąć z `__all__`).
- Uwaga na cykle importów: moduł w `core` nie może importować z `pipeline`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Nie zmieniać zachowania: te same wyniki, te same nazwy publiczne tam, gdzie są importowane z zewnątrz (zaktualizować importy, nie dodawać aliasów „na zapas”).

### REF-263 — jedno `escape`/`unescape` w `core/io/escaping.py`

- [x] `pipeline/lifted_tables/functions.py` ma własne `escape` i `unescape`
  powielające `core/io/escaping.py` (`unescape` identyczne, `escape` ma
  inną implementację: `json.dumps(value, ensure_ascii=False)[1:-1]` kontra
  wyrażenie z `ESCAPE.search`).
- Najpierw dopisać test w `tests/test_escaping.py` (nowy plik), który dla
  zestawu łańcuchów (puste, cudzysłów, backslash, tab, nowa linia,
  znaki sterowne, polskie litery, emoji) sprawdza, że oba `escape` dają ten
  sam wynik i `unescape(escape(x)) == x`. Jeśli wyniki się różnią — zostawić
  oba, opisać różnicę w komentarzu i zakończyć na `unescape`.
- Jeśli identyczne: usunąć `escape` i `unescape` z `lifted_tables/functions.py`
  (i z `lifted_tables/__init__.py`, `__all__`), zaimportować z
  `polmorfex.core.io` w `lifted_tables/join.py` i innych miejscach.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Nie zmieniać zachowania: te same wyniki, te same nazwy publiczne tam, gdzie są importowane z zewnątrz (zaktualizować importy, nie dodawać aliasów „na zapas”).

### REF-264 — jedna funkcja `counts_with_prefix` zamiast `pick` i `counts_with_prefix`

- [x] `pipeline/manual_segmentations/functions.py::pick` i
  `pipeline/words/functions.py::counts_with_prefix` mają to samo ciało
  (słownik liczników z kluczami obciętymi o prefiks, posortowany).
  Zostawić jedną funkcję `counts_with_prefix` w nowym module
  `src/polmorfex/pipeline/counts_with_prefix.py` i użyć jej w obu miejscach
  (usunąć `pick` z `manual_segmentations/functions.py`, zaktualizować
  importy i testy; nie mylić z `pick` w `lifted_tables/spread.py`).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Nie zmieniać zachowania: te same wyniki, te same nazwy publiczne tam, gdzie są importowane z zewnątrz (zaktualizować importy, nie dodawać aliasów „na zapas”).

### REF-265 — `decode_form_lists` współdzielone przez `form_cleanup` i `form_headers`

- [x] Dekodowanie `forms.{form,source,tags}` (parsowanie trzech list
  JSON, kontrola typów `list` i równej długości, te same komunikaty błędów)
  jest w `pipeline/form_cleanup.py::_load_form_lists` i skopiowane na
  początku `pipeline/form_headers.py::extract_form_headers`.
- Zmienić `_load_form_lists` na publiczne `load_form_lists` (zostaje w
  `form_cleanup.py`, bo `form_headers.py` już stamtąd importuje) i użyć go
  w `extract_form_headers`: gdy zwraca `None` — zwrócić
  `dict(row), (), False` jak dotąd. Zaktualizować testy odwołujące się do
  starej nazwy (`grep -rn "_load_form_lists" src tests`).
- Aktualizacja 2026-12-23: wykonane — `_load_form_lists` przemianowane na
  publiczne `load_form_lists` w `form_cleanup.py`, `extract_form_headers`
  używa tej funkcji zamiast własnej kopii dekodowania; brak innych odwołań
  do starej nazwy. Bramki: ruff, mypy --strict, pytest — bez błędów,
  bez zmian zachowania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Nie zmieniać zachowania: te same wyniki, te same nazwy publiczne tam, gdzie są importowane z zewnątrz (zaktualizować importy, nie dodawać aliasów „na zapas”).

### REF-266 — jedna metoda `read` w `SourceInputReader` zamiast czterech kopii

- [x] Cztery czytniki mają identyczną metodę `read`
  (`return self.source_input.parse_with(self.parse_entries)`):
  `readers/lexical/tab_reader.py::TabReader`,
  `source_modules/morphynet/reader.py`, `source_modules/nkjp1m/reader.py`,
  `source_modules/unisegments_metamorphosis/reader.py`.
- Sprawdzić klasę bazową `SourceInputReader` (`grep -rn "class
  SourceInputReader" src`): jeśli deklaruje `parse_entries` (abstrakcyjnie
  lub jako kontrakt), zaimplementować w niej `read` jak wyżej i usunąć
  cztery kopie. Czytniki, które mają własne `read` (`KaikkiReader`,
  `WiktionaryAffixReader`), nadal je nadpisują (`@override`). Jeśli baza
  nie ma `parse_entries` — dodać jego deklarację jako metodę abstrakcyjną
  (`@abstractmethod`) tylko wtedy, gdy każda podklasa, która dziedziczy
  `read`, go implementuje; w przeciwnym razie zostawić zadanie z notatką.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków i nie dodawać `noqa`. Nie zmieniać zachowania: te same wyniki, te same nazwy publiczne tam, gdzie są importowane z zewnątrz (zaktualizować importy, nie dodawać aliasów „na zapas”).

- Wykonanie: `SourceInputReader` nie ma `parse_entries` (`KorbaReader` go nie ma), więc metoda `read` trafiła do nowej klasy pośredniej `ParsedEntriesReader` (`readers/lexical/parsed_entries_reader.py`) z abstrakcyjnym `parse_entries`; `TabReader`, `MorphyNetReader`, `Nkjp1mReader` i `UnisegmentsMetamorphosisReader` dziedziczą po niej i nie mają własnego `read`.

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

### REF-268 — A4-1: pomiar i spike — agregacje PyArrow zamiast `Counter` w etapie 04 (`morph_stats`)

- [x] Cel (bez nowej zależności): sprawdzić, czy `MorphCollector`
  (`pipeline/morph_stats/`) można zastąpić agregacją PyArrow
  (`list_flatten` + `Table.group_by`), co przy REF-156 dało 0,024 s
  wobec 1,158 s na 200 tys. słów.
- Wykonać wyłącznie spike: skrypt w `/tmp/opencode/` (poza repozytorium)
  porównujący liczniki obu metod na wyjściu etapu 03d/04 i zapisać wynik
  (zgodne/niezgodne, czasy) w `agents/wiki/audyt-gotowych-rozwiazan.md`.
  Jeśli zgodne — dopisać zadanie wdrożeniowe do `issues.md` jako REF
  z numerem kolejnym.
- Bramki: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać konfiguracji ruff/mypy/hooków i nie dodawać `noqa`.
- Wykonanie (ręcznie, 2026-12-23): liczniki PyArrow zgodne z tabelami 04 (prefiksy 226/226, sufiksy 369/369), ale bez zysku w czasie (12,4 s wobec 10,4 s pętli Pythona) i z większą pamięcią; zadania wdrożeniowego nie dopisano. Szczegóły: `agents/wiki/audyt-gotowych-rozwiazan.md`.

### REF-269 — A4-2: `import-linter` zamiast własnego `tests/test_import_graph.py`

- [x] Zależność: użytkownik zezwolił na jej dodanie (cel zadania). ``uv add --dev import-linter`` (zmiana `pyproject.toml` i `uv.lock` tylko w sekcjach zależności; nie ruszać `[tool.*]`).
- [x] Napisać `.importlinter` z kontraktami `layers` odzwierciedlającymi
  `docs/zaleznosci-importow.md` oraz `forbidden` (`polmorfex.core` nie
  importuje `polmorfex.pipeline`); kontrakty muszą przechodzić na obecnym
  kodzie (nie dopisywać wyjątków dla istniejących naruszeń bez opisu —
  jeśli naruszenia istnieją, opisać je w `issues.md` i objąć kontraktem tylko
  zgodne pary).
- [x] Usunąć `tests/test_import_graph.py` (162 linie), jeśli `lint-imports`
  go zastępuje (`docs/zaleznosci-importow.md` odwołuje się do
  `build_edges` — zaktualizować dokument), dodać lokalny hook `lint-imports`
  do `.pre-commit-config.yaml`.
- Bramki: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`), `uv lock --check`. Nie zmieniać konfiguracji ruff/mypy ani nie luzować hooków (nowy hook wolno dodać), nie dodawać `noqa`, `type: ignore` ani `ignore_missing_imports`; dla bibliotek bez adnotacji dodać pakiet `types-*`.
- Wykonanie: kontrakty `layers` (cli > pipeline > readers > core) i
  `forbidden` (core ↛ pipeline) w `.importlinter`; warstwy `sources` i
  `source_modules` poza kontraktem (7 krawędzi `core` → `sources`, import
  TYPE_CHECKING `pipeline` → `source_modules`).

### REF-270 — A4-3: `hypothesis` dla funkcji czystych

- [x] Zależność: użytkownik zezwolił na jej dodanie (cel zadania). ``uv add --dev hypothesis`` (zmiana `pyproject.toml` i `uv.lock` tylko w sekcjach zależności; nie ruszać `[tool.*]`).
- [x] Dodać testy własności: `unescape(escape(x)) == x` dla dowolnego
  tekstu (`core/io/escaping.py`), idempotencja `canonical_word`,
  `json_text` zwraca poprawny JSON dla wartości JSON (round-trip przez
  `json.loads`). Nowy plik `tests/test_properties.py`; testy muszą być
  deterministyczne w CI (`@settings(derandomize=True)` albo stały seed).
- Bramki: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`), `uv lock --check`. Nie zmieniać konfiguracji ruff/mypy ani nie luzować hooków (nowy hook wolno dodać), nie dodawać `noqa`, `type: ignore` ani `ignore_missing_imports`; dla bibliotek bez adnotacji dodać pakiet `types-*`.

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

### REF-272 — A4-5: `msgspec` do walidacji manifestów `SOURCE.yaml`

- [x] Zależność: użytkownik zezwolił na jej dodanie (cel zadania). ``uv add msgspec`` (zmiana `pyproject.toml` i `uv.lock` tylko w sekcjach zależności; nie ruszać `[tool.*]`).
- [x] Zastąpić ręczną walidację manifestów (`sources/manifest.py`,
  `source_manifest.py`, `source_file.py`: ok. 450 linii `require_str`
  itp.) strukturami `msgspec.Struct` (`msgspec.convert` na słowniku z
  PyYAML, `strict`), zachować nazwy i treść błędów używanych w testach
  (`SourceError`); wygenerować JSON Schema manifestu
  (`msgspec.json.schema`) do `docs/source-manifest.schema.json`.
- Bramki: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run pytest -q` (w tym `tests/test_golden.py`), `uv lock --check`. Nie zmieniać konfiguracji ruff/mypy ani nie luzować hooków (nowy hook wolno dodać), nie dodawać `noqa`, `type: ignore` ani `ignore_missing_imports`; dla bibliotek bez adnotacji dodać pakiet `types-*`.
- Wykonanie (ręcznie): `sources/manifest_schema.py` (`ManifestSchema`, `FileSchema`, `StatsSchema`, `LicenseSchema`; reguły między polami w `__post_init__`), `SourceFile.from_schema`, `SourceManifest.load` przez `msgspec.convert(strict=True)`; usunięto `require_str`, `parse_checksums`, `parse_file_entry`, `_parse_optional_metadata` oraz dwa `noqa: PLC0415` (cykl importów zniknął); `StorageMode` przeniesiono do `manifest_schema.py` (`types.py` usunięty). Wynik dla wszystkich 17 manifestów w `data/sources` identyczny ze starym kodem (porównanie `repr`). Schemat: `docs/source-manifest.schema.json` + test synchronizacji. Walidacja jest teraz ścisła (np. `bytes: true` odrzucone), wcześniej nieprawidłowe `columns`/`stats` były po cichu ignorowane.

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

- [ ] `PyDefaultArgument` (4): `pipeline/inflected_cleanup.py` l. 127, 130, 142 i `pipeline/form_headers.py` l. 159 mają jako wartość domyślną słownik-stałą (`POS_HEAD_ARGS2_DEFAULTS`, `HEAD_ARGS2_OVERRIDES`, `VERB_ASPECT_TABLE_TAGS`). Zamienić stałe na niemutowalne (`types.MappingProxyType`, krotki) przy definicji w `constants.py` albo użyć wzorca `None` + wartość wewnątrz.
- [ ] `PyArgumentEqualDefault` (28): usunąć jawnie podane argumenty równe wartościom domyślnym w `core/io/functions.py` (5), `readers/base/files.py` (3), `core/sampling.py` (2), `core/io/sampled_line_writer.py` (2), `sources/local_fetchers/http.py` (2), `source_modules/korba/parsers.py` (2), `pipeline/raw_sources/xml_export.py` (2) oraz po jednym w: `etymology_cleanup.py`, `plwordnet/reader.py`, `bucket_spill.py`, `run_manifest/functions.py`, `inflectional_segmentation/processing_context.py`, `typed_segments/typed_segments_writer.py`, `typed_segments/functions.py`, `obserwatorium_uw/fetcher.py`, `tests/test_local_fetchers.py`, `tests/test_run_manifest.py`. Zachować argument, jeśli jawna wartość dokumentuje intencję (np. `strict=False` w `batched`) — wtedy pominąć i nie zmieniać.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-284 — A5-10: drobne czyszczenie (metody statyczne, nieużywane parametry, nawiasy, redeklaracje)

- [ ] `PyMethodMayBeStatic` (5): `table_writers.py` `_split_deferral` (l. ok. 595) i `_dict_key` (l. ok. 1475), `related_cleanup.py` `_row_sense_index` (l. ok. 284), `relation_tables/writer.py` `queued_inflections` (l. ok. 120) i `conflict_file` (l. ok. 148): jeśli metoda nie używa `self` i nie jest przesłaniana — `@staticmethod` (lub funkcja modułu); jeśli nadpisują ją podklasy lub jest częścią interfejsu — pominąć.
- [ ] `PyUnusedParameter` (2): `tests/test_sources.py` l. 312 (`url`) i 334 (`request`) — usunąć parametr lub zmienić nazwę na `_url`/`_request`, jeśli podpis narzuca wywołujący.
- [ ] `PyRedeclaration` (1): `tests/test_helpers.py` l. ok. 668 — `SOURCES_DIR` zdefiniowane dwukrotnie; usunąć pierwszą definicję.
- [ ] `PyRedundantParentheses` (7): `parsed_parquet/reading.py` l. 74, `table_writers.py` l. 1480–1481, `relation_partition/partitioned_relations.py` l. 109, `readers/lexical/functions.py` l. 98, `morph_inventory/upstream_context.py` l. 158, `sense_id.py` l. 226 — usunąć zbędne nawiasy, o ile `ruff format` tego nie cofa.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-285 — A5-11: ujednolicenie nazw (zasłanianie) i dokumentacja funkcji zagnieżdżonych

- [ ] `PyShadowingNames` (41, w tym 32 w `tests/test_helpers.py`): zmienić nazwy parametrów/zmiennych lokalnych, które przesłaniają nazwy z zakresu zewnętrznego (np. `row`, `record`, `sources`, `manifest`); w `src/`: `etymology_cleanup.py` (`node`), `manual_segmentations/functions.py` (`item`), `core/io/utils.py` (`roots`), `obserwatorium_uw/fetcher.py` (`batch`, `msg`), `morph_inventory/upstream_context.py`, `compound_detection/chain_config.py`. Nazwy fixture'ów pytest zachować (pytest wstrzykuje po nazwie) — wtedy przemianować zmienną wewnętrzną, nie parametr.
- [ ] `PyMissingOrEmptyDocstring` (31): dodać jednozdaniowe docstringi (po angielsku, ≤ 72 znaki w linii) do zagnieżdżonych funkcji i metod bez opisu: `nested_columns.py` (3), `core/io/decorators.py` (2), `etymology_cleanup.py`, `source_words/reshape.py`, `inflectional_segmentation/output_tables.py`, `obserwatorium_uw/fetcher.py`, `core/io/functions.py`, `core/io/sampled_tsv_writer.py`, `readers/base/functions.py`, `compound_detection/chain_config.py` oraz testy (`test_local_fetchers.py` 4, `test_sources.py` 4, `test_run_manifest.py` 2, `test_helpers.py` 2, `test_base_lemmas_and_relations.py` 2, `test_singleton_lists.py` 2, `test_ccpl_cleanup.py`, `test_words.py`). Nie dodawać docstringów do metod z `@override` (dziedziczą opis).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-286 — A5-12: konwersja `str()` na typie `object` i wyrażenia regularne

- [ ] `PyStringConversionWithoutDunderMethod` (15): `str(x)` na wartości typu `object` w `related_cleanup.py` (4), `ccpl_cleanup.py` (3), `parsed_sources/functions.py` (2), `lifted_tables/functions.py`, `sources/source_file.py`, `words/merged_words.py`, `text_cleanup.py`, `sample_words.py`, `form_cleanup.py`. Zawęzić typ (np. `str | int`) albo użyć `isinstance` — tak, by `str()` dostawało typ ze znaczącą reprezentacją.
- [ ] `RegExpEscapedMetaCharacter` (21): zbędne ucieczki wewnątrz klas znaków (`[\.]` → `[.]`) m.in. w `core/filters/constants.py` (l. 6, 7, 15, 18), `readers/base/constants.py` l. 44, `readers/lexical/constants.py` l. 110, `readers/base/functions.py` l. 58, `readers/texts/constants.py` l. 6, `pipeline/pl_cleanup.py` l. 38, 40, `etymology_cleanup.py` l. 92; `RegExpUnnecessaryNonCapturingGroup` (1): `core/filters/constants.py` l. 15 `(?:missing_value)`. Zmieniać tylko tam, gdzie wyrażenie zachowuje to samo dopasowanie — dla każdego dopisać test z kilkoma przykładami przed zmianą.
- [ ] `RegExpAnonymousGroup` (34): pominąć — grupy numerowane są używane po indeksie; zmiana na nazwane to osobne, opcjonalne zadanie.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-287 — A5-13: literówki i gramatyka z `Grazie` oraz adresy `http://`

- [ ] `GrazieInspection` (24): przejrzeć wszystkie (np. brakujący rodzajnik w `core/source_flags/functions.py` l. 34, podwójna kropka w `pipeline/benchmark/functions.py` l. 81, `morph_inventory_result.py` l. 56, niesparowany apostrof w `inflectional_segmentation/__init__.py` l. 40, możliwa literówka w `tests/test_stage_contracts.py` l. 39) i poprawić tylko rzeczywiste błędy w komentarzach/docstringach. Uwagi o wielkich literach w nazwach typów plików („File types are usually capitalized”) pominąć.
- [ ] `HttpUrlsUsage` (14): adresy `http://` w `data/sources/lexical/{ccpl,nkjp1m,unisegments_metamorphosis}/SOURCE.yaml` (l. 6, 7, 21, 23), `readers/lexical/constants.py` l. 121, `pipeline/lifted_tables/constants.py` l. 21, `pipeline/inflectional_segmentation/__init__.py` l. 37 oraz testy. Dla adresów źródeł sprawdzić `curl -sI https://…` (przekierowanie 2xx/3xx); jeśli HTTPS działa — zamienić; jeśli nie — zostawić i dopisać komentarz. Przestrzenie nazw XML (np. `http://www.tei-c.org/ns/1.0`) to identyfikatory, nie adresy — nie zmieniać. Jeśli adres wchodzi do `sha256` lub `SOURCE.yaml` weryfikowanej sumy — nie zmieniać bez ponownej weryfikacji pliku.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-288 — A5-14: przegląd ostrzeżeń typów IDE (krokami a, b, c)

- [ ] `PyTypeChecker` (49), `PyUnresolvedReferences` (49), `PyCallingNonCallable` (2), `PyArgumentList` (5), `PyDataclass` (5). Wstępny przegląd próbek (`polish_wfn/functions.py` l. 165–169, `form_headers.py` l. 85–88, `table_writers.py` l. 2381, `parsed_sources/functions.py` l. 100, `runner/stage_tasks.py` l. 105–191 `functools.partial` wobec `StageTask`, `manual_segmentations/annotation.py` l. 100–112, `run_manifest/functions.py` l. 79, `core/io/utils.py`): to w większości zawężanie typów (walrus, `partial`, wartownik `None`) niewidoczne dla IDE, przy zielonym `mypy --strict`.
- [ ] Zadanie dzielone na kroki, bo wpisów jest ok. 110: `REF-288a` (`PyUnresolvedReferences`), `REF-288b` (`PyTypeChecker`), `REF-288c` (reszta, kończy zadanie). Listy wpisów: `agents/narzedzia/pycharm-inspect/ostrzezenia-*.txt` (wyciąg z `wyniki-bede9db.tar.gz`). Dla każdego wpisu: ocenić, czy to usterka (naprawić), czy ograniczenie IDE; jeśli kod da się prosto, bez zmiany zachowania, uczynić zrozumiałym dla IDE (zmienna lokalna po zawężeniu, jawna adnotacja, `isinstance` zamiast `cast`) — zrobić to; w przeciwnym razie nie zmieniać kodu i dopisać wpis do `agents/narzedzia/pycharm-inspect/falszywe-alarmy-typow.md` (plik:fragment — powód w jednym zdaniu). Prawdziwa usterka wymagająca większej zmiany: dopisać do wpisu notkę, orkiestrator założy osobne zadanie REF.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`, nie osłabiać typów (`Any`, `cast` tylko pod IDE); wynik działania programu nie może się zmienić.

### REF-289 — A5-15: bez aliasu `ET` dla `xml.etree.ElementTree` (`PyPep8Naming`, 12)

- [ ] Inspekcja zgłasza `import xml.etree.ElementTree as ET` / `from xml.etree import ElementTree as ET` jako „CamelCase variable imported as constant” w 12 plikach: `pipeline/types.py`, `pipeline/normalized_words/functions.py`, `pipeline/raw_sources/xml_export.py`, `readers/lexical/source_input/source_input.py`, `source_modules/plwordnet/{sense_params,normalizer,functions}.py`, `source_modules/ccpl/functions.py`, `source_modules/ccpl/table/functions.py`, `source_modules/korba/{parsers,adapter}.py` (po REF-271 niektóre mają już tylko import do adnotacji).
- [ ] Zamienić na importy nazw: `from xml.etree.ElementTree import Element, ParseError, SubElement, TreeBuilder, Comment` (tylko używane), a odwołania `ET.Element` → `Element` itd. Importy używane wyłącznie w adnotacjach zostawić pod `TYPE_CHECKING`. Parsowanie nadal przez `defusedxml` (REF-271). Uwaga: w `xml_export.py` istnieje alias `DefusedET` — nazwa jest już zgodna z regułą.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-290 — A5-16: `_fields` bez dostępu do składowej chronionej (`PyProtectedMember`, 3)

- [ ] `pipeline/nested_columns.py` l. ok. 67 (`kind._fields`), 81 i 109 (`record._fields`) używają pola krotki nazwanej. Wszędzie obok jest już `hints = get_type_hints(...)`, a `get_type_hints` zachowuje kolejność deklaracji pól — zastąpić `X._fields` przez `tuple(hints)` (lub przez publiczny helper `record_fields(kind)` w tym samym module, jeśli użyć trzeba w kilku miejscach).
- [ ] Test: istniejące `tests/test_nested_columns.py` (w tym round-trip Arrow) musi przejść bez zmian oczekiwań; kolejność kolumn struktury nie może się zmienić.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-291 — A5-17: grupy numerowane w wyrażeniach regularnych (`RegExpAnonymousGroup`, 34)

- [ ] Miejsca: `source_modules/ccpl/functions.py` l. 30; `pipeline/etymology_cleanup.py` l. 89 (2); `source_modules/ccpl/table/constants.py` l. 36; `pipeline/pl_cleanup.py` l. 38 (2) i 40; `sources/manifest_update.py` l. 10–11 (5); `source_modules/obserwatorium_uw/fetcher.py` l. 40 (2) oraz pozostałe z `RegExpAnonymousGroup.json` (lista w `agents/narzedzia/pycharm-inspect/wyniki-bede9db.tar.gz`).
- [ ] Dla każdego wyrażenia: jeśli grupa nigdy nie jest odczytywana (`group(n)`, `groups()`, `\\1`, `sub` z `\\1`) — zamienić na niezapamiętującą `(?:...)`; jeśli jest odczytywana — nadać nazwę `(?P<nazwa>...)` i zmienić odczyt na `group("nazwa")`. Przed zmianą dopisać test z 2–3 przykładami (dopasowanie i podstawienie), bo zmiana nie może zmienić wyniku dopasowania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-292 — A5-18: pisownia amerykańska w komentarzach i docstringach (`GrazieStyle`, 29)

- [ ] Projekt używa pisowni amerykańskiej (162 × `-iz-`, 10 × `license` wobec 4 × `licence`), a 29 miejsc ma wariant brytyjski: podwojone `-l-` (np. `labelling`, `modelling`: `readers/base/entry.py` l. 74, 159, `pipeline/singleton_lists/{functions,join,spread}.py`, `pipeline/lifted_tables/__init__.py` l. 21, `tests/test_singleton_lists.py` l. 1188), `-ise` (`inflectional_segmentation/dataclasses.py` l. 1, 12, `obserwatorium_uw/fetcher.py` l. 56, `sources/local_fetchers/http.py` l. 110, 141, `sources/sync.py` l. 1), `licence` (`sources/constants.py` l. 9, `raw_export.py` l. 21, `xml_export.py` l. 193, `tests/test_polish_wfn.py` l. 41, `tests/test_raw_sources.py` l. 68), `-yse` (`readers/base/entry.py` l. 28), `-our` (`tests/test_ccpl_cleanup.py` l. 281, `tests/test_ccpl_recovery.py` l. 14).
- [ ] Poprawiać WYŁĄCZNIE komentarze i docstringi. Nie zmieniać identyfikatorów, nazw kolumn, kluczy JSON/YAML, wartości tekstowych w danych ani tekstów wykorzystywanych w asercjach testów; nazwy kolumn/pól w rodzaju `licence` zostawić. `_typos.toml` l. 14 (słowo `licence` na liście wyjątków) — nie zmieniać. Dwa ostrzeżenia o długich zdaniach (`pipeline/sample_words.py` l. 9, `source_modules/ccpl/table/__init__.py` l. 16, ok. 40 słów) rozbić na dwa zdania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

### REF-293 — uprościć typ wyniku `apply_filters`

- [ ] Uprościć typ zwracany przez `apply_filters[K]` w
  `src/polmorfex/core/filters/functions.py`, obecnie
  `tuple[list[tuple[K, int]], list[RemovedRule[K]]]`.
- Rozważyć nazwany generyczny typ wyniku (np. `FilterResult[K]`
  z polami `kept` i `removed`) w osobnym module pakietu `filters/`.
  Wykorzystać istniejące `RemovedRule[K]` i zachować typowanie klucza
  oraz maski źródeł. Zaktualizować publiczny eksport i konsumenta
  `filter_inflections` w `pipeline/word_relations/functions.py`.
- Zachować kolejność zaakceptowanych elementów i reguł, puste listy
  dopasowań oraz możliwość przypisania elementu do kilku reguł naraz.
  Konsument nadal musi móc sortować dopasowania i dopisywać reguły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, w szczególności
  testy relacji, projekcji publicznej i golden.

### REF-294 — uprościć typ wyniku `write_removed_logs`

- [ ] Uprościć typ zwracany przez `write_removed_logs[K]` w
  `src/polmorfex/core/io/table_writers.py`, obecnie
  `tuple[dict[str, int], list[dict[str, object]]]`.
- Analogicznie do REF-293 rozważyć nazwany typ wyniku (np.
  `RemovedLogsResult` z polami `counts` i `summaries`) w osobnym
  module pakietu `core/io/`. Zaktualizować publiczny eksport oraz
  `build_word_relations` w `pipeline/word_relations/functions.py`,
  przekazujący liczniki do `RunSummary.from_run` i podsumowania do
  `write_relations_summary`.
- Zachować możliwość dopisania podsumowania `write_outside_log`,
  liczniki, kolejność i strukturę podsumowań YAML, pełne logi,
  publiczne próbki i usuwanie nieaktualnych plików TSV.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, w szczególności
  testy relacji, projekcji publicznej i golden.

### REF-295 — upublicznić prywatne funkcje w `core/io/functions.py`

- [ ] Zmienić nazwy prywatnych funkcji modułowych w
  `src/polmorfex/core/io/functions.py` na publiczne.
- Obecnie jedyną taką funkcją jest `_arrow_tsv_options`. Zmienić jej
  nazwę na `arrow_tsv_options` i zaktualizować oba wywołania w
  `read_tsv_batches_arrow` oraz `read_tsv_columns_arrow`, a także
  eksport w `core/io/__init__.py` i `__all__`.
- Zachować walidację nagłówka TSV, deduplikację nazw kolumn, ustawienia
  parsowania PyArrow i dotychczasowe komunikaty błędów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`.

### REF-296 — uprościć typ wyniku `source_columns`

- [ ] Uprościć typ zwracany przez `source_columns` w
  `src/polmorfex/core/io/functions.py`, obecnie
  `tuple[tuple[int, ...], tuple[tuple[int, int], ...]]`.
- Rozważyć nazwany typ wyniku (np. `SourceColumns` z polami
  `csv_indices` i `flags`) oraz nazwany typ pary indeksu i bitu
  źródła, zgodnie z konwencjami pakietu `core/io/`.
- Zaktualizować publiczny eksport i wszystkich trzech konsumentów:
  `read_source_masks`, `SampledTsvWriter.__init__` oraz
  `load_identity_forms` w `pipeline/inflectional_segmentation/`.
- Zachować kolejność indeksów i par, obsługę pustych zbiorów kolumn,
  rozpoznawanie `sources` i `*_sources` oraz kolumn flag źródeł
  w starszych tabelach. Zachować maski i publiczną projekcję danych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, w szczególności
  `test_core.py`, `test_helpers.py`, `test_public_projection.py`,
  `test_inflectional_segmentation.py` i `test_golden.py`.

### REF-297 — uprościć i poprawić typowanie dekoratora `atomic_stage`

- [ ] Uprościć typy zwracane przez `atomic_stage[O: StageOptions, R]`
  i jego wewnętrzną funkcję `decorate` w
  `src/polmorfex/core/io/decorators.py`:
  `Callable[[Callable[[O | None], R]], Callable[[O | None], R]]`
  oraz `Callable[[O | None], R]`.
- Ocena wykonana 2026-12-23 (Python 3.14.6, mypy 2.4.1): obecny
  `Callable[[O | None], R]` poprawnie zachowuje typ opcji i wyniku,
  lecz traci nazwę argumentu i jego wartość domyślną. Mypy odrzuca
  wywołania `stage()` oraz `stage(options=opts)`, mimo że `run` je
  obsługuje. Zwykły generyczny alias `Callable` skraca zapis, lecz
  zachowuje ten problem. `ParamSpec` nie jest potrzebny, ponieważ
  dekorator celowo obsługuje jedną określoną sygnaturę.
- Wybrana postać: generyczny protokół `StageCallable[O, R]` opisuje
  funkcję zwracaną przez dekorator, a alias `StageDecorator[O, R]`
  opisuje sam dekorator. Zachować dotychczasowy typ argumentu `build`
  (funkcja wejściowa nie musi mieć wartości domyślnej ani nazwy
  argumentu `options`, ponieważ `run` wywołuje ją pozycyjnie).

  ```python
  class StageCallable[O: StageOptions, R](Protocol):
      def __call__(self, options: O | None = None) -> R: ...


  type StageDecorator[O: StageOptions, R] = Callable[
      [Callable[[O | None], R]], StageCallable[O, R]
  ]
  ```

  `atomic_stage` zwraca `StageDecorator[O, R]`, a `decorate`
  zwraca `StageCallable[O, R]`. Umieścić deklaracje zgodnie z
  konwencjami `core/io/`, bez cyklicznego importu `StageOptions`.
- Prototyp dokładnie tej postaci sprawdzono na tymczasowej kopii
  `src` i `tests`: `mypy --strict` (433 pliki) oraz Ruff dla
  `decorators.py` przeszły. Osobna próba mypy potwierdziła inferencję
  wyniku `int`, akceptację `stage()`, `stage(opts)`, `stage(None)`
  i `stage(options=opts)` oraz odrzucenie `stage("wrong")`.
  Właściwa implementacja i testy wykonania pozostają do realizacji.
- Sprawdzić wszystkich dziesięciu dekorowanych punktów wejścia
  etapów 00a–04, wywołania z opcjami i bez nich oraz wariant `preserve`
  w `source_words`. Zachować `wraps`, blokady, atomową publikację,
  finalizator oraz relokację ścieżek wyniku.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_run_manifest.py`, `test_stage_boundaries.py` i `test_golden.py`.

### REF-298 — dodać `__all__` do wszystkich modułów `constants.py`

- [ ] Dodać lub uzupełnić `__all__` we wszystkich modułach
  `src/**/constants.py` (rekurencyjnie, również dla `source_modules/`).
  Każdy moduł ma jawnie eksportować wszystkie zdefiniowane w nim
  stałe, także stałe z adnotacją typu i nazwą zaczynającą się od `_`.
- Stan 2026-12-23: 33 moduły, z których tylko
  `pipeline/runner/constants.py` ma już `__all__` (`STAGES`, celowy
  reeksport). Pozostałe 32 wymagają dodania listy. Uwzględnić m.in.
  `_GROUP_FILES` w `pipeline/run_manifest/constants.py` i wszystkie
  dziesięć stałych `core/io/constants.py`, w tym `LEMMA_INDEX_SCHEMA`.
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
  `plwordnet` i uwzględnić ją w `load_public_manifest` na podstawie
  `manifest.source_id` oraz `manifest.license_spdx`. Rdzeń ma zachować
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
  - `functions.py` — `ensure_loaded` i współdzielony stan `_STATE`,
  - `source_registry.py` — klasa `SourceRegistry[T]`,
  - `source_set.py` — klasa `SourceSet`,
  - `__init__.py` — publiczne eksporty z powyższych modułów.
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

- [ ] Uprościć typ zwracany przez `write_morph_tables` w
  `src/polmorfex/pipeline/derivational_segmentation/functions.py`,
  obecnie `dict[str, dict[str, object]]`. Funkcja deleguje zapis do
  `SortContext.write_morph_tables`, który ma ten sam typ wyniku.
- Rozważyć nazwany typ podsumowań (np. `MorphTableSummaries`) zgodny
  z `DeferredSummaries` z tego samego pakietu. Standardowy przebieg
  zapisuje trzy tabele z `MORPH_LISTS`: `prefixes`, `suffixes`, `stems`.
  Ocenić nazwane pola dla tych tabel lub alias mapowania, jeśli trzeba
  zachować obsługę dowolnych kluczy `morph_counts` w funkcji delegującej.
- Zaktualizować oba writery, `segment_derivations` oraz pole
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

### REF-33 — `manual_segmentations/__init__.py`: usunąć importy spoza pakietu

Zgłoszone przez użytkownika 2026-12-20 w trakcie ręcznego przeglądu kodu.

- [x] Usunąć z `src/polmorfex/pipeline/manual_segmentations/__init__.py`
  importy (reeksporty) pochodzące spoza pakietu
  `src/polmorfex/pipeline/manual_segmentations/`.

Wykonano 2026-12-20: usunięto import `Heuristic` z `pipeline.types`
oraz wpis `"Heuristic"` z `__all__`. Weryfikacja: `ruff check --fix`,
`ruff format`, `mypy --strict src tests`, `pytest` (294 testy) — bez
błędów, bez zmian w użytkownikach.

Analiza (stan `HEAD` po `3a50362`):

- Jedyny import spoza pakietu to `from polmorfex.pipeline.types import
  Heuristic` (`__init__.py:24`) wraz z wpisem `"Heuristic"` w `__all__`
  (`:38`). Pozostałe importy (`annotation`, `constants`, `functions`)
  pochodzą z samego pakietu.
- `Heuristic` jest aliasem z `pipeline/types.py`; pakiet używa go tylko w
  `manual_segmentations/functions.py:53,279` (import pod `TYPE_CHECKING`
  z `pipeline.types`), a `morph_inventory/functions.py:77,751,847` bierze
  go też bezpośrednio z `pipeline.types`. **Nikt nie importuje
  `Heuristic` przez `manual_segmentations`**: `morph_inventory` importuje
  z pakietu tylko `boundary_tables`, `read_annotations` i
  `write_manual_segmentations`, a `tests/test_manual_segmentations.py`
  tylko stałe, `Annotation`, `lemma_families`, `parse_annotation`,
  `split_of` i `write_manual_segmentations`.
- Zmiana: usunąć import i wpis `"Heuristic"` z `__all__`. Nie trzeba
  zmieniać żadnych użytkowników.
- Sprawdzone wstępnie (na kopii roboczej, zmiana cofnięta): po usunięciu
  przechodzą `ruff check`, `ruff format --check`, `mypy --strict src
  tests` i `pytest` (294 testy).
- Ten sam wzorzec (import z `pipeline/types.py` w `__init__.py`) jest
  jeszcze w `pipeline/polish_wfn/__init__.py`; inne pakiety
  `pipeline/*/__init__.py` go nie mają (stan `3a50362`). Nie zmieniać
  `polish_wfn` w tym issue bez potwierdzenia użytkownika; jeśli uwaga ma
  być ogólna, dopisać osobne issue.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
  tests`, `pytest`.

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
- Kod wspólny (zostaje w rdzeniu lub rodzinie): czytnik, `kaikki_rich.py`, `kaikki_keys.py`, adapter — rodzina `_families/kaikki/` wspólna z `kaikki_plwiktionary`.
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
- Kod wspólny (zostaje w rdzeniu lub rodzinie): jak w `kaikki_enwiktionary` — rodzina `_families/kaikki/`.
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

### SRC-16 — `ban_pl_vulgarisms` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `ban_pl_vulgarisms` do pakietu `src/polmorfex/source_modules/ban_pl_vulgarisms/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/ban_pl_vulgarisms_reader.py` (`BanPlVulgarismsReader`)
  - ekstraktor 00b `native_words(text, table="lines")`, adapter 00c `adapters.vulgar`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/ban_pl_vulgarisms/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/ban_pl_vulgarisms`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `ban_pl_vulgarisms` poza rejestracją pakietu; branch `source/ban_pl_vulgarisms` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/ban_pl_vulgarisms/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_ban_pl_vulgarisms.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-16`), komplet na branchu `source/ban_pl_vulgarisms` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

### SRC-17 — `it_english_borrowings` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `it_english_borrowings` do pakietu `src/polmorfex/source_modules/it_english_borrowings/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/it_english_borrowings_reader.py` (`ItEnglishBorrowingsReader`)
  - ekstraktor 00b `native_words` z kolumnami listowymi (`english`, `polonized`, `polish_equivalent`)
  - adapter 00c `adapters.borrowings`; kolumny próbki w `sample_words.py`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`; licencja `GPL-3.0-only`.
- Manifest: `data/sources/lexical/it_english_borrowings/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/it_english_borrowings`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `it_english_borrowings` poza rejestracją pakietu; branch `source/it_english_borrowings` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/it_english_borrowings/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_it_english_borrowings.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-17`), komplet na branchu `source/it_english_borrowings` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

### SRC-18 — `klauze_dog_names` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `klauze_dog_names` do pakietu `src/polmorfex/source_modules/klauze_dog_names/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/klauze_dog_names_reader.py` (`KlauzeDogNamesReader`)
  - ekstraktor 00b `native_words(derivative, gloss)`, adapter 00c `adapters.dog`; kolumny próbki w `sample_words.py`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`; licencja `CC-BY-ND-4.0`, bez próbek.
- Manifest: `data/sources/lexical/klauze_dog_names/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/klauze_dog_names`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `klauze_dog_names` poza rejestracją pakietu; branch `source/klauze_dog_names` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/klauze_dog_names/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_klauze_dog_names.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-18`), komplet na branchu `source/klauze_dog_names` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

### SRC-19 — `korba` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `korba` do pakietu `src/polmorfex/source_modules/korba/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/korba_reader.py` (`KorbaReader`), `korba_segment_record` w `src/polmorfex/readers/lexical/parsers.py`, `source_input.py`
  - ekstraktor 00b `korba`, `korba_document(s)` i stałe `KORBA_MORPHOLOGY`, `KORBA_SEGMENTATION` (`word_extraction/constants.py`)
  - adapter 00c `adapters.korba`; `KORBA_ATTRIBUTES`, `KORBA_CHILDREN` i wpis `Lift` w `lifted_tables/`; `PARTITIONS = {"korba": "layer"}` w `source_words.py`
  - eksport XML w `src/polmorfex/pipeline/raw_sources/xml_export.py` (ok. linii 79) i `raw_sources/functions.py` (ok. linii 54)
  - bit `SourceFlag.KORBA`, kolumna `in_korba`, `NON_DICT_SOURCES` w `src/polmorfex/pipeline/constants.py`, reguła `split_korba_archaic` w `relation_partition/` (kolejka `deferred/archaic_inflections.tsv`), opis w `relation_tables/functions.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): eksport XML wspólny z CCPL (`_families/xml/`). **Uwaga:** usunięcie KORBA z `master` zmienia schemat tabel 02/03d/04 (kolumna `in_korba`) i `golden.json` — wymaga decyzji z SRC-00 i przeliczenia próbek.
- Testy do przeniesienia lub rozdzielenia: `tests/test_korba_layers.py`, `tests/test_source_words.py`, `tests/test_raw_sources.py`, `tests/test_base_lemmas_and_relations.py`, `tests/test_morph_inventory.py`.
- Dokumentacja: sekcja KORBA w `docs/00b-kolumny.md`; strony `etapy/02.md`, `etapy/04.md` w wiki.
- Manifest: `data/sources/lexical/korba/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/korba`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `korba` poza rejestracją pakietu; branch `source/korba` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie częściowe (2026-12-23): czytnik, adapter i ekstraktor `korba` są w `source_modules/korba/`, test w `tests/source_modules/`. Zostaje na master: ma bit `SourceFlag` i kolumnę `in_korba`; wyłączenie zmienia schemat tabel 02/03d/04 i `golden.json` (decyzja SRC-00, wymaga zgody użytkownika). Kod czytnika, parserów, adaptera i ekstraktora jest już w pakiecie.

### SRC-20 — `mtg_sociolect_wojcik` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `mtg_sociolect_wojcik` do pakietu `src/polmorfex/source_modules/mtg_sociolect_wojcik/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/mtg_sociolect_wojcik_reader.py` (`MtgSociolectWojcikReader`)
  - ekstraktor 00b `mtg`, adapter 00c `adapters.mtg`
  - eksport tekstu w `src/polmorfex/pipeline/raw_sources/text_export.py` (ok. linii 23)
- Testy do przeniesienia lub rozdzielenia: `tests/test_raw_sources.py`, `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/mtg_sociolect_wojcik/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/mtg_sociolect_wojcik`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `mtg_sociolect_wojcik` poza rejestracją pakietu; branch `source/mtg_sociolect_wojcik` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/mtg_sociolect_wojcik/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_mtg_sociolect_wojcik.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-20`), komplet na branchu `source/mtg_sociolect_wojcik` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

### SRC-21 — `ojikm_korpus` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `ojikm_korpus` do pakietu `src/polmorfex/source_modules/ojikm_korpus/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/ojikm_korpus_reader.py` (`OjikmKorpusReader`)
  - ekstraktor 00b `token_words(field="context")`, adapter 00c `adapters.token`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): rodzina `_families/token_corpora/` (zob. `8tags`).
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/ojikm_korpus/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/ojikm_korpus`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `ojikm_korpus` poza rejestracją pakietu; branch `source/ojikm_korpus` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/ojikm_korpus/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_ojikm_korpus.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-21`), komplet na branchu `source/ojikm_korpus` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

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

### SRC-23 — `polish_youth_slang_classification` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `polish_youth_slang_classification` do pakietu `src/polmorfex/source_modules/polish_youth_slang_classification/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/polish_youth_slang_reader.py` (`PolishYouthSlangReader`)
  - ekstraktor 00b `youth`, adapter 00c `adapters.youth`
  - rozdzielanie wejścia: `SPLIT_SOURCES` w `src/polmorfex/pipeline/raw_sources/constants.py` (współdzielone z NKJP1M; zostaje tylko wpis NKJP1M)
- Kod wspólny (zostaje w rdzeniu lub rodzinie): mechanizm `SPLIT_SOURCES` jest ogólny — po wydzieleniu staje się haczykiem `SourceBinding`.
- Testy do przeniesienia lub rozdzielenia: `tests/test_raw_sources.py`, `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/polish_youth_slang_classification/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/polish_youth_slang_classification`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `polish_youth_slang_classification` poza rejestracją pakietu; branch `source/polish_youth_slang_classification` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/polish_youth_slang_classification/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_polish_youth_slang_classification.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-23`), komplet na branchu `source/polish_youth_slang_classification` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

### SRC-24 — `psychatog_mtg_slang` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `psychatog_mtg_slang` do pakietu `src/polmorfex/source_modules/psychatog_mtg_slang/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/psychatog_mtg_slang_reader.py` (`PsychatogMtgSlangReader`)
  - ekstraktor 00b `psych`, adapter 00c `adapters.psych`
  - eksport JSON w `src/polmorfex/pipeline/raw_sources/json_export.py` (ok. linii 50 i 60)
- Testy do przeniesienia lub rozdzielenia: `tests/test_raw_sources.py`, `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/psychatog_mtg_slang/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/psychatog_mtg_slang`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `psychatog_mtg_slang` poza rejestracją pakietu; branch `source/psychatog_mtg_slang` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/psychatog_mtg_slang/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_psychatog_mtg_slang.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-24`), komplet na branchu `source/psychatog_mtg_slang` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

### SRC-25 — `slangu_pl` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `slangu_pl` do pakietu `src/polmorfex/source_modules/slangu_pl/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/slangu_pl_reader.py` (`SlanguPlReader`)
  - ekstraktor 00b `native_words(headword)`, adapter 00c `adapters.slang`; kolumny próbki w `sample_words.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): `src/polmorfex/readers/base/slang_dictionary_reader.py` i `adapters.slang` — rodzina `_families/slang_dictionaries/` (zob. `ojikm_slownik`).
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/slangu_pl/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/slangu_pl`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `slangu_pl` poza rejestracją pakietu; branch `source/slangu_pl` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/slangu_pl/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_slangu_pl.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-25`), komplet na branchu `source/slangu_pl` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).

### SRC-26 — `zabawa_english_loans` (wyłączone)

- [x] Wydzielić cały kod dotyczący wyłącznie `zabawa_english_loans` do pakietu `src/polmorfex/source_modules/zabawa_english_loans/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/zabawa_english_loans_reader.py` (`ZabawaEnglishLoansReader`)
  - ekstraktor 00b `native_words` z kolumnami listowymi (`loan`, `english_model`), adapter 00c `adapters.zabawa`; kolumny próbki w `sample_words.py`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/zabawa_english_loans/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/zabawa_english_loans`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `zabawa_english_loans` poza rejestracją pakietu; branch `source/zabawa_english_loans` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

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

Wykonanie (2026-12-23, `opencode`): moduł `source_modules/zabawa_english_loans/` z czytnikiem, adapterem, ekstraktorem, funkcjami i testem `tests/source_modules/test_zabawa_english_loans.py` wydzielony; usunięty z linii głównej razem z manifestem i wierszem katalogu (commit `SRC-26`), komplet na branchu `source/zabawa_english_loans` (merge przywraca źródło bez edycji rdzenia; możliwy trywialny konflikt w liście README).
