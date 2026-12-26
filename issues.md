# Otwarte sprawy

## Zadania refaktoryzacyjne (2026-12-21)

2026-12-24: na polecenie użytkownika usunięto klasy `TsvSampling`,
`PipelineResult`, `ListColumnStats`, `SourceBinding`, `Reader` (razem
z podklasami), `SourceInput`, `TagIconParser` i `BlockTextExtractor`.
Zastępuje to REF-365 i REF-369 oraz punkty o tych klasach w pozostałych
otwartych zadaniach (z REF-367 usunięcie `ListColumnStats` jest
zrobione). `run_pipeline` zwraca parę `(etapy, sekundy)`, kolejność
plików źródła daje `FILE_ORDER`, a adaptery wołają funkcje (`tab_entry`,
`nkjp_entry`, `morphynet_entries`, `unisegments_entries`).

2026-12-24: na polecenie użytkownika usunięto też metody. Kontrole
`SourceFile` to funkcje `verify_file`, `is_valid`, `fetch_verified`
w `sources/download`, a synchronizacja manifestu jest w
`sources/sync`. `SampledTsvWriter` ma tylko `write_public` (wywołujący
sam filtruje próbkę). `SourceSet` odpowiada tylko na `in`,
a `SourceRegistry` nie jest już `MutableMapping` (testy podmieniają
`_items`). Punkty otwartych zadań o tych metodach są nieaktualne.

2026-12-25: na polecenie użytkownika usunięto funkcje, których `run` nie
wykonuje (według raportu coverage). Nie ma już poleceń `fetch`, `verify`,
`raw-sources`, `source-words`, `normalize-sources` ani opcji `--config`
i `--all-sources`; zostaje `run`. Nie ma pobierania, kontroli sum,
aktualizacji manifestów, parsera obserwatorium_uw ani odczytu Parquet
(testy czytają przez `tests/test_helpers.py`; gałęzie `stage/*` mają
własny kod). Ścieżki, których dane nie używają, zgłaszają teraz błąd:
towarzyszące tabele kluczowane, rozbite klucze, zwinięte listy
jednorodne, odsyłacze UW bez listy celów. Punkty otwartych zadań o
usuniętym kodzie są nieaktualne.

2026-12-24: manifesty przebiegu (`pipeline/run_manifest`, `RUN_MANIFEST.yaml`,
`tests/test_run_manifest.py`) i hashe SHA-256 plików etapów przeniesiono na
gałąź `feature/manifests`. Punkty dotyczące tylko tego kodu usunięto
z otwartych zadań REF-183, REF-300, REF-341, REF-353, REF-354, REF-363,
REF-372, REF-378, SRC-06 i SRC-13; obowiązują na tej gałęzi.

2026-12-24: narzędzie do benchmarkowania potoku (`pipeline/benchmark`,
`tests/test_benchmark.py`) i klasę `RunOptions` przeniesiono na gałąź
`feature/benchmark`. Tam należy zadanie REF-325.

2026-12-24: źródło `korba` przeniesiono na gałąź `source/korba` (SRC-19).
Punkty otwartych zadań o KORBA (klasa `KorbaArchaicSplit`, stałe
`KORBA_*`, czytnik, ekstraktor, adapter) nie dotyczą `master`.

2026-12-24: z `master` usunięto resztę kodu potrzebnego tylko źródłom
z gałęzi `source/*`. Wspólny kod mają gałęzie w
`source_modules/_families/{token_corpora,slang_dictionaries}/`, kod
jednego źródła w jego pakiecie, a haki rdzenia (`PARTITIONS`,
`TEXT_EXPORTERS`, `PARAGRAPH_ONLY`, `SourceSpec.sampled`, licencja
`GPL-3.0-only`) przywraca gałąź przez revert commita usuwającego.

2026-12-24: etap 04 przeniesiono na gałąź `stage/04_morphs` razem
z `morph_inventory`, `morph_stats`, `manual_segmentations`,
`typed_segments` (w tym zapisem tego pliku w etapie 03d) i `spec_of`.
Tam należą zadania REF-87, REF-188, REF-306, REF-314, REF-324,
REF-333–REF-339 i REF-345–REF-350, a w pozostałych zadaniach punkty
o tym kodzie nie dotyczą `master`.

2026-12-24: `master` kończy się na etapie 00c. Etapy 01, 02, 03a, 03b
i 03c są na gałęziach `stage/01_words`, `stage/02_word_relations`,
`stage/03a_base_lemmas`, `stage/03b_segmentations` i `stage/03c_words`;
każda zawiera etapy wcześniejsze. Zadania o tych etapach należą do
gałęzi i nie dotyczą `master`.

2026-12-24: etap 03d przeniesiono na gałąź `stage/03d_inflections` razem
z `inflectional_segmentation` i pomocnikami używanymi tylko przez niego;
`stage/04_morphs` zawiera tę gałąź. Tam należą zadania REF-183, REF-304,
REF-305, REF-307, REF-323 i REF-329–REF-332, a w pozostałych zadaniach
punkty o tym kodzie nie dotyczą `master`.

2026-12-25: na polecenie użytkownika usunięto otwarte zadania, których
kodu nie ma już na `master` (`0b969995`): REF-308, REF-310, REF-355,
REF-365, REF-368, REF-369, REF-382, REF-386, REF-391, REF-392
i REF-398. Zadania etapów 01–04 (REF-26, REF-55, REF-70, REF-87, REF-89,
REF-183, REF-188 i REF-330–REF-332) przeniesiono do
`agents/narzedzia/zadania-etapow-poza-master.md`. Pozostałe otwarte
zadania z kolejki dopasowano do obecnego kodu. Kierunek „funkcje jako
metody klas” obowiązuje dalej: usunięcia z 2026-12-24/25 dotyczyły
martwego kodu.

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
- 2026-12-24: `run_manifest` jest na gałęzi `feature/manifests`.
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

- [x] `PyTypeChecker` (49), `PyUnresolvedReferences` (49), `PyCallingNonCallable` (2), `PyArgumentList` (5), `PyDataclass` (5). Wstępny przegląd próbek (`polish_wfn/functions.py` l. 165–169, `form_headers.py` l. 85–88, `table_writers.py` l. 2381, `parsed_sources/functions.py` l. 100, `runner/stage_tasks.py` l. 105–191 `functools.partial` wobec `StageTask`, `manual_segmentations/annotation.py` l. 100–112, `core/io/utils.py`): to w większości zawężanie typów (walrus, `partial`, wartownik `None`) niewidoczne dla IDE, przy zielonym `mypy --strict`.
- [x] Zadanie dzielone na kroki, bo wpisów jest ok. 110: `REF-288a` (`PyUnresolvedReferences`), `REF-288b` (`PyTypeChecker`), `REF-288c` (reszta, kończy zadanie). Listy wpisów: `agents/narzedzia/pycharm-inspect/ostrzezenia-*.txt` (wyciąg z `wyniki-bede9db.tar.gz`). Dla każdego wpisu: ocenić, czy to usterka (naprawić), czy ograniczenie IDE; jeśli kod da się prosto, bez zmiany zachowania, uczynić zrozumiałym dla IDE (zmienna lokalna po zawężeniu, jawna adnotacja, `isinstance` zamiast `cast`) — zrobić to; w przeciwnym razie nie zmieniać kodu i dopisać wpis do `agents/narzedzia/pycharm-inspect/falszywe-alarmy-typow.md` (plik:fragment — powód w jednym zdaniu). Prawdziwa usterka wymagająca większej zmiany: dopisać do wpisu notkę, orkiestrator założy osobne zadanie REF.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`, nie osłabiać typów (`Any`, `cast` tylko pod IDE); wynik działania programu nie może się zmienić.
- Wykonanie (REF-288c3, 2026-12-24): przegląd 12 wpisów kroku c
  (2 `PyCallingNonCallable`, 5 `PyArgumentList`, 5 `PyDataclass`) — 0
  naprawionych w kodzie, 12 fałszywych alarmów / wpisów nieaktualnych
  (lista w `agents/narzedzia/pycharm-inspect/falszywe-alarmy-typow.md`):
  PyCharm nie rozpoznaje protokołu `_typeshed.DataclassInstance` w
  `replace`/`fields`, nie zawęża po `is_dataclass` i nie wyprowadza typu
  generycznego `SourceRegistry[T].get` (stąd `Unknown | None`), a 6 wpisów
  dotyczy kodu nieistniejącego już w repozytorium (m.in.
  `manual_segmentations/annotation.py`, usunięty w `6830141`). Bramki
  zielone: ruff check/format, mypy --strict (289 plików), pytest
  (416 passed).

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

### REF-295 — publiczne `arrow_tsv_options` zwracające klasę

- [x] Zmienić nazwę `_arrow_tsv_options` w
  `src/polmorfex/core/io/functions.py` na `arrow_tsv_options` (jedyna
  prywatna funkcja modułowa w tym pliku) i dodać ją do eksportów
  `core/io/__init__.py`.
- [x] Zastąpić jej wynik `tuple[pacsv.ParseOptions, pacsv.ConvertOptions]`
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
- Wykonanie (REF-295, 2026-12-24): `_arrow_tsv_options` przemianowana na
  `arrow_tsv_options`, zwraca teraz `ArrowTsvOptions(parse=..., convert=...)`
  z nowego modułu `core/io/arrow_tsv_options.py` (import `pyarrow.csv` w
  bloku `TYPE_CHECKING`, bo adnotacje pól są tylko typami); obie nazwy
  eksportowane z `core/io/__init__.py`. Oba wywołania używają
  `options.parse`/`options.convert`; `ReadOptions` zostały poza klasą.
  Walidacja nagłówka, deduplikacja i komunikaty błędów bez zmian.
  Bramki: ruff check/format, mypy --strict (278 plików), pytest (402
  passed) — zielone.

### REF-296 — klasa `SourceColumns` jako wynik `source_columns`

- [x] Zastąpić wynik `source_columns` w
  `src/polmorfex/core/io/functions.py`, obecnie
  `tuple[tuple[int, ...], tuple[tuple[int, int], ...]]`, klasą danych
  `SourceColumns` (`frozen=True, slots=True`) w nowym module
  `core/io/source_columns.py`. Decyzja użytkownika 2026-12-23.

  Wykonano 2026-12-24: nowa klasa `SourceColumns` z fabryką `of`
  (pary flag jako `NamedTuple` `SourceFlagColumn(column_index, bit)`);
  funkcja `source_columns` usunięta z `functions.py`, zaktualizowano
  `SampledTsvWriter` i eksporty `core/io`. Bramki (ruff, mypy
  --strict, pytest — 402 testy) przeszły.
- Pola: `csv_indices: tuple[int, ...]` oraz `flags` jako krotka
  nazwanych par (indeks kolumny, bit źródła). Funkcję `source_columns`
  zamienić na fabrykę klasy (np. `SourceColumns.of(columns)`).
- Jedynym konsumentem jest `SampledTsvWriter`; liczy maskę po swojemu
  (ogranicza ją do źródeł publicznych i zmienia wartości), więc
  korzysta tylko z pól. Wcześniejsi konsumenci (`read_source_masks`
  i `load_identity_forms` z etapów 01–04) są poza `master`.
- Zachować kolejność indeksów i par, obsługę pustych zbiorów kolumn,
  rozpoznawanie `sources` i `*_sources` oraz kolumn flag źródeł
  w starszych tabelach. Zachować maski i publiczną projekcję danych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, w szczególności
  `test_core.py` i `test_helpers.py`.

### REF-297 — klasa jako wynik dekoratora `atomic_stage`

- [x] Zastąpić domknięcia `decorate` i `run` w `atomic_stage`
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
  `preserve` w `source_words`. Zachować blokady, atomową publikację
  i relokację ścieżek wyniku.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_run_pipeline.py`, `test_stage_boundaries.py` i `test_golden.py`.
- Wykonanie (REF-297b, 2026-12-24): dodano `tests/test_decorators.py`
  (wywołania bez opcji, z `None`, pozycyjnie i `options=...`;
  `__name__`/`__doc__` przez `vars(stage)`; wariant `preserve`);
  pickle: punkty wejścia etapów nie trafiają do `ProcessPoolExecutor`
  (`parallel_map` w `core/parallel.py` dostaje wyłącznie
  `partial(export/...)` wewnątrz buildów), więc nie dodano `__reduce__`
  i nie zmieniano kodu; bramki zielone: ruff check/format,
  mypy --strict, pytest.

