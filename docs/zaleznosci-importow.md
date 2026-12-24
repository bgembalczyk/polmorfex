# Zależności importów w pakiecie `polmorfex`

Dokument opisuje aktualny graf zależności importów w `src/polmorfex/`
na dwóch poziomach: pakiety najwyższego poziomu (`core`, `sources`,
`readers`, `pipeline`, `cli`) oraz podpakiety i moduły wewnątrz
`pipeline/`. Służy jako punkt odniesienia dla ustalania dozwolonych
kierunków importów (zadanie REF-179).

Kontrakty warstw weryfikuje `import-linter` (plik `.importlinter`,
hook `lint-imports` w `.pre-commit-config.yaml`, ręcznie:
`uv run lint-imports`); wcześniejszy własny test AST
`tests/test_import_graph.py` (REF-179a) zastąpiono nim w REF-269.
Graf krawędzi można wypisać poleceniem `uv run lint-imports --verbose`
albo biblioteką `grimp`, od której zależy `import-linter`.

Każdą krawędź klasyfikuje się jako:

- `runtime` — import wykonywany w czasie uruchomienia,
- `TC/local` (type_checking/local) — import w bloku
  `TYPE_CHECKING` albo lokalny import wewnątrz funkcji.

Stan odpowiada commitowi `ae733c9` (gałąź `opencode`).

## Aktualny graf importów

### Poziom 1: pakiety najwyższego poziomu

Krawędzie liczone są między pakietami najwyższego poziomu
(bez krawędzi wewnątrz pakietu). Jedynym węzłem spoza listy
pakietów jest moduł `__main__.py`, który importuje `cli`
(runtime: 1; TC/local: 0).

- `cli` importuje:
  - `core` — runtime: 16; TC/local: 0
  - `pipeline` — runtime: 24; TC/local: 0
  - `sources` — runtime: 2; TC/local: 0
- `core` importuje:
  - `sources` — runtime: 7; TC/local: 0
- `pipeline` importuje:
  - `core` — runtime: 461; TC/local: 0
  - `readers` — runtime: 60; TC/local: 0
  - `sources` — runtime: 9; TC/local: 0
- `readers` importuje:
  - `core` — runtime: 16; TC/local: 0
  - `sources` — runtime: 1; TC/local: 0
- `sources` — nie importuje innych pakietów najwyższego
  poziomu.

### Poziom 2: podpakiety i moduły w `pipeline/`

Węzłami są podpakiety (katalogi) oraz pojedyncze moduły bezpośrednio
w `pipeline/` (`benchmark`, `bucket_spill`, `constants`,
`etymology_cleanup`, `form_cleanup`, `form_headers`,
`inflected_cleanup`, `nested_columns`, `sample_words`,
`singleton_lists`, `source_registry`, `typed_segments`, `types`).
Krawędzie liczone są bez importów wewnątrz jednego węzła.

- `base_lemmas` importuje:
  - `constants` — runtime: 1; TC/local: 0
- `benchmark` importuje:
  - `runner` — runtime: 4; TC/local: 0
- `bucket_spill` importuje:
  - `constants` — runtime: 1; TC/local: 0
- `ccpl_table` importuje:
  - `token_rows` — runtime: 1; TC/local: 0
- `compound_detection` importuje:
  - `constants` — runtime: 4; TC/local: 0
- `etymology_cleanup` importuje:
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `form_cleanup` importuje:
  - `singleton_lists` — runtime: 1; TC/local: 0
- `form_headers` importuje:
  - `form_cleanup` — runtime: 2; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `inflected_cleanup` importuje:
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `inflectional_segmentation` importuje:
  - `morph_stats` — runtime: 6; TC/local: 0
  - `typed_segments` — runtime: 3; TC/local: 0
- `manual_segmentations` importuje:
  - `parsed_parquet` — runtime: 3; TC/local: 0
  - `parsed_sources` — runtime: 1; TC/local: 0
- `morph_inventory` importuje:
  - `constants` — runtime: 11; TC/local: 0
  - `manual_segmentations` — runtime: 3; TC/local: 0
  - `morph_stats` — runtime: 9; TC/local: 0
  - `typed_segments` — runtime: 1; TC/local: 0
- `morph_stats` importuje:
  - `constants` — runtime: 11; TC/local: 0
- `parsed_parquet` importuje:
  - `nested_columns` — runtime: 3; TC/local: 0
- `parsed_sources` importuje:
  - `nested_columns` — runtime: 1; TC/local: 0
  - `normalized_words` — runtime: 1; TC/local: 0
  - `parsed_parquet` — runtime: 7; TC/local: 0
  - `word_extraction` — runtime: 2; TC/local: 0
