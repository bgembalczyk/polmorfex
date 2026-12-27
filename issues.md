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

### REF-281 — A5-7: typowany odczyt kolumn PyArrow zamiast `cast(...)` (129 miejsc)

- [x] Inspekcja pokazała 88 × `PyInvalidCast` (np. `cast("list[str]", column.to_pylist())` gdzie IDE widzi `list[dict[str, object] | None]`) i 41 × `PyUnnecessaryCast`. Największe skupiska: `pipeline/plwordnet_cleanup.py` (17+15), `typed_segments/functions.py` (15), `form_cleanup.py` (12+5), `words/functions.py` (7), `related_cleanup.py` (6+3), `relations/functions.py` (5), `pl_cleanup.py` (5+3), `form_headers.py` (5), `etymology_cleanup.py` (4+3), `inflected_cleanup.py` (3).
- [x] Znaleźć istniejący helper odczytu kolumn (`grep -rn "to_pylist" src | head`) i wprowadzić w `core/io` jedną typowaną funkcję (np. `column_values(table, name, kind)` zwracającą `list[str]`/`list[str | None]`/`list[int]` po walidacji), a następnie zastąpić nią `cast(...)` w wymienionych plikach.
- [x] Nadmiarowe `cast` (PyUnnecessaryCast) usuwać tylko, gdy `mypy --strict` pozostaje zielony (mypy bywa bardziej restrykcyjny niż IDE).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.

- Wykonanie (2026-12-24): krok d — helpery `str_column`/`bool_column`/`int_column` z `polmorfex.core.io` (kroki a–c: `d6842de`, `08b6acb`, `bef85ca`) zastąpiły 50 wywołań `cast("list[str|bool|int]", ...to_pylist())` w 10 plikach: `form_cleanup.py` (12), `form_headers.py` (5), `related_cleanup.py` (6), `etymology_cleanup.py` (3), `inflected_cleanup.py` (1, wielolinijkowy), `sense_id.py` (2), `manual_segmentations/functions.py` (2), `word_relations/functions.py` (10), `word_extraction/raw_records.py` (1), `core/io/functions.py` (8). Zostawiono celowo casty spoza wzorca `to_pylist()`: `json.loads(...)` (np. `inflected_cleanup.py`, `etymology_cleanup.py`, `form_cleanup.py` — rzutowanie wyniku `Any`), dostęp do pól struktury/przesunięć (`.field(...)`, `.offsets` w `typed_segments/functions.py`, zgodnie z krokiem c), casty do `list[dict[str, str]]`, `list[object]`, `Mapping[...]`, `dict[str, Any]`, `YamlValue` oraz `frozenset(cast("list[str]", ...))` w `runner/functions.py`. Wpisów `PyUnnecessaryCast` nie usuwano — wszystkie dotyczą dokładnie tych kategorii castów, które pozostały; usunięcie ich osłabiłoby jawne dokumentowanie typów bez korzyści dla `mypy --strict`. Bramki zielone: ruff, ruff format, mypy --strict (443 plików), lint-imports, pytest (558 testów).

### REF-283 — A5-9: argumenty domyślne (mutowalne i jawnie równe domyślnym)

- [x] `PyDefaultArgument` (4): `pipeline/inflected_cleanup.py` l. 127, 130, 142 i `pipeline/form_headers.py` l. 159 mają jako wartość domyślną słownik-stałą (`POS_HEAD_ARGS2_DEFAULTS`, `HEAD_ARGS2_OVERRIDES`, `VERB_ASPECT_TABLE_TAGS`). Zamienić stałe na niemutowalne (`types.MappingProxyType`, krotki) przy definicji w `constants.py` albo użyć wzorca `None` + wartość wewnątrz.
- [x] `PyArgumentEqualDefault` (28): usunąć jawnie podane argumenty równe wartościom domyślnym w `core/io/functions.py` (5), `readers/base/files.py` (3), `core/sampling.py` (2), `core/io/sampled_line_writer.py` (2), `sources/local_fetchers/http.py` (2), `source_modules/korba/parsers.py` (2), `pipeline/raw_sources/xml_export.py` (2) oraz po jednym w: `etymology_cleanup.py`, `plwordnet/reader.py`, `bucket_spill.py`, `run_manifest/functions.py`, `inflectional_segmentation/processing_context.py`, `typed_segments/typed_segments_writer.py`, `typed_segments/functions.py`, `obserwatorium_uw/fetcher.py`, `tests/test_local_fetchers.py`, `tests/test_run_manifest.py`. Zachować argument, jeśli jawna wartość dokumentuje intencję (np. `strict=False` w `batched`) — wtedy pominąć i nie zmieniać.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`, `uv run mypy --strict src tests`, `uv run lint-imports`, `uv run pytest -q` (w tym `tests/test_golden.py`). Nie zmieniać `pyproject.toml`, konfiguracji ruff/mypy ani hooków, nie dodawać `noqa`, `type: ignore` ani komentarzy `# noinspection`; wynik działania programu nie może się zmienić.
- Wykonanie: kroki a (commit `2eb850d`) i b (commit `3646202`) pokryły 22 z 32 miejsc; krok c usunął jawną wartość domyślną w 8 pozostałych: `.encode("utf-8")`/`.decode("utf-8")` (`bucket_spill.py`, `run_manifest/functions.py`, `typed_segments/functions.py`, `typed_segments_writer.py`, `tests/test_local_fetchers.py`; domyślny encoding `str.encode`/`bytes.decode` to UTF-8), `convert_charrefs=True` w `super().__init__()` HTMLParser (`etymology_cleanup.py`, `obserwatorium_uw/fetcher.py`; domyślne od Pythona 3.5) oraz `"rb"` w `gzip.open` (`plwordnet/reader.py`; domyślny tryb). Zostawiono 2 z intencją dokumentującą jawność: `is_proper=False` w `processing_context.py` (bezpośredni kontrast z `is_proper=True` dla proper-citation poniżej) i `check=False` w `tests/test_run_manifest.py` (test celowo aserkuje niezerowy `returncode`). Bramki po kroku c: `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `lint-imports` i `pytest -q` (558 passed) — zielone.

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
- [x] Dokończyć upublicznienie klasy w
  `pipeline/etymology_cleanup/html_text_stripper.py`. Zmienić nazwę
  `_HtmlTextStripper` na `HtmlTextStripper`, dodać docstring
  `__init__` i zaktualizować wywołanie w `strip_html`. Zachować
  dotychczasowe wyniki parsowania HTML i normalizacji białych znaków.
- [x] Upublicznić wszystkie prywatne funkcje w
  `src/polmorfex/pipeline/etymology_cleanup/functions.py`
  (obecnie 12). Usunąć wiodący `_` z nazw, zaktualizować wywołania
  i importy oraz zachować sygnatury i wyniki przetwarzania etymologii.
- [x] Przenieść `_render_etymology_node` i `_set_template_arg` z
  `pipeline/etymology_cleanup/etymology_node_merger.py` do
  `pipeline/etymology_cleanup/functions.py` jako publiczne funkcje
  `render_etymology_node` i `set_template_arg`. Zaktualizować importy
  i wywołania w `EtymologyNodeMerger`. Zachować format renderowanych
  węzłów i sposób zapisu argumentów szablonu w komórkach wiersza.
- [x] Przenieść `default_link_page` i `link_anchor` z
  `pipeline/etymology_cleanup/etymology_link_row.py` do
  `pipeline/etymology_cleanup/functions.py`. Zaktualizować użycia
  w `EtymologyLinkRow` i `EtymologyLinkMerger`. Uwzględnić, że
  `functions.py` importuje `EtymologyLinkRow`, aby uniknąć cyklu
  importów. Zachować format stron rekonstrukcji i kotwic.
- [x] Upublicznić wszystkie prywatne stałe w
  `pipeline/etymology_cleanup/constants.py` (obecnie siedem). Usunąć
  wiodący `_` z nazw, dodać nowe nazwy do `__all__` i zaktualizować
  importy oraz użycia. Zachować dotychczasowe wartości i wzorce.
- [x] Uprościć typy wyników pięciu funkcji z
  `src/polmorfex/pipeline/etymology_cleanup/functions.py`
  (`_split_top_modifiers`, `clean_etymology_arg`,
  `_dedup_cleaned_templates`, `_clean_single_template`,
  `clean_etymology_row`). Tam, gdzie wynik składa się z kilku
  różnych wartości, użyć nazwanego typu z polami lub metody klasy
  zwracającej taki obiekt. Uwzględnić nazwy po upublicznieniu funkcji
  i zaktualizować wszystkie miejsca rozpakowujące wyniki.
- Weryfikacja obejmuje kolejność i indeksy węzłów po deduplikacji
  oraz zachowanie oryginalnego wiersza, gdy `clean_etymology_row`
  zgłasza kolumny do odłożenia. Uruchomić testy czyszczenia etymologii
  i standardowe bramki projektu.
- [x] Upublicznić cztery funkcje w
  `src/polmorfex/pipeline/form_cleanup/functions.py`. Zmienić nazwy
  `_flush_section`, `_apply_header_item`, `_starts_new_section`
  i `_covers_row_sense` na `flush_section`, `apply_header_item`,
  `starts_new_section` i `covers_row_sense`. Zaktualizować wywołania
  i zachować sygnatury oraz wyniki czyszczenia form.
- [x] Uprościć typy wyników ośmiu funkcji z
  `src/polmorfex/pipeline/form_cleanup/functions.py`
  (`filter_template_group`, `companion_tables_for`,
  `deduplicated_lists_for`, `deduplicate_list_group`,
  `deduplicate_row_lists`, `load_form_lists`, `split_deferred_forms`,
  `merge_deferred_forms`). W razie potrzeby użyć nazwanych typów
  z polami lub przenieść operacje do metod klas zwracających te typy.
  Rozważyć wspólny typ trzech zsynchronizowanych list `forms.*` dla
  `load_form_lists` i `merge_deferred_forms`. Zaktualizować wywołania.
- Weryfikacja obejmuje kolejność i synchronizację list, liczniki
  usuniętych pozycji, dopasowanie kolumn tabel towarzyszących oraz
  odzyskanie pierwotnych list po scaleniu odłożonych form. Uruchomić
  testy czyszczenia form i standardowe bramki projektu.
- [x] Przenieść `_iter_long_companion_file` z
  `pipeline/form_cleanup/companion_merger.py` do
  `pipeline/form_cleanup/functions.py` jako publiczne
  `iter_long_companion_file`. Uprościć typ wyniku przez nazwany typ
  elementu lub metodę klasy zwracającą takie elementy. Zaktualizować
  `CompanionMerger`, zachowując strumieniowy odczyt TSV, kolejność
  oraz grupowanie po numerze wiersza także na granicach partii.
- [x] Upublicznić `_split_id_parts`, `_split_plain_parts`,
  `_validate_id_invariants`, `_extract_stored_id_parts`
  i `_derive_part_value` w `src/polmorfex/pipeline/sense_id/functions.py`
  przez usunięcie wiodącego `_`. Zaktualizować wszystkie wywołania
  i zachować sygnatury oraz reguły rozbijania, walidacji i odtwarzania
  identyfikatorów.
- [x] Przenieść `_only_alternatives` z `singleton_lists/table_split.py`
  do `singleton_lists/functions.py` jako publiczną funkcję
  `only_alternatives`. Zaktualizować wywołanie w `TableSplit.matches`
  i zachować regułę, że wiersz musi mieć wyłącznie warianty z tagiem
  `alternative` i bez wartości w `forms.source`.
  Usunąć z `TableSplit.matches` lokalne importy `filter_template_group`
  i `cell_has_value` oraz związane z nimi `noqa: PLC0415`. Uporządkować
  zależności `form_cleanup` i `singleton_lists`, żeby potrzebne importy
  działały na poziomie modułu. Zachować filtrowanie ignorowanych
  szablonów i warunki kierowania wierszy do podtabel.
- [x] W `src/polmorfex/pipeline/singleton_lists/functions.py` zmienić
  `_is_excluded` na publiczne `is_excluded`. Uprościć typy wyników
  `filtered_values_for`, `filtered_value_patterns_for`,
  `filter_unwrapped_objects`, `unwrapped_labelled_for`,
  `filter_unwrapped_labelled` i `unwrapped_objects_for`, które dziś
  zwracają `dict[str, tuple[str, ...]]`. Zachować kolejność kolumn,
  filtrowanie wartości i wzorców oraz obsługę pomijanych kluczy i etykiet.
- [x] Przenieść `unwrap_row` i `join_unwrapped_objects` z tego samego
  modułu do klas wynikowych `UnwrappedRow` i `Row` jako metody klasowe.
  Zaktualizować wywołania, eksporty i testy. Zachować wykrywanie list
  wieloelementowych, odtwarzanie obiektów JSON i brak cykli importów.
- [x] W `src/polmorfex/pipeline/text_cleanup/functions.py` upublicznić
  funkcje `_clean_json_strings`, `_apply_char_cleanup`,
  `_strip_nested_strings`, `_apply_strip_cleanup`, `_apply_corrections`
  i `_apply_ellipsis_cleanup` przez usunięcie wiodącego `_`.
  Zaktualizować ich wywołania w module i zachować sygnatury oraz reguły
  czyszczenia tekstu.
- [x] Uprościć typy wyników `clear_placeholders`
  (`tuple[dict[str, str], int]`) i `clean_text_row`
  (`tuple[dict[str, str], TextCleanupStats]`) w
  `src/polmorfex/pipeline/text_cleanup/functions.py` przez nazwane typy
  wynikowe (z polami na wiersz i licznik/statystyki) albo przenieść
  operacje do metod zwracających takie obiekty. Zaktualizować wywołania
  w `table_writers/row_checks.py`, `table_writers/cell_cleanup.py`,
  eksporty `text_cleanup/__init__.py` oraz testy
  (`test_wiktionary_suffixes.py`, `test_wiktionary_prefixes.py`).
  Zachować liczniki `text_cleanup` w `SUMMARY.yaml` i wyniki czyszczenia.

### REF-379 — kod plWordNet z `pipeline/` do pakietu źródła

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24. Po REF-371, REF-372 i REF-373.

- [x] Przenieść `pipeline/plwordnet_cleanup.py`,
  `pipeline/plwordnet_relations.py` i `pipeline/plwordnet_writer_base.py`
  do `source_modules/plwordnet/cleanup/`, bez reeksportów, z układem jak
  w REF-378: `constants.py`, `functions.py` i moduł na każdą klasę.
  `PLWN_DC` trafia do `source_modules/plwordnet/constants.py`.
- [x] `pipeline` nie importuje pakietów źródeł, więc dodać w
  `source_words/hooks.py` rejestr `SOURCE_EXPORTS` fabryk klasy, która
  trzyma stan eksportu jednego źródła (protokół `SourceExport`):
  - `encoder(table, columns, …)` — koder tabeli albo `None` (protokół
    `TableEncoder`: `columns`, `summary_key`, `write_row`, `summary`,
    `deferred_summary`), dziś `_make_plwn_writer`,
  - `finish(root, tables, public)` — tabele wspólne dla całego źródła,
    dziś `_attach_plwn_links`.

  Implementuje ją klasa w pakiecie `plwordnet`; zastępuje parametr
  `PlwnState | None` i pary `options` w `export_table`.
- [x] W `word_extraction/hooks.py` dodać rejestr `ROW_RESTORES` klas
  scalających tabele towarzyszące przy odczycie; zarejestrować
  `PlWordNetSynsetMerger` i `PlWordNetEntryMerger`.
- [x] W rdzeniu nazwy `plwn_*` zastąpić ogólnymi (np. `plwn_writer` →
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
- Wykonanie (2026-12-26): krok f — klasy z `plwordnet_cleanup.py`
  przeniesione do osobnych modułów (`plwn_synset_merger.py`,
  `plwn_entry_merger.py`, `plwn_synset_writer.py`,
  `plwn_entry_writer.py`; współdzielony `_NodeChildren` w
  `node_children.py`), funkcje wraz z `PLWN_REL_TYPE_COLUMNS` do
  `functions.py`, `inverse_of` do `plwn_relation.py` (rozwiązanie
  cyklu importów `functions` ↔ `plwn_relation`), stary plik usunięty,
  `cleanup/__init__.py` eksportuje nazwy publiczne. Bramki zielone:
  ruff, mypy --strict, lint-imports, pytest (727 testów).

### REF-380 — kod CCPL z `pipeline/` do pakietu źródła

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24. Po REF-372 i REF-379.

- [x] Przenieść `pipeline/ccpl_cleanup.py` do `source_modules/ccpl/`,
  bez reeksportu. Układ jak w REF-378: podpakiet `cleanup/`
  z `constants.py`, `functions.py` i `token_context.py`
  (`CcplTokenContext`).
- [x] Dodać w `source_words/hooks.py` rejestry:
  - `ROW_ITERATORS` — wiersze tabeli (`SourceRow`) z kontekstem
    kontroli; tu trafia `_iter_ccpl_rows` jako `iter_ccpl_rows`
    w `source_modules/ccpl/rows.py`,
  - `DEFERRAL_CHECKS` — zależne od źródła powody odłożenia wiersza.
- [x] `TableWriters.ccpl_context` zastąpić przez
  `row_context: object`. `ccpl_deferral_hit` ma przyjmować
  `context: object` i zawężać go przez `isinstance`; węższy typ
  parametru odrzuca `mypy`.
- [x] Zmienić import w `tests/test_ccpl_cleanup.py`.
- Wykonanie (2026-12-26): krok c — stałe z `cleanup/functions.py`
  do `cleanup/constants.py` (z `__all__`, nazwy bez podkreślenia),
  `CcplTokenContext` do `cleanup/token_context.py`; importy
  poprawione w `functions.py` i testach. Bramki zielone:
  ruff, mypy --strict, lint-imports, pytest (727).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_ccpl_cleanup.py`
  i `source_modules/test_ccpl.py`.

