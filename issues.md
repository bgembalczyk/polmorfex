# Otwarte sprawy

## Zadania refaktoryzacyjne (2026-12-21)

### REF-177 — `core/morphology/__init__.py` bez importów spoza pakietu

- [x] Usunąć z `src/polmorfex/core/morphology/__init__.py` importy
  (i odpowiadające im wpisy w `__all__`) pochodzące spoza
  `src/polmorfex/core/morphology/`.

Analiza (stan `HEAD` po `cb726d8`):

- Jedyny import spoza pakietu to `from polmorfex.core.types import Pair, Split`
  (wraz z wpisami `"Pair"` i `"Split"` w `__all__`, zostawiony wcześniej przy
  `REF-02`). Importy z `constants`, `functions` i `split_reason` pakietu
  zostają.
- Zewnętrzni użytkownicy tych re-eksportów (11 plików w
  `src/polmorfex/pipeline/`, brak użyć w `tests/`):
  - `Pair`: `pipeline/polish_wfn/functions.py`,
    `pipeline/relation_partition/dataclasses.py`,
    `pipeline/relation_partition/functions.py`,
    `pipeline/relation_partition/named_tuples.py`,
    `pipeline/relation_tables/data_classes.py`,
    `pipeline/relation_tables/functions.py`, `pipeline/types.py`,
    `pipeline/word_relations/dataclasses.py`,
    `pipeline/word_relations/functions.py`;
  - `Split`: `pipeline/derivational_segmentation/dataclasses.py`,
    `pipeline/derivational_segmentation/functions.py`.
- Kolejność: najpierw przepiąć wszystkie 11 importów na
  `polmorfex.core.types` (część pod `TYPE_CHECKING`, zgodnie z regułami `TC`
  ruffa), potem usunąć import i dwa wpisy z `__all__` w
  `core/morphology/__init__.py`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest`, oraz `uv run python -c "import polmorfex.pipeline"`. Zmiana nie
  dotyka zachowania potoku, więc przebieg nie jest potrzebny.

### REF-178 — `NamedTuple` i klasy z `ccpl_table/functions.py` do osobnych plików

- [x] Wydzielić klasy `NamedTuple` z
  `src/polmorfex/pipeline/ccpl_table/functions.py` do nowego modułu
  `src/polmorfex/pipeline/ccpl_table/named_tuples.py` (konwencja analogiczna
  do `src/polmorfex/pipeline/relation_partition/named_tuples.py`), a każdą ze
  zwykłych klas do własnego pliku (`span.py`, `scan.py`).

Analiza (stan `HEAD` po `cb726d8`):

- W `ccpl_table/functions.py` znajdują się:
  - trzy klasy `NamedTuple` do `named_tuples.py`: `Analysis` (`orth`,
    `base`, `ctag`), `Past` (`number`, `gender`, `aspect`, `base`) i `Found`
    (`sentence`, `token`, `ns`, `analysed`);
  - dwie zwykłe klasy do osobnych plików: `Span` →
    `src/polmorfex/pipeline/ccpl_table/span.py` oraz `Scan` →
    `src/polmorfex/pipeline/ccpl_table/scan.py`.
- Brak ryzyka cyklu importów:
  - `named_tuples.py` importuje wyłącznie `from typing import Any,
    NamedTuple`;
  - `span.py` nie ma żadnych importów;
  - `scan.py` importuje `MARKS` z `ccpl_table.constants`, `Span` z
    `ccpl_table.span` oraz `re` pod `TYPE_CHECKING`.
- Zmiany w pakiecie:
  1. Utworzyć `named_tuples.py` (`Analysis`, `Past`, `Found`), `span.py`
     (`Span`) i `scan.py` (`Scan`).
  2. W `ccpl_table/functions.py` usunąć definicje tych pięciu klas,
     `NamedTuple` z importu `typing` oraz blok `if TYPE_CHECKING: import re`
     (używany wyłącznie przez `Scan.read`); zaimportować `Analysis`, `Found`,
     `Past` z `.named_tuples` oraz `Scan` z `.scan`.
  3. W `ccpl_table/__init__.py` przepiąć import `Found` z `.functions` na
     `.named_tuples` (publiczne `__all__` bez zmian; `Span` i `Scan` nie są
     re-eksportowane i żaden plik poza pakietem nie importuje bezpośrednio z
     `ccpl_table.functions`).
- Związek z innymi zadaniami: `SRC-06` planuje później przeniesienie całego
  pakietu `ccpl_table/` do `source_modules/ccpl/`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (w szczególności `tests/test_ccpl_merge.py`,
  `tests/test_ccpl_recovery.py`, `tests/test_source_words.py`,
  `tests/test_token_rows.py`). Zmiana nie dotyka zachowania potoku.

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

### REF-181 — nazwane typy wyników dla `load_identity_forms`, `load_tagged_pairs_with_meta` i `load_tagged_pairs`

- [x] Zastąpić złożone, nienazwane krotki zwracane przez `load_identity_forms`,
  `load_tagged_pairs_with_meta` i `load_tagged_pairs` w
  `src/polmorfex/pipeline/inflectional_segmentation/functions.py` czytelnymi
  nazwanymi typami (`NamedTuple` lub `@dataclass` oraz aliasami dla elementów).

Analiza (stan `HEAD` po `cb726d8`):

- Obecne sygnatury w `inflectional_segmentation/functions.py`:
  - `load_identity_forms` →
    `tuple[dict[str, str], dict[tuple[str, ...], int], dict[str, tuple[int, str]]]`
    (`identity_pos`, `identity_sources`, `identity_rich` z parą `(freq, tags)`);
  - `load_tagged_pairs_with_meta` →
    `tuple[list[tuple[str, str, int]], dict[tuple[str, str], str], dict[tuple[str, str], tuple[int, str]]]`
    (`pairs`, `tags_by_pair`, `pair_meta` z `(word, lemma, mask)` i `(freq, tags)`);
  - `load_tagged_pairs` →
    `tuple[list[tuple[str, str, int]], dict[tuple[str, str], str]]`
    (`pairs`, `tags_by_pair`).
- Wywołujący:
  - `load_identity_forms` i `load_tagged_pairs_with_meta` są wywoływane
    wyłącznie przez `InflectionInputs.load` w
    `inflectional_segmentation/dataclasses.py`;
  - `load_tagged_pairs` jest re-eksportowana w
    `inflectional_segmentation/__init__.py` (brak bezpośrednich wywołań w
    `src/` i `tests/`; użycie `NamedTuple` pozwala zachować kompatybilność z
    rozpakowywaniem krotki, jeśli publiczne API ma pozostać niezmienione).
- Proponowane uproszczenie:
  1. Zdefiniować nazwane typy wyników (np. `IdentityForms`,
     `TaggedPairsWithMeta`, `TaggedPairs` jako `NamedTuple` lub
     `@dataclass(frozen=True, slots=True)` w `dataclasses.py` albo
     `named_tuples.py` pakietu) oraz nazwane typy/aliasy elementów (np.
     `Pair` z `core/types.py`, `MaskedPair` dla `(word, lemma, mask)`,
     `RichMeta` / `InflMeta` dla `(freq, tags)`).
  2. Zaktualizować adnotacje w `load_identity_forms`,
     `load_tagged_pairs_with_meta`, `load_tagged_pairs` oraz wywołania w
     `InflectionInputs.load` (i ewentualnie pola `InflectionInputs`, jeśli
     upraszcza to kod).
- Związek z innymi zadaniami: spójne z `REF-152` (konsekwentne użycie
  `Pair`) oraz `REF-144`–`REF-153` (wspólne aliasy typów w `pipeline/types.py`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_inflectional_segmentation.py`, `tests/test_golden.py`).
  Zmiana nie dotyka zachowania potoku.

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

### REF-184 — usunięcie zbędnych aliasów `DEFAULT_*_MODULUS = SAMPLE_MODULUS`

- [x] Usunąć zbędne stałe-aliasy równe `SAMPLE_MODULUS` (m.in.
  `DEFAULT_SEGMENTATION_MODULUS`, `DEFAULT_PROPAGATED_MODULUS`,
  `DEFAULT_ADVERB_MODULUS`, `DEFAULT_UNINFLECTED_MODULUS`,
  `DEFAULT_ALTERNATION_MODULUS`, `DEFAULT_NON_ALPHA_MODULUS` oraz analogiczne
  w pozostałych pakietach) i używać bezpośrednio `SAMPLE_MODULUS` z
  `polmorfex.core.constants`.

Analiza (stan `HEAD` po `cb726d8`):

- W kodzie istnieje obecnie 21 pustych aliasów o wartości `SAMPLE_MODULUS`
  (`16384`) w pięciu plikach `constants.py`:
  - `src/polmorfex/core/constants.py` (1): `DEFAULT_SAMPLE_MODULUS`;
  - `src/polmorfex/pipeline/words/constants.py` (1):
    `DEFAULT_WORD_LIST_MODULUS`;
  - `src/polmorfex/pipeline/word_relations/constants.py` (11):
    `DEFAULT_INFLECTION_MODULUS`, `DEFAULT_IDENTITY_MODULUS`,
    `DEFAULT_PROPER_NAME_MODULUS`, `DEFAULT_ARCHAIC_MODULUS`,
    `DEFAULT_DIALECT_MODULUS`, `DEFAULT_RARE_MODULUS`,
    `DEFAULT_POLIMORF_CONFLICT_MODULUS`, `DEFAULT_MULTI_LEMMA_MODULUS`,
    `DEFAULT_DERIVATION_MODULUS`, `DEFAULT_AMBIGUOUS_MODULUS`,
    `DEFAULT_RELATION_MODULUS`;
  - `src/polmorfex/pipeline/inflectional_segmentation/constants.py` (6):
    `DEFAULT_SEGMENTATION_MODULUS`, `DEFAULT_PROPAGATED_MODULUS`,
    `DEFAULT_ADVERB_MODULUS`, `DEFAULT_UNINFLECTED_MODULUS`,
    `DEFAULT_ALTERNATION_MODULUS`, `DEFAULT_NON_ALPHA_MODULUS`;
  - `src/polmorfex/pipeline/morph_inventory/constants.py` (2):
    `DEFAULT_WORD_SAMPLE_MODULUS`, `DEFAULT_STEM_SAMPLE_MODULUS`.
- Część etapów (`compound_detection`, `derivational_segmentation`,
  `source_words`, `parsed_sources`, `raw_sources`, `polish_wfn`) już
  korzysta bezpośrednio z `SAMPLE_MODULUS`.
- Kroki:
  1. Zastąpić wszystkie użycia powyższych aliasów bezpośrednim importem
     `from polmorfex.core.constants import SAMPLE_MODULUS` (w `dataclasses.py`,
     `core/io/tsv_sampling.py`, `pipeline/base_lemmas/dataclasses.py`,
     `pipeline/morph_stats/morph_table_writer.py`, `tests/`).
  2. Usunąć definicje aliasów z plików `constants.py` oraz ich re-eksporty
     z `__init__.py` i `__all__` poszczególnych pakietów (m.in.
     `morph_inventory/__init__.py`, `inflectional_segmentation/__init__.py`,
     `word_relations/__init__.py`, `words/__init__.py`, `core/__init__.py`).
- Uwaga: nie zmieniać samej wartości `SAMPLE_MODULUS = 16384` ani domyślnych
  wartości pól w klasach opcji, więc zawartość próbek i `SUMMARY.yaml`
  pozostają identyczne.
- Związek z innymi zadaniami: spójne z `REF-183` (uproszczenie opcji
  `InflectionalSegmentationOptions`) oraz `REF-134`–`REF-143`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest`, oraz `uv run python -c "import polmorfex.pipeline"`. Zmiana nie
  dotyka zachowania potoku.

### REF-185 — wydzielić `present` z `Lift.describe`

- [x] Wydzielić zagnieżdżoną funkcję `present` z `Lift.describe` w
  `src/polmorfex/pipeline/lifted_tables/lift.py` jako pełnoprawną metodę
  pomocniczą (`@staticmethod` w `Lift`) lub funkcję pomocniczą w
  `src/polmorfex/pipeline/lifted_tables/functions.py`.

Analiza (stan `HEAD` po `cb726d8`):

- W `Lift.describe` (`lift.py:110-131`) zagnieżdżona funkcja
  `present(name: str) -> bool` sprawdza wyłącznie
  `name.partition(SEPARATOR)[0] in original` i nie korzysta z `self`.
- Dwie równoważne, bezcykliczne opcje:
  1. funkcja pomocnicza w `lifted_tables/functions.py` (np.
     `is_present(name: str, original: Collection[str]) -> bool`) — `lift.py`
     już importuje `json_text`, `part` i `unescape` z `functions.py`, więc
     nie ma ryzyka cyklu;
  2. `@staticmethod` w klasie `Lift` (jeśli ma pozostać lokalnym szczegółem
     implementacji klasy).
- Przy okazji w `describe` można zbudować raz `original_set = set(original)`
  (i tak liczone w linii 129 dla `ESCAPED_KEY`) i przekazywać go do
  helpera, zachowując identyczny wynik.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_lifted_tables.py`, `tests/test_source_words.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-186 — porządek w `manual_segmentations/functions.py`: publiczne nazwy, `AnnotationRow` i wydzielenie `find`/`pick`

- [x] W `src/polmorfex/pipeline/manual_segmentations/functions.py`:
  1. zamienić prywatną klasę `_AnnotationRow` i prywatną funkcję
     `_batch_annotation_rows` na publiczne (`AnnotationRow`,
     `batch_annotation_rows`);
  2. wydzielić `AnnotationRow` do osobnego pliku w pakiecie
     `manual_segmentations/` (np. `named_tuples.py` albo `annotation_row.py`);
  3. wydzielić zagnieżdżone funkcje `find` (z `lemma_families`) oraz `pick`
     (z `coverage_of`) jako pełnoprawne funkcje modułowe.

Analiza (stan `HEAD` po `cb726d8`):

- Prywatne symbole w `manual_segmentations/functions.py` są dwa i oba są
  używane wyłącznie wewnątrz tego pliku:
  - `_AnnotationRow(NamedTuple)` (`functions.py:53-60`) → `AnnotationRow` w
    osobnym pliku (`named_tuples.py`, spójnie z `relation_partition` i
    `REF-178`, albo `annotation_row.py`); importuje tylko `NamedTuple` oraz
    `Analysis`, `Morph` pod `TYPE_CHECKING`, więc brak ryzyka cyklu;
  - `_batch_annotation_rows` (`functions.py:167-203`) →
    `batch_annotation_rows`, wywoływane w `read_annotations`.
- Zagnieżdżone funkcje do wydzielenia jako funkcje modułowe:
  - `find` w `lemma_families` (`functions.py:243-248`) → np.
    `find(parent: dict[str, str], item: str) -> str` (z zachowaniem
    kompresji ścieżki);
  - `pick` w `coverage_of` (`functions.py:402-407`) → np.
    `pick(counts: Counter[str], prefix: str) -> dict[str, int]`.
- Zaktualizować re-eksporty i `__all__` w
  `manual_segmentations/__init__.py` zgodnie z konwencją pakietu (usunięcie
  `NamedTuple` z importów `functions.py`).
- Związek z innymi zadaniami: `REF-41` dotyczy klasy `Annotation`
  (`classify`, `keys_of`, `row_of`) w tym samym pakiecie — zakresy są
  rozłączne, ale warto skoordynować kolejność zmian w `functions.py`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_manual_segmentations.py`,
  `tests/test_public_projection.py`, `tests/test_golden.py`). Zmiana nie
  dotyka zachowania potoku.

### REF-187 — podział `morph_inventory/functions.py` na mniejsze pliki

- [x] Podzielić `src/polmorfex/pipeline/morph_inventory/functions.py` (1120
  linii, 29 funkcji) na mniejsze, spójne tematycznie moduły w pakiecie
  `src/polmorfex/pipeline/morph_inventory/`.

Analiza (stan `HEAD` po `cb726d8`):

- `morph_inventory/functions.py` jest obecnie jednym z największych plików
  w `pipeline/` i łączy trzy wyraźne odpowiedzialności:
  1. wczytywanie danych upstream (etapy 02, 03a, 03b, 03c): `put_once`,
     `load_base_lemma_masks`, `clean_tags`, `load_identity_meta`,
     `load_deriv_meta`, `read_split_map`, `load_cut_masks`,
     `load_derivations_and_compounds`, `read_splits_and_masks`,
     `load_derivations_compounds_and_masks`, `load_upstream_context`,
     `find_seen_deriv_in_infl` (np. `loading.py`);
  2. strumieniowanie, składanie segmentów i scalanie rekordów:
     `iter_relation_infl_meta`, `lookup_pos`, `classify_propagated`,
     `iter_infl_rows`, `assemble_inflection_pieces`, `check_lemma`,
     `iter_inflection_stream`, `iter_adverbs`, `iter_uninflected`,
     `iter_deriv_and_compound_only`, `merge_word_streams`,
     `iter_typed_segment_records`, `iter_with_deriv_fallback`,
     `iter_merged_word_records`, `stream_word_morphs` (np. `streaming.py`);
  3. skróty wejść i orkiestracja etapu 04: `upstream_digests`,
     `build_morph_inventory` (`functions.py` albo osobne `digests.py`).
- Publiczne API w `morph_inventory/__init__.py` zachować bez zmian; zadbać o
  jednokierunkowe importy między nowymi modułami (bez cykli) oraz sprawdzić
  `CODE_GROUPS` w `pipeline/run_manifest/constants.py` (jeśli wskazuje cały
  pakiet `morph_inventory`, nowe pliki zostaną objęte automatycznie).