### REF-298 — dodać `__all__` do modułów `constants.py` i `core/paths.py`

- [x] Dodać lub uzupełnić `__all__` we wszystkich modułach
  `src/**/constants.py` (rekurencyjnie, również dla `source_modules/`).
  Każdy moduł ma jawnie eksportować wszystkie zdefiniowane w nim
  stałe, także stałe z adnotacją typu i nazwą zaczynającą się od `_`.
- Stan 2026-12-23: 33 moduły, z których tylko
  `pipeline/runner/constants.py` ma już `__all__` (`STAGES`, celowy
  reeksport). Pozostałe 32 wymagają dodania listy. Uwzględnić m.in.
  wszystkie stałe `core/io/constants.py`, w tym `LEMMA_INDEX_SCHEMA`.
- Stan 2026-12-24: w bieżącym drzewie 21 moduły `constants.py`
  (20 bez `__all__`); `core/paths.py` ma 11 stałych, a
  `LEMMA_INDEX_SCHEMA` nie występuje w `src/` — liczebności z
  2026-12-23 są nieaktualne. Dodano `__all__` do 20 modułów i
  `paths.py` (tylko stałe zdefiniowane w danym module);
  `runner/constants.py` bez zmian (REF-366). Bramki zielone:
  ruff check/format, mypy --strict (280 plików), pytest (405).
- REF-366 (polecenie z 2026-12-24) usuwa reeksport `STAGES`
  z `runner/constants.py`; jego `__all__` ma po nim zawierać tylko
  aliasy zakresu etapów.
- [x] Dodać `__all__` także do `src/polmorfex/core/paths.py`
  (polecenie użytkownika 2026-12-23): wszystkie 48 zdefiniowane tam
  stałe, bez importowanego `Path`.
- Zachować alfabetyczną kolejność nazw w `__all__`, istniejące celowe
  reeksporty oraz wartości stałych. Nie eksportować importów używanych
  wyłącznie do konstrukcji stałych, takich jak moduły `re` i `pa`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`.

### REF-299 — przenieść `LicenseRef-plWordNet` do modułu `plwordnet`

- [x] Usunąć `LicenseRef-plWordNet` ze wspólnego `PUBLIC_LICENSES`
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

- [x] Zastąpić `src/polmorfex/core/source_registry.py` pakietem
  `src/polmorfex/core/source_registry/` o strukturze:
  - `constants.py` — `SOURCE_MODULES_PACKAGE` (z `Final` i `__all__`,
    zgodnie z REF-298),
  - `functions.py` — `ensure_loaded` i współdzielony stan `STATE`,
  - `source_registry.py` — klasa `SourceRegistry[T]`,
  - `source_set.py` — klasa `SourceSet`,
  - `__init__.py` — publiczne eksporty z powyższych modułów.

  Wykonano 2026-12-24: moduł podzielony na pakiet pięciu modułów;
  `_STATE` przemianowane na publiczne `STATE` (bez aliasu), bez
  zmian w ścieżkach importów konsumentów i bez cykli importów.
  Bramki (ruff, mypy --strict — 284 pliki, pytest — 406 testów)
  przeszły.
- [x] Zmienić przy tym nazwę prywatnego `_STATE` na publiczne `STATE`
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
- Zaktualizować odnośniki do modułu w dokumentacji. Zadanie uzupełnia
  SRC-00.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_source_modules.py`, `test_source_registry.py`
  i `test_golden.py`.

### REF-301 — przenieść stałe specyficzne dla źródeł z `core/constants.py`

Zaktualizowane 2026-12-25 do obecnego kodu. Decyzja użytkownika
2026-12-23.

- [x] Przenieść stałe związane z konkretnymi źródłami danych z
  `src/polmorfex/core/constants.py` do `src/polmorfex/source_modules/`:
  - `UNISEGMENTS_COLUMNS` → `unisegments_metamorphosis/constants.py`
    (zrobione: `29cb69f`);
  - `MORFEUSZ_COLUMNS` → wspólny moduł `_families/morfeusz/constants.py`
    dla SGJP i PoliMorf;
  - `OBSERVATORIUM_SEE_ALSO_LABEL` i `OBSERVATORIUM_VARIANT_LABEL` →
    `obserwatorium_uw/constants.py` (po REF-344).
- [x] Razem z `MORFEUSZ_COLUMNS` przenieść do rodziny `morfeusz` kod,
  który z niej korzysta: `TAB_TAG_COL`, `TAB_SEMANTIC_COL`,
  `TAB_QUALIFIER_COL` (`readers/base/constants.py`), `tab_meta`
  (`readers/base/tags.py`), `tab_entry` (`readers/lexical/functions.py`)
  i adapter `morfeusz` (`pipeline/normalized_words/adapters.py`).
  Reeksport `MORFEUSZ_COLUMNS` z `pipeline/raw_sources/__init__.py`
  usunąć: nikt go nie używa.
- Uwaga na cykl: import czegokolwiek z `source_modules` uruchamia
  rejestrację wszystkich źródeł, a te importują `readers` i `pipeline`.
  Rodzina może importować z `readers`, `pipeline` i `core`; w drugą
  stronę nie wolno.
- `source_modules/__init__.py` pomija pakiety z `_` na początku nazwy,
  więc `_families/` nie zostanie potraktowany jako źródło.
- Wcześniejsze wykonanie części o rodzinie Morfeusza (REF-301b1–b3)
  przepadło przy scaleniu `1e294943`: klasy i parsery, które
  przenosiło, usunięto wcześniej z `master`.
- W `core/constants.py` pozostawić wspólne stałe próbkowania, semantyki
  relacji i standardu XML (`XML_NS`, `XML_ID`). Zachować wartości,
  kolejność kolumn i wyniki etapów. Uwzględnić REF-298 (`__all__`).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_canonical_word.py`,
  `test_rich_sources.py` i `tests/source_modules/`.
- Wykonanie (2026-12-25): `OBSERVATORIUM_SEE_ALSO_LABEL` i
  `OBSERVATORIUM_VARIANT_LABEL` przeniesione do
  `source_modules/obserwatorium_uw/constants.py` (REF-301g); usunięte
  z `core/constants.py` razem z `__all__`. Bramki zielone: ruff,
  mypy --strict, lint-imports, pytest (568 passed).

### REF-313 — `load_public_manifest` jako metoda `SourceManifest`

Zaktualizowane 2026-12-25 do obecnego kodu.

- [x] Zamienić funkcję `load_public_manifest` z
  `src/polmorfex/core/source_flags/functions.py` na metodę klasową
  `SourceManifest.load_public` w
  `src/polmorfex/sources/source_manifest.py`, obok istniejącej `load`.
  Zwraca `None`, gdy licencji nie ma na liście dozwolonych:

  ```python
  @classmethod
  def load_public(
      cls, manifest_path: Path, licenses: Collection[str]
  ) -> SourceManifest | None: ...
  ```

- [x] Usunąć starą funkcję oraz jej import i wpis w `__all__`
  w `core/source_flags/__init__.py`. Nie zostawiać aliasu.
- `PUBLIC_LICENSES` i `SPECS_BY_ID` leżą w `core/source_flags`, które
  importuje `polmorfex.sources`, więc ich import w `source_manifest.py`
  utworzyłby cykl. Dozwolone licencje przekazuje wywołujący.
- [x] Licencje zależą też od źródła (`SourceSpec.extra_licenses`,
  REF-299), więc dodać w `core/source_flags/functions.py` funkcję
  `public_licenses(source_id: str) -> frozenset[str]`, która łączy
  `PUBLIC_LICENSES` z `extra_licenses` specyfikacji (źródło bez
  specyfikacji ma tylko `PUBLIC_LICENSES`). `public_source_ids` ma wołać
  `SourceManifest.load_public(path, public_licenses(path.parent.name))`:
  `load` sprawdza, że `id` manifestu to nazwa katalogu.
- Zachować `SourceError` dla błędnego manifestu.
- [x] Przestawić testy z `tests/test_sources.py`, które wołają starą
  funkcję; pokryć licencję dozwoloną, niedozwoloną, dodatkową dla źródła
  i jej brak.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_sources.py`
  i `test_source_registry.py`.
- Wykonanie (2026-12-25): `load_public_manifest` zastąpione metodą
  `SourceManifest.load_public(path, licenses)`; dodano
  `public_licenses(source_id)` w `core/source_flags/functions.py`
  (PUBLIC_LICENSES plus `extra_licenses` specyfikacji), a
  `public_source_ids` woła metodę z tymi licencjami. Testy w
  `test_sources.py` pokrywają licencję dozwoloną, niedozwoloną,
  dodatkową dla źródła i jej brak oraz `SourceError` dla
  uszkodzonego manifestu. Bramki zielone: ruff, mypy --strict,
  lint-imports, pytest (571 passed).

### REF-316 — `export_raw_sources` jako metoda klasy `RawSources` (etap 00a)

Zaktualizowane 2026-12-25 do obecnego kodu.

- [x] W `src/polmorfex/pipeline/raw_sources/` zmienić nazwę klasy
  `RawSourcesResult` na `RawSources` i zamienić funkcję
  `export_raw_sources` na jej metodę `RawSources.export`.
- [x] Przenieść klasę z `dataclasses.py` do nowego modułu
  `raw_sources/raw_sources.py`. `RawSourcesOptions` i `Input` zostają
  w `dataclasses.py`, a funkcje pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zaktualizować eksporty `raw_sources/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py` oraz testy:
  `source_modules/test_ccpl.py`, `source_modules/test_nkjp1m.py`,
  `source_modules/test_polish_wfn.py`, `test_helpers.py`,
  `test_raw_sources.py`. Nie zostawiać aliasów starych nazw.
- Zachować pola i bazę klasy, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.
- Wykonanie (2026-12-25, commit `d0a71d47`): klasa
  `RawSourcesResult` przemianowana na `RawSources` i przeniesiona
  z `dataclasses.py` do nowego modułu `raw_sources/raw_sources.py`;
  funkcja `export_raw_sources` stała się statyczną metodą
  `RawSources.export` (`@staticmethod` nad `@atomic_stage(...)`).
  `RawSourcesOptions` i `Input` zostały w `dataclasses.py`,
  pomocnicza funkcja `export` w `functions.py`. Zaktualizowano
  eksporty (`raw_sources/__init__.py`, `pipeline/__init__.py`,
  `runner/stage_tasks.py`) i testy (`test_ccpl.py`, `test_nkjp1m.py`,
  `test_polish_wfn.py`, `test_helpers.py`, `test_raw_sources.py`);
  bez aliasów starych nazw. Bramki zielone: ruff, ruff format,
  mypy --strict, lint-imports, pytest (571 passed).

### REF-317 — `export_source_words` jako metoda klasy `SourceWords` (etap 00b)

Zaktualizowane 2026-12-25 do obecnego kodu.

- [x] W `src/polmorfex/pipeline/source_words/` zmienić nazwę klasy
  `SourceWordsResult` na `SourceWords` i zamienić funkcję
  `export_source_words` na jej metodę `SourceWords.export`.
- [x] Przenieść klasę z `dataclasses.py` do nowego modułu
  `source_words/source_words.py`. `SourceWordsOptions` zostaje w
  `dataclasses.py`, a funkcje pomocnicze w `functions.py`.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zachować wariant `preserve=lambda opts: bool(opts.sources)`
  dekoratora.
- `tests/test_run_pipeline.py` podmienia
  `source_words.functions.export_source`; po przeniesieniu metody nazwę
  trzeba podmieniać w module, który ją woła
  (`source_words/source_words.py`), inaczej test się nie powiedzie.
- Zaktualizować eksporty `source_words/__init__.py`,
  `runner/stage_tasks.py` i testy, które wołają starą nazwę
  (`grep -rlw export_source_words tests`, 14 plików). Nie zostawiać
  aliasów starych nazw.