### REF-383 — funkcje Kaikki i list afiksów do rodzin źródeł

Zaktualizowane 2026-12-25 do obecnego kodu. Polecenie użytkownika
2026-12-24. Każdy kod obsługuje dwa źródła, więc trafia do
`source_modules/_families/` (SRC-00), a nie do pakietu jednego źródła.
Po REF-301 i REF-353.

- [x] Przenieść, bez reeksportów w `readers`:

  | Dziś w `readers/lexical/` | Nowe miejsce w `source_modules/_families/` |
  | --- | --- |
  | `kaikki_rich/` | `kaikki/rich/` |
  | z `functions.py`: `_kaikki_holder_links`, `kaikki_links`, `kaikki_tags`, `kaikki_affix_entry`, `kaikki_entries` | `kaikki/entries.py` |
  | z `functions.py`: `qualifiers`, `affix_kind`, `etymology` | `kaikki/entries.py` (służą tylko temu kodowi) |
  | z `functions.py`: `wiktionary_affix_entries` | `wiktionary_affixes/entries.py` |

- [x] Stałe z `readers/lexical/constants.py` przenieść do
  `_families/kaikki/constants.py`. Wyjątek: `KAIKKI_NOT_FORMS` nie ma
  użytkownika — usunąć razem z eksportem.
- [x] Pakiet `readers/lexical/` jest po tym pusty (`tab_entry` przenosi
  REF-301), więc go usunąć.
- [x] Zaktualizować importy w pakietach `kaikki_enwiktionary`,
  `kaikki_plwiktionary`, `wiktionary_prefixes`, `wiktionary_suffixes`,
  w adapterach rodzin i w testach (`test_rich_sources.py`,
  `test_kaikki_rich_00c.py`).