- Związek z innymi zadaniami: otwarte `REF-39` (`UpstreamContext`),
  `REF-86` (`InflSegRow`), `REF-87` (`WrittenMorphTables`) i `REF-88`
  (`MorphInventoryResult`) przenoszą część powyższych funkcji na metody klas
  danych — warto skoordynować kolejność (wykonać najpierw REF-39/86–88 albo
  zaktualizować w nich ścieżki plików po podziale); zob. też `REF-142`
  (`analysis_source`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_morph_inventory.py`,
  `tests/test_public_projection.py`, `tests/test_manual_segmentations.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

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

### REF-189 — podział `normalized_words/plwn.py` na pakiet i uproszczenie funkcji `plwn`

- [x] Zamienić `src/polmorfex/pipeline/normalized_words/plwn.py` (233
  linie) w podpakiet `plwn/` z podziałem na `types.py`, `named_tuples.py` i
  `functions.py` (oraz `__init__.py` re-eksportujący `plwn`), a funkcję
  `plwn` podzielić na mniejsze, prostsze elementy.

Analiza (stan `HEAD` po `cb726d8`):

- Zawartość `normalized_words/plwn.py`:
  - `types.py`: alias `SenseRelation = tuple[str, str, ET.Element, str, Row]`
    (uwaga: `REF-153` planuje przenieść `SenseRelation` do
    `pipeline/types.py` — skoordynować, żeby nie robić podwójnej migracji);
  - `named_tuples.py`: `class Collected(NamedTuple)` (`sense_word`,
    `sense_text`, `sense_rels`, `synset_words`, `synsets`, `synset_origins`);
  - `functions.py`: `relation_of`, `plwn`, `plwn_relations` oraz wydzielone
    funkcje pomocnicze z `plwn`.
- Podział funkcji `plwn` (`plwn.py:65-166`, ok. 100 linii, 6 struktur
  zbierających i trzy zagnieżdżone pętle):
  1. pomocnicza funkcja zbierająca znaczenia i relacje z `LexicalEntry`
     (`Sense` i `SenseRelation`, zwracająca `(senses, diminutive)`);
  2. pomocnicza funkcja rejestrująca synsety z wierszy grupy `(first,
     *group)`;
  3. pomocnicza funkcja składająca `Entry` dla pojedynczego hasła;
  4. `plwn(rows)` zostaje krótką sekwencją po `groupby` przekazującą
     zebrane dane do `plwn_relations(collected)`.
- Jedyny zewnętrzny import: `normalized_words/registry.py:29`
  (`from polmorfex.pipeline.normalized_words.plwn import plwn`) — przy
  re-eksportowaniu `plwn` w `plwn/__init__.py` nie wymaga zmian. Sprawdzić
  `CODE_GROUPS` w `pipeline/run_manifest/constants.py` (obejmuje cały pakiet
  `normalized_words`).
- Związek z innymi zadaniami: `REF-153` (`SenseRelation` do
  `pipeline/types.py`) oraz `SRC-11` (docelowe przeniesienie kodu
  plWordNet do `source_modules/plwordnet/`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_normalized_words.py`, `tests/test_rich_sources.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-190 — upublicznić `_parquet_ranges` w `parsed_parquet/reading.py`

- [x] Zamienić prywatną funkcję `_parquet_ranges` w
  `src/polmorfex/pipeline/parsed_parquet/reading.py` na publiczną
  `parquet_ranges` i dopisać ją do re-eksportów pakietu.
  (Wykonano 2026-12-22: przemianowana definicja i oba wywołania
  (`parquet_readers`, `parquet_batch_readers`); `parquet_ranges` dopisana
  do importu i `__all__` w `parsed_parquet/__init__.py`. Ruff, mypy
  --strict (300 plików) i 449 testów czyste; zachowanie bez zmian.)

Analiza (stan `HEAD` po `cb726d8`):

- W `parsed_parquet/reading.py` jest jedna prywatna funkcja:
  `_parquet_ranges(path, workers, columns)` (`reading.py:144-158`),
  wywoływana wyłącznie lokalnie przez `parquet_readers` (`:165`) i
  `parquet_batch_readers` (`:173`).
- Kroki:
  1. Zmienić nazwę `_parquet_ranges` → `parquet_ranges` w `reading.py`
     (definicja i oba wywołania).
  2. Dopisać `parquet_ranges` do importu i `__all__` w
     `src/polmorfex/pipeline/parsed_parquet/__init__.py` (spójnie z
     pozostałymi funkcjami `reading.py`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_parsed_sources.py`, `tests/test_golden.py`). Zmiana
  nie dotyka zachowania potoku.

### REF-191 — wydzielić `Written` (`NamedTuple`) z `parsed_parquet/functions.py`

- [x] Wydzielić `Written(NamedTuple)` z
  `src/polmorfex/pipeline/parsed_parquet/functions.py` do nowego modułu
  `src/polmorfex/pipeline/parsed_parquet/named_tuples.py` (i sprawdzić
  ewentualne stałe/typy w tym pliku).

Analiza (stan `HEAD` po `cb726d8`):

- W `parsed_parquet/functions.py` znajduje się jedna klasa `NamedTuple`:
  `Written(rows: int, columns: tuple[str, ...])` (`functions.py:49-53`).
  Nie ma w tym pliku żadnych lokalnych aliasów `type` (jest jedynie stała
  `COMPUTE: Any = pc` w linii 30, którą przy okazji można przenieść do
  `parsed_parquet/constants.py`).
- Nowy moduł `named_tuples.py` importuje wyłącznie `from typing import
  NamedTuple` — brak ryzyka cyklu.
- Kroki:
  1. Utworzyć `src/polmorfex/pipeline/parsed_parquet/named_tuples.py` z
     `Written`.
  2. W `parsed_parquet/functions.py` usunąć `Written` oraz `NamedTuple` z
     importu `typing`, zaimportować `Written` z `.named_tuples`.
  3. W `parsed_parquet/__init__.py` przepiąć import `Written` z `.functions`
     na `.named_tuples` (`__all__` bez zmian).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_parsed_sources.py`, `tests/test_golden.py`). Zmiana
  nie dotyka zachowania potoku.

### REF-192 — upublicznić `_parsed_table_paths` w `parsed_sources/functions.py`

- [x] Zamienić prywatną funkcję `_parsed_table_paths` w
  `src/polmorfex/pipeline/parsed_sources/functions.py` na publiczną
  `parsed_table_paths` i dopisać ją do re-eksportów pakietu.

Analiza (stan `HEAD` po `cb726d8`):

- W `parsed_sources/functions.py` jest jedna prywatna funkcja:
  `_parsed_table_paths` (`functions.py:260-275`), wywoływana wyłącznie
  lokalnie przez `parsed_word_inputs` (`:287`) i `parsed_word_batch_inputs`
  (`:302`).
- Kroki:
  1. Zmienić nazwę `_parsed_table_paths` → `parsed_table_paths` w
     `parsed_sources/functions.py` (definicja i oba wywołania).
  2. Dopisać `parsed_table_paths` do importu i `__all__` w
     `src/polmorfex/pipeline/parsed_sources/__init__.py` (spójnie z
     pozostałymi funkcjami modułu).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_parsed_sources.py`, `tests/test_golden.py`). Zmiana
  nie dotyka zachowania potoku.

### REF-193 — `polish_wfn/__init__.py` bez importów spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/polish_wfn/__init__.py` import
  (i odpowiadający mu wpis w `__all__`) pochodzący spoza
  `src/polmorfex/pipeline/polish_wfn/`.

Analiza (stan `HEAD` po `cb726d8`):

- Jedyny import spoza pakietu to
  `from polmorfex.pipeline.types import Derivations` (`__init__.py:27`) oraz
  wpis `"Derivations"` w `__all__`. Importy z `constants` i `functions`
  pakietu zostają.
- Nikt nie importuje `Derivations` z `polmorfex.pipeline.polish_wfn`
  (`word_relations/functions.py`, `tests/test_polish_wfn.py` i
  `tests/test_source_registry.py` biorą wyłącznie nazwy własne pakietu),
  więc nie trzeba niczego przepinać.
- Kroki: usunąć import `Derivations` i wpis w `__all__`, uruchomić
  `ruff check --fix` i `ruff format`.
- Związek z innymi zadaniami: ten sam wzorzec co `REF-177` (i wcześniejsze
  `REF-05`, `REF-08`–`13`, `REF-33`); `SRC-13` planuje później wydzielenie
  `polish_wfn` do `source_modules/polish_wfn/`.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_polish_wfn.py`, `tests/test_source_registry.py`),
  oraz `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku.

### REF-194 — nazwany typ wyniku dla `export` w `raw_sources/functions.py`

- [x] Zastąpić złożoną, nienazwaną 5-elementową krotkę zwracaną przez
  `export` w `src/polmorfex/pipeline/raw_sources/functions.py` czytelnym
  nazwanym typem (`@dataclass(frozen=True, slots=True)` lub `NamedTuple`).

Analiza (stan `HEAD` po `cb726d8`):

- Obecna sygnatura `export` (`raw_sources/functions.py:116-163`):
  `tuple[str, str, dict[str, dict[str, object]], int, dict[str, Any]]`
  zwraca kolejno: `source`, etykietę zadania (`source` dla źródeł
  podzielonych albo `declared_path`), podsumowania tabel (`table.summary`),
  łączną liczbę wierszy oraz słownik metadanych wejść (`inputs`).
- Funkcja `export` jest wywoływana przez `parallel_map` w
  `export_raw_sources` (`raw_sources/functions.py`), więc docelowy typ musi
  być zdefiniowany na poziomie modułu (serializowalny przez `pickle` między
  procesami), np. `ExportedJob` w `raw_sources/dataclasses.py` lub
  `named_tuples.py` (ewentualnie z osobnym małym typem dla wpisu `inputs`
  zamiast `dict[str, Any]`).
- Spójne z `REF-181` (nazwane typy wyników zamiast złożonych krotek).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_raw_sources.py`, `tests/test_golden.py`). Zmiana nie
  dotyka zachowania potoku ani formatu `SUMMARY.yaml`.

### REF-195 — nazwane typy wyników dla 8 funkcji partycjonujących w `relation_partition/functions.py`

- [x] Uprościć złożone, nienazwane krotki zwracane przez osiem funkcji w
  `src/polmorfex/pipeline/relation_partition/functions.py` przez wprowadzenie
  nazwanych klas wynikowych (`@dataclass(frozen=True, slots=True)` lub
  `NamedTuple`) oraz czytelnych aliasów typów pomocniczych.

Analiza (stan `HEAD` po `cb726d8`):

- Obecne sygnatury zwracane w `relation_partition/functions.py`:
  - `resolve_source_conflicts` (`:312`) →
    `tuple[dict[Pair, int], dict[Pair, int], dict[Pair, int]]`;
  - `partition_derivations` (`:350`) →
    `tuple[dict[Pair, tuple[int, set[DerivMeta]]], dict[Pair, tuple[int, int, set[DerivMeta]]], list[DeferredRow], list[DeferredRow]]`;
  - `resolve_participle_gerund_chains` (`:433`) →
    `tuple[dict[Pair, int], dict[Pair, int], dict[Pair, int]]`;
  - `split_korba_archaic` (`:464`) →
    `tuple[dict[Pair, int], dict[Pair, int]]`;
  - `split_contemporary_infl` (`:478`) →
    `tuple[dict[Pair, int], dict[Pair, int], dict[str, int], dict[str, str]]`;
  - `split_by_lemma_count` (`:502`) →
    `tuple[dict[Pair, int], dict[Pair, int]]`;
  - `promote_multi_lemma_infl` (`:519`) →
    `tuple[QualifiedSplit, dict[Pair, int], dict[Pair, int]]`;
  - `split_proper_names` (`:554`) →
    `tuple[dict[Pair, int], dict[Pair, int]]`.
- Proponowane uproszczenie:
  1. Wprowadzić nazwane klasy wyników (np. w
     `relation_partition/dataclasses.py` lub `named_tuples.py` — użycie
     `NamedTuple` zachowuje kompatybilność z rozpakowywaniem w ewentualnych
     testach jednostkowych) z czytelnymi nazwami pól dla poszczególnych
     koszyków relacji zamiast 2–4-elementowych anonimowych krotek.
  2. Zastosować alias `PairMasks = dict[Pair, int]` (powtarza się w
     każdej z funkcji) oraz `Derivations` z `pipeline/types.py` (zob.
     `REF-146`).
- Związek z innymi zadaniami: skoordynować z `REF-37`
  (`PartitionedRelations.build` — główny wywołujący tych ośmiu funkcji),
  `REF-68` (`QualifiedSplit.resolve`) oraz `REF-146` (`Derivations`);
  spójne z `REF-181` i `REF-194`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_base_lemmas_and_relations.py`, `tests/test_relations.py`,
  `tests/test_public_projection.py`, `tests/test_golden.py`). Zmiana nie
  dotyka zachowania potoku.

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

### REF-197 — `relation_partition/__init__.py` bez importów spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/relation_partition/__init__.py`
  importy (i odpowiadające im wpisy w `__all__`) pochodzące spoza
  `src/polmorfex/pipeline/relation_partition/`. (2026-12-21: usunięto
  import `LEMMA_POS_FLAGS`, `NON_DICT_SOURCES` i wpisy w `__all__`;
  ruff, mypy --strict i pytest przeszły.)

Analiza (stan `HEAD` po `cb726d8`):

- Jedyny import spoza pakietu to `from polmorfex.pipeline.constants import
  LEMMA_POS_FLAGS, NON_DICT_SOURCES` (`__init__.py:3-6`) oraz odpowiadające
  im wpisy w `__all__`. Importy z `dataclasses`, `functions` i
  `named_tuples` pakietu zostają.
- Nikt nie importuje `LEMMA_POS_FLAGS` ani `NON_DICT_SOURCES` z
  `polmorfex.pipeline.relation_partition` (`relation_partition/functions.py`
  importuje je bezpośrednio z `polmorfex.pipeline.constants`), więc nie
  trzeba niczego przepinać.
- Kroki: usunąć blok importu i dwa wpisy w `__all__`, uruchomić
  `ruff check --fix` i `ruff format`.
- Związek z innymi zadaniami: ten sam wzorzec co `REF-177` i `REF-193`.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_base_lemmas_and_relations.py`, `tests/test_core.py`,
  `tests/test_polish_wfn.py`), oraz
  `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku.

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

### REF-200 — upublicznić funkcje i przenieść stałą w `relations/functions.py`

- [x] W `src/polmorfex/pipeline/relations/functions.py`:
  1. zamienić prywatne funkcje (`_record_batch_formations`,
     `_record_batch_links`, `_record_batch_analyses`,
     `_record_batch_details`) na publiczne;
  2. wydzielić stałą `RELATION_SPILL_SCHEMA` do
     `src/polmorfex/pipeline/relations/constants.py`.

Analiza (stan `HEAD` po `cb726d8`):

- Cztery prywatne funkcje w `relations/functions.py`:
  - `_record_batch_formations` (`:107-121`),
  - `_record_batch_links` (`:124-138`),
  - `_record_batch_analyses` (`:141-159`),
  - `_record_batch_details` (`:162-175`).
  Wszystkie cztery są wywoływane lokalnie w `record_batch_relations`; po
  upublicznieniu dopisać je do importu i `__all__` w `relations/__init__.py`.
- Stała `RELATION_SPILL_SCHEMA = pa.schema(...)` (`:233-241`): przenieść do
  `src/polmorfex/pipeline/relations/constants.py` (dodać tam `import pyarrow
  as pa`, dopisać do `__all__` w `relations/__init__.py`),
  a w `functions.py` zaimportować ją z `.constants`. Brak ryzyka cyklu.
  (Alias funkcji `rows = read_part_rows` w linii 337 zostaje w `functions.py`.)
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_relations.py`, `tests/test_canonical_word.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-201 — usunąć `__all__` z `relations/constants.py` i `words/constants.py`

- [x] Usunąć `__all__` z `src/polmorfex/pipeline/relations/constants.py`
  oraz `src/polmorfex/pipeline/words/constants.py`.

Wykonano 2026-12-22: usunięto `__all__` z obu plików `constants.py`
oraz re-eksporty `PART_SEPARATOR` i `BUCKETS`; importy w `relations/`
i `words/` (funkcje oraz `__init__.py`) przepięto wprost na
`polmorfex.pipeline.constants` i `polmorfex.pipeline.bucket_spill`.
Bramki (ruff, mypy --strict, pytest: 449 passed) bez błędów.

Analiza (stan `HEAD` po `cb726d8`):

- `relations/constants.py` i `words/constants.py` to jedyne dwa moduły poza
  `__init__.py` w całym `src/polmorfex/`, które definiują `__all__`.
- W obu przypadkach `__all__` zostało dodane wyłącznie po to, by `ruff` nie
  zgłaszał nieużywanych re-eksportów z `polmorfex.pipeline.bucket_spill`:
  `PART_SEPARATOR` w `relations/constants.py:4` oraz `BUCKETS` i
  `PART_SEPARATOR` w `words/constants.py:5`.
- Kroki po usunięciu `__all__` z obu plików:
  1. przepiąć importy `PART_SEPARATOR` i `BUCKETS` w `relations/` i `words/`
     bezpośrednio na `polmorfex.pipeline.bucket_spill` (docelowo
     `polmorfex.pipeline.constants` w `REF-134`);
  2. usunąć te re-eksporty z `relations/constants.py` i `words/constants.py`
     (oraz ewentualnie z `relations/__init__.py` i `words/__init__.py`,
     zgodnie z zasadą braku re-eksportów spoza pakietu z
     `REF-177`/`REF-193`/`REF-197`, sprawdzając najpierw wywołania
     `words.BUCKETS` w `relations/functions.py` i testach).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_relations.py`, `tests/test_words.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-202 — uproszczenie i rozbicie `stage_tasks` w `runner/stage_tasks.py`

- [x] Rozbić rozbudowaną funkcję `stage_tasks` w
  `src/polmorfex/pipeline/runner/stage_tasks.py` (115 linii zwracających
  10-elementową pozycyjną krotkę `partial(...)` ze wszystkimi opcjami
  etapów naraz) na prostsze, powiązane po nazwie etapu budowanie zadań.

Wykonano 2026-12-22: `stage_tasks` rozbite na prywatne fabryki `_build_*`
(po jednej na etap) rejestrowane w mapie `_BUILDERS` kluczowanej
identyfikatorem etapu; wspólne katalogi wyodrębnione do prywatnego
`StagePaths`; `stage_tasks` buduje krotkę iterując po `STAGES`. Publiczne
API bez zmian. Bramki (ruff, mypy --strict, pytest: 449 passed) bez błędów.

Analiza (stan `HEAD` po `cb726d8`):

- `stage_tasks(opts: PipelineOptions) -> tuple[StageTask, ...]`
  (`stage_tasks.py:64-178`) składa w jednym wywołaniu wszystkie 10 obiektów
  `*Options` i 10 wywołań `partial(...)`, polegając na ukrytym dopasowaniu
  pozycyjnym do kolejności `STAGES` w `runner/constants.py`.
- Wywoływana jest wyłącznie z `runner/functions.py:80` (plus re-eksport w
  `runner/__init__.py`).
- Proponowane uproszczenie:
  1. Wydzielić małe, czytelne fabryki zadań dla poszczególnych etapów (albo
     rejestrować budowniczych w mapie `stage_id -> builder` / przy
     `StageSpec`), zamiast jednej 100-liniowej krotki pozycyjnej.
  2. Rozważyć mapowanie po identyfikatorze etapu (`dict[str, StageTask]`
     lub leniwe budowanie tylko wybranych etapów z zakresu `--from-stage` /
     `--to-stage`), z zachowaniem dotychczasowego `stage_tasks` jeśli
     wymagają tego testy/API.
- Związek z innymi zadaniami: skoordynować z `REF-49` (`PipelineOptions`),
  `REF-94` (`StageSpec`) oraz `REF-138` (wspólne `STAGES`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_runner.py`, `tests/test_run_manifest.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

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

### REF-204 — przenieść `TableWriters` z `source_words/functions.py` do `source_words/dataclasses.py`

- [x] Przenieść `@dataclass(slots=True) class TableWriters` z
  `src/polmorfex/pipeline/source_words/functions.py` do
  `src/polmorfex/pipeline/source_words/dataclasses.py`.

Wykonano 2026-12-22: zgodnie z dopuszczeniem z analizy `TableWriters`
przeniesiono do nowego `source_words/table_writers.py` (nie do
`dataclasses.py`, które ma zostać lekkie) — klasa urosła do ~1050 linii i
w czasie wykonania zależy od `open_writer` oraz ośmiu pomocników
podsumowań używanych tylko przez nią (`_prune_lifted_mappings`,
`filter_sparse_metadata`, `deferred_summary`, `deferred_forms_summary`,
`dictionary_summary`, `companion_summary`, `etymology_nodes_summary`,
`form_headers_summary`), więc przeniesiono je razem z nią; w
`functions.py` został tylko import `TableWriters`, a `__init__.py`
re-eksportuje `TableWriters`, `deferred_summary` i `open_writer` z
`.table_writers` (`__all__` bez zmian). Bramki (ruff, mypy --strict,
pytest: 449 passed) bez błędów.

Analiza (stan `HEAD` po `cb726d8`):

- `TableWriters` (`source_words/functions.py:121-193`) jest klasą danych z
  metodą `write`, używaną w `export_table` (`functions.py:227`) i
  re-eksportowaną w `source_words/__init__.py`.
- Uwaga na potencjalny cykl importów: `TableWriters.write` wywołuje
  `open_writer` z `source_words/functions.py`, podczas gdy `functions.py`
  importuje z `dataclasses.py`. Aby uniknąć cyklu, należy wnieść
  `open_writer` do `TableWriters` (np. jako `@staticmethod` albo pomocnik w
  `dataclasses.py` / osobnym `table_writers.py`, jeśli `dataclasses.py` ma
  pozostać lekkie).
- Kroki:
  1. Przenieść `TableWriters` (i rozwiązać zależność od `open_writer`) do
     `source_words/dataclasses.py`.
  2. W `source_words/functions.py` usunąć definicję `TableWriters` (oraz
     zbędny import `dataclass`) i dodać `TableWriters` do istniejącego
     importu z `source_words.dataclasses`.
  3. W `source_words/__init__.py` przepiąć import `TableWriters` z
     `.functions` na `.dataclasses` (`__all__` bez zmian).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_source_words.py`, `tests/test_singleton_lists.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-205 — przenieść `source_words/constants.py` i `token_rows/constants.py` do `pipeline/constants.py`

- [x] Przenieść zawartość `src/polmorfex/pipeline/source_words/constants.py`
  (`TSV_SUFFIX`, `PARTITIONS`) oraz
  `src/polmorfex/pipeline/token_rows/constants.py` (`SUMMARY_KEY`,
  `RECORD`, `INDEX`) do `src/polmorfex/pipeline/constants.py` i usunąć oba
  pliki `constants.py`.

Wykonano 2026-12-22: stałe przeniesione do `pipeline/constants.py`; dla
ogólnych nazw z `token_rows` przyjęto opisowe nazwy z analizy
(`TOKEN_ROWS_SUMMARY_KEY`, `TOKEN_RECORD_COLUMN`, `TOKEN_INDEX_COLUMN`).
Importy przepięto nie tylko wg kroków, ale też w `table_writers.py`,
`word_extraction/native.py`, `word_extraction/raw_records.py` i
`tests/test_token_rows.py` (importowały stałe przez pakiet). Bramki:
`ruff check`, `ruff format`, `mypy --strict` i `pytest` (449 passed) —
bez błędów.

Analiza (stan `HEAD` po `cb726d8`):

- `source_words/constants.py` (7 linii): `TSV_SUFFIX = ".tsv"`,
  `PARTITIONS = {"korba": "layer"}`. Importy: `source_words/functions.py:39`,
  `source_words/registry.py:4`, `source_words/__init__.py:13`.
- `token_rows/constants.py` (9 linii): `SUMMARY_KEY = "token_rows"`,
  `RECORD = "sentence"`, `INDEX = "token_index"`. Importy:
  `token_rows/token_rows.py:8`, `token_rows/__init__.py:15`.
- Kroki:
  1. Dodać stałe z obu plików do `src/polmorfex/pipeline/constants.py`
     (brak ryzyka cyklu — czyste literały; dla ogólnych nazw
     `SUMMARY_KEY`/`RECORD`/`INDEX` rozważyć bardziej opisowe nazwy w
     wspólnym `pipeline/constants.py`, np. `TOKEN_ROWS_SUMMARY_KEY`,
     `TOKEN_RECORD_COLUMN`, `TOKEN_INDEX_COLUMN`).
  2. Przepiąć importy w `source_words/functions.py`,
     `source_words/registry.py` i `token_rows/token_rows.py` na
     `polmorfex.pipeline.constants`.
  3. Usunąć `source_words/constants.py` i `token_rows/constants.py` oraz
     usunąć re-eksporty tych stałych z `source_words/__init__.py` i
     `token_rows/__init__.py` (sprawdziwszy wcześniej, czy żaden test ani
     inny moduł nie importuje ich przez pakiet).
- Związek z innymi zadaniami: `SRC-19` docelowo wydziela konfigurację
  `korba` (w tym partycjonowanie po `layer`) do `source_modules/korba/`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_source_words.py`, `tests/test_token_rows.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-206 — upublicznić funkcje w `word_extraction/raw_records.py`

- [x] Zamienić prywatne funkcje `_read_jsonl_records` i `_read_tsv_records`
  w `src/polmorfex/pipeline/word_extraction/raw_records.py` na publiczne
  (`read_jsonl_records`, `read_tsv_records`) i dopisać je do re-eksportów
  pakietu.

Analiza (stan `HEAD` po `cb726d8`):

- W `word_extraction/raw_records.py` są dwie prywatne funkcje:
  - `_read_jsonl_records` (`:28-51`),
  - `_read_tsv_records` (`:54-86`).
  Obie są wywoływane wyłącznie lokalnie w `read_raw_records`.
- Kroki:
  1. Zmienić nazwy na `read_jsonl_records` i `read_tsv_records` w
     `raw_records.py`.
  2. Dopisać obie funkcje do importu i `__all__` w
     `src/polmorfex/pipeline/word_extraction/__init__.py` (spójnie z
     `native_columns` i `read_raw_records`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_source_words.py`, `tests/test_golden.py`). Zmiana
  nie dotyka zachowania potoku.

### REF-207 — spłaszczenie zagnieżdżonych pętli i uproszczenie `kaikki` w `word_extraction/kaikki.py`

- [x] Uprościć i spłaszczyć funkcję `kaikki` w
  `src/polmorfex/pipeline/word_extraction/kaikki.py` (4 zagnieżdżone pętle
  `for`) przez wydzielenie generatora pomocniczego i przeniesienie stałych
  poza funkcję (czysty Python, bez nowych zależności).

Analiza (stan `HEAD` po `cb726d8`):

- Ocena narzędzi zewnętrznych: heterogeniczny JSON w kolumnach `senses` i
  listach linków oraz wymaganie zachowania `json_text(item)`,
  `sense_position` i dokładnej kolejności wykluczają zysk z Arrow/Polars
  (`REF-163`), a dekodowanie JSON przez `orjson`/`msgspec` na danych Kaikki
  zmierzono w `REF-159` jako ~0,95–1,03× względem stdlib `json`.
- Proponowany refaktor w czystym Pythonie:
  1. Wyniesienie stałych `LINKS`, `KEEP` i mapy nazw pól
     `SENSE_FIELDS = {key: f"senses.{key}" for key in LINKS}` na poziom
     modułu (lub `word_extraction/constants.py`).
  2. Wydzielenie generatora pomocniczego `iter_kaikki_links(record,
     link_columns)` (z pomocnikiem dla pojedynczego `holder`), który
     eliminuje budowanie pośredniego słownika `top` i ogranicza iterację
     top-level do `link_columns = tuple(k for k in LINKS if k in columns)`.
  3. Wyliczanie `escaped_headword = escape(headword)` raz na rekord (zamiast
     w każdym wywołaniu `out.write`) oraz leniwe budowanie `minimal` dopiero
     gdy rekord posiada co najmniej jeden link.
  4. W `kaikki(source, out)` zostają maksymalnie dwa poziomy zagnieżdżenia.
- Związek z innymi zadaniami: `SRC-07` i `SRC-08` planują docelowo
  wydzielenie kodu Kaikki do `source_modules/kaikki_*`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_source_words.py`, `tests/test_rich_sources.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania ani kolejności
  wierszy Stage 00b.

### REF-208 — `word_extraction/__init__.py` bez importów spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/word_extraction/__init__.py` import
  (i odpowiadający mu wpis w `__all__`) pochodzący spoza
  `src/polmorfex/pipeline/word_extraction/`.

Analiza (stan `HEAD` po `cb726d8`):

- Jedyny import spoza pakietu to `from polmorfex.pipeline.types import
  Extractor` (`__init__.py:3`) oraz wpis `"Extractor"` w `__all__`.
- Jedyny zewnętrzny użytkownik tego re-eksportu:
  `src/polmorfex/pipeline/source_registry.py:25`
  (`from polmorfex.pipeline.word_extraction import SOURCE_READERS,
  Extractor`).
- Kolejność kroków:
  1. W `src/polmorfex/pipeline/source_registry.py` przepiąć import
     `Extractor` na `polmorfex.pipeline.types` (prawdopodobnie do bloku
     `TYPE_CHECKING` zgodnie z regułami `TC` ruffa).
  2. Usunąć import `Extractor` oraz wpis `"Extractor"` z `__all__` w
     `word_extraction/__init__.py`.
- Związek z innymi zadaniami: ten sam wzorzec co `REF-177`, `REF-193` i
  `REF-197`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_source_registry.py`, `tests/test_source_words.py`),
  oraz `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku.

### REF-209 — przenieść stałe i uprościć typy wyników 7 funkcji w `word_relations/functions.py`

- [x] W `src/polmorfex/pipeline/word_relations/functions.py`:
  1. przenieść pięć stałych modułowych (`INFLECTION_FLAGS`,
     `AFFIX_SOURCE_IDS`, `STAGE02_SOURCES`, `RELATION_SCAN_COLUMNS`,
     `INFLECTION_SPILL_SCHEMA`) do
     `src/polmorfex/pipeline/word_relations/constants.py`;
  2. zastąpić złożone, nienazwane krotki zwracane przez siedem funkcji
     (`load_morphynet_derivations`, `collect_inflections`,
     `split_abbreviations`, `load_derivations`, `filter_inflections`,
     `merge_inflection_chunks`, `run_unified_scan`) nazwanymi typami
     wyników (`@dataclass(frozen=True, slots=True)` lub `NamedTuple`).

Analiza (stan `HEAD` po `cb726d8`):

- Stałe w `word_relations/functions.py` do przeniesienia do
  `word_relations/constants.py`:
  - `INFLECTION_FLAGS` (`:97`), `AFFIX_SOURCE_IDS` (`:98`),
    `STAGE02_SOURCES` (`:99-107`), `RELATION_SCAN_COLUMNS` (`:108-116`),
    `INFLECTION_SPILL_SCHEMA` (`:484-493`).
- Obecne sygnatury zwracane 7 funkcji:
  - `load_morphynet_derivations` (`:164`) →
    `tuple[dict[Pair, tuple[int, set[DerivMeta]]], dict[Pair, int]]`;
  - `collect_inflections` (`:204`) i `merge_inflection_chunks` (`:605`) →
    `tuple[dict[Pair, int], dict[Pair, int], PairAnnotations, dict[Pair, int]]`;
  - `split_abbreviations` (`:261`) →
    `tuple[dict[Pair, int], list[tuple[Pair, int]]]`;
  - `load_derivations` (`:277`) →
    `tuple[dict[Pair, tuple[int, set[DerivMeta]]], dict[Pair, int], list[tuple[Pair, str]]]`;
  - `filter_inflections` (`:324`) →
    `tuple[dict[Pair, int], list[RemovedRule[Pair]]]`;
  - `run_unified_scan` (`:673`) → zagnieżdżona 3-krotka łącząca `Relations`,
    wynik `merge_inflection_chunks` i wynik `load_derivations`.
- Proponowane nazwane typy (w `word_relations/dataclasses.py` lub
  `named_tuples.py`):
  - `CollectedInflections` (wspólny dla `collect_inflections` i
    `merge_inflection_chunks`, zob. też warunkowe `REF-70`);
  - `LoadedDerivations` / `MorphyNetDerivations` (z aliasem `Derivations` z
    `REF-146`);
  - `UnifiedScanResult` (z polami `relations`, `inflections`,
    `derivations`) dla `run_unified_scan`;
  - małe typy dla `split_abbreviations` i `filter_inflections`.
- Związek z innymi zadaniami: spójne z `REF-70` (`CollectedInflections`),
  `REF-146` (`Derivations`), `REF-181`, `REF-194`, `REF-195` oraz `REF-184`
  (porządek w `word_relations/constants.py`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_base_lemmas_and_relations.py`, `tests/test_relations.py`,
  `tests/test_public_projection.py`, `tests/test_golden.py`). Zmiana nie
  dotyka zachowania potoku.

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

### REF-211 — porządek w `words/functions.py`: stałe, publiczne nazwy i spłaszczenie zagnieżdżonych pętli

- [x] W `src/polmorfex/pipeline/words/functions.py`:
  1. przenieść cztery stałe modułowe (`LEMMA_IN_COL`, `HOMONYMS_COL`,
     `ACCEPTED_LEMMA_MASK`, `BATCH_EXTRA_COLUMNS`) do
     `src/polmorfex/pipeline/words/constants.py`;
  2. zamienić prywatne funkcje `_record_batch_extras` i
     `_merge_buckets_and_write` na publiczne (`record_batch_extras`,
     `merge_buckets_and_write`);
  3. spłaszczyć i w miarę możliwości zoptymalizować zagnieżdżone pętle w
     `record_batch_extras` i `merge_buckets_and_write`.

Analiza (stan `HEAD` po `cb726d8`):

- Stałe do przeniesienia do `words/constants.py`:
  - `LEMMA_IN_COL` (`:71`), `HOMONYMS_COL` (`:72`),
    `ACCEPTED_LEMMA_MASK` (`:73`, wymaga importu `LEMMA_SOURCES` z
    `core.source_flags`), `BATCH_EXTRA_COLUMNS` (`:74-82`).
  Brak ryzyka cyklu; po przeniesieniu dopisać do `words/__init__.py`
  (uwaga: `REF-201` usuwa `__all__` z `words/constants.py`).
- Prywatne funkcje do upublicznienia (wywoływane lokalnie w
  `words/functions.py`, dopisać do `words/__init__.py`):
  - `_record_batch_extras` (`:175-192`) → `record_batch_extras`;
  - `_merge_buckets_and_write` (`:452-489`) → `merge_buckets_and_write`.
- Spłaszczenie i optymalizacja zagnieżdżeń:
  - `record_batch_extras` (3 poziomy `for`: `BATCH_EXTRA_COLUMNS` →
    `zip(row_words, values)` → `clean(value).split("|")`): wydzielić
    pomocnik dla pojedynczej kolumny `record_batch_column(target_col,
    values, row_words, facts)`; dodatkowo szybka ścieżka dla najczęstszego
    przypadku bez `"|"` (uniknięcie alokacji listy z `.split("|")`) oraz
    ewentualne odfiltrowanie pustych wartości w Arrow, jeśli pomiar
    potwierdzi zysk;
  - `merge_buckets_and_write`: wydzielić mały generator
    `iter_part_keyed_rows(part)` dla podwójnie zagnieżdżonego generatora w
    `heapq.merge(...)` oraz pomocnik scalający wyniki `parallel_map`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_words.py`, `tests/test_public_projection.py`,
  `tests/test_golden.py`). Zmiana nie dotyka zachowania potoku.

### REF-212 — `words/__init__.py` bez importów spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/words/__init__.py` importy
  (i odpowiadające im wpisy w `__all__`) pochodzące spoza
  `src/polmorfex/pipeline/words/`.

Wykonano 2026-12-22: usunięto z `words/__init__.py` import
`bucket_of`, `read_part_rows` z `polmorfex.pipeline.bucket_spill` oraz
odpowiadające im wpisy w `__all__`; pośrednie re-eksporty
`BUCKETS`/`PART_SEPARATOR` zniknęły już wraz z `REF-201`. Bramki (ruff,
mypy --strict, pytest: 449 passed) bez błędów.

Analiza (stan `HEAD` po `cb726d8`):

- Bezpośredni import spoza pakietu:
  `from polmorfex.pipeline.bucket_spill import bucket_of, read_part_rows`
  (`__init__.py:9`, wpisy `"bucket_of"`, `"read_part_rows"` w `__all__`).
- Pośrednie re-eksporty spoza pakietu (przez `words/constants.py`, zob.
  `REF-201`): `BUCKETS` i `PART_SEPARATOR` (również pochodzą z
  `polmorfex.pipeline.bucket_spill`).
- Żaden zewnętrzny moduł ani test nie importuje `bucket_of`,
  `read_part_rows`, `BUCKETS` ani `PART_SEPARATOR` z
  `polmorfex.pipeline.words` (zewnętrzni użytkownicy biorą `WordsOptions`,
  `WordsResult`, `collect_words`, `record`), więc wystarczy usunąć importy
  oraz odpowiadające im wpisy w `__all__`.
- Związek z innymi zadaniami: ten sam wzorzec co `REF-177`, `REF-193`,
  `REF-197` i `REF-208`; skoordynować z `REF-201` (`__all__` i `BUCKETS` /
  `PART_SEPARATOR` w `words/constants.py`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_words.py`, `tests/test_relations.py`,
  `tests/test_canonical_word.py`), oraz
  `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku.

### REF-213 — podział `typed_segments.py` na pakiet i upublicznienie `_iter_row_groups`

- [x] Zamienić `src/polmorfex/pipeline/typed_segments.py` (224 linie) w
  pakiet `src/polmorfex/pipeline/typed_segments/` z podziałem na stałe,
  `NamedTuple`, główną klasę i funkcje pomocnicze, jednocześnie zamieniając
  `_iter_row_groups` na publiczną `iter_row_groups`.

Analiza (stan `HEAD` po `cb726d8`):

- Proponowany układ pakietu `src/polmorfex/pipeline/typed_segments/`:
  - `constants.py`: `BATCH_SIZE`, `STREAM_RANGES_KEY`, `PIECE_TYPE`,
    `TYPED_SEGMENTS_SCHEMA` (`:17-44`);
  - `named_tuples.py`: `TypedSegmentRow(NamedTuple)` (`:47-61`, importuje
    `MorphPiece` pod `TYPE_CHECKING`);
  - `typed_segments_writer.py` (lub `writer.py`): `TypedSegmentsWriter`
    (`:64-139`);
  - `functions.py`: `iter_row_groups` (dawniej `_iter_row_groups`,
    `:142-200`) oraz `iter_typed_segments` (`:203-224`);
  - `__init__.py`: re-eksport publicznego API (włącznie z
    `iter_row_groups`) i `__all__`, bez importów spoza pakietu.
- Brak ryzyka cyklu importów (`constants` i `named_tuples` są liśćmi,
  `typed_segments_writer` i `functions` importują z nich).
- Zewnętrzni użytkownicy (`inflectional_segmentation/`, `morph_inventory/`,
  `tests/test_morph_inventory.py`) importują z
  `polmorfex.pipeline.typed_segments`, więc nie wymagają zmian. Sprawdzić
  `CODE_GROUPS` w `pipeline/run_manifest/constants.py` pod kątem wpisu
  `typed_segments.py` → `typed_segments`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_morph_inventory.py`,
  `tests/test_inflectional_segmentation.py`, `tests/test_golden.py`).
  Zmiana nie dotyka zachowania potoku ani bajtów `typed_segments.parquet`.
  Wykonano 2026-12-21 (commit w main repo): pakiet `typed_segments/` z
  modułami `constants.py`, `named_tuples.py`, `typed_segments_writer.py`,
  `functions.py` i `__init__.py` re-eksportującym API; `_iter_row_groups`
  stało się publicznym `iter_row_groups` w `functions.py`. `CODE_GROUPS`
  nie zawierało wpisu `typed_segments.py`, więc nie wymagało zmian.
  Bramki: ruff, mypy --strict, pytest (449 passed).

### REF-214 — podział `source_registry.py` na pakiet `source_registry/`

- [x] Zamienić `src/polmorfex/pipeline/source_registry.py` (125 linii) w
  pakiet `src/polmorfex/pipeline/source_registry/` z podziałem na
  `dataclasses.py`, `functions.py`, `registry.py` i `__init__.py`.

Analiza (stan `HEAD` po `cb726d8`):

- Proponowany układ pakietu:
  - `dataclasses.py`: `SourceBinding` (`:34-53`);
  - `functions.py`: `validate_source_registry`, `build_source_bindings`,
    `binding_for`, `bindings_with`;
  - `registry.py`: `SOURCE_BINDINGS: dict[str, SourceBinding] =
    build_source_bindings()` (albo wywołanie w `registry.py` zamiast w
    `functions.py`, żeby rozdzielić definicje od rejestru);
  - `__init__.py`: re-eksport publicznego API i `__all__` (bez importów
    spoza pakietu).
- Związek z innymi zadaniami: `REF-208` przepina import `Extractor` w
  `source_registry`; `SRC-00` docelowo rozwija `SourceBinding`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_source_registry.py`, `tests/test_golden.py`). Zmiana
  nie dotyka zachowania potoku.

### REF-215 — podział `singleton_lists.py` na pakiet `singleton_lists/`

- [x] Zamienić `src/polmorfex/pipeline/singleton_lists.py` (250 linii) w
  pakiet `src/polmorfex/pipeline/singleton_lists/` z podziałem na
  `constants.py`, `dataclasses.py`, `functions.py` i `__init__.py`.

Analiza (stan `HEAD` po `cb726d8`):

- Proponowany układ pakietu:
  - `constants.py`: `DEFERRED_DIRNAME`, `UNWRAPPED_LISTS_KEY`,
    `UNWRAPPED_OBJECTS_KEY`, `DEFER_REASON_COLUMN`, `DEFER_COLUMNS_COLUMN`,
    `DEFER_METADATA_COLUMNS`, `MULTI_ELEMENT_REASON`, `SINGLETON_THRESHOLD`,
    `SINGLETON_LISTS`, `UNWRAPPED_OBJECTS` (`:32-60`);
  - `dataclasses.py`: `ListColumnStats` (`:64-91`);
  - `functions.py`: `json_text`, `singleton_columns_for`, `unwrap_cell`,
    `unwrap_row`, `rewrap_cell`, `rewrap_cells`, `unwrapped_objects_for`,
    `expand_columns`, `spread_unwrapped_objects`, `join_unwrapped_objects`
    (`:94-250`);
  - `__init__.py`: re-eksport publicznego API i `__all__` (bez importów
    spoza pakietu).
- **Ważne (`CODE_GROUPS`)**: `src/polmorfex/pipeline/run_manifest/constants.py`
  (`:25`, `:36`) wymienia `"singleton_lists.py"` — w tym samym commicie
  zaktualizować oba wpisy na `"singleton_lists"`, inaczej `compute_sha256`
  zakończy się błędem brakującego pliku.
- Związek z innymi zadaniami: `SRC-06`–`SRC-08` docelowo przeniosą wpisy
  źródłowe z `SINGLETON_LISTS`/`UNWRAPPED_OBJECTS` do `source_modules/`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_singleton_lists.py`, `tests/test_source_words.py`,
  `tests/test_run_manifest.py`, `tests/test_golden.py`).

### REF-216 — podział `benchmark.py` na pakiet `benchmark/`

- [x] Zamienić `src/polmorfex/pipeline/benchmark.py` (225 linii) w pakiet
  `src/polmorfex/pipeline/benchmark/` z podziałem na `dataclasses.py`,
  `functions.py`, `__main__.py` (dla uruchamiania przez `-m`) i `__init__.py`.

Wykonano 2026-12-22: pakiet `benchmark/` z `dataclasses.py`
(`BenchmarkOptions`, `StageMeasurement`, `BenchmarkReport`), `functions.py`
(7 funkcji, bez zmian logicznych), `__main__.py` (`raise SystemExit(main())`)
i `__init__.py` z re-eksportem i `__all__`. Import `Path` w `dataclasses.py`
pod `TYPE_CHECKING` (tylko adnotacje, wzór jak inne `dataclasses.py`).
Bramki (ruff, mypy --strict, pytest: 449 passed) bez błędów;
`python -m polmorfex.pipeline.benchmark --help` działa.

Analiza (stan `HEAD` po `cb726d8`):

- Proponowany układ pakietu:
  - `dataclasses.py`: `BenchmarkOptions`, `StageMeasurement`,
    `BenchmarkReport` (`:32-70`);
  - `functions.py`: `current_git_rev`, `directory_stats`, `peak_rss_mb`,
    `process_cpu_seconds`, `run_benchmark`, `write_benchmark_report`, `main`
    (`:73-221`);
  - `__main__.py`: punkt wejścia wywołujący `main()` (zachowanie
    `python -m polmorfex.pipeline.benchmark`);
  - `__init__.py`: re-eksport publicznego API i `__all__` (bez importów
    spoza pakietu).
- Brak ryzyka cyklu importów (`dataclasses.py` jest liściem).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` oraz `uv run python -m polmorfex.pipeline.benchmark --help`.

### REF-217 — przenieść stałe z `sample_words.py` i `bucket_spill.py` do `pipeline/constants.py`

- [x] Przenieść stałe modułowe z `src/polmorfex/pipeline/sample_words.py`
  (`FIELDS`, `LISTED`, `TOKEN_COLUMNS`, `SEPARATORS`) oraz
  `src/polmorfex/pipeline/bucket_spill.py` (`BUCKETS`, `PART_SEPARATOR`) do
  `src/polmorfex/pipeline/constants.py`.

Wykonano 2026-12-22: stałe przeniesione do `pipeline/constants.py`;
`PART_SEPARATOR` już tam był (zakres `REF-134`), przeniesiono `BUCKETS`
oraz cztery stałe z `sample_words.py` pod nazwami z analizy
(`SAMPLE_FIELDS`, `SAMPLE_LISTED_FIELDS`, `SAMPLE_TOKEN_COLUMNS`,
`SAMPLE_SEPARATORS`), żeby uniknąć kolizji z `LISTED`/`TOKEN_COLUMNS`
pakiety `ccpl_table`. Zaktualizowano importy w `sample_words.py`,
`bucket_spill.py`, `words/functions.py`, `relations/functions.py` i
`tests/test_bucket_spill.py`. Bramki (ruff, mypy --strict, pytest:
449 passed) bez błędów; zachowanie potoku bez zmian.

Analiza (stan `HEAD` po `cb726d8`):

- `sample_words.py`: 4 stałe (`FIELDS`, `LISTED`, `TOKEN_COLUMNS`,
  `SEPARATORS = re.compile(r"[/,;]")`, `:26-58`). W wspólnym
  `pipeline/constants.py` rozważyć bardziej opisowe nazwy (np.
  `SAMPLE_FIELDS`, `SAMPLE_LISTED_FIELDS`, `SAMPLE_TOKEN_COLUMNS`,
  `SAMPLE_SEPARATORS`), żeby uniknąć kolizji ogólnych nazw między etapami.
- `bucket_spill.py`: 2 stałe (`BUCKETS = 64`, `PART_SEPARATOR = "\x1e"`,
  `:17-18`). Przeniesienie `PART_SEPARATOR` realizuje i aktualizuje zakres
  `REF-134` (który powstawał przed wydzieleniem `bucket_spill.py`), a
  przeniesienie obu stałych upraszcza `REF-201` i `REF-212`.
- Sprawdzić importy w `sample_words.py`, `bucket_spill.py`,
  `words/constants.py`, `relations/constants.py` i testach
  (`tests/test_sample_words.py` itd.). Brak ryzyka cyklu — czyste literały
  i wyrażenie regularne.
- Związek z innymi zadaniami: `REF-134`, `REF-201`, `REF-212`; docelowo
  wpisy źródłowe z `FIELDS`/`TOKEN_COLUMNS` przejdą do `source_modules/`
  (`SRC-00`–`SRC-26`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_sample_words.py`, `tests/test_words.py`,
  `tests/test_relations.py`, `tests/test_golden.py`). Zmiana nie dotyka
  zachowania potoku.

### REF-218 — przenieść `SCALARS` z `nested_columns.py` do `pipeline/types.py`

- [x] Przenieść mapę typów skalarnych `SCALARS: dict[type, pa.DataType]` z
  `src/polmorfex/pipeline/nested_columns.py` (`:20-24`) do
  `src/polmorfex/pipeline/types.py` (albo ocenić `pipeline/constants.py`,
  jeśli `pipeline/types.py` ma pozostać bez importu uruchomieniowego
  `pyarrow`).

  Wykonano 2026-12-22: przeniesiono `SCALARS` do `pipeline/types.py`
  (przy typach storage kolumnarnego) i zaimportowano ją w
  `nested_columns.py`; wariantu z `pipeline/constants.py` nie wybrano,
  bo `pipeline/types.py` ma już uruchomieniowy `import pyarrow as pa`,
  więc przeniesienie nie dokłada kosztu importu. Bramki: ruff
  check/format czysto, mypy --strict bez uwag (318 plików), pytest
  449 passed.

Analiza (stan `HEAD` po `cb726d8`):

- `SCALARS` (`{str: pa.string(), int: pa.int64(), bool: pa.bool_()}`) jest
  używane wyłącznie w `nested_columns.py:54` (`arrow_type`).
- Uwaga praktyczna: `SCALARS` jest słownikiem uruchomieniowym (wymaga
  `import pyarrow as pa` w czasie wykonania), podczas gdy `pipeline/types.py`
  zawiera dziś same aliasy `type` z `pyarrow` pod `TYPE_CHECKING`. Przed
  przeniesieniem sprawdzić, czy uruchomieniowy import `pyarrow` w
  `pipeline/types.py` nie obciąża lekkich importów (np. CLI) i czy
  właściwszym miejscem nie jest `pipeline/constants.py` (zob. `REF-179`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_nested_columns.py`, `tests/test_parsed_sources.py`,
  `tests/test_golden.py`).

### REF-219 — ocena i uproszczenie struktury 28-polowej klasy `Entry` w `readers/base/entry.py`

- [x] Ocenić liczbę pól w `Entry(NamedTuple)` (28 pól) w
  `src/polmorfex/readers/base/entry.py` i rozważyć jej uproszczenie
  (pogrupowanie w spójne podobiekty i/lub wycofanie płaskich pól
  duplikujących bogate struktury).

Analiza (stan `HEAD` po `cb726d8`):

- `Entry` (`readers/base/entry.py:123-159`) ma obecnie 28 pól w dwóch
  wyraźnych warstwach:
  1. 14 płaskich pól starszego modelu (`form`, `lemma`, `pos`, `name_type`,
     `qualifiers`, `segmentation`, `affix`, `token`, `formation`, `origin`,
     `links`, `inflection`, `base_pos`, `homonym`);
  2. 14 bogatych pól strukturalnych (`analyses`, `parts`, `context`,
     `morphs`, `senses`, `templates`, `etymology`, `relations`, `node`,
     `affix_info`, `fields`, `labels`, `source_category`,
     `source_qualifiers`).
- **Ważne ograniczenie architektoniczne**: schemat kolumn Stage 00c
  (Parquet i TSV) jest dziś wyprowadzany bezpośrednio przez introspekcję
  `Entry._fields` i `Entry._make` w:
  - `pipeline/parsed_parquet/constants.py` (`NESTED`, `SCHEMA`),
    `functions.py`, `reading.py`,
  - `pipeline/parsed_sources/constants.py` (`COLUMNS`), `functions.py`,
  - testach (`test_parsed_sources.py`, `test_nested_columns.py`,
    `test_kaikki_rich_00c.py`, `test_word_readers.py`).
- Zakres prac:
  1. Zbadać, które z 14 płaskich pól są jeszcze potrzebne po przejściu
     etapów 01/02/04 na bezpośredni odczyt `pa.RecordBatch`, a które można
     wyprowadzać z bogatych struktur (`analyses`, `relations`, `morphs`
     itd.) albo pogrupować (np. `RichMetadata` / `LexicalInfo`).
  2. Oddzielić ewentualną refaktoryzację modelu `Entry` od bezpośredniego
     sprzężenia ze schematem `00c/entries.parquet` (albo świadomie
     zaplanować zmianę schematu 00c z aktualizacją golden testów i
     przebudową 00c).
- Związek z innymi zadaniami: spójne z `REF-147`–`REF-148`, `REF-183`,
  `REF-188`, `REF-196`, `REF-199`, `REF-210`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_nested_columns.py`, `tests/test_parsed_sources.py`,
  `tests/test_rich_sources.py`, `tests/test_kaikki_rich_00c.py`,
  `tests/test_word_readers.py`, `tests/test_golden.py`).
  Wykonano 2026-12-22: ocena wykonana — zdecydowano NIE pogrupować pól
  `Entry` i NIE wycofać płaskich pól (wymagałoby to przebudowy 00c i
  aktualizacji golden testów, czego zabrania zakaz uruchamiania potoku).
  Uzasadnienie: wszystkie 14 płaskich pól jest nadal czytanych po nazwie
  przez etapy 01/02/04 (`words/functions.py`: `name_type`, `qualifiers`,
  `segmentation`, `affix`, `formation`, `origin`, `homonym`, `analyses`;
  `word_relations/functions.py`: `links`, `affix`, `affix_info`,
  `base_pos`, `pos`; `relations/`, `manual_segmentations/`:
  `segmentation`, `inflection`, `morphs`), więc pogrupowanie lub
  wycofanie złamałoby odczyt kolumn 00c bez przebudowy tego etapu.
  Zrealizowano zakres 2: sprzężenie modelu ze schematem 00c rozdzielono —
  stała `ENTRY_COLUMNS` (28 nazw, aktualna kolejność) w
  `pipeline/parsed_parquet/constants.py` zasila `NESTED`, `SCHEMA` i
  `COLUMNS` (TSV) zamiast live-introspekcji `Entry._fields`; wszystkie
  odwołania w `src/` przechodzą przez `ENTRY_COLUMNS` (testy celowo
  nadal używają `Entry._fields` jako wzorca live). Nowy
  `tests/test_entry_schema.py` pilnuje, że zmiana `Entry` jawnie psuje
  test (dryf nazw/kolejności), a nie cicho przebudowuje schemat 00c.
  Pozostałość: typy pól wciąż płyną z `get_type_hints(Entry)` oraz
  `EMPTY_ENTRY` w `constants.py` (nazwy/kolejność spięte, typy nie).
  Bramki: ruff, mypy --strict, pytest (451 passed).

### REF-220 — podział `readers/lexical/kaikki_rich.py` na pakiet `kaikki_rich/`

- [ ] Zamienić `src/polmorfex/readers/lexical/kaikki_rich.py` (487 linii) w
  podpakiet `src/polmorfex/readers/lexical/kaikki_rich/` z podziałem na
  klasy, klasy danych i funkcje pomocnicze.

Analiza (stan `HEAD` po `cb726d8`):

- Zawartość `kaikki_rich.py`:
  - `InflectionTableState` (`@dataclass(slots=True)` z logiką stanową,
    `:252-342`, 91 linii) → osobny plik `inflection_table_state.py`;
  - `ParsedForms` (`@dataclass(frozen=True, slots=True)`, `:368-374`) →
    `dataclasses.py`;
  - 13 funkcji (`texts`, `words_of`, `extra_fields`, `kaikki_senses`,
    `kaikki_categories`, `kaikki_templates`, `kaikki_etymology`,
    `kaikki_relations`, `classify_form_relation`, `kaikki_form_relation`,
    `kaikki_form_analysis`, `parse_kaikki_forms`, `kaikki_affix_info`) →
    `functions.py` (ewentualnie rozdzielone tematycznie na `functions.py` i
    `forms.py` / `relations.py`, jeśli poprawia czytelność);
  - `__init__.py`: re-eksport publicznego API i `__all__` (bez importów
    spoza pakietu).
- Jedyny zewnętrzny importer: `src/polmorfex/readers/lexical/functions.py:38`
  — przy re-eksportach w `kaikki_rich/__init__.py` nie wymaga zmian.
  Sprawdzić `CODE_GROUPS` w `pipeline/run_manifest/constants.py` (obejmuje
  cały pakiet `readers/lexical`).
- Związek z innymi zadaniami: `SRC-07` i `SRC-08` planują wspólny pakiet
  rodziny `_families/kaikki/` z `kaikki_rich`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_kaikki_rich_00c.py`, `tests/test_rich_sources.py`,
  `tests/test_word_readers.py`, `tests/test_golden.py`). Zmiana nie dotyka
  zachowania czytników.

### REF-221 — spłaszczenie pętli i uproszczenie typów wyników w `readers/lexical/functions.py`

- [ ] W `src/polmorfex/readers/lexical/functions.py`:
  1. spłaszczyć zagnieżdżenia (do maksymalnie dwóch poziomów `for`) w
     `kaikki_links`, `uw_links` i `uw_relations`;
  2. uprościć zwracane typy `kaikki_links` (`tuple[tuple[str, str, str],
     ...]`) oraz `uw_links` (`Iterator[tuple[str, str, str]]`) przez
     nazwany alias lub `NamedTuple`.

Analiza (stan `HEAD` po `cb726d8`):

- Zagnieżdżone pętle (3 poziomy `for`):
  - `kaikki_links` (`:99-114`): `holder` → `name in lists` → `item in
    holder.get(name, [])`; można wydzielić mały generator pomocniczy dla
    pojedynczego `holder` (albo pary `(holder, name)`).
  - `uw_links` (`:338-348`) i `uw_relations` (`:351-365`): obie funkcje
    powielają tę samą 3-poziomową pętlę (`holder` → `field` → `other in
    variants(...)`); wydzielenie jednego wspólnego generatora
    `uw_link_fields(entry)` (zwracającego `(sense_number, label, relation,
    text)` lub gotowe `(sense_number, label, relation, other)`) usuwa
    zarówno 3. poziom zagnieżdżenia, jak i duplikację między obiema
    funkcjami.
- Zwracane typy `kaikki_links` i `uw_links`:
  - zastąpić surowe `tuple[str, str, str]` wspólnym aliasem `RelationKey`
    z `core/types.py` (zob. `REF-147`) albo `NamedTuple` (kompatybilnym z
    krotką 3-elementową w `Entry.links`).
- Związek z innymi zadaniami: spójne z `REF-147` (`RelationKey`),
  `REF-207` (`kaikki`), `SRC-07`/`SRC-08` i `SRC-10` (`obserwatorium_uw`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_word_readers.py`, `tests/test_kaikki_rich_00c.py`,
  `tests/test_rich_sources.py`, `tests/test_golden.py`). Zmiana nie dotyka
  zachowania czytników.

### REF-222 — wydzielić pomocniki (stałe, klasy, funkcje niebędące testami) z 27 plików `tests/` do `tests/helpers.py`

- [ ] Wydzielić wszystkie pomocniki (stałe, klasy i funkcje niebędące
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

### REF-223 — wydzielić klasy z metodami z 11 plików `dataclasses.py` / `data_classes.py` do osobnych modułów

- [ ] Wydzielić wskazane klasy (wszystkie klasy z metodami, po jednej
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
  wyłącznie czyste rekordy danych (DTO bez metod). Łącznie **43 klasy** do
  wydzielenia:

| Plik źródłowy | Wydzielane klasy | Pozostaje w `dataclasses.py` | Uwagi |
| --- | --- | --- | --- |
| `pipeline/words/dataclasses.py` | `MergedWords` | `WordsOptions`, `WordsResult` | — |
| `pipeline/word_relations/dataclasses.py` | `PairAccumulator`, `WordRelationsResult`, `RunSummary` | `WordRelationsOptions`, `UnifiedWorkerChunk` | Powiązane z `REF-210`. |
| `pipeline/runner/dataclasses.py` | `PipelineResult` | `PipelineOptions` | Powiązane z `REF-203` (przeniesienie `StageSpec`). |
| `pipeline/relation_tables/data_classes.py` | `WrittenRelationTables`, `PairAnnotations` | *(pusty)* | Po wydzieleniu usunąć `data_classes.py`. Powiązane z `REF-198` i `REF-199`. |
| `pipeline/relation_partition/dataclasses.py` | `PartitionedRelations`, `QualifiedSplit` | *(pusty)* | Przenieść też pomocniczą `qualifier_bucket` (do `qualified_split.py` lub `functions.py`) i usunąć `dataclasses.py`. Powiązane z `REF-196`. |
| `pipeline/morph_stats/dataclasses.py` | 12 klas (`BaseMorphStats`, `CliticStats`, `EndingStats`, `InterfixStats`, `PrefixStats`, `RecordContext`, `SeparatorStats`, `StemStats`, `SuffixStats`, `WordRecord`, `RoleStats`, `CoverageCounters`) | `DerivPosIndex`, `DerivationalSplits`, `MorphPiece`, `TypedSpan`, `WrittenMorphTables` | 7 klas `*_stats.py` dziedziczy z `BaseMorphStats` (brak cykli po wydzieleniu `base_morph_stats.py`). |
| `pipeline/morph_inventory/dataclasses.py` | `StreamAudit` | `InflSegRow`, `MorphInventoryOptions`, `MorphInventoryResult`, `UpstreamContext` | Powiązane z `REF-188` i `REF-33` (`EXAMPLE_LIMIT`). |
| `pipeline/inflectional_segmentation/dataclasses.py` | `BuildCounters`, `InflectionInputs`, `OutputTables`, `ProcessingContext`, `InflectionalSegmentationResult` | `InflectionRules`, `PairClassification`, `IdentityClassification`, `InflectionalSegmentationOptions` | Powiązane z `REF-182` i `REF-183`. |
| `pipeline/derivational_segmentation/dataclasses.py` | `Pair`, `CutSets`, `SortedOutputs`, `SortContext`, `DeferredSummaries`, `SegmentationCounts`, `SegmentationContext`, `DerivationalSegmentationResult` | `DerivationalSegmentationOptions` | — |
| `pipeline/compound_detection/dataclasses.py` | `Boundaries`, `BoundaryAcc`, `ChainConfig`, `CompoundDetectionResult`, `WordIndex`, `CompoundPaths`, `MorphologyData`, `CompoundRows` | `CompoundDetectionOptions` | Przenieść `build_chain_configs` (obok `ChainConfig` lub do `functions.py`); `pick_longer` osobno w `REF-180`. |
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

- [ ] Zmienić nazwę pliku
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

### REF-34 — stała `EXAMPLE_LIMIT` z `morph_inventory/dataclasses.py` do `constants.py`

Zgłoszone przez użytkownika 2026-12-20 w trakcie ręcznego przeglądu kodu.

- [x] Przenieść stałe z
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py` do
  `src/polmorfex/pipeline/morph_inventory/constants.py`.

  Wykonane 2026-12-20: `EXAMPLE_LIMIT = 3` przeniesione do `constants.py`
  (z komentarzem o zbieraniu przykładów przez `StreamAudit`), definicja
  usunięta z `dataclasses.py`, stała dopisana do istniejącego importu z
  `constants.py`. Nazwy nie zmieniano (zgodnie z uwagą — bez zgody
  użytkownika). Bramki: `ruff check --fix`, `ruff format`,
  `mypy --strict src tests`, `pytest` — bez błędów (294 testów).

Analiza (stan `HEAD` po `1522e9d`):

- W `dataclasses.py` jest **jedna** stała modułowa: `EXAMPLE_LIMIT = 3`
  (`:90`, między `MorphInventoryResult` a `StreamAudit`). Używa jej tylko
  `StreamAudit` (`:104`, `if len(found) < EXAMPLE_LIMIT`). Poza tym
  plikiem nikt jej nie importuje i nie ma jej w `__init__.py`.
  Pozostałe `DEFAULT_*` w `dataclasses.py` to ścieżki zaimportowane z
  `core.paths` oraz `DEFAULT_WORD_SAMPLE_MODULUS` i
  `DEFAULT_STEM_SAMPLE_MODULUS`, które już leżą w `constants.py`; nie ma
  więc co przenosić poza `EXAMPLE_LIMIT`.
- `dataclasses.py` już importuje z `constants.py` (dwie stałe `DEFAULT_*`
  modułu próbkowania), więc nie ma ryzyka cyklu importów; wystarczy
  dopisać `EXAMPLE_LIMIT` do istniejącego importu.
- Uwaga o nazwie: `morph_stats/constants.py` ma `DEFAULT_EXAMPLE_LIMIT =
  5` i `INTERFIX_EXAMPLE_LIMIT = 10`. To inny pakiet i inne znaczenie
  (limit przykładów w statystykach), ale przy przenoszeniu sprawdzić,
  czy nazwa `EXAMPLE_LIMIT` nie myli się z nimi. Zmiana nazwy tylko za
  zgodą użytkownika; wartość 3 zachować.
- Kroki: dodać `EXAMPLE_LIMIT = 3` do `constants.py` (z opisem, czego
  dotyczy limit: liczby przykładów zbieranych przez `StreamAudit`),
  usunąć definicję z `dataclasses.py`, dopisać stałą do importu z
  `constants.py`. Po usunięciu uruchomić `ruff format`.
- Do zachowania: wynik etapu 04 bez zmian (zmiana nie dotyka logiki);
  `data/stages/04_morphs` bez różnic po uruchomieniu etapu 04
  osobno.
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

### REF-37 — `PartitionedRelations`

- [x] Rozszerzyć klasę `PartitionedRelations` w
  `src/polmorfex/pipeline/relation_partition/dataclasses.py`
  (`build`, `related_words`, `removed_rules`;
  `partition_word_relations` i `collect_related_words`
  pozostają delegujące, `partition_removed_rules`
  deleguje do `removed_rules`; algorytmy konfliktów
  pozostają funkcjami).

Zależności — REF-68.

- `partition_word_relations` (`functions.py:574`) składa
  16 pól po rozdzieleniu relacji fleksyjnych, derywacyjnych
  i konfliktów. Przenieść do `PartitionedRelations.build`.
- `collect_related_words` (626) → `related_words()`;
  `partition_removed_rules` z `word_relations/functions.py:349`
  → `removed_rules()`. Zmienić wywołania w etapie 02.
- Zachować rozłączność tabel, promocję kaskadową i przyczyny
  usunięcia. `partition_word_relations` jest bezpośrednio
  importowana przez testy, zachować delegujące API. Algorytmy
  rozwiązujące konflikty na słownikach pozostają funkcjami.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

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

### REF-39 — `UpstreamContext`

- [x] Rozszerzyć klasę `UpstreamContext` w
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py`.

Wykonano 2026-12-21. `iter_uninflected` i
`iter_deriv_and_compound_only` przeniesione do metod
`UpstreamContext` (ciała 1:1, `ctx.` -> `self.`); zbiór słów
derywacyjnych/złożonych bez własnego wpisu fleksyjnego liczy
metoda `deriv_compound_words()` (`build_morph_inventory`
przepięty); `InflSegRow.from_table` istniała już od REF-86.
`stream_word_morphs` przepięty na metody kontekstu bez zmiany
orkiestracji; eksporty obu generatorów usunięte z
`__init__.py`. Weryfikacja: `ruff check`, `ruff format`,
`mypy --strict src tests`, `pytest` (406 passed).

Zależności — REF-34, REF-86, REF-81, REF-82.

- `load_upstream_context` (`functions.py:279`) → `load(opts)`
  budująca 11 pól; `load_derivations_and_compounds` (234) i
  `load_deriv_meta` (156) są krokami budowy indeksów.
- Przenieść `lookup_pos` (355), `classify_propagated` (366),
  `check_lemma` (443), `iter_inflection_stream` (453),
  `iter_adverbs` (538), `iter_uninflected` (595) oraz
  `iter_deriv_and_compound_only` (618) do metod tego
  kontekstu. Przepiąć także fabrykę morfów `InflSegRow`.
- Własną metodą obliczać zbiór słów derywacyjnych/złożonych
  i słowa bez wpisu fleksyjnego. Zachować wspólny
  `StreamAudit` oraz weryfikację porządku, także po
  ostatnim dopasowaniu fleksji, maski faktów i strumieniowanie.
- `stream_word_morphs` (746) koordynuje generatory,
  `heapq.merge`, zapis i niezależnego kolektora; użyć metod
  kontekstu bez zmiany tej orkiestracji. Dodać metodę
  podsumowania integralności korzystającą z audytu tylko
  jeśli jest potrzebna do uproszczenia wyniku.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł, `test_manual_segmentations.py`.

### REF-40 — `RecordContext`

- [x] Rozszerzyć klasę `RecordContext` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`.

Wykonano 2026-12-21. Budowa kontekstu przeniesiona z
`MorphRecorder._build_record_context` do fabryki klasowej
`RecordContext.from_record(rec, public_sources)` (nadpisania
`morphs`/`shown_mask` jako opcjonalne keyword-only); `MorphRecorder.record`
przepięte do fabryki, internowanie, kolejność przykładów, maska
publiczna i końcówka zerowa zachowane. Weryfikacja: `ruff check`,
`ruff format`, `mypy --strict src tests`, `pytest` (397 passed).

- `MorphRecorder._build_record_context`
  (`morph_recorder.py:40`) buduje 11 pól flag, przykładu
  i morfów słowa. Przenieść do
  `RecordContext.from_record(rec, public_sources)`.
- Przepiąć `MorphRecorder.record`. Zachować internowanie,
  kolejność przykładów, maskę publiczną i końcówkę zerową.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-41 — `Annotation`

- [x] Rozszerzyć klasę `Annotation` w
  `src/polmorfex/pipeline/manual_segmentations/annotation.py`.
  (`Annotation.from_row`, `family_keys`, `classify`, `as_row`;
  `annotation_of` zostaje delegatem dla testów.)

Zależności — REF-33.

- Przenieść z `functions.py`: `parse_annotation` → fabryka
  `from_row`, `classify`, `keys_of` → `family_keys`
  i `row_of` → `as_row`. Wywołać metody w
  `read_annotations` i `write_manual_segmentations`.
- Zachować delegujące `parse_annotation` (używają jej testy),
  powody odłożenia, zakresy, alternatywy, kolejność TSV
  i filtrowanie heurystyk prywatnych. Łączenie rodzin,
  rozdział train/eval oraz pomocnicze algorytmy
  `partition`, `intervals`, `decode_payload`, `format_spans`
  pozostają funkcjami.

Weryfikacja — `test_manual_segmentations.py`, `test_golden.py` (04), `test_public_projection.py`.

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

### REF-47 — `TableInfo`

- [x] Rozszerzyć klasę `TableInfo` w
  `src/polmorfex/core/io/table_info.py`.
  (`TableInfo.from_file`; `table_info` pozostaje delegacją.)

- `core/io/functions.py:47`, `table_info(path, rows)`
  oblicza hash i tworzy obiekt trzech pól. Przenieść
  do fabryki `TableInfo.from_file(path, rows)`.
- Przepiąć wywołania w `relation_tables/functions.py`,
  zachować publiczną funkcję jako delegację i użyć
  istniejącego `sources.compute_sha256`.

Weryfikacja — `test_core.py`, `test_public_projection.py`, `test_base_lemmas_and_relations.py`, `test_golden.py`.

### REF-48 — `FilterRule`

- [x] Rozszerzyć klasę `FilterRule` w
  `src/polmorfex/core/filters/rules.py`.
  (`FilterRule.excludes`; `apply_filters` i `merge_bucket`
  korzystają z metody.)

- Dodać `excludes(word, *, listed=False)` z obecnym
  warunkiem `not (listed and rule.spares_listed) and rule.matches(word)`.
  Warunek powtarza się w `pipeline/words/functions.py:209,342`
  w obu silnikach.
- `apply_filters` (`core/filters/functions.py:128`)
  korzysta z domyślnego `listed=False`, zachowując
  aktualną semantykę. Projekcja publiczna wielu reguł
  `local_only` pozostaje operacją na kolekcji reguł.

Weryfikacja — `test_words.py` (oba silniki), `test_core.py`, `test_public_projection.py`.

### REF-49 — `PipelineOptions`

- [x] Rozszerzyć klasę `PipelineOptions` w
  `src/polmorfex/pipeline/runner/dataclasses.py`.
  (`PipelineOptions.stage_range`; `stage_range` pozostaje delegacją.)

- `stage_range` (`runner/functions.py:59`) czyta
  `from_stage` i `to_stage`; przenieść do metody
  `PipelineOptions.stage_range()` korzystającej ze
  `STAGES` z constants.py.
- Zachować inkluzywny zakres, aliasy, błędy i delegujące
  dotychczasowe API. `stage_tasks`, `execute` oraz
  `run_pipeline` pozostają koordynacją etapów.

Weryfikacja — `test_cli.py`, `test_run_manifest.py`, `test_stage_boundaries.py`.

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

### REF-62 — `WordIndex`

- [x] Rozszerzyć klasę `WordIndex` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`.
  (`WordIndex.boundaries_for`; skanowanie słów korzysta z metody.)

Zależności — REF-35, REF-61.

- `collect_boundaries` (`functions.py:170`) przeszukuje
  mapy cięć i relacje indeksu. Przenieść do
  `WordIndex.boundaries_for(word)`; korzystać z metody
  akumulatora.
- Zachować inicjalizację stanów, kolejkę, kontrolę odwiedzonych
  stanów i wynikowe zbiory granic. Przepiąć skanowanie słów.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-63 — `ChainConfig`

- [x] Rozszerzyć klasę `ChainConfig` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`.

Zależności — REF-61.

- `find_filtered_chain` (`functions.py:262`) czyta pięć
  pól konfiguracji. Przenieść wyszukiwanie do metody klasy,
  korzystając z metod `Boundaries`.
- `build_chain_configs` (377) przygotowuje dwie konfiguracje.
  Dodać fabryki konfiguracji dla -o- i innych interfiksów;
  zachować ich zakres i regułę zero_interfix.
- Algorytmy `find_compound_chain` i `pick_longer` pozostają
  funkcjami. Sprawdzić wygraną pierwszego łańcucha przy remisie.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-64 — `CompoundPaths`

- [x] Rozszerzyć klasę `CompoundPaths` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`.

- `prepare_compound_detection` (`functions.py:314`) tworzy
  katalog i obiekt pięciu ścieżek. Przenieść do
  `CompoundPaths.prepare(opts)`.
- Zachować usuwanie starych nazw plików i miejsce wywołania
  wewnątrz atomowej publikacji.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-65 — `CompoundRows`

- [x] Rozszerzyć klasę `CompoundRows` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`.
  (`CompoundRows.counts` i `CompoundRows.write_tables`; zapis
  dwóch tabel i zliczanie korzystają z metod.)

Zależności — REF-64.

- Z `write_compound_tables` (`functions.py:496`) przenieść
  zapis dwóch własnych list (tabela `compounds_o` i
  `compounds_other`) do metody. Zapis osobnej tabeli słów
  przekaże metoda `MorphologyData`.
- Dodać metodę zliczania `o` i `other` wykorzystywaną
  w `compound_summary` (533) oraz `compound_detection_result`
  (562). Zachować kolejność kluczy, źródła i sampling.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-66 — `MorphologyData`

- [x] Rozszerzyć klasę `MorphologyData` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`.

Zależności — REF-62, REF-63, REF-65.

- `load_morphology_data` (`functions.py:333`) → `load(opts)`;
  włączyć krok `load_splits` (448) zwracający trzy kolekcje
  z zachowaniem liczenia słów per tabela.
- `scan_words` (468) → metoda korzystająca z własnego indeksu,
  masek i konfiguracji łańcuchów. `process_word_for_compounds`
  (406) może być jej krokiem koordynującym dwa wyszukiwania.
  Korzystać z jednego indeksu zamiast powtarzać mapy cięć
  i zbiór `known`.
- Przenieść do metody zapis tabeli słów z
  `write_compound_tables` (496); użyć metod `CompoundRows`
  dla tabel wynikowych. `compound_summary` (533) uprościć
  przez metodę sekcji danych morfologicznych i metody
  `CompoundRows`, zachowując kolejność kluczy i sortowanie.
- Przepiąć `detect_compounds`. Czytniki TSV oraz
  `format_compound_row` pozostają funkcjami.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-67 — `CompoundDetectionResult`

- [x] Rozszerzyć klasę `CompoundDetectionResult` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`
  (`from_run`; `compound_detection_result` pozostaje delegujący).

Zależności — REF-66, REF-64.

- `compound_detection_result` (`functions.py:562`) →
  `CompoundDetectionResult.from_run`. Wykorzystać ścieżki,
  liczniki `CompoundRows` i dane `MorphologyData`.
- Przepiąć `detect_compounds`, zachowując siedem pól,
  liczniki słów per tabela i łącznie, czas oraz publiczny wynik.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-68 — `QualifiedSplit`

- [x] Rozszerzyć klasę `QualifiedSplit` w
  `src/polmorfex/pipeline/relation_partition/dataclasses.py`
  (`resolve`; `resolve_qualified_multi_lemma` pozostaje
  delegujący, `qualifier_bucket` przeniesiony do
  `dataclasses.py`).

- `resolve_qualified_multi_lemma` (`functions.py:268`)
  tworzy pięć kolekcji. Przenieść do fabryki
  `QualifiedSplit.resolve`; zachować rozdział kwalifikatorów.
- `promote_multi_lemma_infl` (519) korzysta z fabryki, ale
  nadal koordynuje szerszą promocję, modyfikując zewnętrzne
  kolekcje i usuwając skróty. Zachować kaskadową promocję.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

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

### REF-71 — `WrittenRelationTables`

- [x] Rozszerzyć klasę `WrittenRelationTables` w
  `src/polmorfex/pipeline/relation_tables/data_classes.py`.

Zależności — REF-37, REF-69.

- `write_relation_tables` (`functions.py:483`) składa
  wynik trzynastu tabel. Przenieść do fabryki
  `WrittenRelationTables.write` korzystającej z kroków
  `write_active_tables`, `write_deferred_queues` i
  `write_linguistic_queues`.
- Z `write_relations_summary` (497) wydzielić metody
  sekcji własnych tabel aktywnych, kolejek odłożonych
  i lingwistycznych. Zachować w podsumowaniu także dane
  `Relations` i dodatkową kolejkę WFN oraz kolejność
  zapisu i projekcję publiczną.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

### REF-72 — `RunSummary`

- [x] Rozszerzyć klasę `RunSummary` w
  `src/polmorfex/pipeline/word_relations/dataclasses.py`
  (`from_run`; `build_word_relations` przepięte na fabrykę).

Zależności — REF-71.

- W `build_word_relations` (`functions.py:408`) składane
  jest pięć pól podsumowania przebiegu (ścieżka, usunięcia,
  statystyki relacji, czas i liczba workerów). Dodać
  `RunSummary.from_run` przygotowującą te dane z wyników
  przebiegu.
- Zachować pola, moment pomiaru czasu i źródło
  `relations.stats`. Fabryka publicznego wyniku należy do
  REF-73.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

### REF-73 — `WordRelationsResult`

- [x] Rozszerzyć klasę `WordRelationsResult` w
  `src/polmorfex/pipeline/word_relations/dataclasses.py`
  (`from_run`; `build_word_relations` przepięte na fabrykę,
  funkcja `word_relations_result` usunięta).

Zależności — REF-72, REF-71.

- `word_relations_result` (`functions.py:380`) przepisuje
  18 pól z `WrittenRelationTables` i `RunSummary`.
  Przenieść do `WordRelationsResult.from_run(written, run)`.
- Zaktualizować `build_word_relations`, zachowując wszystkie
  pola, typy i CLI. Korzystać z przygotowanych obiektów,
  bez odczytywania zapisanych tabel od nowa.

Weryfikacja — `test_base_lemmas_and_relations.py`, `test_core.py`, `test_relations.py`, `test_public_projection.py`, `test_golden.py` (02).

### REF-74 — `PrefixStats`

- [x] Rozszerzyć klasę `PrefixStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`record_occurrence(rctx, *, origin, next_morph)` na bazie
  `record_common`; `MorphRecorder._record_prefix` przepięte —
  wybór/internowanie klucza po stronie recordera; własne
  kolumny TSV prefiksów wyodrębnione do `count_columns()`
  analogicznie do `usage_columns`, writer zachowuje kolejność,
  próbkowanie i zapis).

Zależności — REF-40.

- W `morph_recorder.py:97`, `MorphRecorder._record_prefix`
  wybiera licznik i aktualizuje jego pola. Przenieść aktualizację
  do `PrefixStats.record_occurrence`, korzystając z istniejącej
  `record_common`. Zostawić wybór/internowanie klucza po
  stronie recordera i przepiąć wywołanie wyłącznie tej roli.
- Zachować rodzaj prefiksu, lematy, liczniki fleksyjne, propagację, przysłówki/złożenia i następny morf.
- Drobny dodatkowy krok: jeśli `MorphTableWriter._write_prefixes`
  odczytuje wiele pól statystyki, wydzielić obliczanie jej
  własnych dodatkowych kolumn analogicznie do `usage_columns`.
  Writer zachowuje kolejność kolumn, próbkowanie i zapis.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-75 — `SuffixStats`

- [x] Rozszerzyć klasę `SuffixStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`.

Zależności — REF-40.

- W `morph_recorder.py:121`, `MorphRecorder._record_suffix`
  wybiera licznik i aktualizuje jego pola. Przenieść aktualizację
  do `SuffixStats.record_occurrence`, korzystając z istniejącej
  `record_common`. Zostawić wybór/internowanie klucza po
  stronie recordera i przepiąć wywołanie wyłącznie tej roli.
- Zachować rodzaj i kanoniczną formę sufiksu, pochodzenie adwerbialne, clipped/propagated, lematy i sąsiednie morfy.
- Drobny dodatkowy krok: jeśli `MorphTableWriter._write_suffixes`
  odczytuje wiele pól statystyki, wydzielić obliczanie jej
  własnych dodatkowych kolumn analogicznie do `usage_columns`.
  Writer zachowuje kolejność kolumn, próbkowanie i zapis.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-76 — `InterfixStats`

- [x] Rozszerzyć klasę `InterfixStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`record_occurrence` na bazie `record_common` z limitem
  INTERFIX_EXAMPLE_LIMIT; `count_columns` użyte w
  `MorphTableWriter._write_interfixes`; recorder zostawia
  internowanie klucza i wyznaczanie sąsiadów).

Zależności — REF-40.

- W `morph_recorder.py:154`, `MorphRecorder._record_interfix`
  wybiera licznik i aktualizuje jego pola. Przenieść aktualizację
  do `InterfixStats.record_occurrence`, korzystając z istniejącej
  `record_common`. Zostawić wybór/internowanie klucza po
  stronie recordera i przepiąć wywołanie wyłącznie tej roli.
- Zachować lematy złożeń, propagację, lewy/prawy rdzeń i INTERFIX_EXAMPLE_LIMIT.
- Drobny dodatkowy krok: jeśli `MorphTableWriter._write_interfixes`
  odczytuje wiele pól statystyki, wydzielić obliczanie jej
  własnych dodatkowych kolumn analogicznie do `usage_columns`.
  Writer zachowuje kolejność kolumn, próbkowanie i zapis.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-77 — `SeparatorStats`

- [x] Rozszerzyć klasę `SeparatorStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`record_occurrence(rctx, *, prev_morph, next_morph)` na bazie
  `record_common`; `count_columns` użyte w
  `MorphTableWriter._write_separators`; recorder zostawia
  internowanie klucza i wyznaczanie sąsiadów).

Zależności — REF-40.

- W `morph_recorder.py:171`, `MorphRecorder._record_separator`
  wybiera licznik i aktualizuje jego pola. Przenieść aktualizację
  do `SeparatorStats.record_occurrence`, korzystając z istniejącej
  `record_common`. Zostawić wybór/internowanie klucza po
  stronie recordera i przepiąć wywołanie wyłącznie tej roli.
- Zachować sąsiadujący rdzeń i końcówkę.
- Drobny dodatkowy krok: jeśli `MorphTableWriter._write_separators`
  odczytuje wiele pól statystyki, wydzielić obliczanie jej
  własnych dodatkowych kolumn analogicznie do `usage_columns`.
  Writer zachowuje kolejność kolumn, próbkowanie i zapis.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-78 — `CliticStats`

- [x] Rozszerzyć klasę `CliticStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`.

Zależności — REF-40.

- W `morph_recorder.py:185`, `MorphRecorder._record_clitic`
  wybiera licznik i aktualizuje jego pola. Przenieść aktualizację
  do `CliticStats.record_occurrence`, korzystając z istniejącej
  `record_common`. Zostawić wybór/internowanie klucza po
  stronie recordera i przepiąć wywołanie wyłącznie tej roli.
- Zachować zbiory rdzeni/końcówek oraz klasy gramatyczne.
- Drobny dodatkowy krok: jeśli `MorphTableWriter._write_clitics`
  odczytuje wiele pól statystyki, wydzielić obliczanie jej
  własnych dodatkowych kolumn analogicznie do `usage_columns`.
  Writer zachowuje kolejność kolumn, próbkowanie i zapis.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-79 — `EndingStats`

- [x] Rozszerzyć klasę `EndingStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`record_occurrence(rctx, *, stem)` na bazie `record_common` przejęła
  aktualizację pól z `MorphRecorder._record_ending_occurrence`, które
  zostało przepięte na metodę; `_write_endings` używa `count_columns`).

Zależności — REF-40, REF-84.

- W `morph_recorder.py:200`, `MorphRecorder._record_ending_occurrence`
  wybiera licznik i aktualizuje jego pola. Przenieść aktualizację
  do `EndingStats.record_occurrence`, korzystając z istniejącej
  `record_common`. Zostawić wybór/internowanie klucza po
  stronie recordera i przepiąć wywołanie wyłącznie tej roli.
- Zachować cytowania, fleksję, rdzeń, prefiks i klasy gramatyczne, także końcówkę zerową.
- Drobny dodatkowy krok: jeśli `MorphTableWriter._write_endings`
  odczytuje wiele pól statystyki, wydzielić obliczanie jej
  własnych dodatkowych kolumn analogicznie do `usage_columns`.
  Writer zachowuje kolejność kolumn, próbkowanie i zapis.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-80 — `StemStats`

- [x] Rozszerzyć klasę `StemStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`record_occurrence` na bazie `record_common` z rolami sąsiadów;
  `count_columns`; `_write_stems` przepięte, recorder wyznacza tylko
  sąsiadów i klucz).

Zależności — REF-40.

- W `morph_recorder.py:219`, `MorphRecorder._record_stem`
  wybiera licznik i aktualizuje jego pola. Przenieść aktualizację
  do `StemStats.record_occurrence`, korzystając z istniejącej
  `record_common`. Zostawić wybór/internowanie klucza po
  stronie recordera i przepiąć wywołanie wyłącznie tej roli.
- Zachować role źródłowe, lewą/prawą stronę złożeń oraz zbiory prefiksów, sufiksów i końcówek.
- Drobny dodatkowy krok: jeśli `MorphTableWriter._write_stems`
  odczytuje wiele pól statystyki, wydzielić obliczanie jej
  własnych dodatkowych kolumn analogicznie do `usage_columns`.
  Writer zachowuje kolejność kolumn, próbkowanie i zapis.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-81 — `DerivPosIndex`

- [x] Rozszerzyć klasę `DerivPosIndex` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`counts_for(lemmas)` przeniesiona z `MorphTableWriter._deriv_pos_counts`;
  `load_deriv_meta` bez zmian — mapy źródłowe i docelowe współdzielone
  z kontekstem).

- `MorphTableWriter._deriv_pos_counts`
  (`morph_table_writer.py:63`) agreguje znaczniki POS
  z map indeksu. Przenieść do metody indeksu, np.
  `counts_for(lemmas)`, zachowując format liczników.
- W `morph_inventory/functions.py:156`, `load_deriv_meta`
  buduje również indeks POS; zachować mapy źródłowe i docelowe
  oraz współdzielenie ich z kontekstem.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-82 — `DerivationalSplits`

- [x] Rozszerzyć klasę `DerivationalSplits` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`suffix_cut_for_word` i `build_lemma_spans` jako metody klasy,
  obsługa złożeń w statycznej `_compound_spans`;
  `load_derivations_and_compounds`,
  `load_derivations_compounds_and_masks` i 03d przepięte na metody,
  stare funkcje usunięte z `functions.py` i `__init__.py`;
  pierwszeństwo złożeń i znane cięcia zachowane, 397 testów przechodzi).

- `morph_stats/functions.py:18,66`, `suffix_cut_for_word`
  oraz `build_lemma_spans` czytają trzy mapy segmentacji.
  Przenieść do metod klasy.
- Przepiąć `load_derivations_and_compounds` z
  `morph_inventory/functions.py:234`; zachować pierwszeństwo
  złożeń oraz znane cięcia prefiksów/sufiksów.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-83 — `TypedSpan`

- [x] Rozszerzyć klasę `TypedSpan` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (metoda `clip_to(text, propagated=...)` oblicza pojedynczy
  `MorphPiece`; `clip_spans` w `functions.py` pozostaje pętlą
  korzystającą z metody).

- W `functions.py:106`, `clip_spans` przycina zakresy
  i tworzy dla nich pojedyncze `MorphPiece`.
  Przenieść obliczanie pojedynczego morfu do metody
  `TypedSpan`, np. `clip_to(text, propagated=...)`.
- Pętla po uporządkowanych zakresach pozostaje funkcją.
  Zachować zakończenie iteracji, pochodzenie i postać
  kanoniczną sufiksów/prefiksów oraz granice znaków.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

### REF-84 — `WordRecord`

- [x] Rozszerzyć klasę `WordRecord` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`
  (`ending_stem(idx)` obok metod zapisu rekordu;
  `MorphRecorder.record` przepięte na metodę, funkcja
  `ending_stem` usunięta z `functions.py` i `__init__.py`).

- `ending_stem` (`functions.py:164`) odczytuje krotkę
  `pieces` rekordu przy indeksie końcówki. Przenieść do
  `WordRecord.ending_stem(idx)` obok metod zapisu rekordu.
- Przepiąć wywołanie `MorphRecorder.record` i zachować
  przypadek separatora i braku poprzedniego morfu.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł.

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

### REF-86 — `InflSegRow`

- [x] Rozszerzyć klasę `InflSegRow` w
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py`
  (fabryka-iterator `from_table` tworzy rekordy z tabel, także
  starszych bez kolumny `clitics`; metoda `assemble_pieces`
  składa morfy i pochodzenie z pomocą obecnych funkcji
  kontekstu — `clip_spans` i `classify_propagated`).

Zależności — REF-34, REF-83.

- `iter_infl_rows` (`functions.py:387`) tworzy siedmiopolowe
  rekordy. Przenieść do fabryki/iteratora
  `InflSegRow.from_table`, uwzględniając starsze wejścia bez
  kolumny `clitics`.
- `assemble_inflection_pieces` (406) → metoda rekordu
  składająca morfy i pochodzenie z pomocą kontekstu.
  Początkowo korzysta z obecnych funkcji kontekstu; ich
  migracja ma osobne issue. Zachować przypadek nazw własnych
  oraz propagowane, przycięte zakresy.

Weryfikacja — `test_morph_inventory.py`, `test_public_projection.py`, `test_golden.py` (04); liczniki, kolejność i maski źródeł, `test_manual_segmentations.py`.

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

### REF-88 — `MorphInventoryResult`

- [x] Rozszerzyć klasę `MorphInventoryResult` w
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py`.

Wykonano 2026-12-21. Składanie 22-polowego wyniku przeniesione
do fabryki `MorphInventoryResult.from_run`, korzystającej z gotowych
pól `MorphCollector` (`coverage`, `stats`) oraz
`WrittenMorphTables.multi_role_morphs`; `build_morph_inventory`
przepięty na wywołanie fabryki z `out`, `summary_path`, kolektorem,
zapisanymi tabelami i czasem (`round(..., 2)`). Pola wyniku,
ścieżki, kolejność sekcji SUMMARY.yaml i zawartość porównania
ręcznych segmentacji bez zmian. REF-87 nierozwiązane, więc fabryka
korzysta z istniejących pól `WrittenMorphTables`. Weryfikacja:
`ruff check`, `ruff format`, `mypy --strict src tests`,
`pytest` (406 passed).

Zależności — REF-39, REF-85; REF-87 jeżeli zadanie zostanie wykonane.

- Końcówka `build_morph_inventory` (`functions.py:816`)
  tworzy 22-polowy wynik. Przenieść składanie do
  `MorphInventoryResult.from_run`, korzystając z gotowych
  pól `MorphCollector` oraz `WrittenMorphTables`.
- Przy przepinaniu zapisu podsumowania używać metod
  przygotowanych w innych zadaniach. Zachować pola
  wyniku, czas, ścieżki, kolejność sekcji i zawartość
  porównania ręcznych segmentacji.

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

### REF-93 — `TsvSampling`

- [x] Rozszerzyć klasę `TsvSampling` w
  `src/polmorfex/core/io/tsv_sampling.py`.
  (`TsvSampling.includes(values)` przejmuje klucz i decyzję
  canary; maski, stałe i ograniczanie próbki bez zmian.)

- W `core/io/table_writers.py:20`, `write_tsv_summary`
  korzysta z czterech pól polityki próbkowania.
  Przenieść obliczanie klucza i decyzję o próbce do
  metody np. `TsvSampling.includes(values)`.
- Zachować maski, flagę stałych, rozróżnienie samplingu
  wstępnego i późniejszego ograniczania próbki; osobnej
  reguły `in_pair_sample` nie zmieniać na klucz komórek.
  Funkcje wspólnego zapisu nadal korzystają z polityki.

Weryfikacja — `test_core.py`, `test_public_projection.py`, `test_base_lemmas_and_relations.py`, `test_golden.py`.

### REF-94 — `StageSpec`

- [x] Rozszerzyć klasę `StageSpec` w
  `src/polmorfex/pipeline/run_manifest/dataclasses.py`
  (`StageSpec.from_options` z `stage_parameters` i `code_fingerprint`;
  runner buduje specje fabryką, test łata `run_manifest.dataclasses`).

- `execute` (`runner/functions.py:73`) buduje pięciopolowy
  `StageSpec` z identyfikatora, katalogu, parametrów
  opcji, liczby workerów i odcisku kodu.
- Przenieść do `StageSpec.from_options(stage, path, options)`,
  korzystając z `stage_parameters` i `code_fingerprint`.
  Przepiąć konstrukcję w runnerze, zachować semantyczne
  parametry, blokady oraz kolejność validate/finalize/published.

Weryfikacja — `test_cli.py`, `test_run_manifest.py`, `test_stage_boundaries.py`.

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

### Podział siedmiu modułów na samodzielne pakiety (REF-95..REF-133)

Zlecenie użytkownika z 2026-12-20: rozbić na samodzielne moduły, tak jak
w REF-14..REF-24, siedem plików: `pipeline/word_extraction.py` (891
linii), `pipeline/token_rows.py` (137), `pipeline/source_words.py` (341),
`pipeline/parsed_parquet.py` (223), `pipeline/lifted_tables.py` (861),
`pipeline/ccpl_table.py` (196) i `readers/lexical/source_input.py`
(166). **Jeden nowy moduł — jedno issue.** Każda grupa zaczyna od
zamiany pliku w pakiet bez dzielenia treści (jak REF-14a), a dalej każde
issue wydziela jeden moduł.

Konwencja (jak REF-14..REF-24, `1cc89e9`; numery linii i nazw to stan
`35a4534`): pakiet `X/` z `constants.py`, `dataclasses.py` (małe klasy
danych bez logiki), `functions.py` (reszta funkcji) i osobnym plikiem na
klasę z metodami; rejestry w `registry.py`; aliasy `type` w
`pipeline/types.py`. `__init__.py` re-eksportuje to samo publiczne API co
dziś, bez nowych re-eksportów z `pipeline.types` i `pipeline.constants`.
Jedno issue = jeden commit.

Grupy i kolejność od liści do korzenia (zależą od siebie jak w REF-14..19):

| Grupa | Issue | Moduły |
| --- | --- | --- |
| `token_rows` | REF-95..REF-97 | pakiet, `constants`, `token_rows` |
| `lifted_tables` | REF-98..REF-104 | pakiet, `constants`, `kaikki_keys`, `spread`, `join`, `lift`, `registry` |
| `ccpl_table` | REF-105..REF-107 | pakiet, `constants`, `tokens` |
| `word_extraction` | REF-108..REF-123 | pakiet, `constants`, `cells`, `dataclasses`, `raw_records`, `raw_source`, `word_table`, `xml_nodes`, `native`, `ccpl`, `kaikki`, `korba`, `wordnet`, `wfn`, `slang`, `registry` |
| `source_words` | REF-124..REF-128 | pakiet, `constants`, `dataclasses`, `reshape`, `registry` |
| `parsed_parquet` | REF-129..REF-131 | pakiet, `constants`, `reading` |
| `source_input` | REF-132..REF-133 | pakiet, `source_input` |

Zalecana kolejność: `token_rows` → `lifted_tables` → `ccpl_table` →
`word_extraction` → `source_words`; `parsed_parquet` i `source_input` są
niezależne od reszty.

Wspólne ustalenia

- `word_extraction` importuje `lifted_tables`, `ccpl_table` i
  `token_rows`; `ccpl_table` importuje `token_rows`; `source_words`
  importuje wszystkie cztery. Stąd kolejność. Wewnątrz grupy: stałe i
  funkcje pomocnicze przed modułami, które z nich korzystają; `registry.py`
  zawsze na końcu.
- Odcisk kodu: `CODE_GROUPS` w `pipeline/run_manifest/constants.py`
  wymienia pliki `source_words.py`, `word_extraction.py`, `ccpl_table.py`,
  `lifted_tables.py`, `token_rows.py` i `parsed_parquet.py`. Po zamianie
  w pakiet wpis z `.py` wskazuje nieistniejący plik, a `compute_sha256`
  się wywali; zmiana nazwy na pakiet jest częścią issue zamieniającego
  plik. Zapisane `RUN_MANIFEST.yaml` w `data/stages/` przestają pasować
  po każdej zmianie kodu, więc etapy 00b i 00c trzeba przeliczyć przed
  wznowieniem potoku od środka.
- Testy łatają atrybuty modułów (`source_words.export_source`,
  `parsed_parquet.ROW_GROUP_SIZE`); po podziale celem ma być moduł, w
  którym funkcja jest wywoływana. Pozostałe testy importują z
  `polmorfex.pipeline.<pakiet>`; to API zostaje.
- Związek z issue klas danych (REF-30..REF-94): REF-44 (`SourceInput`),
  REF-45 (`RawSource`), REF-91 (`Record`) i REF-92 (`Reshape`) podają
  ścieżki starych plików (`source_input.py`, `word_extraction.py`,
  `source_words.py`). REF-92 już zakłada, że ścieżki trzeba dostosować po
  powstaniu pakietu. Rekomendacja: wykonać podziały przed REF-44, REF-45,
  REF-91 i REF-92 i w ostatnim issue każdej grupy zaktualizować ścieżki w
  tych issue (nowe pliki: `readers/lexical/source_input/source_input.py`,
  `pipeline/word_extraction/raw_source.py`,
  `pipeline/word_extraction/dataclasses.py`,
  `pipeline/source_words/reshape.py`).
- Powtórzenia (`escape`, `unescape`, `json_text`, `XML_ID`, `tag_name`,
  `SAMPLE_MODULUS`) w tych plikach i w `parsed_sources`/`raw_sources`
  zostają tak, jak są (zob. REF-14..REF-19); usuwanie duplikatów to
  osobne zadanie.
- To czysta zmiana położenia kodu. Na końcu każdej grupy uruchomić etapy
  00b i 00c (nie cały potok) do tymczasowych katalogów i porównać z
  `data/stages` (`cmp`); po `word_extraction` i `source_words` wystarczy
  jeden taki przebieg. Wiki (`agents/wiki/architektura.md`): po każdej
  grupie przenieść wpis o niepodzielonych plikach do opisanej konwencji,
  osobny commit przez `git -C agents`.

### REF-109 — `word_extraction/constants.py`

- [x] Wydzielić stałe (`word_extraction.py:31-46`) do
  `src/polmorfex/pipeline/word_extraction/constants.py`.

  (Wykonano 2026-12-20: do `word_extraction/constants.py` przeniesiono
  `ESCAPE`, `TOKEN`, `BASE_COLUMNS`, `XML_ID`, `KORBA_MORPHOLOGY`,
  `KORBA_SEGMENTATION`; `functions.py` importuje je z `constants.py`,
  a `__init__.py` re-eksportuje stałe z `constants.py`. `SAMPLE_MODULUS`
  importowany jest już z `core.constants` (bez zmian), `NS_ELEMENT` nie
  występuje w aktualnym kodzie. ruff, mypy --strict i 379 testów czyste.)

Zależności — REF-108.

- Stałe: `ESCAPE`, `TOKEN` (skompilowane wyrażenia), `BASE_COLUMNS`,
  `SAMPLE_MODULUS` (300, klucz próbek 00b/00c — nie zmieniać), `XML_ID`,
  `NS_ELEMENT`, `KORBA_MORPHOLOGY`, `KORBA_SEGMENTATION`.
- `ESCAPE`, `XML_ID` i `SAMPLE_MODULUS` powtarzają się w innych pakietach
  (`parsed_sources`, `raw_sources`); zostawić każde w swoim pakiecie
  (usuwanie duplikatów to osobne zadanie, jak w REF-14..REF-19).

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-123 — `word_extraction/registry.py` (`SOURCE_READERS`)

- [x] Wydzielić rejestr `SOURCE_READERS` (`word_extraction.py:831-880`)
  do `src/polmorfex/pipeline/word_extraction/registry.py`.

Zależności — wszystkie moduły ekstraktorów tej grupy
(REF-116..REF-122).

- Rejestr jest słownikiem `partial(...)` i funkcji, więc nie może leżeć w
  `constants.py` (cykl; konwencja REF-14..REF-19).
- Alias `Extractor` (`:831`) przenieść do `pipeline/types.py`.
- `tests/test_source_registry.py:31` i `tests/test_parsed_sources.py:23`
  importują `SOURCE_READERS` z `pipeline.word_extraction`;
  `__init__.py` re-eksportuje go.
- Zachować klucze i ich kolejność (26 źródeł) oraz parametry `partial`.
- Po tym issue `functions.py` zawiera tylko `extract_words` (`:882`);
  to ostatnie issue grupy.

Wykonano 2026-12-20: rejestr `SOURCE_READERS` przeniesiony bez zmian treści
do nowego modułu `word_extraction/registry.py` (klucze i kolejność 26 źródeł
oraz parametry `partial` zachowane), alias `Extractor` przeniesiony do
`pipeline/types.py` (sekcja „Word extraction types"), a `functions.py`
importuje rejestr z nowego modułu i zawiera już tylko `extract_words`.
`__init__.py` re-eksportuje `SOURCE_READERS` z `word_extraction.registry`
i `Extractor` z `pipeline.types` (`__all__` bez zmian). Bramki: `ruff check`,
`ruff format`, `mypy --strict`, `pytest` (379 passed), `polmorfex --help`
— OK.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-130 — `parsed_parquet/constants.py`

- [x] Wydzielić stałe i schemat Arrow (`parsed_parquet.py:23-56`) do
  `src/polmorfex/pipeline/parsed_parquet/constants.py`.
  (Wykonano 2026-12-21: przeniesione `PARQUET_FILENAME`, `KEY_COLUMNS`,
  `PROVENANCE`, `ROW_GROUP_SIZE`, `READ_BATCH_SIZE`, `LINK`, `INFLECTION`,
  `FIELD_TYPES`, `SCHEMA`, `EMPTY_ENTRY` oraz `HINTS`/`NESTED` wymagane do
  zbudowania `SCHEMA`; schemat bajt w bajt. `ArrowList` do
  `pipeline/types.py` (z runtime `import pyarrow`), z re-eksportu pakietu
  usunięty. `functions.py` importuje stałe z `constants`, więc test
  nadal łata `functions.ROW_GROUP_SIZE` i `write_parquet` czyta binding z
  tego modułu; `parsed_sources/constants.py` bez zmian. `__init__.py`
  re-eksportuje stałe z `constants`. Ruff, mypy --strict (264 plików) i
  379 testów czyste; `polmorfex --help` działa.)

Zależności — REF-129.

- Stałe: `PARQUET_FILENAME`, `KEY_COLUMNS`, `PROVENANCE`,
  `ROW_GROUP_SIZE`, `READ_BATCH_SIZE`, typy `LINK`, `INFLECTION`,
  `FIELD_TYPES`, `SCHEMA` oraz `EMPTY_ENTRY`. Schemat jest wartością
  stałą (`pa.struct`, `pa.schema`), nie zależy od funkcji.
- Alias `ArrowList` (`:58`) przenieść do `pipeline/types.py`.
- `KEY_COLUMNS` importuje `parsed_sources/constants.py`; `__init__.py`
  re-eksportuje `KEY_COLUMNS`, `PARQUET_FILENAME` i pozostałe publiczne
  stałe.
- Test łata `ROW_GROUP_SIZE`: wymusić, żeby funkcja zapisu czytała stałą z
  modułu, który test łata (zob. REF-129).
- Zachować schemat bajt w bajt: zmiana kolejności pól zmieni plik
  Parquet.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_parsed_sources.py`, `test_golden.py`; 00c identyczny.

## Współdzielenie stałych po audycie `constants.py` (2026-12-20)

Audyt objął 27 modułów i 247 definicji, również stałe obliczane oraz
kolekcje. Poniższe zadania dotyczą wspólnych pojęć i formatów. Wspólna
wartość powinna mieć jedną definicję w najbliższym wspólnym pakiecie
lub w istniejącym module warstwy `core`, jeśli korzystają z niej różne
warstwy. Zachować kierunek zależności między pakietami. Dostosować ścieżki
do podziałów REF-95..REF-133, zależnie od kolejności ich wykonania.

Wspólna weryfikacja każdego zadania — `ruff check`, `ruff format`,
`mypy --strict src tests`, `pytest` oraz zgodność wyników etapów z tymi
sprzed refaktoryzacji. Sprawdzić aktualność importów, re-eksportów,
`CODE_GROUPS` i odcisków kodu w manifestach. Zaktualizować wiki po
wdrożeniu i zatwierdzić każde spójne zadanie osobnym commitem.

### REF-134 — wspólny `PART_SEPARATOR`

- [x] Przenieść `PART_SEPARATOR = "\x1e"` z `pipeline/words/constants.py`
  i `pipeline/relations/constants.py` do `pipeline/constants.py`.

Oba etapy używają separatora między wierszem tabeli a informacją o jego
publicznych źródłach w tymczasowych plikach. Przepiąć zapis i odczyt na
wspólną stałą, zachowując format plików.

Wykonano 2026-12-21: definicja (wcześniej w `pipeline/bucket_spill.py`,
wydzielonym po powstaniu wpisu) przeniesiona do `pipeline/constants.py`;
`bucket_spill.py`, `words/constants.py` i `relations/constants.py`
importują ją ze wspólnego modułu, a `tests/test_bucket_spill.py` z
`pipeline.constants`. Format plików tymczasowych bez zmian. Weryfikacja:
`ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`
(406 testów) — bez błędów.

### REF-135 — wspólna ścieżka archiwum Polish WFN

- [x] Zastąpić `MEMBER` z `pipeline/polish_wfn/constants.py` i
  `WFN_MEMBER` z `readers/lexical/constants.py` jedną definicją.

Wartość to `polish-wfn-0.5/polish-wfn.tsv`. Wspólną nazwą powinno być
`WFN_MEMBER`. Umieścić ją w `core/constants.py` lub zachować istniejącą
definicję w `readers/lexical/constants.py`, jeśli wszystkie zastosowania
mogą korzystać z niej zgodnie z kierunkiem zależności. Uwzględnić czytnik
Polish WFN, eksport 00a, etap 02 i publiczne re-eksporty.

Wykonano 2026-12-21: jedyną definicją pozostało `WFN_MEMBER` w
`readers/lexical/constants.py` (kierunek zależności zachowany — `pipeline`
importuje `readers.lexical`, a eksport 00a korzystał z niej już wcześniej).
`MEMBER` usunięto z `pipeline/polish_wfn/constants.py` i z re-eksportów
pakietu (brak zewnętrznych użytkowników); etap 02
(`pipeline/polish_wfn/functions.py`) importuje `WFN_MEMBER` z
`polmorfex.readers.lexical`. Czytnik, eksport 00a i testy bez zmian.
Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
`pytest` (406 testów), `polmorfex --help` — bez błędów.

### REF-136 — wspólne stałe przestrzeni nazw XML

- [x] Przenieść `XML_NS` oraz identyfikator `XML_ID` do
  `core/constants.py` i używać `XML_ID = f"{XML_NS}id"`.

  Wykonane 2026-12-21: `XML_NS` i `XML_ID = f"{XML_NS}id"` przeniesione do
  `core/constants.py`. Usunięto definicje z `raw_sources/constants.py`,
  `lifted_tables/constants.py` (`KORBA_ATTRIBUTES` używa teraz `XML_ID`),
  `word_extraction/constants.py` oraz `readers/lexical/constants.py`
  (`XML_ID_ATTR` usunięty, `parsers.py` używa `XML_ID`). Pakiety
  re-eksportują stałe z `core` przez `__init__.py`. Bramki:
  `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest` —
  bez błędów (406 testów).

Obecne definicje są w `pipeline/raw_sources/constants.py`,
`pipeline/lifted_tables/constants.py`, `pipeline/word_extraction.py`
(po REF-109 w pakiecie) i `readers/lexical/constants.py` (`XML_ID_ATTR`).
Ujednolicić także użycie identyfikatora w `KORBA_ATTRIBUTES`. Zweryfikować
eksport i odczyt XML, w szczególności KORBY.

### REF-137 — wspólna klasyfikacja relacji symetrycznych

- [x] Wydzielić wspólne typy relacji symetrycznych do `core/constants.py`
  i wykorzystać je w `pipeline/relations/constants.py` oraz
  `readers/lexical/constants.py`.

Wykonane (2026-12-21, commit patrz `git log`): `SYMMETRIC_RELATIONS`
w `core/constants.py` definiuje pięć typów; `SYMMETRIC` w etapie
`relations` to alias wspólnej definicji, a `KAIKKI_SYMMETRIC` to
wyprowadzony podzbiór bez `see_also` (Kaikki go nie zgłasza).
`PLWN_SYMMETRIC` zachowuje własną semantykę typów natywnych plWordNet.
Bramki: ruff, mypy --strict, pytest (406 passed).

`SYMMETRIC` obejmuje `family`, `synonym`, `antonym`, `variant`, `see_also`.
`KAIKKI_SYMMETRIC` obejmuje pierwsze cztery. Wyprowadzić podzbiór Kaikki
ze wspólnej definicji, zachowując obsługę kierunku relacji. Sprawdzić
również pozostałe zastosowania typów relacji. `PLWN_SYMMETRIC` opisuje
natywne typy relacji plWordNet i wymaga zachowania własnej semantyki.

### REF-138 — wspólne identyfikatory etapów

- [x] Przenieść kanoniczne `STAGES` do `pipeline/constants.py` i powiązać
  z nim klucze `CODE_GROUPS` w `pipeline/run_manifest/constants.py`.

`pipeline/runner/constants.py` oraz `CODE_GROUPS` opisują te same dziesięć
etapów. Zapewnić zgodność kluczy i kolejności bez utrzymywania dwóch
niezależnych list. Zachować przypisanie plików do każdego etapu i relacje
zależności oraz sprawdzić, czy wpisy odcisków kodu istnieją.

### REF-139 — wspólne natywne schematy UniSegments i Morfeusza

- [x] Wydzielić wspólne schematy tabel do `core/constants.py` i używać
  ich w eksporcie, normalizacji i czytnikach.

UniSegments — `HEADERLESS["unisegments_metamorphosis"]` w
`pipeline/raw_sources/constants.py`, `NATIVE_COLUMNS` i `PAYLOAD_COLUMN`
w `pipeline/manual_segmentations/constants.py` oraz lista przekazywana
adapterowi 00c. Wspólny schemat musi obejmować `annotation_json`.
Morfeusz — `MORFEUSZ_COLUMNS` i indeksy `TAB_TAG_COL`,
`TAB_SEMANTIC_COL`, `TAB_QUALIFIER_COL` w `readers/base/constants.py`.
Wyznaczyć indeksy z kanonicznego schematu i ponownie użyć nazw kolumn
w adapterach SGJP i PoliMorf. Zachować kolejność oraz obsługę brakujących
opcjonalnych pól.

### REF-140 — wspólny rejestr źródeł afiksów

- [x] Powiązać `AFFIX_LISTS` z `pipeline/polish_wfn/constants.py` z
  rejestrem `core/source_flags` i `AFFIX_SOURCES` z
  `pipeline/run_manifest/constants.py`.

  Wykonane 2026-12-21: `SourceSpec` dostał pole `affix_type`, a wpisety
  `wiktionary_prefixes`/`wiktionary_suffixes` w rejestrze
  `core/source_flags/constants.py` deklarują obok możliwości
  `AFFIX_LISTS` swój typ afiksu (`prefix`/`suffix`). `AFFIX_LISTS` w
  `pipeline/polish_wfn/constants.py` jest teraz wyprowadzone z rejestru
  (kolejność: prefiksy, potem sufiksy, zgodna z dotychczasową
  definicją); `AFFIX_SOURCES` w `pipeline/run_manifest/constants.py`
  wyprowadzał się już z rejestru (`sources_with(Capability.AFFIX_LISTS)`)
  i bez zmian. Reguły zaufania afiksom w etapie 02 nietknięte. Bramki:
  `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`
  — bez błędów (407 testów).

Oba miejsca wymieniają źródła `wiktionary_prefixes` i
`wiktionary_suffixes`. Deklarować tożsamość źródła oraz jego typ afiksu
w jednym miejscu. Wyprowadzać listę źródeł i pary źródło–typ z tej
definicji, zachowując kolejność i reguły zaufania afiksom w etapie 02.

### REF-141 — wspólne etykiety Obserwatorium UW i nazwy pospolitej

- [x] Ujednolicić nazwy `Odsyłacze` i `Warianty` używane w
  `OBSERVATORIUM_LABELS` i `UW_LINKS` oraz `COMMON_NAME` używane w
  `readers/lexical/constants.py` i jako literał w `readers/base/tags.py`.

  Wykonane 2026-12-21: `OBSERVATORIUM_SEE_ALSO_LABEL` i
  `OBSERVATORIUM_VARIANT_LABEL` dodano do `core/constants.py`;
  `OBSERVATORIUM_LABELS` w `pipeline/lifted_tables/constants.py` oraz
  `UW_LINKS` w `readers/lexical/constants.py` używają tych stałych
  (pisownia i mapowania relacji bez zmian). `COMMON_NAME` przeniesiono
  do `readers/base/constants.py` (re-eksport z `readers.base`);
  `readers/base/tags.py` i `readers/lexical/tab_reader.py` korzystają ze
  współdzielonej stałej zamiast literału i własnej definicji. Bramki:
  `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`
  — bez błędów (407 testów).

Umieścić współdzielone etykiety Obserwatorium w `core/constants.py`,
a `COMMON_NAME` w `readers/constants.py` lub innym istniejącym wspólnym
module czytników. Zachować oryginalną pisownię i mapowania relacji oraz
reguły metadanych nazw pospolitych.

### REF-142 — wspólne identyfikatory rodzajów segmentacji

- [x] Przenieść wspólne nazwy `analysis_source` do
  `pipeline/constants.py` i używać ich w `morph_inventory` oraz
  `morph_stats`.

`morph_stats/constants.py` zawiera `INFL_SOURCES` i `DERIV_ONLY_SOURCES`,
których 11 wartości powtarza się w `morph_inventory/functions.py`, np.
`03d_inflection`, `03d_propagated_compound`, `03c_compound`, `03b_prefix`
i `03b_no_cut`. Wyprowadzić zbiory do klasyfikacji statystyk z tych samych
definicji, których używa producent rekordów. Zachować wszystkie napisy
w wynikowych tabelach i reguły klasyfikacji.

### REF-143 — wspólne reguły escapowania komórek TSV

- [x] Przenieść `ESCAPE` z `pipeline/parsed_sources/constants.py` oraz
  `pipeline/word_extraction.py` do `core/io/constants.py`.

Oba miejsca mają identyczne wyrażenie `re.compile(r'[\x00-\x1f"\\]')`
i korzystają z niego przy kodowaniu komórek. Sprawdzić funkcje `escape`
i `unescape` obu modułów i współdzielić ich implementację w `core/io`,
jeśli zachowuje identyczny format. Uwzględnić tabulatory, znaki sterujące,
cudzysłowy, ukośniki odwrotne i Unicode; sprawdzić zgodność 00b i 00c.

### Granice współdzielenia

Wartości `2`, `3`, `4`, `5`, `200_000` oraz `"|"` powtarzają się także
w niezależnych progach, indeksach i formatach. Zachować osobne definicje
tam, gdzie parametry mają odrębne znaczenie lub mogą się niezależnie
zmieniać. Domyślne moduły próbkowania o wartości 16384 już korzystają
ze wspólnego `SAMPLE_MODULUS` w `core/constants.py`.

## Współdzielenie typów po audycie `types.py` (2026-12-20)

Audyt objął pięć modułów `types.py` z 30 aliasami oraz adnotacje typów
w pozostałych modułach. Definicje współdzielone przez etapy powinny leżeć
w `pipeline/types.py`, a typy wspólne dla czytników i potoku w
`core/types.py`. Wykorzystywać istniejące aliasy, zachowując ich znaczenie
i kierunek zależności pakietów. Uwzględnić importy `TYPE_CHECKING`,
re-eksporty i aktualne ścieżki po wykonaniu REF-95..REF-133.

Weryfikacja każdego zadania — `ruff check`, `ruff format`,
`mypy --strict src tests`, `pytest` oraz zgodność typów, publicznego API
i wyników etapów z tymi sprzed refaktoryzacji. Po wdrożeniu uaktualnić
wiki i zatwierdzić spójne zmiany osobnym commitem.

### REF-144 — usunięcie podwójnego `ParentRel`

- [x] Usunąć lokalny alias `ParentRel` z
  `pipeline/compound_detection/dataclasses.py` i importować alias
  z `pipeline/types.py` pod `TYPE_CHECKING`.

Obie definicje to `tuple[str, str, str]` w kolejności `base_lemma`,
`morpheme`, `affix_type`. Funkcje detekcji złożeń już korzystają z aliasu
wspólnego. Zachować adnotację `WordIndex.parents_02` i kolejność pól.

Wykonano 2026-12-21: lokalny alias `ParentRel` usunięty z
`compound_detection/dataclasses.py`, alias importowany z
`pipeline.types` pod `TYPE_CHECKING` (adnotacja `WordIndex.parents_02`
bez zmian). Weryfikacja: `ruff check --fix`, `ruff format`,
`mypy --strict src tests`, `pytest` (407 testów) — bez błędów.

### REF-145 — konsekwentne wykorzystanie `WrittenTable`

- [x] Zastąpić powtórzoną adnotację `tuple[TableInfo, dict[str, object]]`
  aliasem `WrittenTable` z `pipeline/types.py` w całym
  `pipeline/relation_tables`.

Audyt znalazł 13 pól `WrittenRelationTables` w `data_classes.py` oraz
siedem zwracanych typów funkcji w `functions.py`. Ten sam alias jest już
używany do typowania słowników wynikowych tabel. Usunąć zbędne importy
`TableInfo`, jeżeli po zmianie w danym pliku nie są potrzebne.

### REF-146 — konsekwentne wykorzystanie `Derivations`

- [x] Zastąpić powtórzone adnotacje `dict[Pair, tuple[int, set[DerivMeta]]]`
  istniejącym aliasem `Derivations` z `pipeline/types.py`.

Dziewięć wystąpień jest w `relation_partition/dataclasses.py`,
`relation_partition/functions.py`, `word_relations/functions.py`
i `relation_tables/functions.py`. Uwzględnić także zagnieżdżone adnotacje
typów zwracanych. Zachować strukturę masek źródeł i zbiorów metadanych.

Wykonano 2026-12-21: we wszystkich dziewięciu wystąpieniach (cztery
pliki, także zagnieżdżone adnotacje typów zwracanych) użyto aliasu
`Derivations` z `pipeline/types.py`, importowanego w blokach
`TYPE_CHECKING`. Weryfikacja: `ruff check --fix`, `ruff format`,
`mypy --strict src tests`, `pytest` (407 testów) — bez błędów.

### REF-147 — wspólny typ znormalizowanej relacji leksykalnej

- [x] Wydzielić `RelationKey = tuple[str, str, str]` jako alias `type`
  w `core/types.py` i korzystać z niego w czytnikach oraz pipeline.

Reprezentuje trójkę `word`, `other`, `relation`, m.in. w `Entry.links`,
`readers/lexical/functions.py`, `pipeline/parsed_parquet.py` oraz
`pipeline/types.py` (alias `Key`). Uwspólnić adnotacje i zachować
kompatybilność aliasu `Key`, jeśli jest nadal importowany. Oddzielnie
typować relacje do identyfikatorów znaczeń plWordNet i rozszerzony
`Relation` z `readers/base/entry.py`, zgodnie z ich własną strukturą.

Wykonano 2026-12-21: dodano alias `RelationKey` w `core/types.py`
(obok `Pair` i `Split`); użyto go w `Entry.links` (import czasu
wykonania, bo `get_type_hints(Entry)` go rozwiązuje), w
`readers/lexical/functions.py` (`kaikki_links`, `uw_links`) oraz w
`pipeline/parsed_parquet/reading.py` (`decode_links`). Alias `Key`
w `pipeline/types.py` zachowano jako zgodny alias `RelationKey`
(nadal importowany przez `relations/`, `word_relations/` i testy).
Relacje plWordNet do identyfikatorów znaczeń
(`sense_rels`, `plwn_links`, `plwn_sense_relation`) oraz rozszerzony
`Relation` z `readers/base/entry.py` pozostają oddzielnymi typami
zgodnie z ich strukturą; komentarze wyjaśniają tę różnicę. Inne
struktury trójek stringów o odmiennej semantyce (`ParentRel`, MSD KORBA,
`classify_form_relation`, pola morfologiczne) nie zostały ruszone.
Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
tests`, `pytest` (407 testów) — bez błędów.

### REF-148 — wspólny typ metadanych fleksyjnych rekordu

- [x] Wydzielić alias `Inflection` dla typu
  `tuple[tuple[str, ...], int, str]` w `core/types.py`.

Obecne powtórzenia to `Entry.inflection` w `readers/base/entry.py` oraz
`decode_inflection` wraz z rzutowaniem w `pipeline/parsed_parquet.py`.
Zachować kolejność grupy lematów, maski metadanych i tagu oraz możliwość
wartości `None`. Istniejący `InflMeta` dotyczy innej struktury metadanych
etapu 04 i pozostaje osobnym aliasem. Sprawdzić zgodność schematu Arrow.

### REF-149 — konsekwentne wykorzystanie `Row` i `Splitter`

- [x] Zdefiniować `Splitter` jako `Callable[[Row], Row]` i stosować
  oba aliasy z `pipeline/types.py` w przetwarzaniu wierszy tabel.

`Row = dict[str, str]` powtarza się w adnotacjach `lifted_tables`,
`source_words`, `word_extraction`, `token_rows` i `ccpl_table`. W klasie
`Reshape` z `source_words.py` użyć `Callable[[], Splitter]`. Wartość
`Record.cells` oraz funkcje rozbijania i składania kolumn również opisują
wiersze tabel. Sprawdzić poszczególne użycia `dict[str, str]` i zachować
jawne typy słowników reprezentujących inne mapowania (np. lematy, hasze
lub identyfikatory). Po zmianie sprawdzić pełny przepływ 00b–00c.

Wykonano 2026-12-21: `Splitter = Callable[[Row], Row]` w
`pipeline/types.py`; aliasy `Row`/`Splitter` użyto w `lifted_tables`
(lift, join, spread), `source_words` (reshape, functions),
`word_extraction` (dataclasses), `token_rows` i `ccpl_table` (fill,
fill_row, split_record, build_token). `Reshape.splitter` ma typ
`Callable[[str], Splitter]`, bo fabryka z registry przyjmuje ścieżkę
tabeli. Jawne `dict[str, str]` pozostawiono dla mapowań innych niż
wiersze (lematy, hasze, identyfikatory, cechy, zakresy). Weryfikacja:
`ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`
(407 testów) — bez błędów; przepływu 00b–00c nie uruchamiano (zakaz).

### REF-150 — wspólny alias `RichParser`

- [x] Dodać `type RichParser = Callable[[Iterable[str]], Iterator[RichRecord]]`
  do `readers/base/types.py` obok `Parser` i `RichRecord`.

Przepiąć adnotację zwracaną przez `plain_as_rich` w
`readers/base/functions.py` oraz wartości `RICH_PARSERS` w
`readers/lexical/parsers.py`. Używać aliasu w pozostałych miejscach,
które przyjmują parser o tej samej sygnaturze. Zachować re-eksporty
publicznych typów czytników.

Wykonano 2026-12-21: dodano alias `RichParser` w `readers/base/types.py`
i przepięto nim adnotację zwrotną `plain_as_rich` oraz typ wartości
`RICH_PARSERS`; alias dodano do re-eksportów `readers/base` i
`readers`. Inne adnotacje parserów (`Callable[[Iterable[str]], Iterator[T]]`
w `source_input.py`, `Iterator[Entry]` w `normalized_words`) mają inną
sygnaturę lub znaczenie i zostały bez zmian. Weryfikacja: `ruff check
--fix`, `ruff format`, `mypy --strict src tests`, `pytest` (407 testów)
— bez błędów.

### REF-151 — wspólne typy segmentacji i map podziałów

- [x] Dodać alias `CompoundSplit = tuple[str, str, str]` w
  `pipeline/types.py` dla trójki `before`, `chain`, `after` i użyć go
  w `morph_inventory` oraz `morph_stats`.
- [x] W tym samym module wydzielić alias mapy słów na dwuczłonową
  segmentację dla `compound_detection/functions.py` i `dataclasses.py`.

Uwzględnić typy pól `UpstreamContext.compounds`, funkcje odczytu złożeń
i budowy ich segmentacji. Mapy `pref_splits` i `suf_splits` opisują
te same struktury podziałów słowotwórczych. Zachować kolejność członów.
Identyczne typy występujące w parserze KORBY mają inną semantykę.

Wykonano 2026-12-21: dodano aliasy `CompoundSplit` (trójka
`before`, `chain`, `after`) i `MorphSplits` (mapa słowo → dwuczłonowy
podział) w `pipeline/types.py`; przepięto nimi `UpstreamContext.compounds`
i `load_derivations_compounds_and_masks` w `morph_inventory`,
`_compound_spans`/`WrittenMorphTables.compounds` w `morph_stats`,
funkcję odczytu złożeń w `inflectional_segmentation` oraz `pref_splits`/
`suf_splits` w `compound_detection` (`functions.py` i `dataclasses.py`).
Typy KORBY i pozostałe nietrafione (`words`, `split_separated_inflection`)
zostawiono bez zmian. Weryfikacja: `ruff check --fix`, `ruff format`,
`mypy --strict src tests`, `pytest` (407 testów) — bez błędów.

### REF-152 — konsekwentne wykorzystanie `Pair`

- [x] Korzystać z `Pair` z `core/types.py` w adnotacjach rzeczywiście
  opisujących parę formy i lematu albo słowa i podstawy słowotwórczej.

Audyt znalazł 46 wystąpień `tuple[str, str]` w 13 modułach, także wewnątrz
kolekcji. Sprawdzić szczególnie `inflectional_segmentation` i
`morph_inventory`. Zachować jawne typy lub odrębne aliasy par mających
inne znaczenie, np. nazwy afiksu i rodzaju, identyfikatorów oraz wyników
odczytu. `Pair` z `derivational_segmentation/dataclasses.py` jest klasą
danych o odrębnej strukturze.

### REF-153 — pozostałe aliasy w `pipeline/types.py`

- [x] Przenieść `SenseRelation` z `pipeline/normalized_words/plwn.py`
  do `pipeline/types.py`, zachowując typ `ET.Element` i `Row`.
- [x] Zweryfikować przeniesienie `Extractor` oraz `ArrowList` przewidziane
  odpowiednio w REF-123 i REF-130. Jeżeli nadal są zdefiniowane lokalnie,
  dokończyć zakres tych issue w porozumieniu z ich wykonawcą.

Zachować zależności pod `TYPE_CHECKING`, gdzie są potrzebne wyłącznie
do adnotacji. Zwrócić uwagę na cykle wynikające ze wskazań na `RawSource`,
`WordTable` i typy Arrow. Pozostałe aliasy rozdzielać według ich znaczenia,
np. `Split` reprezentuje pozycje cięć w dwóch słowach, a przedziały
znaków lub zakresy bajtów plików mają własne zastosowania.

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

- [ ] Zaprojektować pakiet źródła `src/polmorfex/source_modules/<id>/`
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

### SRC-11 — `plwordnet` (all-sources)

- [ ] Wydzielić cały kod dotyczący wyłącznie `plwordnet` do pakietu `src/polmorfex/source_modules/plwordnet/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/plwordnet_reader.py` (`PlWordNetReader`)
  - ekstraktor 00b `wordnet`; wpis `Lift` z listami list i polami opcjonalnymi (`record.*`)
  - adapter 00c `src/polmorfex/pipeline/normalized_words/plwn.py` (`plwn`, odtwarzanie znacznika korzenia)
  - eksport XML `.xml.gz` w `src/polmorfex/pipeline/raw_sources/functions.py` (ok. linii 101); kolumny próbki w `sample_words.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): ogólne mechanizmy `Lift` (`lifted_tables`) zostają w rdzeniu; wpis rejestru przechodzi do modułu.
- Testy do przeniesienia lub rozdzielenia: `tests/test_source_words.py`, `tests/test_word_readers.py`, `tests/test_raw_sources.py`, `tests/test_sources.py`.
- Dokumentacja: sekcje plWordNet w `docs/00b-kolumny.md` i `docs/00c-audyt.md`.
- Manifest: `data/sources/lexical/plwordnet/SOURCE.yaml` (grupa `lexical`).
- Źródło jest włączone, więc moduł zostaje na `master`; zadanie nie zmienia wyników etapów.

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `plwordnet` poza rejestracją pakietu; wyniki 00a–04 są identyczne.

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

### SRC-16 — `ban_pl_vulgarisms` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `ban_pl_vulgarisms` do pakietu `src/polmorfex/source_modules/ban_pl_vulgarisms/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/ban_pl_vulgarisms_reader.py` (`BanPlVulgarismsReader`)
  - ekstraktor 00b `native_words(text, table="lines")`, adapter 00c `adapters.vulgar`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/lexical/ban_pl_vulgarisms/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/ban_pl_vulgarisms`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `ban_pl_vulgarisms` poza rejestracją pakietu; branch `source/ban_pl_vulgarisms` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

### SRC-17 — `it_english_borrowings` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `it_english_borrowings` do pakietu `src/polmorfex/source_modules/it_english_borrowings/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/it_english_borrowings_reader.py` (`ItEnglishBorrowingsReader`)
  - ekstraktor 00b `native_words` z kolumnami listowymi (`english`, `polonized`, `polish_equivalent`)
  - adapter 00c `adapters.borrowings`; kolumny próbki w `sample_words.py`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`; licencja `GPL-3.0-only`.
- Manifest: `data/sources/lexical/it_english_borrowings/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/it_english_borrowings`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `it_english_borrowings` poza rejestracją pakietu; branch `source/it_english_borrowings` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

### SRC-18 — `klauze_dog_names` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `klauze_dog_names` do pakietu `src/polmorfex/source_modules/klauze_dog_names/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/lexical/klauze_dog_names_reader.py` (`KlauzeDogNamesReader`)
  - ekstraktor 00b `native_words(derivative, gloss)`, adapter 00c `adapters.dog`; kolumny próbki w `sample_words.py`
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`; licencja `CC-BY-ND-4.0`, bez próbek.
- Manifest: `data/sources/lexical/klauze_dog_names/SOURCE.yaml` (grupa `lexical`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/klauze_dog_names`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `klauze_dog_names` poza rejestracją pakietu; branch `source/klauze_dog_names` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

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

### SRC-20 — `mtg_sociolect_wojcik` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `mtg_sociolect_wojcik` do pakietu `src/polmorfex/source_modules/mtg_sociolect_wojcik/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/mtg_sociolect_wojcik_reader.py` (`MtgSociolectWojcikReader`)
  - ekstraktor 00b `mtg`, adapter 00c `adapters.mtg`
  - eksport tekstu w `src/polmorfex/pipeline/raw_sources/text_export.py` (ok. linii 23)
- Testy do przeniesienia lub rozdzielenia: `tests/test_raw_sources.py`, `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/mtg_sociolect_wojcik/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/mtg_sociolect_wojcik`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `mtg_sociolect_wojcik` poza rejestracją pakietu; branch `source/mtg_sociolect_wojcik` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

### SRC-21 — `ojikm_korpus` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `ojikm_korpus` do pakietu `src/polmorfex/source_modules/ojikm_korpus/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/ojikm_korpus_reader.py` (`OjikmKorpusReader`)
  - ekstraktor 00b `token_words(field="context")`, adapter 00c `adapters.token`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): rodzina `_families/token_corpora/` (zob. `8tags`).
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/ojikm_korpus/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/ojikm_korpus`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `ojikm_korpus` poza rejestracją pakietu; branch `source/ojikm_korpus` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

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

### SRC-23 — `polish_youth_slang_classification` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `polish_youth_slang_classification` do pakietu `src/polmorfex/source_modules/polish_youth_slang_classification/`.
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

### SRC-24 — `psychatog_mtg_slang` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `psychatog_mtg_slang` do pakietu `src/polmorfex/source_modules/psychatog_mtg_slang/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/psychatog_mtg_slang_reader.py` (`PsychatogMtgSlangReader`)
  - ekstraktor 00b `psych`, adapter 00c `adapters.psych`
  - eksport JSON w `src/polmorfex/pipeline/raw_sources/json_export.py` (ok. linii 50 i 60)
- Testy do przeniesienia lub rozdzielenia: `tests/test_raw_sources.py`, `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/psychatog_mtg_slang/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/psychatog_mtg_slang`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `psychatog_mtg_slang` poza rejestracją pakietu; branch `source/psychatog_mtg_slang` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

### SRC-25 — `slangu_pl` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `slangu_pl` do pakietu `src/polmorfex/source_modules/slangu_pl/`.
- Kod do wydzielenia:
  - czytnik `src/polmorfex/readers/texts/slangu_pl_reader.py` (`SlanguPlReader`)
  - ekstraktor 00b `native_words(headword)`, adapter 00c `adapters.slang`; kolumny próbki w `sample_words.py`
- Kod wspólny (zostaje w rdzeniu lub rodzinie): `src/polmorfex/readers/base/slang_dictionary_reader.py` i `adapters.slang` — rodzina `_families/slang_dictionaries/` (zob. `ojikm_slownik`).
- Testy do przeniesienia lub rozdzielenia: `tests/test_word_readers.py`.
- Dokumentacja: sekcja w `docs/00b-kolumny.md`.
- Manifest: `data/sources/texts/slangu_pl/SOURCE.yaml` (grupa `texts`).
- **Źródło jest obecnie wyłączone:** po wydzieleniu moduł, testy, dokumentacja kolumn, wpis rejestru i manifest mają trafić na branch `source/slangu_pl`, a z `master` zostać usunięte (zasady i warunek wstępny w SRC-00).

Kryterium ukończenia — w rdzeniu nie ma kodu ani identyfikatora `slangu_pl` poza rejestracją pakietu; branch `source/slangu_pl` odtwarza źródło bez edycji rdzenia, a `master` go nie zawiera.

### SRC-26 — `zabawa_english_loans` (wyłączone)

- [ ] Wydzielić cały kod dotyczący wyłącznie `zabawa_english_loans` do pakietu `src/polmorfex/source_modules/zabawa_english_loans/`.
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

| Etap | Czas [s] | Udział | Skala | Katalog wyjściowy |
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

| Funkcja | Wywołania | Czas własny [s] | Skumulowany [s] |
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

| Funkcja | Wywołania | Czas własny [s] | Skumulowany [s] |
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
- [x] **AUD-08 — Zastąpić tekstowy format roboczy kolumnowym Parquet.**
  `parsed_sources._encode/_decode` przekształca 14 pól w TSV i JSON dla
  `links` oraz `inflection`. Każdy odczyt tworzy nowe obiekty `Entry`.
  00b kopiuje natywne pola i pochodzenie w kolejnych wierszach. 01/02
  wczytują wszystkie kolumny także wtedy, gdy jest potrzebny ich podzbiór.
  PyArrow jest już zależnością projektu. Wprowadzić jawny schemat Arrow
  z typowanymi listami/strukturami, kodem źródła i metą relacji oraz
  podziałem na źródło/partycję. Próbki TSV generować do ludzkiego przeglądu.
  Porównać rozmiar, zapis i odczyt `scan` tylko wymaganych kolumn;
  zachować Unicode, kolejność i identyczną semantykę. Pilotaż SGJP.
  [Arrow Dataset](https://arrow.apache.org/docs/python/dataset.html).

  **Wdrożenie 2026-12-19:** Stage 00c zapisuje `entries.parquet` z Zstd
  osobno dla każdego źródła. Schemat Arrow obejmuje listę struktur relacji,
  strukturę danych fleksyjnych, kod źródła i pochodzenie rekordu 00a.
  01 i 02 odczytują projekcje kolumn w grupach wierszy. Pełne tabele
  natywne 00b pozostają wejściem normalizacji. Próbki 00c są nadal w TSV,
  a samodzielne etapy mogą odczytać istniejące eksporty 00c w TSV.

  Pilotaż SGJP na 7 458 563 rekordach z tego samego 00b, 1 worker,
  katalog tymczasowy na tmpfs, zastany cache, czas ścienny:

  | Pomiar | TSV | Parquet |
  | --- | ---: | ---: |
  | Rozmiar danych roboczych | 1 374 894 623 B | 90 482 920 B |
  | Normalizacja i zapis 00c | 61,31 s | 75,19 s |
  | Odczyt wszystkich pól `Entry` | 20,96 s | 5,56 s |
  | Odczyt pól dla 01 | pełny odczyt | 4,03 s |
  | Odczyt pól relacji ogólnych 02 | pełny odczyt | 2,89 s |
  | Odczyt pól fleksji 02 | pełny odczyt | 4,11 s |

  Porównano wszystkie rekordy `Entry` w kolejności oraz bajty publicznej
  próbki i jej podsumowania. Na pełnym SGJP wszystkie 76 artefaktów 01–02
  było zgodnych po normalizacji ścieżek w podsumowaniach. Testy golden
  01–04 przeszły z tymi samymi odciskami dla różnych liczb workerów
  i kompresji źródeł.
- [x] **AUD-09 — Zrównoleglić 00a/00b/00c i ograniczyć liczbę przejść.**
  `raw_sources._export` rozdziela pracę po plikach, nie po porcjach dużego
  pliku; `_export_json` odczytuje wszystkie rekordy dla ustalenia schematu
  i ponownie dla eksportu, a niektóre źródła trzeci raz dla akapitów.
  `source_words.export_source_words` sekwencyjnie iteruje po źródłach;
  `_RawSource.records` buduje słownik z nagłówków dla każdego wiersza.
  `parse_sources` jawnie wywołuje `reader_inputs(..., 1)` i tworzy zadanie
  na źródło, dlatego w SGJP jeden proces wykonuje cały eksport.
  Po AUD-01/AUD-08 przetestować porcje/row groups i batche bez konwersji
  do obiektów na każdy wiersz. Kolejność deterministyczna po `(file, row)`.
  Gzip odczytać jednokrotnie, bez obowiązkowych kopii rozpakowanych.

  **Wdrożenie 2026-12-19:** 00a ustala schemat JSON w trakcie zapisu
  rekordów i akapitów. Każdy gzip jest dekompresowany w jednym przebiegu.
  00b przetwarza niezależne źródła w procesach i publikuje podsumowanie
  w kolejności źródeł. 00c przetwarza źródła w procesach, a przy wolnych
  workerach nakłada kodowanie następnej grupy wierszy Arrow na zapis
  poprzedniej. Testy golden porównują przebiegi z 1 i 8 workerami.
  Pojedynczy strumień gzip zachowuje sekwencyjną dekompresję.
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