- `polish_wfn` importuje:
  - `relation_partition` — runtime: 1; TC/local: 0
  - `types` — runtime: 1; TC/local: 0
- `raw_sources` importuje:
  - `sample_words` — runtime: 3; TC/local: 0
- `relation_partition` importuje:
  - `constants` — runtime: 4; TC/local: 0
- `relations` importuje:
  - `bucket_spill` — runtime: 7; TC/local: 0
  - `constants` — runtime: 1; TC/local: 0
  - `parsed_parquet` — runtime: 3; TC/local: 0
  - `parsed_sources` — runtime: 1; TC/local: 0
- `run_manifest` importuje:
  - `constants` — runtime: 1; TC/local: 0
- `runner` importuje:
  - `base_lemmas` — runtime: 2; TC/local: 0
  - `compound_detection` — runtime: 2; TC/local: 0
  - `constants` — runtime: 1; TC/local: 0
  - `derivational_segmentation` — runtime: 2; TC/local: 0
  - `inflectional_segmentation` — runtime: 2; TC/local: 0
  - `morph_inventory` — runtime: 2; TC/local: 0
  - `parsed_sources` — runtime: 2; TC/local: 0
  - `raw_sources` — runtime: 2; TC/local: 0
  - `run_manifest` — runtime: 5; TC/local: 0
  - `source_words` — runtime: 2; TC/local: 0
  - `word_relations` — runtime: 2; TC/local: 0
  - `words` — runtime: 2; TC/local: 0
- `sample_words` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
- `singleton_lists` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
  - `lifted_tables` — runtime: 19; TC/local: 0
- `source_registry` importuje:
  - `lifted_tables` — runtime: 2; TC/local: 0
  - `normalized_words` — runtime: 1; TC/local: 0
  - `raw_sources` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 2; TC/local: 0
  - `word_extraction` — runtime: 2; TC/local: 0
- `source_words` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
  - `etymology_cleanup` — runtime: 7; TC/local: 0
  - `form_cleanup` — runtime: 21; TC/local: 0
  - `form_headers` — runtime: 8; TC/local: 0
  - `inflected_cleanup` — runtime: 6; TC/local: 0
  - `lifted_tables` — runtime: 10; TC/local: 0
  - `sample_words` — runtime: 3; TC/local: 0
  - `singleton_lists` — runtime: 54; TC/local: 0
  - `token_rows` — runtime: 2; TC/local: 0
  - `word_extraction` — runtime: 1; TC/local: 0
- `token_rows` importuje:
  - `lifted_tables` — runtime: 1; TC/local: 0
- `typed_segments` importuje:
  - `morph_stats` — runtime: 1; TC/local: 0
- `word_extraction` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
  - `etymology_cleanup` — runtime: 1; TC/local: 0
  - `form_cleanup` — runtime: 5; TC/local: 0
  - `form_headers` — runtime: 1; TC/local: 0
  - `inflected_cleanup` — runtime: 2; TC/local: 0
  - `lifted_tables` — runtime: 4; TC/local: 0
  - `singleton_lists` — runtime: 14; TC/local: 0
  - `token_rows` — runtime: 4; TC/local: 0
  - `types` — runtime: 1; TC/local: 0
- `word_relations` importuje:
  - `bucket_spill` — runtime: 2; TC/local: 0
  - `parsed_parquet` — runtime: 3; TC/local: 0
  - `parsed_sources` — runtime: 2; TC/local: 0
  - `polish_wfn` — runtime: 4; TC/local: 0
  - `relation_partition` — runtime: 3; TC/local: 0
  - `relation_tables` — runtime: 3; TC/local: 0
  - `relations` — runtime: 6; TC/local: 0
- `words` importuje:
  - `bucket_spill` — runtime: 9; TC/local: 0
  - `constants` — runtime: 1; TC/local: 0
  - `parsed_parquet` — runtime: 2; TC/local: 0
  - `parsed_sources` — runtime: 1; TC/local: 0

### Cykle

Na poziomie pakietów najwyższego poziomu cykle importów: brak
(porządek: `cli`/`core`/`readers` -> `sources`/`pipeline` ->
`core` -> `sources`; `pipeline` nie tworzy cyklu z `core` ani
`readers`). Również wewnątrz `pipeline/` nie ma cykli.

## Docelowy schemat warstw i kierunków importów

**PROPOZYCJA** — nieobowiązująca, do akceptacji użytkownika. Sekcja
wyprowadza docelowe kierunki importów z sekcji „Aktualny graf importów"
powyżej oraz z krotki `STAGES` w
`src/polmorfex/pipeline/constants.py`. Odchyłki opisują stan obecny;
ich usunięcie to kolejne kroki zadania REF-179. Obowiązujące reguły
powstaną po akceptacji tej propozycji.