- [x] Poprawić odnośniki w `docs/00c-audyt.md` i wiki.
- `pipeline` i `readers` nie mogą importować `source_modules`.
  `lint-imports` tego nie wykryje, bo kontrakt warstw pomija
  `source_modules`, więc sprawdzić
  `grep -rn "import.*source_modules" src/polmorfex/readers src/polmorfex/pipeline`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_rich_sources.py`,
  `test_kaikki_rich_00c.py`, `tests/source_modules/`
  i `test_source_modules.py`.
- Wykonanie (2026-12-26): `git mv` — `kaikki_rich/` →
  `_families/kaikki/rich/`, `functions.py` → `_families/kaikki/entries.py`
  (krok a przeniósł już `wiktionary_affix_entries`), `constants.py` →
  `_families/kaikki/constants.py`; usunięto niepotrzebne `KAIKKI_NOT_FORMS`
  i cały pakiet `readers/lexical/` (bez reeksportów). Importy poprawione
  w `kaikki_enwiktionary`, `kaikki_plwiktionary`, adapterze rodziny i
  testach; odnośniki w `docs/00c-audyt.md` i wiki. Kontrola
  `grep -rn "import.*source_modules" src/polmorfex/readers
  src/polmorfex/pipeline` — zero trafień. Bramki: ruff check/format,
  mypy --strict (377 plików), lint-imports (3 kontrakty), pytest
  (727 passed).

### REF-401 — usunąć nieużywane bity `SourceFlag` i `Capability`

2026-12-26, z przeglądu zadań SRC. Na `master` nie ma etapów, które
czytały maski i kolumny `in_<źródło>`; `LEMMA_SOURCES`,
`INFLECTION_SOURCES` i `Capability` czytają tylko testy. Po REF-389.

- [x] Usunąć `SourceFlag`, `Capability`, `ALL_SOURCES`, `LEMMA_SOURCES`,
  `INFLECTION_SOURCES` i pola `SourceSpec.flag` oraz
  `SourceSpec.capabilities` (z pakietów źródeł usunąć argumenty
  `Capability.*`).
- [x] `core/io/source_columns.py`: zostaje tylko sprawdzenie kolumn
  `sources` i `*_sources` użyte w `SampledTsvWriter`; usunąć
  `SourceFlagColumn`. Zachowanie próbek bez zmian.
- [x] Wpisy `SPECS_BY_ID` dla `morphynet`,
  `unisegments_metamorphosis`, `sgjp`, `polimorf`, `nkjp1m`
  i `polish_wfn` przenieść do `__init__.py` ich pakietów (jak w `ccpl`);
  uprościć `validate_source_registry`.
- [x] Przenieść `validate_source_registry` z
  `src/polmorfex/pipeline/source_registry/functions.py` do nowego
  `src/polmorfex/pipeline/functions.py` i usunąć pakiet
  `src/polmorfex/pipeline/source_registry/`. Zaktualizować importy
  w `pipeline/__init__.py` i `tests/test_source_registry.py` oraz
  odnośniki w wiki. Zachować eksport i wywołanie walidatora przy
  imporcie `polmorfex.pipeline`, dotychczasowe komunikaty błędów
  i brak cykli importów.
- [x] Usunąć testy bitów w `tests/test_source_registry.py`; poprawić
  `docs/` i wiki.
- Nie ruszać `DISABLED_BY_DEFAULT` (rejestrują w nim gałęzie
  `source/*`) ani nazwy pakietu `core/source_flags` (importują ją
  gałęzie). Gałąź `source/korba` przywraca bit przez revert commita.
- Weryfikacja: `uv run ruff check src tests`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.

### REF-402 — nie tworzyć pustych plików próbek

Polecenie użytkownika 2026-12-26: próbka, która poza nagłówkiem nie ma
żadnego wiersza, nie ma powstawać. Dotyczy próbek TSV i JSONL (pusty
plik). W repozytorium jest dziś 15 takich plików w `data/stages/`
(źródła bez publicznych wierszy, m.in. `obserwatorium_uw`
i `polish_wfn`).

- [x] Załatwić to w jednym miejscu, w `LineSampler`
  (`core/io/sampled_line_writer.py`), przez który przechodzą wszystkie
  próbki. Gdy po zamknięciu nie zostaje żaden wiersz, pliku próbki nie
  ma (usunąć także plik z poprzedniego przebiegu), a `sample_summary`
  nie daje wpisu.
- [x] Wpis `sample_file` pomijać w `SUMMARY.yaml`, a przez to także
  w `sample_SUMMARY.yaml` (`write_summary_yaml`). Poprawić miejsca,
  które zakładają, że wpis lub plik istnieje: `SampledLineWriter.summary`,
  `LineSampler.keep_columns`, `ExportedTable`
  (`pipeline/parsed_sources/exported_table.py`)
  i `etymology_nodes_summary`
  (`pipeline/source_words/table_tsv_writer.py`).
- [x] Dodać testy: próbka bez wierszy (TSV i JSONL) nie tworzy pliku
  ani wpisu `sample_file`; próbka z wierszami bez zmian.
- [x] Usunąć puste próbki z `data/stages/` (`git rm`) wraz z ich
  wpisami w śledzonych `sample_SUMMARY.yaml`; nie uruchamiać potoku.
  Poprawić `docs/00b-kolumny.md`, `docs/00c-audyt.md` i wiki, jeśli
  opisują próbki.
- Pełne pliki (bez przedrostka `sample_`) i próbki z wierszami zostają
  bez zmian.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_core.py`, `test_raw_sources.py`,
  `test_source_words.py` i `test_parsed_sources.py`.

### REF-427 — usunąć martwy kod po usunięciu odczytu 00b

Po `2bfac9cc` poniższe definicje nie mają użyć w `src/` (sprawdzone
2026-12-27). Usunąć je razem z eksportami w `__init__.py`, testami tylko
tych definicji i wszystkim, co przez to przestaje być używane (funkcje,
stałe, importy). Nazwa nadal używana w `src/` zostaje.

- [x] `pipeline/singleton_lists/functions.py`: `expand_mapped_cells`,
  `expand_sense_index_cell`, `expand_shape_constants`,
  `join_unwrapped_labelled`, `rewrap_cells`;
  `pipeline/shared_cells/functions.py`: `unfold_names`.
- [x] `pipeline/sense_id/functions.py`: `collapse_column_names`,
  `compile_split_id_restorer`, `key_read_columns`,
  `key_values_from_batch`.
- [x] `pipeline/form_cleanup/functions.py`: `expand_dictionary_cells`,
  `iter_forms_source_exceptions`, `iter_long_companion_file`,
  `load_column_dictionaries`; `pipeline/etymology_cleanup/functions.py`:
  `render_etymology_node`, `set_template_arg`.
  Usunięte przez `ea854aab`.
- [x] `pipeline/pl_cleanup/functions.py`: `iter_pl_etymology_links`,
  `iter_pl_etymology_texts`; `pipeline/pl_compaction.py`: `compose`,
  `restore_pl_cells`; `pipeline/related_cleanup/functions.py`:
  `iter_groups`, `load_related_tags`.
  Usunięte przez `ea854aab`.
- [x] `source_modules/plwordnet/cleanup/functions.py`:
  `_companion_paths`, `_iter_keyed_examples`, `_read_ids`,
  `load_relation_types`, `synset_parts_of_speech`, `with_inverses`.
  Usunięte przez `ea854aab`.
- [x] `core/types.py`: `Inflection` (resztę tego punktu usunął
  `ea854aab`).
- [x] Nagłówki form: po `2bfac9cc` nagłówki wyjątków nie są nigdzie
  zapisywane. Usunąć z wyniku `extract_form_headers` listę wyjątków,
  a z nimi `FormHeaderRow`, `FORM_HEADER_COLUMNS`, nieużywane pola
  i parametry `table_writers/form_headers.py::FormHeaders`
  (`form_headers`, `form_headers_rows`, `stack`, `sampling`) i gałąź
  podsumowania zależną od liczby zapisanych wyjątków. `standard_rows`
  w `SUMMARY.yaml` bez zmian.
- Weryfikacja: `ruff`, `mypy --strict`, `lint-imports`, `pytest`;
  zapisywane dane bez zmian.

## Zadania refaktoryzacyjne dla innego agenta (2026-12-19)

Zadania zlecone przez użytkownika, jeszcze niewykonane. Każde ma analizę
zakresu i ryzyka, żeby wykonawca nie musiał jej powtarzać. Obowiązują
zasady z `AGENTS.md` (`ruff`, `mypy --strict`, hooki bez `--no-verify`,
commit po spójnym etapie, bez `git push`).

### REF-403 — przenieść stałe z `core/morphology` do `core/constants.py`

Otwarte ponownie 2026-12-27: po `2bfac9cc` funkcje `core/morphology`
(`clean`, `clean_word`, `canonical_word`, `is_word`) nie mają już użyć
w `src/`. Same funkcje i ich testy usunął już `ea854aab`.

- [x] Przenieść `MORPH_SEPARATOR` i `RESERVED` z
  `src/polmorfex/core/morphology/constants.py` do
  `src/polmorfex/core/constants.py` (dodać do `__all__`) i przepiąć
  import `RESERVED` w `core/filters/functions.py`.
- [x] Usunąć pakiet `src/polmorfex/core/morphology/`; nieużywane
  `GLUED`, `INVISIBLE` i `TEMPLATE` usunąć razem z nim.
- Wykonanie (2026-12-27): `MORPH_SEPARATOR` i `RESERVED` przeniesione do
  `core/constants.py`, import `RESERVED` przepięty na
  `polmorfex.core.constants`; pakiet `core/morphology/` usunięty razem z
  nieużytymi `GLUED`, `INVISIBLE`, `TEMPLATE`; brak odwołań do
  `core.morphology` w `src` i `tests`; bramki (ruff, mypy --strict,
  lint-imports, pytest 651) zielone. Uwaga: nieaktualny link do
  `core/morphology/functions.py` w `README.md` (już po `ea854aab`)
  zostawiono bez zmian — poza zakresem zadania.
- Weryfikacja: brak odwołań do `core.morphology` w `src` i `tests`,
  reguły filtrowania słów bez zmian, `ruff`, `mypy --strict`,
  `lint-imports`, `pytest`.

### REF-404 — `select_sources` jako metoda klasowa `SourceManifest`

- [x] Przenieść `select_sources` z
  `src/polmorfex/core/source_flags/functions.py` do `SourceManifest`
  w `src/polmorfex/sources/source_manifest.py` jako `@classmethod`.
  Wykorzystać `cls.load` przy odczycie manifestów. Uporządkować
  zależności między `sources` i `core/source_flags`, aby uniknąć cyklu
  importów. Zachować `require_supported` dla etapu 00b.
- [x] Zaktualizować wywołania w `pipeline/raw_sources/raw_sources.py`,
  `pipeline/runner/functions.py` i `tests/test_source_registry.py`.
  Usunąć zbędny eksport `select_sources` z `core/source_flags`.
- Weryfikacja obejmuje kolejność manifestów, wybór domyślny i jawny,
  ostrzeżenie o pomijanym źródle bez pakietu oraz błędy dla nieznanych
  i niewspieranych identyfikatorów. Uruchomić `ruff`, `mypy --strict`,
  `lint-imports` i `pytest`.

### REF-405 — przenieść `STATE` do `core/source_registry/constants.py`

- [x] Przenieść jeden współdzielony słownik `STATE` z
  `src/polmorfex/core/source_registry/functions.py` do
  `src/polmorfex/core/source_registry/constants.py` i dodać go do
  `__all__` modułu docelowego. Zaktualizować import w `functions.py`
  i zachować publiczny eksport `STATE` z `core.source_registry`.
- Weryfikacja obejmuje leniwe ładowanie pakietów, odczyt rejestru
  podczas importu i reset flagi `loading` po błędzie. Uruchomić
  `ruff`, `mypy --strict`, `lint-imports` i `pytest`.

### REF-406 — metody elementu XML w eksporcie 00a

- [x] Utworzyć klasę dziedziczącą po `xml.etree.ElementTree.Element`
  i przenieść do niej `xml_name`, `tag_name` oraz `xml_data` z
  `src/polmorfex/pipeline/raw_sources/xml_export.py` jako metody
  instancji. Przepiąć wywołania w `raw_sources/tables.py`.
- [x] Skonfigurować tworzenie nowej klasy w obu ścieżkach parsowania
  przez `defusedxml`. Uwzględnić elementy potomne, komentarze i
  instrukcje przetwarzania w dokumentach z archiwów ZIP. Zachować
  strumieniowe przetwarzanie i zwalnianie poddrzew plWordNet.
- Wykonanie (2026-12-26): obie ścieżki parsowania używają
  `xml_parser` i `XmlElement`; usunięto `xml_export.py` oraz jego
  eksporty z `raw_sources/__init__.py`; bramki i testy zielone.
- Weryfikacja obejmuje dotychczasowe rekordy JSONL, przestrzenie nazw,
  tekst przed i po elementach, ścieżki wydzielonych zdań i obsługę
  błędnego XML. Uruchomić testy `test_raw_sources.py` i standardowe
  bramki projektu.

### REF-407 — uprościć typ wyniku `execute` i `run_pipeline`

- [x] Uprościć wspólny typ zwracany przez `execute` i `run_pipeline`
  w `src/polmorfex/pipeline/runner/functions.py`. Zastąpić powtórzoną
  adnotację `tuple[dict[str, StageResult], float]` jednym nazwanym
  aliasem typu. Zachować parę `(wyniki etapów, sekundy)` zgodnie
  z decyzją o usunięciu klasy `PipelineResult` z 2026-12-24.
- Wykonanie (2026-12-27): alias `type PipelineRun =
  tuple[dict[str, StageResult], float]` w `runner/functions.py`;
  `execute` i `run_pipeline` wracają `PipelineRun`, rozpakowanie i
  raportowanie czasu bez zmian; `StageResult` importowany bezpośrednio;
  bramki (ruff, mypy --strict, pytest 739) zielone.
- Weryfikacja obejmuje dotychczasowe rozpakowanie wyniku, kolejność
  etapów i raportowanie czasu w CLI. Uruchomić `tests/test_run_pipeline.py`
  i standardowe bramki projektu.

### REF-408 — dalszy podział `TableWriters` w etapie 00b

Kontynuacja REF-371. Zmiany dotyczą
pakietu `src/polmorfex/pipeline/source_words/table_writers/`.

- [ ] Przenieść `prune_lifted_mappings` i `filter_sparse_metadata` do
  `src/polmorfex/pipeline/source_words/table_writers/functions.py`.
  Przepiąć importy i zachować dotychczasowe eksporty pakietu.
- [ ] Przenieść `_AFFIX_DROPPED` i `DROPPED_COLUMNS` z `table_files.py`
  do `table_writers/constants.py`. Upublicznić `AFFIX_DROPPED`, dodać
  obie nazwy do `__all__` i zaktualizować `TableFiles.dropped`.
  Zachować mapowania i wartości domyślne. Uzgodnić lokalizację
  `DROPPED_COLUMNS` z rejestrem planowanym w SRC-09a0.
- [ ] Przenieść `_SINGLE_CATEGORY` z `companions.py` do
  `table_writers/constants.py` jako publiczne `SINGLE_CATEGORY` i dodać
  do `__all__`. Zaktualizować `Companions.write_companions` oraz importy
  w `companions.py`. Zachować mapowanie tabel kategorii i odkładanie
  wierszy z wieloma kategoriami; docelowe zastąpienie hakami uzgodnić
  z SRC-07 i SRC-08.
- [ ] Podzielić `TableWriters` według odpowiedzialności. Wydzielić
  przygotowanie i zapis wierszy oraz budowę podsumowań do spójnych
  części. Wykorzystać istniejące klasy od układu kolumn, zapisu plików
  i czyszczenia wierszy. Uzgodnić obsługę źródeł z hakami z SRC-07–10.
- [ ] Podzielić `write`, `_transform_active_row` i `active_summary`
  na prostsze operacje. Zachować kolejność przekształceń, decyzji
  o odłożeniu rekordu, zapisu tabel bocznych i składania metadanych.
- [ ] Uprościć `dict[str, dict[str, Any]]` zwracany przez
  `collect_summaries` albo zastąpić go klasą wynikową. Dostosować
  `RawSource.export_table` i zachować format podsumowań dla wywołujących.
- [ ] Zmniejszyć liczbę parametrów konstruktora `RowChecks` w
  `table_writers/row_checks.py`. Wykorzystać istniejące obiekty
  konfiguracji i wydzielić spójne odpowiedzialności. Zaktualizować
  tworzenie obiektu w `RawSource.export_table`.
- [ ] Uprościć typy wyników metod `deferral_trigger`, `split_deferral`,
  `_uw_deferral`, `uw_cleaned`, `check_etymology`, `prepare_row`,
  `check_post_prepare_deferral` i `listed_deferral`. Rozważyć użycie
  istniejącego typu `Hit` dla powodu i kolumn odłożenia, a dla wyników
  z dodatkowymi danymi użyć nazwanych typów lub klas. Zaktualizować
  wywołania, zachowując kolejność kontroli, powody i kolumny odłożenia.
  Uzgodnić zmiany metod Obserwatorium UW z SRC-10.
- [ ] Usunąć z `ColumnLayout` (`table_writers/column_layout.py`)
  parametry i metody specyficzne dla konkretnych źródeł
  (`clean_etymology`, `clean_pl_etymology`, `clean_related`,
  `derived_head_rules`, `uw_index`, `uw_listed`, `listed`,
  `is_paradigm`, `is_records`, `strips_head_tags`,
  `derives_inflection`, `derives_head_name`, `moves_etymology`,
  `relocated`, `derived_elsewhere` oraz wywołanie `uw_columns`).
  Przenieść je do podklas dziedziczących po `ColumnLayout` dla
  odpowiednich źródeł (wybieranych przez rejestr), pozostawiając
  w bazowym `ColumnLayout` wyłącznie ogólny układ kolumn i podziały.
  Zaktualizować `RawSource.export_table` i wywołania oraz uzgodnić
  podział z SRC-07, SRC-08 i SRC-10.
- [ ] Uprościć typ zwracany przez `ColumnLayout.dict_specs_for`
  w `table_writers/column_layout.py` albo zastąpić go dedykowaną klasą.
  Zaktualizować wywołania w `table_writers.py` i `dictionaries.py`,
  zachowując dobór specyfikacji słowników dla części i podtabel.
- Weryfikacja obejmuje zgodność bajtową TSV, próbek oraz `SUMMARY.yaml`,
  w tym kolejność kluczy, i standardowe bramki projektu.

### REF-409 — podział `RawSource.export_table` w etapie 00b

- [ ] Podzielić rozbudowaną metodę `RawSource.export_table` w
  `src/polmorfex/pipeline/source_words/raw_source.py` (obecnie ponad
  220 linii) na mniejsze, spójne elementy według odpowiedzialności:
  wyznaczenie planu kolumn i reguł czyszczenia tabeli, zbudowanie
  obiektów konfiguracji i pisarzy (`ColumnLayout`, `TableFiles`,
  `RowChecks`, `SharedCells`, `CellCleanup`, `ListCleanup`,
  `TableWriters`), wstępne przebiegi zliczające (`list_records`,
  `count_listed`) oraz wykonanie zapisu i zebranie podsumowań.
- [ ] Rozważyć wydzielenie pośredniej struktury lub metod pomocniczych
  (albo klas budujących konfigurację), tak aby ograniczyć liczbę
  zmiennych lokalnych i argumentów przekazywanych między etapami
  przygotowania tabeli.
- [ ] Uzgodnić zmiany z REF-408 (podział `TableWriters`, `RowChecks`,
  `ColumnLayout` i wynik `collect_summaries`) oraz z SRC-07–SRC-10
  (zastępowanie gałęzi dla konkretnych źródeł hakami).
- Zachować kolejność przebiegów (`list_records` i `count_listed` przed
  utworzeniem `row_folder` i zapisem wierszy), zgodność bajtową TSV,
  próbek oraz `SUMMARY.yaml` (w tym kolejność kluczy).
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`
  i `test_singleton_lists.py`.

### REF-410 — upublicznić funkcje i uprościć typy wyników w `source_words/functions.py`

- [ ] W `src/polmorfex/pipeline/source_words/functions.py` upublicznić
  funkcje `_written_cells` i `_count_records` przez usunięcie wiodącego
  `_` (`written_cells`, `count_records`) oraz zaktualizować ich
  wywołania w `list_records`.
- [ ] Uprościć typy wyników `input_columns`, `written_cells`
  (`_written_cells`) i `count_records` (`_count_records`) albo zastąpić
  je dedykowanymi klasami:
  - `input_columns`: zastąpić `tuple[list[str], list[str]]` nazwanym
    typem (np. klasą z polami `columns` i `json_columns`) i zaktualizować
    wywołanie w `RawSource.export_table` (spójnie z REF-409).
  - `written_cells`: zastąpić
    `Callable[[dict[str, str]], tuple[Mapping[str, str], Hit]]` klasą
    wywoływalną lub uproszczonym typem wynikowym dla pary
    `(komórki, trafienie)`, uzgadniając kontrakt z `RecordLists`,
    protokołem `TableEncoder.written` (`pipeline/source_words/hooks.py`)
    oraz implementacjami `PlWordNetSynsetWriter.written`
    (`source_modules/plwordnet/cleanup/plwn_synset_writer.py`)
    i `PlWordNetEntryWriter.written` (`plwn_entry_writer.py`), tak aby
    uprościć także typ zwracany przez `PlWordNetSynsetWriter.written`.
  - `count_records`: uprościć `list[dict[str, str]]` albo zastąpić go
    nazwanym typem/klasą wynikową i zaktualizować użycie w `list_records`.
- Zachować kolejność przygotowania komórek, zliczania powtórzeń,
  obsługi `TableEncoder` i `ITEM_DEFERRAL_SPECS` oraz zgodność bajtową
  wyjścia etapu 00b.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`
  i `test_singleton_lists.py`.

### REF-411 — porządki w pakiecie `word_extraction`

- [x] Przenieść funkcję `merge_companions` z
  `src/polmorfex/pipeline/word_extraction/record.py` do nowego modułu
  `src/polmorfex/pipeline/word_extraction/functions.py`, tak aby
  `record.py` zawierał wyłącznie klasę `Record`.
- [x] Zaktualizować importy w `word_extraction/record.py` (przenieść
  importy używane tylko przez `merge_companions`, m.in. `RowMerger`
  i `Sequence`, do `functions.py`). Zachować sygnaturę i kolejność
  wywołań `merge_into` zarejestrowanych klas scalających.
- [x] W `src/polmorfex/pipeline/word_extraction/raw_records.py`
  upublicznić funkcje `_restore_derived_prefixes`
  i `_restore_scalar_cells` przez usunięcie wiodącego `_`
  (`restore_derived_prefixes`, `restore_scalar_cells`) oraz
  zaktualizować ich wywołania w `restore_scalar_cells`
  i `restore_cells`.
- [x] Uprościć typ zwracany przez `read_scattered_rows`
  (`dict[str, list[Row]]`) w
  `src/polmorfex/pipeline/word_extraction/raw_records.py` albo zastąpić
  go nazwanym typem lub klasą. Zaktualizować wywołania w
  `RawSource.scattered_rows` (`source_words/raw_source.py`) oraz
  w odbiorcach (`RowFolder`), zachowując grupowanie rozproszonych
  wierszy według `key_column`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_source_words.py`
  i `test_singleton_lists_sources.py`.

### REF-412 — podzielić `pipeline/shared_cells.py` na pakiet

- [x] Zamienić `src/polmorfex/pipeline/shared_cells.py` na pakiet
  `src/polmorfex/pipeline/shared_cells/` zgodny z układem REF-378:
  - `constants.py`: `SHARED_CELLS_KEY` (z `__all__`),
  - `shared_cells.py`: klasa `SharedCells`,
  - `shared_cells_reader.py`: klasa `SharedCellsReader`,
  - `registry.py`: rejestr `SHARED_CELLS`,
  - `functions.py`: `shared_cells_for`, `fold_names`, `unfold_names`,
  - `__init__.py`: eksport publicznych nazw pakietu (z zachowaniem
    dotychczasowych importów `from polmorfex.pipeline.shared_cells import …`).
- [x] Upewnić się, że w pakiecie nie ma cykli importów
  (`constants` → klasy → `registry` → `functions` → `__init__`) oraz
  zaktualizować ewentualne odnośniki w `docs/` i wiki.
- Zachować działanie tabel współdzielonych (`lexemes.tsv`, klucz
  `shared_cells` w `SUMMARY.yaml`) i zgodność bajtową wyjścia 00b.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/test_sgjp.py`
  i `tests/test_listed_deferral.py`.

### REF-413 — upublicznić `_numbers` w `pipeline/sense_coverage.py`

- [x] W `src/polmorfex/pipeline/sense_coverage.py` zmienić funkcję
  `_numbers` na publiczną `numbers` i zaktualizować jej wywołania
  w `covers`. Zachować sygnaturę i reguły parsowania numerów znaczeń
  oraz zakresów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_kaikki_pl_cleanup.py`
  i `test_singleton_lists.py`.

### REF-414 — rozdzielić `pipeline/listed_deferral.py` na moduły, `types.py` i `constants.py`

- [x] Przenieść alias typu `Hit` z
  `src/polmorfex/pipeline/listed_deferral.py` do nowego modułu
  `src/polmorfex/pipeline/types.py`.
- [x] Przenieść stałą `NO_HIT` z `pipeline/listed_deferral.py` do
  `src/polmorfex/pipeline/constants.py` (z importem `Hit` z
  `pipeline/types.py`) i dodać `NO_HIT` do `__all__`.
- [x] Przenieść klasy `Condition` i `RecordLists` do osobnych plików
  (np. zamieniając `pipeline/listed_deferral.py` w pakiet
  `src/polmorfex/pipeline/listed_deferral/` z modułami `condition.py`,
  `record_lists.py`, `registry.py` dla `LISTED_CONDITIONS`
  i `__init__.py` z eksportami).
- [x] Zaktualizować importy `Hit` i `NO_HIT` w całym kodzie (m.in.
  `source_modules/plwordnet/cleanup/plwn_synset_writer.py`,
  `plwn_entry_writer.py`, `pipeline/source_words/functions.py`,
  `pipeline/source_words/hooks.py`, `pipeline/listed_deferral/`)
  oraz sprawdzić importy `Condition`, `RecordLists` i `LISTED_CONDITIONS`
  w rejestracjach źródeł i testach (`tests/test_listed_deferral.py`,
  `tests/conftest.py`). Uzgodnić użycie `Hit` i `RecordLists` z REF-408
  i REF-410.
- Zachować brak cykli importów (`types` → `constants` → klasy →
  `registry`), kolejność warunków odkładania i zgodność wyjścia 00b.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/test_listed_deferral.py`
  i `tests/test_source_words.py`.
- Wykonano 2026-12-27: `listed_deferral.py` zastąpiony pakietem
  (`condition.py`, `record_lists.py`, `registry.py`, `__init__.py`);
  `Hit` w `pipeline/types.py`, `NO_HIT` w `pipeline/constants.py`
  (w `__all__`); importy zaktualizowane w `source_words/functions.py`,
  `source_words/hooks.py` i writerach plWordNet. Bramki: ruff, mypy
  --strict, lint-imports (3 kontrakty) i pytest (741) przechodzą.

### REF-415 — podzielić `pipeline/item_deferral.py` na pakiet i uprościć wynik `split_broken_items`

- [x] Zamienić `src/polmorfex/pipeline/item_deferral.py` na pakiet
  `src/polmorfex/pipeline/item_deferral/` zgodny z układem REF-378:
  - `constants.py`: `DEFERRED_ITEMS_KEY`, `ITEMS_TABLE`,
    `ITEMS_COLUMNS` (z `__all__`),
  - `dataclasses.py`: `BrokenItem`, `ItemDeferralSpec`,
  - `deferred_item.py`: klasa `DeferredItem`,
  - `registry.py`: rejestr `ITEM_DEFERRAL_SPECS`,
  - `functions.py`: `split_broken_items`,
  - `__init__.py`: eksport publicznych nazw pakietu (z zachowaniem
    dotychczasowych importów `from polmorfex.pipeline.item_deferral import …`).
- [x] Uprościć typ zwracany przez `split_broken_items`
  (`tuple[dict[str, str], list[DeferredItem]]`) przez nazwany typ
  wynikowy lub klasę z polami na zaktualizowany wiersz i listę
  odłożonych elementów. Zaktualizować wywołania w
  `pipeline/source_words/functions.py` oraz testach
  (`tests/source_modules/test_wiktionary_suffixes.py`,
  `tests/source_modules/test_wiktionary_prefixes.py`).
- Zachować brak cykli importów, walidację brakujących wartości,
  1-indeksowane pozycje w listach i format tabeli `records_items`
  oraz klucza `deferred_items` w `SUMMARY.yaml`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `test_wiktionary_suffixes.py`,
  `test_wiktionary_prefixes.py` i `test_source_words.py`.

### REF-416 — podzielić `pipeline/derived_rows.py` na pakiet

- [x] Zamienić `src/polmorfex/pipeline/derived_rows.py` na pakiet
  `src/polmorfex/pipeline/derived_rows/` zgodny z układem REF-378:
  - `constants.py`: `DERIVED_ROWS_KEY`, `EXCEPTIONS_TABLE`,
    `EXCEPTIONS_COLUMNS`, `EXCEPTIONS_FILE_KEY` (z `__all__`),
  - `dataclasses.py` (i ewentualnie `named_tuples.py`): czyste rekordy
    danych (`DerivedRow`, `BaseRule`, `DerivedFamily`,
    `DerivedRowsSpec`, `KeptRow`, `FamilyStats`),
  - `registry.py`: rejestr `DERIVED_ROWS`,
  - `tag_rules.py`: klasa `TagRules`,
  - `row_folder.py`: klasa `RowFolder`,

- [x] Zachować brak cykli importów (`constants` → rekordy danych →
  `TagRules` → `RowFolder` → `registry` /
  `functions` → `__init__`), działanie składania wierszy
  pochodnych oraz format `derived_rows_exceptions.tsv`
  i `derived_row_families` w `SUMMARY.yaml`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/test_sgjp.py`
  i `tests/source_modules/test_polimorf.py`.

### REF-417 — podzielić `pipeline/conditional_defaults.py` na pakiet

- [x] Zamienić `src/polmorfex/pipeline/conditional_defaults.py` na
  pakiet `src/polmorfex/pipeline/conditional_defaults/` zgodny z układem
  REF-378:
  - `constants.py`: `CONDITIONAL_DEFAULTS_KEY` (z `__all__`),
  - `conditional_default.py`: klasa `ConditionalDefault`,
  - `registry.py`: rejestr `CONDITIONAL_DEFAULTS`,
  - `functions.py`: `conditional_defaults_for`, `encode_defaults`,
  - `__init__.py`: eksport publicznych nazw pakietu (z zachowaniem
    dotychczasowych importów
    `from polmorfex.pipeline.conditional_defaults import …`).
- [x] Zachować brak cykli importów (`constants` → `ConditionalDefault`
  → `registry` → `functions` → `__init__`), działanie kodowania
  i odtwarzania domyślnych wartości oraz wpis `conditional_defaults`
  w `SUMMARY.yaml`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/source_modules/test_sgjp.py`
  i `tests/source_modules/test_polimorf.py`.

Wykonano 2026-12-27 (commit patrz git log): pakiet zawiera
`constants.py`, `conditional_default.py`, `registry.py`,
`functions.py` i `__init__.py` z re-eksportami; importy w modułach
źródeł bez zmian. Bramki: ruff, mypy --strict, lint-imports i
pytest (659 passed) bez błędów.

### REF-418 — przenieść `json_values` i `COMMON_NAME` na poziom pakietu i usunąć `readers/`

Otwarte ponownie 2026-12-27: po `2bfac9cc` z `readers/` używane są już
tylko `json_values` i `COMMON_NAME`
(`UPOS` stracił użycie po `ea854aab`).

- [x] Przenieść `json_values` z
  `src/polmorfex/readers/base/functions.py` do nowego modułu
  `src/polmorfex/functions.py` i zaktualizować import w
  `src/polmorfex/pipeline/raw_sources/json_export.py`.
- [x] Przenieść `COMMON_NAME` z
  `src/polmorfex/readers/base/constants.py` do
  `src/polmorfex/constants.py`, dodać do `__all__` i zaktualizować import
  w `source_modules/_families/morfeusz/compaction.py` (po REF-419:
  `families/`).
- [x] Usunąć pakiet `src/polmorfex/readers/` razem z resztą jego
  nieużywanej zawartości (`UPOS`, `inflection_meta.py`).
- [x] Zaktualizować `.importlinter` (usunąć warstwę `polmorfex.readers`
  z kontraktu `warstwy-pakietow`) oraz odnośniki do `readers/` w `docs/`
  i wiki.
- Weryfikacja: brak odwołań do `polmorfex.readers` w `src` i `tests`,
  `ruff`, `mypy --strict`, `lint-imports`, `pytest`.
- Wykonano 2026-12-27: `json_values` przeniesiono do
  `src/polmorfex/functions.py`, `COMMON_NAME` do `src/polmorfex/constants.py`
  (dodany do `__all__`); importy zaktualizowano w
  `pipeline/raw_sources/json_export.py` i
  `source_modules/families/morfeusz/compaction.py`; pakiet `readers/`
  usunięto; warstwę `polmorfex.readers` usunięto z `.importlinter`;
  odnośniki zaktualizowano w `docs/00c-audyt.md` i wiki
  (`architektura.md`). Brak odwołań do `polmorfex.readers` w `src` i
  `tests`; ruff, mypy --strict, lint-imports (3 kontrakty) i pytest
  (660 testów) przeszły.

### REF-419 — zmienić nazwę `source_modules/_families` na `source_modules/families`

- [x] Usunąć puste pakiety rodzin `_families/kaikki/`
  i `_families/wiktionary_affixes/` (po `2bfac9cc` mają tylko
  `__init__.py`); `families/kaikki/` utworzy dopiero SRC-08d.
- [x] Przenieść `src/polmorfex/source_modules/_families/` do
  `src/polmorfex/source_modules/families/` (`git mv`).
- [x] W `src/polmorfex/source_modules/__init__.py` zaktualizować pętlę
  automatycznego ładowania pakietów źródeł (`pkgutil.iter_modules`),
  aby jawnie pomijała pakiet `families` (dotychczas pomijany tylko
  przez warunek `not _info.name.startswith("_")`).
- [x] Zaktualizować importy z `polmorfex.source_modules._families`
  na `polmorfex.source_modules.families` w
  `source_modules/sgjp/registrations.py`
  i `source_modules/polimorf/registrations.py` (oraz sprawdzić
  pozostałe wystąpienia w `src/` i `tests/`).
- [x] Zaktualizować odnośniki w wiki (`agents/wiki/moduly-zrodel.md`,
  `agents/wiki/architektura.md`) oraz uzgodnić ścieżkę z otwartymi
  zadaniami SRC-08 / SRC-08d (`families/kaikki/`) i REF-418.
- Weryfikacja: brak odwołań do `source_modules._families` w `src`
  i `tests`, `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`.
- Wykonano 2026-12-27: usunięto puste pakiety `kaikki/` i
  `wiktionary_affixes/`, `_families/` przeniesiono do `families/`
  (`git mv`), pętla ładowania pakietów w `source_modules/__init__.py`
  pomija teraz `families` jawnie (`_SKIP_PACKAGES`), importy w
  `sgjp/registrations.py` i `polimorf/registrations.py` zaktualizowane.
  Brak odwołań do `_families` w `src` i `tests`; ruff, mypy --strict,
  lint-imports (3 kontrakty) i pytest (660 testów) przeszły.

### REF-420 — upublicznić funkcje i uprościć typy wyników w `ccpl/cleanup/functions.py`

- [x] W `src/polmorfex/source_modules/ccpl/cleanup/functions.py`
  upublicznić 11 funkcji przez usunięcie wiodącego `_`:
  `_token_has_blank_ctag`, `_has_bad_unicode`,
  `_is_missing_pl_diacritics`, `_pair_cols`, `_check_broken`,
  `_check_script_and_chars`, `_check_filter_predicates`,
  `_check_tag_pos`, `_check_word_shape`, `_check_lex_noise`
  i `_check_casing_and_errors`. Zaktualizować ich wywołania w module.
- [x] Uprościć typy wyników (lub zastąpić je klasami / nazwanymi typami)
  dla `check_broken`, `check_script_and_chars`,
  `check_filter_predicates`, `check_tag_pos`, `check_word_shape`,
  `check_lex_noise`, `check_casing_and_errors` oraz `ccpl_deferral_hit`:
  - `check_broken`: zastąpić
    `tuple[str, str, str, tuple[str, tuple[str, ...]] | None]` nazwanym
    typem lub klasą z polami na zdekodowane pola tokenu (`orth`, `base`,
    `ctag`) i ewentualne trafienie odłożenia.
  - pozostałe funkcje `check_*` oraz `ccpl_deferral_hit`: zastąpić
    `tuple[str, tuple[str, ...]]` (i wariant `| None`) typem `Hit`
    (z `pipeline/types.py` po REF-414) albo dedykowaną klasą wynikową;
    uzgodnić sygnaturę `ccpl_deferral_hit` z kontraktem
    `DeferralCheck` (`pipeline/source_words/hooks.py`),
    `table_writers/row_checks.py` (REF-408) oraz `tests/test_ccpl_cleanup.py`.
- Zachować priorytet reguł odkładania, powody (`defer_reason`)
  i kolumny (`defer_columns`) oraz zgodność wyjścia 00b dla CCPL.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/test_ccpl_cleanup.py`
  i `tests/source_modules/test_ccpl_stage00b.py`.

### REF-421 — usunąć lokalne importy i uprościć typy wyników w `ccpl/table/functions.py`

- [x] Usunąć lokalne importy (`# noqa: PLC0415`) z funkcji
  `recover_token` i `split_record` w
  `src/polmorfex/source_modules/ccpl/table/functions.py`. Przerwać cykl
  między `functions.py` i `tokens.py` (obecnie `tokens.py` importuje
  `check` z `functions.py`), np. przenosząc `check` do osobnego modułu
  pomocniczego lub porządkując zależności wewnątrz `ccpl/table/`,
  i przenieść importy `blank` oraz `split_token` na poziom modułu.
- [x] Uprościć typy wyników `merge_at`
  (`tuple[int, dict[str, Any]] | None`), `merge_verbs`
  (`tuple[list[dict[str, Any]], list[int]]`) i `recover_token`
  (`tuple[dict[str, Any], bool] | None`) przez nazwane typy wynikowe
  (np. w `ccpl/table/named_tuples.py`) lub klasy z polami. Zaktualizować
  wywołania w `recover_tokens`, `split_record` oraz eksporty
  `ccpl/table/__init__.py`.
- Zachować reguły łączenia form czasowników, odzyskiwania uszkodzonego
  XML i zgodność bajtową wyjścia 00b dla CCPL.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/test_ccpl_merge.py`,
  `tests/test_ccpl_recovery.py`, `tests/source_modules/test_ccpl.py`
  i `tests/source_modules/test_ccpl_stage00b.py`.
- Wykonano 2026-12-27: `check` przeniesiony do nowego modułu
  `ccpl/table/checks.py` (cykl `functions` ↔ `tokens` przerwany;
  importy `blank` i `split_token` na poziomie modułu); typy wyników
  `merge_at`, `merge_verbs` i `recover_token` zastąpione nazwanymi
  typami `Merged`, `MergedVerbs` i `Recovered` w `named_tuples.py`.
  ruff, mypy --strict, lint-imports i pytest (651 testów) przeszły.

### REF-422 — porządki w pakiecie `plwordnet/cleanup/`

- [x] Uprościć typ zwracany przez `PlWordNetEntryWriter._learn`
  (`tuple[str, str, list[tuple[str, str, list[PlwnRelation], list[str]]]]`)
  w `src/polmorfex/source_modules/plwordnet/cleanup/plwn_entry_writer.py`,
  zastępując zagnieżdżone krotki nazwanymi typami lub klasami wynikowymi
  (np. na wpis z polami `headword`, `pos`, `senses` oraz nazwany typ
  pojedynczego znaczenia spójny z `extract_plwn_entry`
  w `plwordnet/cleanup/functions.py`). Zaktualizować wywołania w
  `set_aside` i `write_row`.
- [x] Zamknięte 2026-12-27: `node_children.py` i mergery usunął
  `2bfac9cc`.
- [x] Przenieść `PLWN_REL_TYPE_COLUMNS` z
  `plwordnet/cleanup/functions.py` do `plwordnet/cleanup/constants.py`
  (dodać do `__all__`). Aby uniknąć cyklu z `relation_type.py`
  (który importuje stałe z `constants.py`), zapisać krotkę nazw kolumn
  wprost jako literały `("relation", "rel_type", "dc_type",
  "dc_identifier", "dc_description", "inverse")`. Zaktualizować
  import w `functions.py`.
- [x] W `src/polmorfex/source_modules/plwordnet/cleanup/functions.py`
  upublicznić przez usunięcie wiodącego `_` funkcje:
  `_is_malformed_definition`, `_is_placeholder_example`,
  `_relation_columns`, `_write_relations`,
  `_write_senses`, `_check_parts_of_speech`,
  `_write_deferred_relations` i `_write_pos_exceptions`. Zaktualizować
  importy i wywołania w `functions.py`, `plwn_synset_writer.py`
  i `plwn_entry_writer.py`.
- [x] Uprościć typy wyników (lub zastąpić je nazwanymi typami/klasami)
  funkcji z `plwordnet/cleanup/functions.py`: `without_inverses`,
  `relation_columns` (`_relation_columns`), `extract_plwn_synset`,
  `extract_plwn_entry`,
  `write_senses` (`_write_senses`) i `write_plwn_links`. Uzgodnić typ
  wyniku `extract_plwn_entry` z `PlWordNetEntryWriter._learn`
  i zaktualizować wywołania (`plwn_synset_writer.py`,
  `plwn_entry_writer.py`, `plwordnet/export.py` oraz testy).
- Uproszczenie typu zwracanego przez `PlWordNetEntryWriter.written`
  (wspólny kontrakt `TableEncoder.written`) jest objęte zadaniem REF-410.
- Zachować numerację wpisów, zliczanie sensów, strumieniowanie relacji
  i przykładów oraz zgodność bajtową wyjścia 00b dla plWordNet.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza `tests/test_plwordnet_cleanup.py`
  i `tests/source_modules/test_plwordnet.py`.

### REF-423 — porządki w pakiecie `unisegments_metamorphosis/`

- [x] W `src/polmorfex/source_modules/unisegments_metamorphosis/broken_items.py`
  zmienić `_WRONG_ANNOTATION` na publiczne `WRONG_ANNOTATION`
  i zaktualizować użycie w `BROKEN_ITEMS`.
- [x] W `src/polmorfex/source_modules/unisegments_metamorphosis/cleanup/constants.py`
  zmienić `_KEPT_COLUMNS`, `_OWN_COLUMNS` i `_STORED_FEATURES` na
  publiczne `KEPT_COLUMNS`, `OWN_COLUMNS` i `STORED_FEATURES` (oraz
  dodać `__all__` obejmujące stałe modułu).
- [x] Przenieść `_FEATURE_PREFIX`, `_SPAN_COLUMN` i `_MORPH_SEPARATOR`
  z `unisegments_metamorphosis/cleanup/compaction.py` do
  `unisegments_metamorphosis/cleanup/constants.py` jako publiczne
  `FEATURE_PREFIX`, `SPAN_COLUMN` i `MORPH_SEPARATOR` (dodać do
  `__all__`).
- [x] Zaktualizować użycia w `COMPACT_COLUMNS` oraz importy i odwołania
  w `src/polmorfex/source_modules/unisegments_metamorphosis/cleanup/compaction.py`.
- [x] Uprościć typy wyników metod `UniSegmentsCompaction.deferral`
  (`tuple[str, tuple[str, ...]]`) i `UniSegmentsCompaction._spans`
  (`list[list[int]]`) w `compaction.py`:
  - dla `deferral` użyć `Hit` (z `pipeline/types.py` po REF-414) albo
    dedykowanej klasy wynikowej, uzgadniając kontrakt z protokołem
    `RowCompaction` (`pipeline/row_compaction.py`), `row_checks.py`
    (REF-408) i `tests/source_modules/test_unisegments_metamorphosis.py`,
  - dla `_spans` użyć uproszczonego nazwanego typu lub klasy przy
    zachowaniu identycznej serializacji JSON przez `json_text`
    w `restore`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza
  `tests/source_modules/test_unisegments_metamorphosis.py`
  i `tests/source_modules/test_unisegments_metamorphosis_stage00b.py`.

### REF-424 — upublicznić stałe w `wiktionary_prefixes/broken_items.py`

- [x] W `src/polmorfex/source_modules/wiktionary_prefixes/broken_items.py`
  zmienić 12 stałych na publiczne (usunąć wiodący `_`):
  `_LOST_EXPONENT`, `_TEMPLATE_RESIDUE`, `_MERGED_ETYMOLOGIES`,
  `_EXAMPLE_WITHOUT_AFFIX`, `_MISSPELLED_EXAMPLE`,
  `_LANGUAGE_NAME_ONLY`, `_TRUNCATED_ETYMOLOGY`, `_CROSS_REFERENCE`,
  `_MEANINGS`, `_BROKEN_ETYMOLOGIES`, `_ETYMOLOGIES` i `_EXAMPLES`.
  Zaktualizować ich użycia w module i zachować `BROKEN_ITEMS`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza
  `tests/source_modules/test_wiktionary_prefixes.py`
  i `tests/source_modules/test_wiktionary_affixes_stage00b.py`.
- Wykonano 2026-12-27: wszystkie 12 stałych publicznych, użycia w module
  zaktualizowane, `BROKEN_ITEMS` bez zmian; ruff, mypy --strict i pytest
  (741 testów) przeszły.

### REF-425 — upublicznić stałe w `wiktionary_suffixes/`

- [x] W `src/polmorfex/source_modules/wiktionary_suffixes/corrections.py`
  zmienić 7 stałych na publiczne (usunąć wiodący `_`):
  `_EN`, `_PL`, `_EMPTY_MEANINGS`, `_CUT_MEANINGS`, `_OSC_START`,
  `_IN_START` i `_ETYMOLOGIES`. Zaktualizować ich użycia w module
  i zachować `CORRECTIONS`.
- [x] W `src/polmorfex/source_modules/wiktionary_suffixes/broken_items.py`
  zmienić 5 stałych na publiczne (usunąć wiodący `_`):
  `_TEMPLATE_RESIDUE`, `_LANGUAGE_NAME_ONLY`, `_TRUNCATED_ETYMOLOGY`,
  `_CROSS_REFERENCE` i `_WRONG_EXAMPLE`. Zaktualizować ich użycia
  w module i zachować `BROKEN_ITEMS`.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q`, zwłaszcza
  `tests/source_modules/test_wiktionary_suffixes.py`
  i `tests/source_modules/test_wiktionary_affixes_stage00b.py`.

### REF-426 — przenieść pomocniki i stałe z testów do `tests/helpers/`

- [x] Przenieść `_SPEC` z
  `tests/source_modules/test_wiktionary_prefixes.py` do
  `tests/helpers/constants.py` jako publiczną, opisową stałą (np.
  `WIKTIONARY_PREFIX_ITEM_SPEC`), dodać ją do `__all__`
  w `tests/helpers/__init__.py` i zaktualizować import oraz użycia
  w `tests/source_modules/test_wiktionary_prefixes.py`.
- [x] Przenieść z `tests/source_modules/test_sgjp.py` do `tests/helpers/`
  (np. nowy moduł `tests/helpers/sgjp.py` analogicznie do `nkjp.py`
  i `ccpl.py`, z eksportem w `tests/helpers/__init__.py`): `COLUMNS`
  (np. jako `SGJP_COLUMNS`), `cells_of`, `export_sgjp`, `table_summary`,
  `stored_rows`, `assert_round_trip` oraz definicję
  markera `pytestmark` (`pytest.mark.usefixtures("unlisted")`, z
  zachowaniem przypisania `pytestmark` na poziomie modułu
  `test_sgjp.py`, żeby pytest nadal aplikował fiksturę `unlisted`).
  Zaktualizować importy w `tests/source_modules/test_sgjp.py` oraz
  `tests/test_listed_deferral.py` (usunąć import `test_sgjp`).
- [x] Przenieść z `tests/source_modules/test_polimorf.py` do
  `tests/helpers/` (np. nowy moduł `tests/helpers/polimorf.py`
  z eksportem w `tests/helpers/__init__.py`): `COLUMNS`, `COMMON`,
  `KOT`, `FIRM`, `KTO`, `PO`, `export` (np. jako
  `export_polimorf`, żeby nie kolidowało z `tests.helpers.export`),
  `stored` oraz współdzieloną z `test_sgjp.py`
  definicję `pytestmark` (z zachowaniem przypisania `pytestmark` na
  poziomie modułu `test_polimorf.py`). Rozważyć przeniesienie także
  `AFF` i `NEG`, żeby całkowicie usunąć import `test_polimorf` z
  `tests/test_listed_deferral.py`. Zaktualizować importy w
  `tests/source_modules/test_polimorf.py`
  i `tests/test_listed_deferral.py`.
- [x] Przenieść `make_sense` z
  `tests/source_modules/test_kaikki_enwiktionary_etymology.py` do
  `tests/helpers/` (np. `tests/helpers/cells.py` obok `kaikki_cells`,
  z eksportem w `tests/helpers/__init__.py`) i zaktualizować import
  w `test_kaikki_enwiktionary_etymology.py`.
- [x] Przenieść z `tests/test_uw_cleanup.py` do `tests/helpers/`
  (np. nowy moduł `tests/helpers/uw.py`, jako nazwy publiczne bez
  wiodącego `_` i bez kolizji z istniejącymi eksportami, z eksportem
  w `tests/helpers/__init__.py`): `_URL`, `_link`, `_record`,
  `_export`, `_references`, `_texts`, `_YEARS`, `_listed` i `_reasons`.
  Zaktualizować importy i wywołania w `tests/test_uw_cleanup.py`.
- [x] Przenieść `_sentence` (jako publiczną funkcję bez kolizji
  z `tests.helpers.sentence`, np. w `tests/helpers/nkjp.py`) oraz
  `WORDS` z `tests/test_token_rows.py` do `tests/helpers/` (z eksportem
  w `tests/helpers/__init__.py`) i zaktualizować importy oraz użycia
  w `tests/test_token_rows.py`.
- [x] Przenieść z `tests/test_sources.py` do `tests/helpers/` (np.
  `tests/helpers/manifests.py`): `write_manifest_text`
  i `write_license_manifest`.
- [x] Przenieść `_demo_source` (jako nazwę publiczną) z
  `tests/test_source_words.py` do `tests/helpers/`.
- [x] Przenieść z `tests/test_plwordnet_cleanup.py` do `tests/helpers/`
  (np. nowy moduł `tests/helpers/plwordnet.py`, bez kolizji z istniejącą
  nazwą `export`): `NOTED`, `relation`, `entry`,
  `synset`, `export`, `table_lines`,
  `deferred_synsets` oraz współdzieloną definicję `pytestmark`
  (z zachowaniem przypisania `pytestmark` w `test_plwordnet_cleanup.py`).
- [x] Przenieść z `tests/test_listed_deferral.py` do `tests/helpers/`
  (np. `tests/helpers/listed_deferral.py`): `rows_of`, `reasons_of`,
  `export_source`, `annotated`, `affix`, `IDENTIFIED`, `word`,
  `defined`.
- [x] Przenieść z `tests/test_kaikki_pl_cleanup.py` do `tests/helpers/`
  (np. `tests/helpers/kaikki_pl.py`, jako nazwy publiczne bez wiodącego
  `_`): `_cell`, `_forms_row`, `_round_trip`, `_listed_record`,
  `_phrases`.
- [x] Przenieść z `tests/test_kaikki_en_cleanup.py` do `tests/helpers/`
  (np. `tests/helpers/kaikki_en.py`, jako nazwy publiczne bez wiodącego
  `_` i bez kolizji nazw z innymi pomocnikami): `_SOURCE`, `_row`,
  `_node`, `_paradigm_row`, `_record`, `_TREE`, `_declined`, `_listed`,
  `_form_record`, `_adjective_record`, `_export_listed`, `_rows`,
  `_words`.
- [x] Przenieść z `tests/test_downloads_guard.py` do `tests/helpers/`:
  `GuardOptions` i `write_marker`.
- [x] Przenieść z `tests/test_decorators.py` do `tests/helpers/`:
  `DemoOptions`, `build` i `named_build`.
- [x] Przenieść fiksturę `unlisted` z `tests/conftest.py` do
  `tests/helpers/` (np. `tests/helpers/fixtures.py`), zachowując jej
  automatyczne wykrywanie przez `pytest` (np. przez re-eksport lub
  `pytest_plugins` w `tests/conftest.py`).
- Dla wszystkich przeniesionych symboli dodać eksporty w
  `tests/helpers/__init__.py` i zaktualizować importy w plikach testów.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` (pełny zestaw testów).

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

## Moduły źródeł (2026-12-20, zaktualizowane 2026-12-26)

Cel: kod jednego źródła leży w `source_modules/<id>/`, a kod dwóch
źródeł w `source_modules/_families/<rodzina>/`. Stan 2026-12-26: na
`master` są etapy 00a–00c; czytniki, ekstraktory, adaptery, rejestracje
i testy 13 źródeł są już w pakietach, a źródła wyłączone na gałęziach
`source/*`. W rdzeniu zostały moduły czyszczenia kilku źródeł,
porównania identyfikatorów źródeł i sześć wpisów `SPECS_BY_ID`.

Wspólne reguły otwartych zadań:

- `pipeline` i `readers` nie importują `source_modules`. Rdzeń woła kod
  źródła przez rejestry w `source_words/hooks.py`
  i `word_extraction/hooks.py` (zakładają je REF-379 i REF-380).
- Bez reeksportów; układ pakietu jak w REF-378 (`constants.py`,
  `functions.py`, moduł na klasę). Kroki na tyle małe, żeby każdy dało
  się wykonać i sprawdzić osobno.
- Pliki wyjściowe 00a–00c i kolejność kluczy w `SUMMARY.yaml` bez zmian.
- Weryfikacja: `uv run ruff check src tests`, `uv run ruff format`,
  `uv run mypy --strict src tests`, `uv run lint-imports`,
  `uv run pytest -q` i porównanie plików zapisywanych w testach.

### SRC-01 — `morphynet`

- [x] Zamknięte 2026-12-26: kod źródła jest w pakiecie. Pozostały wpis
  w `core/source_flags/constants.py` i bit `SourceFlag` usuwa REF-401.

### SRC-02 — `unisegments_metamorphosis`

- [x] Przenieść `pipeline/unisegments_cleanup.py` (`compact_row`,
  `restore_row`, `unisegments_deferral_hit`, stałe) do
  `source_modules/unisegments_metamorphosis/cleanup/`. Po REF-380.
- Rdzeń używa go w `source_words/table_writers/` (`table_writers.py`,
  `row_checks.py`, `column_layout.py`, `pl_cleanup_writers.py`, w tym
  `source == UNISEGMENTS_SOURCE`) i w `word_extraction/raw_records.py`.
- Haki: powód odłożenia przez `DEFERRAL_CHECKS` (REF-380), odtwarzanie
  przez `ROW_RESTORES` (REF-379), zwarte kolumny cech przez nowy rejestr.
- Importy w `tests/source_modules/test_unisegments_metamorphosis.py`
  i `tests/test_singleton_lists.py`.
- Wykonanie (2026-12-26): przeniesiono jako
  `source_modules/unisegments_metamorphosis/cleanup/`
  (`compaction.py`, `constants.py`, `__init__.py`); poprawiono importy
  w `registrations.py` i testach oraz link w `docs/00b-kolumny.md`;
  usunięto linie modułu z `docs/zaleznosci-importow.md`. Bramki zielone.

### SRC-07 — `kaikki_enwiktionary`

- [ ] Przenieść kod angielskiego Kaikki z `pipeline/`. Po REF-383 i SRC-10;
  wykonywać w podanej kolejności, każdy punkt osobno.
  1. Porównania `source == KAIKKI_EN_SOURCE` w `table_writers/`
     (`column_layout.py`, `paradigms.py`, `etymology_sidecars.py`,
     `row_checks.py`, `pl_cleanup_writers.py`) i w `kaikki_deferral.py`
     zastąpić rejestrami rejestrowanymi w pakiecie źródła.
  2. `form_headers/` i `inflected_cleanup/` do
     `source_modules/kaikki_enwiktionary/`.
  3. `kaikki_en_cleanup.py` tam samo.
  4. `etymology_cleanup/` tam samo. Stałe, których używają
     `kaikki_deferral.py` i `pl_cleanup/`, przenieść dopiero razem
     z tym kodem (SRC-08) albo zostawić w rdzeniu jako ogólne.
- Testy: `tests/test_kaikki_en_cleanup.py`,
  `tests/test_singleton_lists.py`.

Plan przeniesienia (2026-12-26, decyzja użytkownika: pełne przeniesienie
w małych krokach). Najpierw haki w miejscu, potem `git mv`. Rdzeń nie
może importować `source_modules`; wyniki muszą być bajt w bajt takie
same, także kolejność kluczy w `SUMMARY.yaml` i kolejność kolumn.

Uwaga 2026-12-26 (po scaleniu `master` `4edb97c1`): etap 00c jest na
gałęzi `stage/00c_normalized_sources`, ale strona odczytu (`Record.read`,
mergery i restorery) zostaje na `master`, więc kroki odczytu są aktualne.
Doszły `pipeline/listed_deferral.py` i `item_deferral.py` z własnymi
rejestrami (`LISTED_CONDITIONS`, `ITEM_DEFERRAL_SPECS`); nie dublować
ich. Przed SRC-09a stoi krok SRC-09a0 (rejestr `DROPPED_COLUMNS`),
a po SRC-10b1 krok SRC-10b3 (zliczanie powtórzeń UW).

Uwaga 2026-12-27: `2bfac9cc` usunął odczyt 00b, więc kroki odczytu
(07d, 07f, 07i, 07l, 08b) odpadają, a `RecordRestorer`
i `RECORD_RESTORERS` z projektu niżej nie są potrzebne.

Projekt haków (każdy krok dodaje tylko metody, których sam używa):

- Zapis: klasa bazowa `TablePlugin` (wszystkie metody puste) i rejestr
  `TABLE_PLUGINS: SourceRegistry[tuple[type[TablePlugin], ...]]`
  w `pipeline/source_words/table_plugin.py`; `__init__(source, columns)`
  i `bind(...)` z pisarzami. Etapy przekształcania wiersza w kolejności
  obecnych wywołań: `after_form_deferral`, `before_list_dedup`,
  `after_list_dedup`, `after_form_exceptions`, `before_null_cleanup`,
  `before_companions`, po wierszu `after_row`, na końcu `finalize`.
  Kontrole: `row_check`, `stored_forms`. Układ kolumn: `relocated`,
  `dropped_columns`, `available_columns`, `derived_columns`,
  `json_dropped`. SUMMARY: `metadata_before_deferred`,
  `metadata_after_deferred`, `metadata_after_derived`.
- Odczyt (`Record.read`): klasa bazowa `RecordRestorer` i rejestr
  `RECORD_RESTORERS` w `pipeline/word_extraction/hooks.py`; metody:
  `active`, `decodes`, `restore_ids`, `texts_into`, `decode`, `merge`,
  `merge_last` oraz classmethods `columns_before_forms_source`
  i `columns_after`, każda wywoływana tam, gdzie dziś stoi zastępowane
  wywołanie w `record.py` i `raw_records.py`.
- Klasa pluginu leży w osobnym module obok funkcji, z której korzysta
  (np. `pipeline/form_headers/table_plugin.py`), bez reeksportu
  w `__init__.py` pakietu (unika cykli).

Kroki (po kolei, jeden commit na krok; SRC-08a–d stoją przed SRC-07m):

- [ ] SRC-07a: ogólny pisarz odroczonych elementów (`DeferredItems`)
  wydzielony z `PlCleanup`.
  Przenieść `_ITEM_TABLE_COLUMNS` z `table_writers/pl_cleanup_writers.py`
  do `table_writers/constants.py` jako publiczne `ITEM_TABLE_COLUMNS`
  i dodać do `__all__`. Przenieść `_item_columns` z tego samego modułu
  do `table_writers/functions.py` jako publiczne `item_columns`.
  Przepiąć wywołania i zachować nagłówki, w tym klucz tabeli
  alternatyw zależny od części danych.
  Wspólny zapis odroczeń i ich metadanych obsługuje także Kaikki EN
  oraz Obserwatorium UW. Wydzielić tę część do `DeferredItems`
  i przepiąć jej użytkowników. Zachować format TSV i `SUMMARY.yaml`.
- [ ] SRC-07b: warunki list Kaikki (`KaikkiListed`) za rejestrem
  `LISTED_CHECKS`.
- [ ] SRC-07c: `TablePlugin` i nagłówki form, zapis.
  Uprościć typ wyniku `extract_form_headers` z
  `src/polmorfex/pipeline/form_headers/functions.py`: po REF-427 to
  wiersz i informacja o standardowym nagłówku; zastąpić krotkę nazwanym
  typem i zaktualizować wywołania w `row_checks.py`
  i `table_writers/form_headers.py`. Zachować obsługę standardowych
  nagłówków i znacznika `NO_HEADERS_SENTINEL`.
  Zmienić też `_matches_default_headers` na publiczną funkcję
  `matches_default_headers` w tym samym module, aktualizując jej
  wywołanie w `extract_form_headers` i zachowując reguły dopasowania.
  Przenieść `form_header_rule_for` z `form_headers/functions.py` do
  klasy `FormHeaderRule` jako metodę klasową. Zaktualizować wywołanie
  w `source_words/raw_source.py` i eksporty pakietu `form_headers`.
  Zachować wybór reguły z `FORM_HEADER_RULES` oraz zwracanie `None`,
  gdy źródło nie ma reguły lub brakuje wymaganych kolumn.
- [x] SRC-07d: zamknięte 2026-12-27, odczyt usunął `2bfac9cc`.
- [ ] SRC-07e: szablony `head` (`inflected_cleanup`), zapis.
- [x] SRC-07f: zamknięte 2026-12-27, odczyt usunął `2bfac9cc`.
- [ ] SRC-07g: tabele boczne etymologii, zapis.
  Uprościć typy wyników `EtymologySidecars.split_nodes` i `_split_links`
  w `source_words/table_writers/etymology_sidecars.py`. Rozważyć
  nazwane typy lub klasy wynikowe z polami na zachowane i odłożone
  elementy oraz nazwany typ odłożonego linku z powodem odłożenia.
  Dostosować wywołania w `TableWriters` i `write_etymology_links`.
  Zachować kolejność elementów, powody odłożenia i format tabel.
- [ ] SRC-07h: kontrole i czyszczenie etymologii.
- [x] SRC-07i: zamknięte 2026-12-27, odczyt usunął `2bfac9cc`.
- [ ] SRC-07j: paradygmaty, zapis i układ kolumn.
  Wydzielić pola i metody Kaikki EN z `ColumnLayout` do podklasy
  dziedziczącej po `ColumnLayout` (zgodnie z REF-408).
- [ ] SRC-07k: paradygmaty, kontrole wiersza.
- [x] SRC-07l: zamknięte 2026-12-27, odczyt usunął `2bfac9cc`.
- [ ] SRC-07m: `git mv` `form_headers`, `inflected_cleanup`
  i `etymology_cleanup` do `source_modules/kaikki_enwiktionary/`.
- [ ] SRC-07n: `git mv` `kaikki_en_cleanup` i pluginów paradygmatów tamże.

### SRC-08 — `kaikki_plwiktionary`

- [ ] Przenieść kod polskiego i wspólnego Kaikki z `pipeline/`. Po SRC-07.
  1. Porównania `source == KAIKKI_PL_SOURCE` (`companions.py`,
     `kaikki_deferral.py`) zastąpić rejestrami.
  2. `pl_cleanup/`, `pl_compaction.py` i `related_cleanup/` do
     `source_modules/kaikki_plwiktionary/`.
  3. `kaikki_deferral.py` (oba źródła) do `_families/kaikki/`.
- Testy: `tests/test_kaikki_pl_cleanup.py`,
  `tests/test_singleton_lists.py`, `tests/conftest.py`
  (`KAIKKI_LISTED_SOURCES`).

Plan (2026-12-26): projekt haków jest w SRC-07. Kroki a–d wykonywać przed
SRC-07m, krok e na końcu.

- [ ] SRC-08a: czyszczenie PL (`pl_cleanup`, `pl_compaction`), zapis.
  Po wydzieleniu wspólnego zapisu odroczeń w SRC-07a sprawdzić
  pozostałe użycia `PlCleanup`. Gdy zostanie wyłącznie logika Kaikki PL,
  przenieść klasę do `source_modules/kaikki_plwiktionary/` i podłączyć
  ją przez haki źródła. Wydzielić pola i obsługę Kaikki PL
  (`clean_pl_etymology`, `clean_related`, `listed`) z bazowego
  `ColumnLayout` do podklasy (zgodnie z REF-408).
- [x] SRC-08b: zamknięte 2026-12-27, odczyt usunął `2bfac9cc`.
- [ ] SRC-08c: hasła powiązane (`related_cleanup`), zapis.
  W `src/polmorfex/pipeline/related_cleanup/functions.py` upublicznić
  `_names_headword`, `_is_phrase`, `_defer_phrases`, `_sense_code`,
  `_defer_listed` i `_encode_related` przez usunięcie wiodącego `_`.
  Uprościć typy wyników `defer_phrases`, `defer_listed`,
  `encode_related` i `drop_poorer_duplicates`.

  Przenieść `extract_related_rows` do `RelatedSplit` jako metodę
  klasową tworzącą wynik. Zaktualizować wywołania, eksporty i testy,
  unikając cyklu importów między `functions.py` i `related_split.py`.
  Zachować deduplikację, powody odłożenia i kolejność wyników.
- [ ] SRC-08d: `git mv` `kaikki_deferral.py` do
  `source_modules/_families/kaikki/`.
- [ ] SRC-08e: `git mv` `pl_cleanup`, `pl_compaction` i `related_cleanup`
  do `source_modules/kaikki_plwiktionary/`. Przenieść cały pakiet
  `related_cleanup`, w tym `functions.py`, po wydzieleniu haków
  zapisu i odczytu w SRC-08c. Razem z `pl_cleanup` przenieść
  `pl_form_cleanup_stats.py`
  i `pl_deferred.py`. Użycia `PlFormCleanupStats`
  i `PlDeferred` przenieść do kodu źródła przy wydzielaniu haków
  zapisu, odczytu i obsługi haseł powiązanych (SRC-08a–c). Rdzeń ma
  korzystać z haków, a wspólny zapis odroczonych elementów obsługiwać
  także inne źródła. Zachować liczniki w `SUMMARY.yaml`, format TSV
  odroczonych elementów i odtwarzanie etymologii z tabel bocznych.
  W `pl_cleanup/functions.py` upublicznić `_strip_qualifier`,
  `_append_variant_tags`, `_is_malformed_form`, `_link_reason`,
  `_listed_link_reason`, `_etymology_reason` i `_anchor_language`
  przez usunięcie wiodącego `_`. Zaktualizować wywołania, zachowując
  sygnatury i reguły czyszczenia.
  Uprościć też typy wyników `_split_form_value`, `clean_pl_forms_row`,
  `split_malformed_forms`, `split_malformed_gloss`, `split_pl_links`,
  `split_malformed_etymology` i `encode_pl_etymology_links`. Użyć nazwanych
  typów wynikowych lub metod klas, które zwracają takie obiekty.
  Rozważyć wspólne typy dla rozdzielania aktywnych i odłożonych danych.
  Zaktualizować wywołania i zachować liczniki, powody odłożenia,
  format danych oraz strumieniowy odczyt tabel etymologii.

### SRC-09 — `nkjp1m`

- [x] Przenieść `pipeline/nkjp_cleanup.py` (`broken_lemma`,
  `clean_token_cells`, `lemmas_metadata`, `restore_lemma`, stałe) do
  `source_modules/nkjp1m/`. Po SRC-02.
- Wykonanie (2026-12-26): `pipeline/nkjp_cleanup.py` przeniesiony do
  `source_modules/nkjp1m/lemmas.py` (SRC-09b); import poprawiony w
  `registrations.py`; rdzeń (`SPECS_BY_ID`, hak `token_rows`) bez zmian
  w tym kroku — reszta punktów sekcji do wykonania przez orkiestratora.
- Rdzeń: `source_words/table_writers/table_writers.py` (dwa porównania
  z `NKJP_SOURCE`) i `word_extraction/raw_records.py`
  (`restore_lemma`); zastąpić hakami. `token_rows` jest wspólne z CCPL
  i zostaje w rdzeniu.
- Wpis w `SPECS_BY_ID` i bit `SourceFlag` usuwa REF-401.

### SRC-10 — `obserwatorium_uw`

- [x] Przenieść `pipeline/obserwatorium_uw_cleanup.py` (931 linii) do
  `source_modules/obserwatorium_uw/cleanup/`, a plik
  `pipeline/source_words/table_writers/uw_sidecars.py` bezpośrednio do
  `source_modules/obserwatorium_uw/uw_sidecars.py`. Po SRC-09.
  1. Podzielić moduł na pakiet w miejscu (jak REF-378).
  2. Dodać haki zamiast `source == UW_SOURCE` w `raw_source.py` oraz
     wywołań z `column_layout.py`, `row_checks.py`, `table_writers.py`,
     `word_extraction/raw_records.py` i `record.py`.
     Wydzielić `_uw_deferral` i `uw_cleaned` z ogólnego `RowChecks`,
     wraz z rozpoznawaniem przekierowań. Rozważyć podklasę `RowChecks`
     w pakiecie źródła, wybieraną przez rejestr, albo istniejące haki
     źródłowe. Zachować działanie zliczania powtórzeń w `count_uw`
     i powiązać typy wyników metod z REF-408.
     Wydzielić pola `uw_index`, `uw_listed` oraz wywołanie `uw_columns`
     z bazowego `ColumnLayout` do podklasy `ColumnLayout` w pakiecie
     źródła (zgodnie z REF-408).
  3. Przenieść pakiet czyszczenia i `uw_sidecars.py`. Uruchamiać
     `UwSidecars` przez haki źródła i zachować format tabel bocznych
     oraz wpisów w `SUMMARY.yaml`.
- Testy: `tests/test_uw_cleanup.py`,
  `tests/source_modules/test_obserwatorium_uw.py`.
- Wykonanie (2026-12-26): pakiet czyszczenia przeniesiony do
  `source_modules/obserwatorium_uw/cleanup/`, a `uw_sidecars.py` do
  `source_modules/obserwatorium_uw/uw_sidecars.py`; poprawiono importy
  (`registrations`, `functions`, testy, dokumentacja). Bramki zielone:
  ruff, mypy --strict, lint-imports, 737 testów.

### SRC-12 — `polimorf`

- [x] Zamknięte 2026-12-26: kod źródła jest w pakiecie i w rodzinie
  `_families/morfeusz/`; reguły etapu 02 są na gałęzi etapu. Wpis
  w rdzeniu i bit `SourceFlag` usuwa REF-401.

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