- Zachować pola i bazę klasy, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.
- Wykonanie (2026-12-25): klasa `SourceWordsResult` przemianowana na
  `SourceWords` i przeniesiona z `dataclasses.py` do nowego modułu
  `source_words/source_words.py`; funkcja `export_source_words` stała
  się statyczną metodą `SourceWords.export` (`@staticmethod` nad
  `@atomic_stage(...)`, z `preserve=lambda opts: bool(opts.sources)`).
  `SourceWordsOptions` została w `dataclasses.py`, pomocnicze funkcje
  w `functions.py`. Zaktualizowano eksporty (`source_words/__init__.py`,
  `runner/stage_tasks.py`) i 14 plików testów; podmianę
  `export_source` w `test_run_pipeline.py` przeniesiono do modułu
  `source_words/source_words.py` (cel podmiany jako ścieżka
  stringiem); bez aliasów starych nazw. Bramki zielone: ruff, ruff
  format, mypy --strict, lint-imports, pytest (571 passed).

### REF-318 — `parse_sources` jako metoda klasy `ParsedSources` (etap 00c)

Zaktualizowane 2026-12-25 do obecnego kodu.

- [x] W `src/polmorfex/pipeline/parsed_sources/` zmienić nazwę klasy
  `ParsedSourcesResult` na `ParsedSources` i zamienić funkcję
  `parse_sources` na jej metodę `ParsedSources.parse`.
- [x] Przenieść klasę z `dataclasses.py` do nowego modułu
  `parsed_sources/parsed_sources.py`. `ParsedSourcesOptions` zostaje w
  `dataclasses.py`, a funkcje pomocnicze w `functions.py`.
  REF-354 przenosi te funkcje do klas; po obu zadaniach
  `functions.py` znika.
- Metoda ma być statyczna (`@staticmethod` nad `@atomic_stage(...)`),
  bo dekorator obsługuje tylko argument `options`, bez `cls`.
- Zaktualizować eksporty `parsed_sources/__init__.py` i
  `pipeline/__init__.py`, `runner/stage_tasks.py` oraz testy:
  `source_modules/test_polimorf.py`, `test_parsed_sources.py`,
  `test_run_pipeline.py`. Nie zostawiać aliasów starych nazw.
- Zachować pola i bazę klasy, atomową publikację, tabele, próbki
  i `SUMMARY.yaml`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.
- Wykonanie (2026-12-25): klasa `ParsedSourcesResult` przemianowana na
  `ParsedSources` i przeniesiona z `dataclasses.py` do nowego modułu
  `parsed_sources/parsed_sources.py`; funkcja `parse_sources` stała się
  statyczną metodą `ParsedSources.parse` (`@staticmethod` nad
  `@atomic_stage(...)`). `ParsedSourcesOptions` została w `dataclasses.py`,
  pomocnicze funkcje w `functions.py` (prywatny `_row_count` przeniesiono
  do nowego modułu, bo służy tylko ciału metody). Zaktualizowano eksporty
  (`parsed_sources/__init__.py`, `pipeline/__init__.py`,
  `runner/stage_tasks.py`) i testy (`test_polimorf.py`,
  `test_parsed_sources.py`, `test_run_pipeline.py`); bez aliasów starych
  nazw. Bramki zielone: ruff, ruff format, mypy --strict, lint-imports,
  pytest (571 passed).

### REF-340 — `lift_of` jako metoda klasowa `Lift`, bez `splitter`

Zaktualizowane 2026-12-25 do obecnego kodu. Decyzje użytkownika
2026-12-23.

- [x] Zamienić funkcję `lift_of` z
  `src/polmorfex/pipeline/lifted_tables/registry.py` na metodę klasową
  `Lift.of(source, path="")` w `lifted_tables/lift.py`.
- [x] Usunąć także funkcję `splitter` z `registry.py`. Byłaby tylko
  skrótem do `Lift.of(source, path).split_cells`; wpisać to wyrażenie
  w miejscach wywołań.
- [x] Usunąć importy obu funkcji i ich wpisy w `__all__`
  w `lifted_tables/__init__.py`. Nie zostawiać aliasów.
- Rejestr ma należeć do klasy, żeby `lift.py` nie importował
  `registry.py`:

  ```python
  registry: ClassVar[SourceRegistry[Lift]] = SourceRegistry("LIFTS", {})
  ```

  W `registry.py` ustawić `LIFTS = Lift.registry`. Nazwa `LIFTS` i jej
  eksport zostają, bo używają jej moduły źródeł.
- Zaktualizować wywołania w `source_words/reshape.py` oraz
  w `test_kaikki_enwiktionary.py` i `test_plwordnet.py`
  z `tests/source_modules/`.
- Pole `Reshape.splitter` i typ `Splitter` zostają: pole wybiera funkcję
  podziału dla tabeli i używa go `source_words/functions.py`.
- Zachować wybór ustawień tabeli po nazwie pliku bez rozszerzenia
  i powrót do ustawień źródła, gdy tabela nie ma własnych.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `source_modules/test_plwordnet.py`
  i `test_source_words.py`.
- Wykonanie (2026-12-25): `lift_of` stała się metodą klasową
  `Lift.of(source, path="")` w `lifted_tables/lift.py`; rejestr
  przeszedł do klasy jako `registry: ClassVar[SourceRegistry[Lift]]`,
  a `registry.py` zawiera tylko `LIFTS = Lift.registry` (nazwa i eksport
  zostają dla modułów źródeł). Funkcja `splitter` usunięta — jej miejsca
  wywołań wpisane jako `Lift.of(source, path).split_cells`
  (`source_words/reshape.py`, oba testy). Usunięto importy i wpisy
  `__all__` obu funkcji; bez aliasów. Zachowany wybór ustawień tabeli
  po nazwie pliku z powrotem do ustawień źródła. Bramki zielone: ruff,
  ruff format, mypy --strict, lint-imports, pytest (571 passed).

### REF-341 — przenieść `kaikki_keys.py` do pakietów źródeł Kaikki

- [x] Przenieść stałe z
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
- Prototyp (kopia repozytorium, 2026-12-23): wartości wszystkich stałych
  identyczne; Ruff, `mypy --strict src tests`, `lint-imports` i `pytest`
  (557 testów) przeszły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_kaikki_enwiktionary.py`,
  `test_singleton_lists.py` i `test_source_modules.py`.
- Wykonanie (2026-12-25): stałe przeniesione bez zmian (nazwy, wartości,
  kolejność, komentarze) — 13 `KAIKKI_EN_*` do
  `source_modules/kaikki_enwiktionary/constants.py` i 8 `KAIKKI_PL_*` do
  `source_modules/kaikki_plwiktionary/constants.py`; stary plik usunięty,
  bez reeksportu w `lifted_tables` i bez `_families/kaikki/`. Importy
  zaktualizowane w `__init__.py` obu pakietów i w
  `tests/test_singleton_lists.py`. Bramki zielone: ruff, ruff format,
  mypy --strict, lint-imports, pytest (571 passed).

### REF-342 — klasa `Row` z metodami składania i odczytu kolumn

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenia użytkownika
2026-12-23. Wykonać po REF-352.

- [x] Zamienić alias `type Row = dict[str, str]` z
  `src/polmorfex/pipeline/types.py` na klasę `Row(dict[str, str])` w
  `src/polmorfex/pipeline/lifted_tables/row.py`.
- [x] Zamienić funkcje z `lifted_tables/join.py` na metody `Row`:
  `join_cells`, `join_column`, `join_labelled`, `join_features`,
  `join_list` i `join_object`. Argument `cells` staje się `self`,
  a `join_cells` zwraca `Row`.
- [x] Zamienić funkcje z `normalized_words/functions.py` na metody `Row`:

  | Funkcja | Metoda |
  | --- | --- |
  | `text(row, name)` | `row.text(name)` |
  | `json_fields(row)` | `row.json_fields()` |
  | `tabular(row, columns, parser)` | `row.tabular(columns, parser)` |
  | `records(rows)` | statyczna `Row.records(rows)` |
  | `adapt(rows, adapter, …)` | klasowa `Row.adapt(rows, adapter, …)` |

  Rejestracje adapterów używają `partial(Row.adapt, adapter=…)`.
  W `functions.py` zostaje tylko `element`.
- [x] `Normalized.normalize_words(source, path)` z REF-352 zmienić na
  `normalize_words(source, rows)`; plik TSV czyta nowa metoda klasowa
  `Row.read(path)`. `Row.adapt` tworzy `Normalized`, więc
  `normalized.py` nie może importować `Row` w czasie działania.
- W `join.py` zostają `original_columns`, `lifted_columns` i `build`.
  `row.py` importuje z niego `build`, więc `join.py` nie może importować
  `Row`.
- `row.py` zostaje w `lifted_tables`. W `pipeline/row.py` powstaje cykl
  importów, gdy `lift.py` importuje `Row` w czasie działania.
- `row | inne` i `{**row, …}` zwracają zwykły `dict`, więc adaptery,
  `Row.adapt` i odczyt tabel (`word_extraction/raw_records.py`:
  `_stored_cells`, `_restore_cells`; `expand_mapped_cells`
  i `join_unwrapped_objects` z `singleton_lists`) muszą z nich tworzyć
  `Row(...)`. Bez tego `join_cells` nie istnieje w czasie działania.
- Funkcje, które tylko czytają komórki i nie wołają metod `Row`, mają
  przyjmować `Mapping[str, str]`; pozostałe miejsca mają tworzyć `Row`.
  Nie używać `cast` ani `type: ignore`.
- Testy, które wywołują adaptery ze zwykłym słownikiem
  (`test_rich_sources.py`, `source_modules/test_obserwatorium_uw.py`),
  mają tworzyć `Row`.
- REF-377: `types.py` nie może importować `Row`. `RowAdapter` →
  `normalized_words/types.py`, `Splitter` → `lifted_tables/types.py`,
  `SenseRelation` → `source_modules/plwordnet` (jedyny użytkownik).
- Zaktualizować importy i eksporty, usunąć stare funkcje bez aliasów.
- Koszt z prototypu dla 12 kolumn: utworzenie 341 ns zamiast 319,
  odczyt 191 zamiast 182.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`,
  `test_singleton_lists.py` i `test_parsed_sources.py`.
- Wykonanie (2026-12-25): `text`, `json_fields`, `tabular` oraz
  statyczna `records` i klasowa `adapt` przeniesione do klasy `Row` w
  `lifted_tables/row.py`; `Row.adapt` importuje `Normalized` w czasie
  działania (bez cyklu — `normalized.py` nie importuje `Row`);
  rejestracje sześciu źródeł używają `partial(Row.adapt, …)`;
  adaptery i `plwordnet/normalizer.py` wołają metody `Row`;
  w `normalized_words/functions.py` zostaje tylko `element`;
  `word_extraction/raw_records.py` tworzy `Row` bez zbędnych kopii.
  Bramki (ruff, ruff format, mypy --strict, lint-imports) zielone,
  571 testów przeszło.

### REF-343 — klasa `Keys` z metodą `kept_keys`

- [x] Zamienić alias `Keys` z `src/polmorfex/pipeline/types.py` na klasę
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
- Wykonanie (2026-12-25): klasa `Keys` z metodą `kept_keys(skip, drop)`
  w `lifted_tables/keys.py`; alias `Keys` z `pipeline/types.py` i
  funkcja `kept_keys` usunięte; pola `Lift` i stałe `KAIKKI_*_SKIP`
  opisane typem `Mapping[str, tuple[str, ...]]`; `KAIKKI_EN_LISTS` i
  `KAIKKI_PL_LISTS` instancjami `Keys`, rejestracje obu źródeł
  wołają metodę `KAIKKI_*_LISTS.kept_keys(...)`; eksporty
  `lifted_tables/__init__.py` zaktualizowane (brak aliasu). Bramki
  (ruff, mypy, lint-imports) zielone, 571 testów przeszło.

### REF-344 — przenieść stałe źródeł z `lifted_tables/constants.py`

Zaktualizowane 2026-12-25 do obecnego kodu. Decyzja użytkownika
2026-12-23.

- [x] Przenieść z `src/polmorfex/pipeline/lifted_tables/constants.py`:

  | Stałe | Nowe miejsce |
  | --- | --- |
  | `PLWN_SENSE_ATTRIBUTES`, `PLWN_RELATION_ATTRIBUTES` | `source_modules/plwordnet/constants.py` |
  | `OBSERVATORIUM_LABELS`, `OBSERVATORIUM_SENSE_LABELS`, `OBSERVATORIUM_DROPPED_LABELS`, `OBSERVATORIUM_SKIP` | `source_modules/obserwatorium_uw/constants.py` |
  | `PLWN_DC` | `pipeline/plwordnet_relations.py` |
  | `UD_FEATURES` | `pipeline/unisegments_cleanup.py` |