### Pakiety najwyższego poziomu

Kolejność warstw od najwyższej do najniższej; moduł może importować
wyłącznie pakiety z warstw niższych:

1. `cli` — może importować: `core`, `pipeline`, `readers`, `sources`
   (docelowo także `source_modules`).
2. `pipeline` — może importować: `core`, `readers`, `sources` (docelowo
   także `source_modules`); nie importuje `cli`.
3. `readers` — może importować: `core`, `sources`.
4. `core` — nie importuje niczego z `pipeline`, `readers`, `sources`,
   `cli`.
5. `sources` — warstwa najniższa; nie importuje innych pakietów
   najwyższego poziomu.

Odchyłka obecna (poziom 1): `core` importuje `sources` (runtime: 7 —
patrz graf powyżej). Kierunek ten wymaga rozstrzygnięcia w jednym z
dalszych kroków REF-179.

Miejsce na przyszły pakiet `source_modules` (zadanie SRC-00, tu tylko z
nazwy): rezerwacja w warstwie dolnej, obok `sources`; dokładne kierunki
importów potwierdzi SRC-00. Dziś żaden pakiet go nie importuje.

### Pakiety wewnątrz `pipeline/`

Kierunek importów jest zgodny z kolejnością etapów z krotki `STAGES`
(`00a`, `00b`, `00c`, `01`, `02`, `03a`, `03b`, `03c`, `03d`, `04`):
moduły późniejszego etapu mogą importować moduły wcześniejszych etapów;
import z etapu wcześniejszego do późniejszego jest wzbroniony.

Mapowanie etapów na pakiety (zgodne z `STAGE_SPECS` w
`src/polmorfex/pipeline/runner/constants.py`): `00a` -> `raw_sources`,
`00b` -> `source_words`, `00c` -> `parsed_sources`, `01` -> `words`,
`02` -> `word_relations`, `03a` -> `base_lemmas`,
`03b` -> `derivational_segmentation`, `03c` -> `compound_detection`,
`03d` -> `inflectional_segmentation`, `04` -> `morph_inventory`.

Moduły współdzielone (`types`, `constants`, `token_rows`, `ccpl_table`,
`lifted_tables`, `singleton_lists`, `bucket_spill`, `nested_columns`,
`typed_segments`, `morph_stats`, `form_cleanup`, `form_headers`,
`inflected_cleanup`, `etymology_cleanup`, `sample_words`,
`normalized_words`, `word_extraction`, `manual_segmentations`,
`parsed_parquet`, `relation_partition`, `relation_tables`, `polish_wfn`,
`run_manifest`, `relations`, `source_registry`) stanowią warstwę niższą
niż etapy: moduły etapów mogą je importować swobodnie; moduły
współdzielone nie importują modułów etapów. Importy między modułami
współdzielonymi są dozwolone, dopóki nie tworzą cykli (dziś cykli
brak).

Warstwa orkiestracji: `runner` może importować dowolny moduł
`pipeline/`; poza nim (i poza `cli` na poziomie 1) nic go nie
importuje. `benchmark` należy do warstwy orkiestracji i może
importować `runner`.

Odchyłki obecne (wewnątrz `pipeline/`):

- `source_registry` (współdzielony) importuje `raw_sources` (etap
  `00a`) — warstwa współdzielona importuje etap.
- `manual_segmentations` (współdzielony) importuje `parsed_sources`
  (etap `00c`) — warstwa współdzielona importuje etap.

### Warstwy wewnątrz pakietu

Kolejność warstw wewnątrz pojedynczego pakietu od najwyższej do
najniższej; moduł może importować wyłącznie warstwy niższe:

1. `types` / `enums` — czyste typy i wyliczenia.
2. `constants` — stałe.
3. `named_tuples` — nazwane krotki.
4. `dataclasses` — klasy danych.
5. pliki klas z logiką (np. `scan.py`, `span.py`, `reshape.py`,
   parsery typu `ccpl.py`, `wfn.py`).
6. `functions` — funkcje.
7. `registry` — rejestracje i instancje.
8. `__init__` — publiczne API pakietu (importuje dowolne moduły
   pakietu).

Rozstrzygnięcie dla `constants.py` (propozycja):

- `constants.py` wolno importować klasy z innego pakietu tylko z
  warstw niższych (sekcja wyżej) i tylko z warstw danych pakietu
  docelowego: `types`/`enums`, `constants`, `named_tuples`,
  `dataclasses`.
- Instancje klas z logiką (takie, których metody wykonują obliczenia)
  nie należą do `constants.py`, tylko do `registry.py` (albo osobnego
  modułu rejestracji).