- `PLWN_DC` i `UD_FEATURES` czyta kod rdzenia (`plwordnet_relations`,
  `unisegments_cleanup`), a `pipeline` nie może importować
  `source_modules`: import uruchamia rejestrację wszystkich źródeł
  i grozi cyklem. Pakiety źródeł i `tests/test_singleton_lists.py` mają
  importować je z nowych miejsc w `pipeline`.
- [x] `PLWN_DC_TYPE` i `PLWN_DC_DESCRIPTION`
  w `source_modules/plwordnet/constants.py` zbudować z `PLWN_DC`
  zamiast powtarzać cały adres.
- [x] Usunąć `NKJP_NS`: nie ma użytkowników.
- W `lifted_tables/constants.py` zostają separatory, klucze podsumowania
  (`*_KEY`) i `LABEL_VALUES`. Usunąć eksporty przeniesionych stałych
  z `lifted_tables/__init__.py`, bez aliasów.
- Etykiety `OBSERVATORIUM_SEE_ALSO_LABEL` i `OBSERVATORIUM_VARIANT_LABEL`
  przenosi z `core/constants.py` REF-301. Do tego czasu importować je
  z `core`.
- Zachować wartości i kolejność, bo wyznaczają kolejność kolumn 00b.
- REF-379 przenosi `plwordnet_relations` do pakietu źródła razem
  z `PLWN_DC`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`
  i `test_singleton_lists.py`.
- Wykonanie (2026-12-25): stałe przeniesione we wskazane miejsca;
  `PLWN_DC` i `UD_FEATURES` zdefiniowane w `pipeline`
  (`plwordnet_relations.py`, `unisegments_cleanup.py`), a
  `PLWN_DC_TYPE`/`PLWN_DC_DESCRIPTION` zbudowane z `PLWN_DC`. Usunięto
  `NKJP_NS` (brak użytkowników) i eksporty z `lifted_tables/__init__.py`
  bez aliasów; importy zaktualizowano w pakietach źródeł
  (`plwordnet`, `obserwatorium_uw`, `unisegments_metamorphosis`) i w
  `tests/test_singleton_lists.py`. Bramki (ruff, mypy, lint-imports)
  zielone, 568 testów przeszło.

### REF-352 — `Normalized` jako klasa z metodą `normalize_words` (etap 00c)

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-23.

- [x] Zamienić alias `type Normalized = tuple[Entry, Row]` z
  `pipeline/types.py` na klasę w nowym pliku
  `normalized_words/normalized.py`, a funkcję `normalize_words` z
  `normalized_words/registry.py` na jej metodę klasową.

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
  W `sample_rows` (`parsed_sources/functions.py`) zamiast `item[0]`
  użyć `item.entry`.
- W `registry.py` zostaje tylko `ADAPTERS`. Zaktualizować eksporty
  `normalized_words`, bez aliasu `normalize_words`.
- Adaptery mają tworzyć `Normalized(...)` zamiast krotek: `adapt`
  w `normalized_words/functions.py`, `kaikki` i `affixes`
  w `adapters.py`, `morphynet`, `ccpl` oraz `entry_of`
  i `plwn_relations` w `plwordnet/normalizer.py`.
- Testy: `test_helpers.py` i `test_uw_cleanup.py` wywołują metodę,
  a testy, które tworzą pary wpis–pochodzenie dla `write_parquet`
  (`test_parsed_sources.py`, `test_nested_columns.py`,
  `test_kaikki_rich_00c.py`), tworzą `Normalized`.
- [x] REF-377: `types.py` nie może importować `Normalized`, więc alias
  `Adapter` przenieść do nowego `normalized_words/types.py`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_parsed_sources.py`,
  `test_source_registry.py` i `tests/source_modules/`.

### REF-353 — adaptery 00c rodzin źródeł do `source_modules/_families`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-23. Adapter `morfeusz` przenosi REF-301.

- [x] Przenieść z `pipeline/normalized_words/adapters.py` do pakietów
  rodzin:

  | Funkcja | Moduł w `source_modules/_families/` | Źródła |
  | --- | --- | --- |
  | `kaikki` | `kaikki/adapter.py` | Kaikki EN i PL |
  | `affixes`, `listed` | `wiktionary_affixes/adapter.py` | dwie listy afiksów |

  `listed` służy tylko `affixes`, więc idzie razem z nią.
- [x] Usunąć `adapters.py`, który po przeniesieniu jest pusty.
- Zaktualizować importy w pakietach `kaikki_enwiktionary`,
  `kaikki_plwiktionary`, `wiktionary_prefixes`, `wiktionary_suffixes`
  i w `test_rich_sources.py`, bez reeksportów.
- Rodzina może importować `readers` i `pipeline`; `pipeline` i `readers`
  nie mogą importować `source_modules`.
- [x] Zaktualizować `agents/wiki/moduly-zrodel.md`, które mówi, że te
  adaptery zostają w rdzeniu.
- Gałęzie `source/*` importują te funkcje z `adapters.py`; przy
  ponownym włączaniu źródła trzeba poprawić import.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`,
  `test_rich_sources.py` i `test_source_modules.py`.

### REF-354 — funkcje `parsed_sources` jako metody klas

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
o miejscu metod (2026-12-23/24). Wykonać po REF-318 i REF-352.

| Funkcja z `parsed_sources/functions.py` | Nowe miejsce |
| --- | --- |
| `export` | klasowa `ExportedTable.export` |
| `_row_count` | zbędna: `ExportedTable.rows` jest liczbą |
| `encode` | `Entry.encode(source)` |
| `encode_field` | `Entry._encode_field` |
| `sample_key` | `Entry.sample_key()` |
| `sample_line` | `Normalized.sample_line(source)` |
| `sample_rows` | `LineSampler.sample_items` |
| `keep_sample_columns` | `LineSampler.keep_columns(kept)` |

- [x] `export` ma zwracać klasę zamiast krotki `(źródło, słownik)`:
  `ExportedTable(NamedTuple)` w `parsed_sources/exported_table.py`
  z polami `source`, `path`, `rows`, `size`, `columns`
  i `sample_file` oraz metodą `summary()`. Metoda zwraca wpis do
  `SUMMARY.yaml` z tymi samymi kluczami i kolejnością co dziś (w tym
  `bytes` i `storage: local`).
- `export` staje się metodą klasową
  `ExportedTable.export(output, public, native)`. Zamiast
  `item: tuple[str, RawSource]` bierze `native: RawSource`, bo nazwa
  źródła jest w `native.source`. `ParsedSources.parse` przekazuje ją do
  `parallel_map` przez `partial`.
- [x] Dodać `Entry.encode`, `Entry.sample_key` i prywatne
  `Entry._encode_field` w `readers/base/entry.py`. Funkcja
  `pipeline/sample_words.py: sample_key(words, fallback)` to coś innego
  i zostaje.
- [x] `readers` nie mogą importować `pipeline`, więc przenieść też:
  `to_arrow`, `pruned`, `render_json` i protokół `RecordValue`
  z `pipeline/nested_columns.py` do nowego `core/nested_values.py`,
  a `NESTED` z `parsed_parquet/constants.py` do `readers/base/entry.py`
  (pod klasę). Importować je z nowych miejsc, bez reeksportów.
  `ENTRY_COLUMNS` zostaje w `parsed_parquet`; w `entry.py` używać
  `Entry._fields` (zgodności pilnuje `test_entry_schema.py`).
- [x] Dodać `Normalized.sample_line`.
- [x] Dodać do `LineSampler` metody
  `sample_items(items, word_of, line_of)` i `keep_columns(kept)`.
  `core` nie zna `Normalized`, więc `sample_items` jest generyczna
  i dostaje dwie funkcje: słowo decydujące o próbce i wiersz próbki.
- Metody nie można nazwać `sample_rows`: `LineSampler` ma już atrybut
  o tej nazwie (licznik), który by ją przesłonił.
- `keep_columns` bierze dotychczasowe kolumny z `self.sample_columns`.
- Testy: `test_parsed_sources.py` i `test_canonical_word.py` wołają
  `entry.encode(…)`, a `test_nested_columns.py` importuje `to_arrow`
  i `render_json` z `core.nested_values`.
- [x] Usunąć eksporty starych nazw, bez aliasów, i `functions.py`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_parsed_sources.py`,
  `test_canonical_word.py` i `test_nested_columns.py`.
- Wykonanie (2026-12-25): kroki a–c zakończone; `ExportedTable`
  w `parsed_sources/exported_table.py`, `LineSampler.sample_items`
  i `keep_columns` w `core/io/sampled_line_writer.py`,
  `parsed_sources/functions.py` usunięty. Bramki zielone,
  571 testów przechodzi.

### REF-356 — `parsed_parquet/functions.py`: metody klas i prostsze typy

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenia użytkownika
2026-12-23. Wykonać po REF-352 i REF-354.

| Funkcja | Nowe miejsce |
| --- | --- |
| `parquet_row` | `Normalized.parquet_row(source)` |
| `write_parquet` | klasowa `Written.write_parquet` |
| `arrow_table` | statyczna `Written.arrow_table` |
| `has_values` | `Written._has_values` |
| `keep_columns` | `Written._keep_columns` |

- [x] `Written` przenieść z `named_tuples.py` do
  `parsed_parquet/written.py` razem z metodami i stałą `COMPUTE`,
  potrzebną tylko tam. Usunąć `functions.py` i `named_tuples.py`.
- [x] Uprościć typ argumentu: w `pipeline/types.py` dodać
  `type ParquetRow = tuple[object, ...]` i
  `type ParquetBatch = Sequence[ParquetRow]`, a w sygnaturze użyć
  `arrow_table(batch: ParquetBatch)`.
- [x] Usunąć eksporty starych nazw z `parsed_parquet/__init__.py`, bez
  aliasów.
- [x] Testy wołają `Written.write_parquet`. `test_parsed_sources.py`
  podmienia `ROW_GROUP_SIZE` w module `functions`; po zmianie ma to
  robić w `written`, inaczej test się nie powiedzie.
- `ExportedTable.export` (REF-354) woła `write_parquet`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_parsed_sources.py`
  i `test_nested_columns.py`.

### REF-357 — etapy odmawiają publikacji wyniku nachodzącego na `DEFAULT_DOWNLOADS_DIR`

Polecenie użytkownika 2026-12-24. Wcześniejsza treść zadania
(`polish_wfn`: ścieżki zapasowe, `merge_polish_wfn`, `LINK_HOOKS`,
`WordsOptions.downloads_dir`, `WordRelationsOptions.downloads_dir`)
dotyczyła etapów 01–02 i została wycięta, bo ich kod jest poza `master`
od 2026-12-24 (gałęzie `stage/*`; tekst w
`agents/narzedzia/zadania-etapow-poza-master.md`).

- [x] Każdy etap ma zawsze odmawiać publikacji wyniku, który nachodzi
  na domyślny katalog pobrań `DEFAULT_DOWNLOADS_DIR`: sam katalog,
  jego podkatalog lub katalog nadrzędny (decyzja użytkownika
  2026-12-24). Dodać to w `roots()` w `core/io/utils.py`, po pętli po
  polach, żeby dotychczasowe komunikaty się nie zmieniły. Test
  w `tests/test_downloads_guard.py`: trzy takie ścieżki, plik
  w pobraniach zostaje.
  - Ścieżka jest względna wobec katalogu roboczego, tak jak wartość
    domyślna. Katalog pobrań w innym miejscu chronią tylko etapy, które
    mają pole `downloads_dir`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-358 — eksport 00a jako metody `Tables` i `ExportedJob`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenia użytkownika
2026-12-24 dla modułów `pipeline/raw_sources/`: `xml_export.py`,
`tabular.py`, `json_export.py` i `functions.py`.

| Funkcja | Metoda |
| --- | --- |
| `export_xml_archive` | `Tables.export_xml_archive(archive)` |
| `export_wordnet` | `Tables.export_wordnet(path)` |
| `export_xml_zip` | `Tables.export_xml_zip(path, archive)` |
| `tabular` | `Tables.tabular(lines, columns)` |
| `export_json` | `Tables.export_json(path)` |
| `export_zip` | `Tables.export_zip(path)` |
| `export_file` | `Tables.export_file(path)` |
| `export` | klasowa `ExportedJob.export(root, public, flat, items)` |

- [x] Przenieść funkcje do `tables.py`. `ExportedJob` z metodą `export`
  przenieść do `raw_sources/exported_job.py`.
- [x] Usunąć `tabular.py` i `named_tuples.py`. W `xml_export.py` zostają
  `xml_name`, `tag_name` i `xml_data`, a w `json_export.py` tylko
  `json_records`. `functions.py` po REF-316 jest pusty, więc usunąć
  też ten plik.
- [x] Pakiety `ccpl` i `plwordnet` rejestrują
  `Tables.export_xml_zip` i `Tables.export_wordnet`, a
  `polish_wfn/raw_export.py` woła `tables.tabular(…)`.
- `tables.py` zacznie importować `hooks.py`, więc `hooks.py` ma
  importować `Tables` tylko pod `TYPE_CHECKING`, inaczej powstanie
  cykl.
- `export_xml_zip` tylko pomija `path`, ale zgodnie z poleceniem
  zostaje osobną metodą.
- [x] Usunąć eksporty starych nazw z `raw_sources/__init__.py`, bez
  aliasów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_raw_sources.py`
  i `tests/source_modules/`.
- Wykonanie (2026-12-25): krok a — eksport 00a jako metody `Tables`
  (commit 1dd00474); krok b — `ExportedJob` z klasową metodą `export`
  w `raw_sources/exported_job.py`, `raw_sources.py` używa
  `partial(ExportedJob.export, …)`, usunięte `named_tuples.py` i
  `functions.py`, `__init__.py` bez starych eksportów; bramki zielone
  (ruff, mypy --strict, lint-imports, 575 testów).

### REF-363 — `runner`: publiczne nazwy

Polecenie użytkownika 2026-12-24.

- [x] W `runner/registry.py` zmienić `_spec_names` na `spec_names`.
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły.
- Wykonane 2026-12-25: zmiana nazwy; ruff, mypy --strict i 575
  testów przeszły.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run pytest -q`, zwłaszcza
  `test_run_pipeline.py`.

### REF-364 — `runner`: budowanie etapów jako metody

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24 dotyczące `pipeline/runner/stage_tasks.py`.

- [x] Zamienić na metody `StagePaths`:

  | Funkcja | Metoda |
  | --- | --- |
  | `_stage_paths` | `StagePaths.of` (klasowa) |
  | `_build_raw_sources` | `raw_sources_task` |
  | `_build_source_words` | `source_words_task` |
  | `_build_parsed_sources` | `parsed_sources_task` |

- [x] Metody mają sygnaturę `(self, opts)`; poprawić `StageBuilder`.
- [x] Zamienić `stage_tasks(opts)` na
  `PipelineOptions.stage_tasks()` w `runner/dataclasses.py`
  i usunąć eksport funkcji z `runner/__init__.py`.
- [x] `_BUILDERS` zmienić na `BUILDERS`, bo czyta je drugi moduł.
- [x] Usunąć funkcję `stage_range` z `runner/functions.py` i jej
  eksport; tylko woła `PipelineOptions.stage_range()` (decyzja
  użytkownika 2026-12-24).
- `run_pipeline` i `execute` zostają funkcjami i zwracają parę
  `(etapy, sekundy)`: klasę wyniku usunięto na polecenie użytkownika
  2026-12-24.
- Wykonane 2026-12-25: fabryki etapów jako metody `StagePaths`
  (`of`, `raw_sources_task`, `source_words_task`,
  `parsed_sources_task`) i `BUILDERS`; iteracja etapów przeniesiona
  do `PipelineOptions.stage_tasks()`; usunięto funkcję `stage_range`
  z `functions.py` oraz eksporty `stage_range`/`stage_tasks` z
  `runner/__init__.py`; ruff, mypy --strict, lint-imports i 575
  testów przeszły.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_run_pipeline.py`
  i `test_stage_boundaries.py`.

### REF-366 — `runner/constants.py`: aliasy zakresu zamiast reeksportu

Polecenie użytkownika 2026-12-24.

- [x] Przenieść `_RANGE_START_ALIASES` i `_RANGE_END_ALIASES`
  z `runner/dataclasses.py` do `runner/constants.py` jako
  `RANGE_START_ALIASES` i `RANGE_END_ALIASES`, bo czyta je inny moduł.
- [x] Usunąć z `runner/constants.py` import i reeksport `STAGES`;
  `__all__` ma zawierać obie nowe stałe.
- [x] Wszystkie moduły `runner/`, które brały stamtąd `STAGES`, mają
  importować je z `pipeline/constants.py`. Pakiet `runner` nadal
  eksportuje `STAGES`; polecenie tego nie obejmuje.
- Zmienia stan opisany w REF-298 (nowsze polecenie ma pierwszeństwo).
- Prototyp (kopia repozytorium, 2026-12-24): Ruff,
  `mypy --strict src tests`, `lint-imports` i 557 testów przeszły,
  a 182 pliki z etapów 00b–04 były identyczne.
- Wykonanie (REF-366, 2026-12-25): aliasy przeniesione do
  `runner/constants.py` jako `RANGE_START_ALIASES` i
  `RANGE_END_ALIASES` (definiowane w tym module, `__all__` zawiera
  tylko je, alfabetycznie); reeksport `STAGES` usunięty, a `functions.py`,
  `dataclasses.py` i `runner/__init__.py` importują `STAGES` z
  `pipeline/constants.py` (pakiet `runner` nadal go eksportuje).
  Bramki zielone: ruff check/format, mypy --strict (271 plików),
  lint-imports (2 kontrakty), pytest (575 testów).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_stage_boundaries.py`.

### REF-367 — `singleton_lists`: metody, klasy w osobnych modułach

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenia użytkownika
2026-12-24 dotyczące `pipeline/singleton_lists/functions.py`
i `dataclasses.py`.

- [x] `compact_sense_index_cell(cell, spec)` zamienić na
  `CompactSenseIndexSpec.compact_cell(cell)`; wywołanie jest
  w `source_words/table_writers.py`.
- [x] Zmienić nazwy `_fill_shape`, `_strip_values`, `_has_non_null`,
  `_has_value`, `_spread_labelled_group` i `_has_non_empty_sibling` na
  publiczne (bez podkreślenia) i dodać je do eksportów pakietu. Bez
  aliasów.
- [x] `unwrap_row` ma zwracać `UnwrappedRow(cells, multi_columns)`
  (`NamedTuple` w `unwrapped_row.py`). Rozpakowanie u wywołujących
  działa bez zmian.
- [x] Przenieść `TableSplit` (z pomocniczą `_only_alternatives`)
  z `dataclasses.py` do `table_split.py` i poprawić importy
  w `registry.py`, `functions.py`, `source_words/table_writers.py` oraz
  pakietach `kaikki_enwiktionary`, `obserwatorium_uw`
  i `wiktionary_suffixes`. Lokalny import z `noqa: PLC0415`
  w `matches` przechodzi razem z klasą, bo `functions.py` nadal
  importuje `TableSplit`.
- [x] Usunąć martwą stałą `SINGLETON_THRESHOLD` (po usunięciu
  `ListColumnStats` nikt jej nie czyta) z `constants.py`, eksportów
  i docstringa `functions.py`.
- `_is_excluded` i `table_splits_for` zostają; polecenia ich nie
  obejmują.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_singleton_lists.py`
  i `test_source_words.py`.
- Wykonanie (2026-12-25): krok a (`CompactSenseIndexSpec.compact_cell`,
  publiczne nazwy) i krok b: `unwrap_row` zwraca `UnwrappedRow`
  (`NamedTuple` w `unwrapped_row.py`), `TableSplit` z
  `_only_alternatives` przeniesione do `table_split.py`, importy
  poprawione w `registry.py`, `functions.py`, `__init__.py` i pakietach
  `kaikki_enwiktionary`, `obserwatorium_uw`, `wiktionary_suffixes`;
  `SINGLETON_THRESHOLD` usunięta. Bramki zielone (ruff, mypy --strict,
  lint-imports, pytest: 575 passed).

### REF-370 — `table_writers.py`: funkcje jako metody pisarza tabel

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenia użytkownika
2026-12-24 dla `pipeline/source_words/table_writers.py`.

- [x] `_prune_lifted_mappings` → `prune_lifted_mappings`.
- [x] `open_writer` → metoda klasowa `SampledTsvWriter.open` w
  `core/io/sampled_tsv_writer.py`.
- [x] Siedem funkcji `*_summary` (`deferred_summary`,
  `deferred_forms_summary`, `dictionary_summary`, `companion_summary`,
  `etymology_nodes_summary`, `etymology_links_summary`,
  `form_headers_summary`) jako metody nowej klasy
  `TableTsvWriter(SampledTsvWriter)` w
  `source_words/table_tsv_writer.py`. Nie mogą trafić wprost do
  `SampledTsvWriter`, bo potrzebują stałych kolumn z `pipeline`, a
  `core` nie może go importować (kontrakt `lint-imports`).
  `companion_summary` i `form_headers_summary` są statyczne, bo
  dostają też `writer=None`.
- [x] `TableWriters` otwiera i przechowuje `TableTsvWriter`. Usunąć
  eksporty `open_writer` i `deferred_summary` z `source_words`.
  Bez aliasów.
- Metoda `deferred_summary` w `plwordnet_writer_base.py` to coś innego
  i zostaje.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`
  i `test_singleton_lists.py`.
- Wykonanie (2026-12-25): REF-370a i REF-370b zakończone.
  `_prune_lifted_mappings` → `prune_lifted_mappings` (commit `2b2d73ef`).
  Siedem funkcji `*_summary` przeniesione do
  `source_words/table_tsv_writer.py` jako metody klasy
  `TableTsvWriter(SampledTsvWriter)`; `companion_summary` i
  `form_headers_summary` jako `@staticmethod`. Pola `TableWriters` i
  helpery zmienione na `TableTsvWriter`, wywołania `.open(...)` na
  `TableTsvWriter.open(...)`. Eksport `deferred_summary` usunięty z
  `source_words/__init__.py` (bez aliasów). Bramki zielone: ruff,
  mypy --strict (274 plików), lint-imports, pytest 575 passed.

### REF-371 — podzielić `TableWriters` na mniejsze klasy

Zaktualizowane 2026-12-26: na `master` usunięto zapis kolokacji
(`fd350a4e`) i klasę `CompactedRows`, więc klas `RelatedCollocations`
i `CompactedRows` nie ma.

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24: `TableWriters` to god object (dziś 115 pól, 107 metod, ok.
2850 linii). Przenieść do osobnego pliku i podzielić na części
o mniejszej odpowiedzialności. Po REF-370.

Pakiet `source_words/table_writers/`, po jednej klasie na moduł.
`TableWriters` w `table_writers.py` zostaje koordynatorem. Każda część
ma własny stan, zapis i fragment streszczenia. Liczniki i słowniki
pisarzy dostają `field(default_factory=dict)`, więc znikają puste
argumenty w `export_table`.

| Klasa | Zakres (dzisiejsze pola i metody) |
| --- | --- |
| `ColumnLayout` | układ kolumn i podziały: `_matching_split`, `_sidecar_name`, `_part_has_col`, `_companions_for`, `_constants_for`, `_dict_specs_for`, `_derived_head_cols_for`, `_is_paradigm`, `_is_records`, `_strips_head_tags`, `_derives_inflection`, `_moves_etymology`, `_relocated`, `_derived_elsewhere`, `_columns_for`, `_kept_columns_for`, `_omitted_for`, `_dedup_available_cols` |
| `TableFiles` | `root`, `source`, `public`: `_public_row`, `_write_row`, `_sidecar_writer`, `_related_file` |
| `RowChecks` | decyzja o odłożeniu: `_prepare_row`, `_deferral_trigger`, `_split_deferral`, `_source_deferral`, `_check_post_prepare_deferral`, `_paradigm_mismatch`, `_check_etymology`, `_validate_derived_prefixes`, `_check_mapped_for_row`, `_record_mapped` |
| `DeferredRows` | `deferred`, `deferred_by_*`: `_write_deferred` |
| `CellCleanup` | `compact_*`, `unquoted_json`, `text_cleanup*`, `conditional_defaults`: `_compact_scalars`, `_clear_null_cells`, `_compact_sense_index_cell`, `_compact_pl_cells`, `_apply_text_cleanup`, `_count_placeholders`, `_apply_empty_and_compact_metadata` |
| `ListCleanup` | `template_filters`, `tmpl_filtered_*`, `dedup_*`, `uniform_lists`, `seen_rows`, `dropped_dup_rows`: `_filter_templates`, `_deduplicate_lists`, `_is_duplicate_row`, `_clean_etymology_active` |
| `Dictionaries` | `dict_*`: `_dict_key`, `_intern_dict_value`, `_encode_dictionaries` |
| `Companions` | `companion_*`: `_companion_writer`, `_companion_row_key`, `_write_companions` |
| `SharedCells` | `shared_*`, `split_ids`: `_stored_names`, `_stored_values`, `_apply_shared_metadata` |
| `DeferredForms` | `deferred_forms*`: `_deferred_forms_writer`, `_write_deferred_forms` |
| `FormHeaders` | `form_header*`: `_extract_form_headers`, `_write_form_headers` |
| `FormExceptions` | `forms_source*`, `forms_s*_*`: `_extract_forms_source`, `_extract_forms_sense_index`, `_apply_forms_*_metadata` |
| `DerivedHeads` | `derived_head_rules`, `head_*`: `_extract_derived_heads`, `_apply_head_metadata` |
| `Paradigms` | `alternatives`, `inflection_exceptions`, `long_etymology`: `_write_alternatives`, `_alternatives_key`, `_compact_records`, `_write_long_etymology`, `_apply_paradigm_metadata` |
| `EtymologySidecars` | `etymology_*`, `deferred_links`: `_write_etymology_nodes`, `_write_etymology_links`, `_write_deferred_links`, `_constant_node_columns`, `finalize_etymology_nodes`, `_apply_etymology_links_metadata` |
| `RelatedSidecars` | `related_*`: `_write_related`, `_write_related_phrases`, `_write_related_list`, `_intern_related_tags`, `_apply_related_metadata` |
| `PlCleanup` | `pl_*`: `_clean_pl_forms`, `_defer_pl_items`, `_defer_listed_items`, `_write_pl_deferred`, `_apply_pl_deferred_metadata`, `_write_pl_etymology`, `_apply_pl_etymology_metadata` |
| `UwSidecars` | `uw_*`: `_clean_uw`, `_apply_uw_metadata` |

W koordynatorze zostają `write`, `write_kept`, `_transform_active_row`,
`_header`, `active_summary`, `_finish_active_summary`, `_plwn_columns`,
`_plwn_summary` i składanie metadanych kolumn (`_apply_column_metadata`,
`_apply_derived_metadata`, `_apply_collection_metadata`,
`_apply_derived_row_metadata`).

Kroki, każdy osobnym commitem z zielonymi bramkami:

- [x] 1. Utworzyć pakiet i przenieść `TableWriters` bez zmian.
- [x] 2. `ColumnLayout` i `TableFiles` (używają ich pozostałe części).
- [x] 3. `RowChecks` i `DeferredRows`.
- [x] 4. `CellCleanup` i `ListCleanup`.
- [x] 5. `Dictionaries`, `Companions`, `SharedCells`.
- [x] 6. `DeferredForms`, `FormHeaders`, `FormExceptions`,
  `DerivedHeads`, `Paradigms`.
- [x] 7. `EtymologySidecars`, `RelatedSidecars`, `PlCleanup`,
  `UwSidecars`.

Zasady:

- Kolejność kroków w `_transform_active_row` bez zmian.
- Kolejność kluczy w `SUMMARY.yaml` bez zmian. Fragmenty różnych części
  się przeplatają, więc części dają małe metody, a koordynator woła je
  w dzisiejszej kolejności.
- Bez aliasów, nowych `noqa` i `type: ignore`.
- Podział nie był prototypowany. Tabela pochodzi z analizy pól
  używanych przez metody (stan 2026-12-25); przydział można
  skorygować, jeśli zmniejszy to zależności między częściami.
- Porównanie wyników etapu 00b robi orkiestrator, nie wykonawca zadania.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`,
  `test_token_rows.py` i `test_singleton_lists.py`.
- Wykonanie (2026-12-25): kroki 1–7 zakończone. Ostatni krok
  (REF-371g5) przeniósł `_clean_uw` i `_apply_uw_metadata` do
  `table_writers/uw_sidecars.py` jako metody `clean_uw` i
  `apply_uw_metadata` klasy `UwSidecars`; `TableWriters` tworzy ją w
  `__post_init__` i woła przez `self.uw_sidecars`. Kolejność kroków w
  `_transform_active_row` i kluczy SUMMARY.yaml bez zmian; bez
  `noqa`, `type: ignore` i aliasów. Bramki zielone: ruff check,
  ruff format, mypy --strict (297 plików), lint-imports (2 umowy),
  pytest (727 passed).

### REF-372 — `source_words/functions.py`: metody `RawSource` i `TableWriters`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenia użytkownika
2026-12-24. `export_source_words` przenosi REF-317. Kod CCPL
i plWordNet z tego pliku przenoszą REF-380 i REF-379.

- [x] `table_rows`, `export_table`, `export_source` jako metody
  `RawSource`. Przenieść przy tym klasę z `word_extraction/` do
  `source_words/raw_source.py`: w starym miejscu import kodu etapu 00b
  daje cykl. Bez reeksportu; poprawić importy w `parsed_sources`,
  `types.py`, ekstraktorach i testach.
- [x] Zamiast krotek zwracać klasy `SourceRow(key, row, context=None)`
  (`table_rows` i wiersze CCPL) oraz
  `ExportedSource(source, tables, rows, deferred)` (`export_source`),
  w osobnych modułach. `export_table` nadal zwraca słownik tabel.
- `RowFolder.fold` w `pipeline/derived_rows.py` rozpakowuje dziś pary
  `(klucz, wiersz)`; ma czytać `item.key` i `item.row`. `SourceRow`
  importować tam tylko pod `TYPE_CHECKING`.
- [x] `_write_table_rows` → `TableWriters.write_rows`,
  `_collect_table_summaries` → `TableWriters.collect_summaries`
  (bez parametru `plwn_writer`, który jest polem klasy).
- `_make_plwn_writer`, `_attach_plwn_links`, `_iter_ccpl_rows`,
  `_with_synthetic_columns` i `_row_folder` zostają w `functions.py`
  jako funkcje pomocnicze.
- `tests/test_run_pipeline.py` podmienia `export_source` przez
  `monkeypatch`; po zmianie ma podmieniać `RawSource.export_source`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`,
  `test_ccpl_cleanup.py`, `test_plwordnet_cleanup.py`
  i `test_run_pipeline.py`.
- Wykonanie (2026-12-25): kroki a–c zakończone (98ae76d1, 4cf32408,
  c001cbc8 i REF-372c: `write_table_rows`/`collect_table_summaries`
  jako `TableWriters.write_rows`/`collect_summaries`); bramki zielone
  (ruff, mypy --strict, lint-imports, pytest 727).

### REF-373 — `word_extraction/raw_records.py`: metody `Record`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

- [x] Przenieść wszystko, co tworzy `Record`, do
  `word_extraction/record.py` jako metody klasowe:

  | Funkcja | Metoda |
  | --- | --- |
  | `read_raw_records` | `Record.read` (istnieje, przejmuje treść) |
  | `read_jsonl_records` | `Record.read_jsonl` |
  | `read_tsv_records` | `Record.read_tsv` |
  | `_restore_defaults` | `Record._restore_defaults` |
  | `_restore_derived_rows` | `Record._restore_derived_rows` |

- [x] Usunąć z `Record.read` import lokalny i `# noqa: PLC0415`: gdy
  `raw_records.py` nie importuje `Record`, cykl znika.
- [x] Usunąć eksporty trzech funkcji z `word_extraction/__init__.py`,
  bez aliasów. Testy i docstringi w `token_rows/__init__.py`
  i `source_words/__init__.py` przestawić na `Record.read`.
- [x] Funkcje, które woła teraz `record.py`, upublicznić (bez
  podkreślenia): w `raw_records.py` `_parse_jsonl_rows`,
  `_restore_cells`, `_needs_restore_cells`, `_restore_ids`,
  `_merge_side_tables` i `_stored_cells`.
- [x] `_RESTORE_CELL_KEYS` → `RESTORE_CELL_KEYS` w
  `word_extraction/constants.py`.
- W `read_tsv` zmienną lokalną `needs_restore_cells` nazwać
  `restoring`. Pod nazwą funkcji dałaby `UnboundLocalError`.
- W `raw_records.py` zostają przywracanie komórek,
  `read_scattered_rows` i `native_columns`; dostosować docstring modułu.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`,
  `test_singleton_lists.py`, `test_token_rows.py`,
  `source_modules/test_sgjp.py` i `source_modules/test_polimorf.py`.
- Wykonanie (2026-12-25): kroki a i b — funkcje pomocnicze
  upublicznione w `raw_records.py`, `RESTORE_CELL_KEYS` w
  `constants.py`, a `read_raw_records`, `read_jsonl_records`,
  `read_tsv_records`, `_restore_defaults` i `_restore_derived_rows`
  jako metody `Record` w `record.py`; cykl importów zniknął,
  `raw_records.py` nie importuje `Record`; testy i docstringi
  przepisane na `Record.read`. Bramki zielone (727 testów).

### REF-374 — ekstraktory 00b: metody `RawSource`, kod w pakietach

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenia użytkownika
2026-12-24. Po REF-372 (`RawSource` w `source_words/raw_source.py`)
i REF-353 (rodzina `kaikki`).

- [x] `native_words` i `extract_words` jako metody `RawSource`. Pakiety
  źródeł rejestrują `partial(RawSource.native_words, …)`,
  a `parsed_sources` i testy wołają `raw.extract_words(directory)`.
- [x] Usunąć `word_extraction/functions.py`. W `native.py` zostaje tylko
  `native_names`, której polecenie nie obejmuje (używają jej też
  ekstraktory Kaikki, `polish_wfn` i `nkjp1m`); zmienić docstring.
- [x] Przenieść `word_extraction/kaikki.py` do
  `source_modules/_families/kaikki/extractor.py`, bo używają go oba
  źródła Kaikki.
- [x] Usunąć eksporty przeniesionych nazw z
  `word_extraction/__init__.py`, bez aliasów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/`,
  `test_source_words.py`, `test_token_rows.py`
  i `test_source_modules.py`.

### REF-375 — `Inflection` jako klasa z nazwanymi polami

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24. Metoda `record_into` odpada: jej treść (zbieranie par dla
etapu 02) usunięto z `master`.

- [x] Alias `Inflection` w `core/types.py` zamienić w tym samym pliku na
  `NamedTuple` z polami `lemmas`, `meta` i `tag`. Osobny moduł wymagałby
  nowego `# noqa: TC001` w `readers/base/entry.py`, bo
  `get_type_hints(Entry)` potrzebuje importu w czasie działania.
- [x] Zamiast krotek tworzyć `Inflection(...)`: `tab_entry` (rodzina
  `morfeusz`), adaptery `nkjp1m` i `unisegments_metamorphosis` oraz testy
  `test_parsed_sources.py`. W `test_canonical_word.py` czytać
  `first.inflection.lemmas` zamiast `[0]`.
- Zapis się nie zmienia: `json.dumps` i `pyarrow` traktują `NamedTuple`
  jak krotkę. `inflection` zostaje poza `NESTED`.
- Koszt: utworzenie obiektu trwa 93–96 ns zamiast 14 ns, czyli ok. 0,8 s
  więcej na 10 mln wierszy z fleksją.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_canonical_word.py`,
  `test_parsed_sources.py` i `test_entry_schema.py`.

### REF-377 — `pipeline/types.py` bez importów z modułów `pipeline/`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

- [x] `src/polmorfex/pipeline/types.py` nie może importować niczego
  z `polmorfex.pipeline`, także pod `TYPE_CHECKING`. Dziś importuje
  `RawSource` i `WordTable`. Importy z `core` i `readers` zostają.
- [x] Alias `Extractor`, który z nich korzysta, przenieść do nowego
  `word_extraction/types.py` i poprawić import w
  `word_extraction/registry.py`, bez reeksportu w `types.py`. Import
  `RawSource` ma iść z miejsca, w którym klasa jest po REF-372.
- [x] Sprawdzić, że po REF-342 i REF-352 w `types.py` nie zostały
  `Adapter`, `RowAdapter`, `Splitter` ani `SenseRelation`; jeśli
  zostały, przenieść je według tych zadań.
- [x] Dodać do `.importlinter` kontrakt, który pilnuje tej reguły:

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

- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.
- Wykonanie (2026-12-26): alias `Extractor` przeniesiony do
  `word_extraction/types.py` z importem `RawSource` z
  `source_words/raw_source.py`; `pipeline/types.py` bez importów z
  `pipeline`; kontrakt `types-bez-pipeline` w `.importlinter`. Brak
  `Adapter`, `RowAdapter`, `Splitter`, `SenseRelation`. Bramki (ruff,
  ruff format, mypy --strict, lint-imports) zielone, 727 testów
  przeszło.

### REF-378 — podzielić 10 modułów `pipeline/` na pakiety

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

- [x] Zamienić każdy z poniższych modułów w pakiet o tej samej nazwie,
  z układem: `constants.py`, `functions.py`, `types.py`, `errors.py`
  (tylko gdy jest co w nich umieścić) i po jednym module na klasę.

  | Moduł w `pipeline/` | Linie | Klasy | Poza `constants`/`functions` |
  | --- | ---: | ---: | --- |
  | `form_cleanup` | 1205 | 14 | — |
  | `etymology_cleanup` | 931 | 6 | `errors.py` (`EtymologyParseError`) |
  | `related_cleanup` | 497 | 7 | — |
  | `pl_cleanup` | 459 | 3 | — |
  | `sense_id` | 455 | 2 | — |
  | `form_headers` | 437 | 3 | — |
  | `inflected_cleanup` | 350 | 2 | — |
  | `text_cleanup` | 327 | 3 | — |
  | `sample_words` | 100 | 0 | `types.py` (`RecordWords`) |
  | `nested_columns` | ok. 60 | 1 | bez `constants.py` |

- `__init__.py` każdego pakietu eksportuje publiczne nazwy, więc importy
  `from polmorfex.pipeline.<nazwa> import …` działają bez zmian.
- Nazwy prywatne używane po podziale przez inny moduł stają się
  publiczne, bez aliasów, m.in. klasy `_ExceptionStreamRestorer`,
  `_SectionState`, `_HtmlTextStripper` i `_GroupStream` oraz wyrażenia
  regularne i funkcje pomocnicze. `HtmlTextStripper` potrzebuje wtedy
  docstringa `__init__` (D107).
- `RecordType` z `nested_columns.py` jest dziś protokołem zdefiniowanym
  pod `TYPE_CHECKING`. We własnym module ma być zwykłą klasą
  (`Protocol` importowany w czasie działania). `to_arrow`, `pruned`,
  `render_json` i `RecordValue` przenosi wcześniej REF-354.
- Nowe `constants.py` mają mieć `__all__` (REF-298).
- [x] Poprawić odnośniki w `README.md`, `docs/00c-audyt.md` i wiki.
- `form_cleanup/functions.py` i `etymology_cleanup/functions.py`
  pozostaną duże; polecenie nie obejmuje ich dalszego podziału.
- Zadanie wykonywać modułami, każdy osobnym commitem z zielonymi
  bramkami.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_singleton_lists.py`,
  `test_nested_columns.py` i `test_source_words.py`.
- Wykonanie (2026-12-26): wszystkie 10 modułów podzielone na pakiety
  krokami REF-378a–j8; ostatni krok j8 przeniósł klasy i helpery
  `form_cleanup` do modułów pakietu; bramki zielone.

### REF-379 — kod plWordNet z `pipeline/` do pakietu źródła

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24. Po REF-371, REF-372 i REF-373.

- [ ] Przenieść `pipeline/plwordnet_cleanup.py`,
  `pipeline/plwordnet_relations.py` i `pipeline/plwordnet_writer_base.py`
  do `source_modules/plwordnet/cleanup/`, bez reeksportów, z układem jak
  w REF-378: `constants.py`, `functions.py` i moduł na każdą klasę.
  `PLWN_DC` trafia do `source_modules/plwordnet/constants.py`.
- [ ] `pipeline` nie importuje pakietów źródeł, więc dodać w
  `source_words/hooks.py` rejestr `SOURCE_EXPORTS` fabryk klasy, która
  trzyma stan eksportu jednego źródła (protokół `SourceExport`):
  - `encoder(table, columns, …)` — koder tabeli albo `None` (protokół
    `TableEncoder`: `columns`, `summary_key`, `write_row`, `summary`,
    `deferred_summary`), dziś `_make_plwn_writer`,
  - `finish(root, tables, public)` — tabele wspólne dla całego źródła,
    dziś `_attach_plwn_links`.

  Implementuje ją klasa w pakiecie `plwordnet`; zastępuje parametr
  `PlwnState | None` i pary `options` w `export_table`.
- [ ] W `word_extraction/hooks.py` dodać rejestr `ROW_RESTORES` klas
  scalających tabele towarzyszące przy odczycie; zarejestrować
  `PlWordNetSynsetMerger` i `PlWordNetEntryMerger`.
- [ ] W rdzeniu nazwy `plwn_*` zastąpić ogólnymi (np. `plwn_writer` →
  `encoder`, `_plwn_columns` → `_encoded_columns`, `_plwn_summary` →
  `_encoded_summary`).
- W `Record.read_tsv` pętla po klasach scalających może przekroczyć
  limit złożoności (C901); wydzielić ją do funkcji
  (`merge_companions`).
- Zachować kolejność kluczy w `SUMMARY.yaml`, nazwy plików i kolumn.
- Poprawić importy w `tests/test_plwordnet_cleanup.py`
  i `tests/test_singleton_lists.py`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `source_modules/test_plwordnet.py`,
  `test_plwordnet_cleanup.py` i `test_source_words.py`.

### REF-380 — kod CCPL z `pipeline/` do pakietu źródła

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24. Po REF-372 i REF-379.

- [ ] Przenieść `pipeline/ccpl_cleanup.py` do `source_modules/ccpl/`,
  bez reeksportu. Układ jak w REF-378: podpakiet `cleanup/`
  z `constants.py`, `functions.py` i `token_context.py`
  (`CcplTokenContext`).
- [ ] Dodać w `source_words/hooks.py` rejestry:
  - `ROW_ITERATORS` — wiersze tabeli (`SourceRow`) z kontekstem
    kontroli; tu trafia `_iter_ccpl_rows` jako `iter_ccpl_rows`
    w `source_modules/ccpl/rows.py`,
  - `DEFERRAL_CHECKS` — zależne od źródła powody odłożenia wiersza.
- [ ] `TableWriters.ccpl_context` zastąpić przez
  `row_context: object`. `ccpl_deferral_hit` ma przyjmować
  `context: object` i zawężać go przez `isinstance`; węższy typ
  parametru odrzuca `mypy`.
- [ ] Zmienić import w `tests/test_ccpl_cleanup.py`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_ccpl_cleanup.py`
  i `source_modules/test_ccpl.py`.

### REF-381 — flagi z `readers/base/tags.py` jako metody `InflectionMeta`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

- [ ] Przenieść do `InflectionMeta`
  (`readers/base/inflection_meta.py`) jako metody klasowe
  i usunąć funkcje:

  | Funkcja | Metoda |
  | --- | --- |
  | `common_lemma_pos_flag(pos)` | `InflectionMeta.from_lemma_pos(pos)` |
  | `qualifier_meta(raw_qual)` | `InflectionMeta.from_qualifiers(raw_qual)` |

- [ ] Zaktualizować wywołania w `tab_meta` (jedyny użytkownik; po
  REF-301 w rodzinie `morfeusz`) oraz usunąć eksporty
  z `readers/base/__init__.py`, bez aliasów.
- `InflectionMeta` to `IntEnum`; metody klasowe nie stają się elementami
  wyliczenia. Stałe `COARSE_*` i `*_QUALIFIERS` importować
  z `readers/base/constants.py`, które nie importuje `inflection_meta`,
  więc cykl nie powstaje.
- Zachować kolejność sprawdzania: części mowy (`N`, `J`, `R`, `V`)
  i kwalifikatory (dawne, gwarowe, rzadkie, bez kwalifikatora).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-383 — funkcje Kaikki i list afiksów do rodzin źródeł

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24. Każdy kod obsługuje dwa źródła, więc trafia do
`source_modules/_families/` (SRC-00), a nie do pakietu jednego źródła.
Po REF-301 i REF-353.

- [ ] Przenieść, bez reeksportów w `readers`:

  | Dziś w `readers/lexical/` | Nowe miejsce w `source_modules/_families/` |
  | --- | --- |
  | `kaikki_rich/` | `kaikki/rich/` |
  | z `functions.py`: `_kaikki_holder_links`, `kaikki_links`, `kaikki_tags`, `kaikki_affix_entry`, `kaikki_entries` | `kaikki/entries.py` |
  | z `functions.py`: `qualifiers`, `affix_kind`, `etymology` | `kaikki/entries.py` (służą tylko temu kodowi) |
  | z `functions.py`: `wiktionary_affix_entries` | `wiktionary_affixes/entries.py` |

- [ ] Stałe z `readers/lexical/constants.py` przenieść do
  `_families/kaikki/constants.py`. Wyjątek: `KAIKKI_NOT_FORMS` nie ma
  użytkownika — usunąć razem z eksportem.
- [ ] Pakiet `readers/lexical/` jest po tym pusty (`tab_entry` przenosi
  REF-301), więc go usunąć.
- [ ] Zaktualizować importy w pakietach `kaikki_enwiktionary`,
  `kaikki_plwiktionary`, `wiktionary_prefixes`, `wiktionary_suffixes`,
  w adapterach rodzin i w testach (`test_rich_sources.py`,
  `test_kaikki_rich_00c.py`).
- [ ] Poprawić odnośniki w `docs/00c-audyt.md` i wiki.
- `pipeline` i `readers` nie mogą importować `source_modules`.
  `lint-imports` tego nie wykryje, bo kontrakt warstw pomija
  `source_modules`, więc sprawdzić
  `grep -rn "import.*source_modules" src/polmorfex/readers src/polmorfex/pipeline`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_rich_sources.py`,
  `test_kaikki_rich_00c.py`, `tests/source_modules/`
  i `test_source_modules.py`.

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

- [x] Na branchach źródeł przenieść ten kod do pakietu źródła
  (`source_modules/mtg_sociolect_wojcik/constants.py`,
  `source_modules/psychatog_mtg_slang/functions.py`) i poprawić importy
  w `reader.py`, `adapter.py`, `raw_export.py` i `extractor.py`. Commit
  na każdym z dwóch branchy, bez pushu.
- [x] Na `master` usunąć cały pakiet `readers/texts/` (także
  `functions.py`, martwy tak samo jak stałe) oraz eksport `MTG_ENTRY`
  z `readers/__init__.py`.
- Cel: ponowne włączenie źródła (SRC-00) nie może wymagać kodu
  usuniętego z rdzenia. Sprawdzić to próbnym merge'em brancha do kopii
  `master`: pakiet źródła ma się importować, bez przywracania
  `readers/texts/`.
- Pozostałe branche `source/*` też mają kopie obu pakietów (powstały
  później z `master`). Nie są branchami tych źródeł — nie zmieniać.
- `tokens` i wyrażenia tokenów są na gałęziach w
  `_families/token_corpora/` (2026-12-24).
- Punkt inspekcji PyCharm o zbędnych ucieczkach wskazuje
  `readers/texts/constants.py` l. 6; po usunięciu pominąć go na `master`.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`; `grep -rn "readers.texts\|MTG_" src tests` na
  `master` nic nie zwraca.

### REF-387 — `__init__.py` pakietów źródeł tylko z importem i eksportem

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24 dla wszystkich pakietów w `source_modules/`.

13 pakietów wykonuje rejestracje wprost w `__init__.py`: `ccpl`,
`kaikki_enwiktionary`, `kaikki_plwiktionary`, `morphynet`, `nkjp1m`,
`obserwatorium_uw`, `plwordnet`, `polimorf`, `polish_wfn`, `sgjp`,
`unisegments_metamorphosis`, `wiktionary_prefixes`,
`wiktionary_suffixes`.

- [ ] W każdym z tych pakietów przenieść rejestracje, z ich danymi
  i potrzebnymi importami, do nowego `registrations.py`. Zachować
  kolejność i argumenty.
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
  odkrywająca pakiety zostaje. Pakiety `_families/` niczego nie
  rejestrują.
- Nikt spoza pakietów nie importuje nazw wprost z ich `__init__.py`,
  więc inne importy zostają.
- [ ] Opisać układ na stronie wiki „Moduły źródeł”.
- Na gałęziach `source/*` pakiety źródeł wyłączonych mają stary układ;
  po ich ponownym włączeniu przenieść rejestracje tak samo (zapisać to
  na tej samej stronie wiki).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_modules.py`,
  `test_source_registry.py` i `tests/source_modules/`; zawartość
  rejestrów przed i po ma być taka sama.

### REF-389 — stałe `WFN_*` do `polish_wfn/constants.py`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

- [ ] Przenieść `WFN_RAW_COLUMNS` z
  `source_modules/polish_wfn/raw_export.py` do nowego
  `source_modules/polish_wfn/constants.py` (z `__all__`, REF-298)
  i importować ją w `raw_export.py`. Wartość i kolejność kolumn bez
  zmian.
- [ ] Przenieść tam też `WFN_MEMBER` z `pipeline/polish_wfn/constants.py`:
  czytają ją tylko `raw_export.py` i
  `tests/source_modules/test_polish_wfn.py`.
- [ ] Usunąć pakiet `pipeline/polish_wfn/`. Druga jego stała,
  `WFN_PARENT`, nie ma użytkowników.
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

- [x] Przenieść `EXAMPLES_HEADING_RE` do
  `source_modules/ojikm_slownik/constants.py` (z `__all__`, REF-298)
  i poprawić import w `fetcher.py`. Wyrażenie bez zmian.
- [x] Na branchu `source/ojikm_korpus` zmienić w
  `source_modules/ojikm_korpus/fetcher.py` import `MULTI_SPACE_RE` na
  `polmorfex.sources.local_fetchers.http`. Commit na branchu, bez pushu.
  Po REF-391 właściwym modułem jest
  `polmorfex.sources.local_fetchers.constants`.
  Inne branche `source/*` mają kopie tego pakietu, ale nie są branchami
  tego źródła — nie zmieniać.
- [x] Usunąć `sources/local_fetchers/ojikm.py` na `master`.
- Powiązane: REF-385 (podobne porządkowanie branchy). Od 2026-12-24
  `ojikm_slownik` jest na gałęzi `source/ojikm_slownik`.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`; `grep -rn "local_fetchers.ojikm" src tests` nic
  nie zwraca. Próbny merge `source/ojikm_korpus` do kopii `master`:
  pakiet źródła ma się importować.

### REF-393 — funkcje z `sources/manifest.py` do `SourceManifest`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

- [ ] Usunąć z `sources/manifest.py` i z eksportów `sources/__init__.py`
  dwie funkcje, które tylko delegują do metod, bez aliasów:

  | Funkcja | Zamiast niej | Wywołania |
  | --- | --- | --- |
  | `load_manifest(path)` | `SourceManifest.load(path)` | `discover_manifests`, `test_sources.py`, `test_helpers.py` |
  | `resolve_file_path(manifest, item, downloads_dir)` | `manifest.resolve_file(item, downloads_dir)` | eksport etapu 00a (`pipeline/raw_sources/`) |

- `is_reference_file`, `discover_manifests`, `select_manifests`
  i `raw_source_path` zostają w `manifest.py`.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_sources.py`,
  `test_raw_sources.py` i `test_source_registry.py`;
  `grep -rnwE "load_manifest|resolve_file_path" src tests`
  nic nie zwraca.

### REF-394 — usunąć puste moduły testów

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

- [ ] Usunąć `tests/test_word_readers.py` i `tests/test_polish_wfn.py`.
  Oba zawierają tylko docstring, bez testu i pomocnika, więc pokrycie
  się nie zmienia. Testy WFN są
  w `tests/source_modules/test_polish_wfn.py` i zostają.
- Zadania SRC wymieniają `test_word_readers.py` wśród „testów do
  przeniesienia lub rozdzielenia”. Nie ma w nim czego przenosić — te
  wzmianki pominąć.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów przed i po);
  `grep -rn "test_word_readers" tests` nic nie zwraca.

### REF-395 — rozdzielić `tests/test_singleton_lists.py`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

Plik ma ok. 6250 linii i 55 testów. Tylko kilka testuje sam
`pipeline/singleton_lists`; reszta sprawdza etap 00b konkretnych źródeł,
więc trafia obok ich testów.

- [ ] Rozłożyć testy na pliki według przydziału poniżej. Ciał testów
  i nazw nie zmieniać; każdy nowy plik dostaje docstring modułu i tylko
  potrzebne importy.
- [ ] Funkcje pomocnicze: `make_sense` do
  `test_kaikki_enwiktionary_etymology.py` (jedyni użytkownicy).
  `adecl_paradigm`, `us_rec` i `_without_html` są potrzebne w dwóch
  plikach, więc przenieść je do `tests/test_helpers.py`
  (`_without_html` pod nazwą `without_html`).
- Istniejących plików w `tests/source_modules/` nie rozbudowywać; nowe
  testy mają osobne pliki, żeby żaden nie urósł ponownie.
- Weryfikacja: nazwy testów z `uv run pytest --collect-only -q` są przed
  i po te same (porównać bez ścieżek plików), `uv run pytest -q`,
  `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`.

Przydział testów:

`test_singleton_lists.py`:

- `test_unwrap_and_rewrap_cell_preserves_types`
- `test_unwrap_and_rewrap_cell_nested_depth`
- `test_unwrap_cell_flags_multi_element_and_rejects_non_list`
- `test_unwrap_row_preserves_all_original_columns_when_deferred`
- `test_cell_has_non_null_and_sparse_hits`
- `test_collapse_uniform_lists`
- `test_fill_json_shape_preserves_nesting_and_nulls`
- `test_prefix_regex_groups_keep_results`

`test_singleton_lists_sources.py`:

- `test_stage00b_nested_objects_roundtrip_all_sources`
- `test_stage00b_sparse_deferral_for_uw_and_plwordnet`
- `test_stage00b_unwraps_new_singleton_lists_and_defers_multi`

`source_modules/test_ccpl_stage00b.py`:

- `test_ccpl_build_token_accepts_unwrapped_lex_cells`
- `test_stage00b_ccpl_unwraps_and_defers_multi_lex`
- `test_stage00b_ccpl_defers_merged_tokens`

`source_modules/test_unisegments_metamorphosis_stage00b.py`:

- `test_stage00b_unisegments_keeps_rare_ud_feats_active`

`source_modules/test_plwordnet_stage00b.py`:

- `test_stage00b_plwordnet_stage4_constants_id_and_strip`

`source_modules/test_wiktionary_affixes_stage00b.py`:

- `test_stage00b_wiktionary_affixes_cleanup_and_split`

`source_modules/test_obserwatorium_uw_stage00b.py`:

- `test_stage00b_uw_defers_sparse_and_missing_required`
- `test_stage00b_uw_deduplicates_rows_and_drops_constant_dataset`
- `test_stage00b_uw_unwraps_senses_and_spreads_labelled_fields`
- `test_stage00b_uw_leaves_the_html_in_stage00a`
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

### REF-396 — strategia `json_values` do `tests/helpers/`

Zaktualizowane 2026-12-25 do obecnego kodu (część o czytniku testowym
odpadła razem z jego klasą bazową). Polecenie użytkownika 2026-12-24.

- [ ] Utworzyć pakiet `tests/helpers/` z `__init__.py`, który tylko
  importuje i eksportuje.
- [ ] Przenieść strategię `json_values` z `tests/test_properties.py` do
  `tests/helpers/strategies.py`, a używaną przez nią stałą `TEXT` do
  `tests/helpers/constants.py`; test importuje obie z `tests.helpers`.
- `polmorfex.readers.base.json_values` to inna funkcja (czyta plik) —
  nie łączyć ich.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów),
  `uv run ruff check src tests`, `uv run mypy --strict src tests`.

### REF-397 — `tests/test_helpers.py` do pakietu `tests/helpers/`

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24.

Plik ma 1122 linie, żadnego testu i 64 definicje na poziomie modułu.

- [ ] Rozłożyć go na moduły pakietu `tests/helpers/` i usunąć
  `tests/test_helpers.py`. Ciał funkcji i nazw nie zmieniać.

- `constants.py`: `NKJP_COLUMNS`, `REPO_ROOT`, `SOURCES_DIR`, `DC`,
  `ENTRY`, `SYNSET`, `FULL_TOKEN`, `SENTENCE`, `TWO`, `NODES`, `ORIGIN`,
  `EXPECTED_SAMPLE_ROWS`, `USAGE_ERROR`, `PRAET`, `AGLT`, `Token`,
  `JSON_COLUMNS`, `CASES`, `UNCHANGED`
- `tables.py`: `read_jsonl`, `read_entries`, `decoded`
- `manifests.py`: `write_manifest`, `load_yaml_mapping`,
  `sources_write_manifest`, `singleton_lists_write_manifest`,
  `write_unsupported_source`
- `fixtures.py`: `create_fixture_sources`, `sources`, `staged`, `read`,
  `options`, `full_entry`
- `raw_exports.py`: `write_files`, `write_raw`, `write_raw_jsonl`,
  `export`, `export_files`, `write_reference_source`,
  `export_wordnet_xml`
- `ccpl.py`: `token`, `ccpl_record`, `sentence`, `error_record`,
  `extract`, `write_ccpl`, `token_node`, `ccpl_merge_sentence`, `merge`,
  `ccpl_merge_forms`, `tok`, `ccpl_recovery_forms`
- `nkjp.py`: `write_nkjp`, `export_nkjp`
- `cells.py`: `uw_cells`, `unisegments_cells`, `kaikki_cells` oraz
  pomocniki z REF-395 (`adecl_paradigm`, `us_rec`, `without_html`)
- `sampling.py`: `sample_words`, `sample_after`, `sample_words_sentence`
- `cli.py`: `parse_cli`

- [ ] `write_tsv`, `write_external_manifest` i `EXPECTED_LCP` nie mają
  użytkowników — usunąć zamiast przenosić.
- [ ] `tests/helpers/__init__.py`: tylko importy i `__all__`. Testy
  zmieniają jedynie `tests.test_helpers` na `tests.helpers`.
- [ ] **Uwaga na ścieżkę z `__file__`:** w `tests/helpers/constants.py`
  `REPO_ROOT` to `parents[2]`.
- Jeśli przydział daje cykl importów, przenieść pomocnika do modułu,
  który go używa.
- Weryfikacja: `uv run pytest -q` (ta sama liczba testów),
  `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`;
  `grep -rn "test_helpers" tests` nic nie zwraca.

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
  korpusy tokenów (ojikm_korpus), słowniki slangu
  (slangu_pl), XML (CCPL, KORBA: `xml_export.py`,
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
pakiety `source_modules/<id>/` z rejestracjami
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
  - bit `SourceFlag.POLISH_WFN`; kolejka `deferred/polish_wfn.tsv`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): zależność od `wiktionary_prefixes` i `wiktionary_suffixes` (listy afiksów) musi być jawna w SRC-00.
- Testy do przeniesienia lub rozdzielenia: `tests/test_polish_wfn.py`, `tests/test_public_projection.py`, `tests/test_raw_sources.py`, `tests/test_words.py`, `tests/test_golden.py`.
- Dokumentacja: sekcja WFN w `docs/00b-kolumny.md`; strona `etapy/02.md` w wiki.
- Manifest: `data/sources/lexical/polish_wfn/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `polish_wfn` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

Wykonanie częściowe (2026-12-23, `opencode`): czytnik, adapter 00c, ekstraktor 00b, parsery, funkcje i stałe czytnika, a dla ccpl pakiet `table/`, dla plWordNet normalizator, a dla źródeł lokalnych pobieracz — w `source_modules/<id>/`; testy źródła w `tests/source_modules/test_<id>.py`. Zostają w rdzeniu (do REF): moduły czyszczenia 00b (`ccpl_cleanup`, `plwordnet_cleanup`, `*_cleanup` Kaikki) wołane z `table_writers.py`, gałęzie MorphyNet i WFN w etapie 02 oraz `SourceSpec` siedmiu źródeł z bitem `SourceFlag`.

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