- Odchyłka: `ccpl_table/constants.py` tworzy instancję
  `TOKEN_ROWS = TokenRows(...)` klasy z `pipeline/token_rows` (dataclass
  z metodami); docelowo instancja przenosi się do `registry.py`.

## Odchylenia od schematu

Stan na `HEAD` po REF-179c; krawędzie wyliczone wcześniej własnym testem AST
(usuniętym w REF-269). Każde odchylenie ma decyzję: wymaga
refaktoryzacji (propozycja nowego zadania REF) albo jest akceptowalne.

### Odchylenia wymagające refaktoryzacji

- `core.io` (`functions`, `sampled_line_writer`, `table_info`) i
  `core.source_flags.functions` importują `polmorfex.sources` (runtime,
  razem 7 krawędzi): `core` stoi nad `sources`, więc kierunek jest
  odwrócony względem propozycji. Decyzja: wymaga refaktoryzacji
  (proponowane nowe REF: przenieść importowane typy źródeł do `core`
  albo przesunąć `core.io`/`core.source_flags` ponad `sources`).
- `source_registry` importuje `raw_sources` (etap `00a`), a
  `manual_segmentations` i `relations` importują `parsed_sources`
  (etap `00c`): moduł współdzielony importuje etap (po 1 krawędzi
  runtime). Decyzja: wymaga refaktoryzacji (proponowane nowe REF:
  wynieść wspólne typy/stałe do modułu współdzielonego poniżej etapów).
- `ccpl_table/constants.py` tworzy instancję `TOKEN_ROWS = TokenRows(...)`
  klasy z `pipeline/token_rows`. Decyzja: wymaga refaktoryzacji
  (proponowane nowe REF: przenieść instancję do `registry.py` pakietu
  `ccpl_table`).

### Importy wzajemne modułów w obrębie pakietu

Pary modułów z importami w obu kierunkach (jeden kierunek jest zwykle
lokalnym importem w funkcji, `# noqa: PLC0415`):

- `ccpl_table`: `functions` <-> `tokens`;
- `compound_detection`, `inflectional_segmentation`, `morph_inventory`,
  `relation_partition`: `dataclasses` <-> `functions`;
- `manual_segmentations`: `annotation` <-> `functions`;
- `word_extraction`: `dataclasses` <-> `raw_records`;
- `sources`: `dataclasses` <-> `manifest` (oraz lokalne importy
  `dataclasses` -> `download`).

Decyzja: akceptowalne do czasu zadań wydzielających klasy z
`dataclasses.py` (REF-223), które usuwają większość tych par;
pozostałe (`ccpl_table`, `manual_segmentations`) do ponownego
sprawdzenia po REF-223 i ewentualnego osobnego REF.

### Brak odchyleń

- Cykle na poziomie pakietów najwyższego poziomu: brak.
- Importy wsteczne między etapami względem `STAGES`: brak.
- Import `runner`/`benchmark` spoza warstwy orkiestracji: tylko
  `pipeline/__init__.py` re-eksportuje `runner` (akceptowalne).

## Bramka importów

Rekomendacja (tylko rekomendacja, bez zmian w `pyproject.toml` i bez
testu egzekwującego reguły):

- `import-linter` ma gotowe kontrakty `layers` i `forbidden`, konfigurację
  w `pyproject.toml` i jest utrzymywany; trzeba zweryfikować zgodność z
  Pythonem 3.14 i `uv` przed przyjęciem. Nie rozróżnia wygodnie importów
  `TYPE_CHECKING` od runtime (wymaga opcji) i dodaje zależność deweloperską.
- `tach` wymusza granice modułów z `tach.toml`; to nowe narzędzie
  spoza obecnego zestawu hooków, z własnym formatem konfiguracji, więc
  koszt utrzymania jest wyższy przy tej wielkości repozytorium.
- Lekki test AST w `tests/` na bazie `tests/test_import_graph.py` nie
  dodaje zależności, rozróżnia `runtime`/`type_checking`/`local` i
  pozwala wyrazić regułę kolejności etapów z `STAGES` jednym kodem;
  koszt to utrzymanie ok. kilkudziesięciu linii własnego kodu.
- Rekomendacja: zacząć od testu AST (reguły: `core` nie importuje
  wyższych warstw, moduł współdzielony nie importuje etapu, brak cykli
  pakietów), z listą znanych wyjątków z sekcji „Odchylenia”, a do
  `import-linter` wrócić, jeśli reguł przybędzie. Po akceptacji
  schematu przez użytkownika.
- Decyzja z 2026-12-23 (REF-269, audyt A4): zamiast własnego testu
  AST wdrożono `import-linter`; powyższą rekomendację zastąpiono nim.
