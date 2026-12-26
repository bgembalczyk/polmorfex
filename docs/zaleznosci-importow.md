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

Stan z 2026-12-26, po przeniesieniu etapu 00c na gałąź
`stage/00c_normalized_sources`. Liczby to liczby importowanych nazw.

## Aktualny graf importów

### Poziom 1: pakiety najwyższego poziomu

Krawędzie liczone są między pakietami i modułami najwyższego poziomu
(bez krawędzi wewnątrz pakietu).

- `__main__` importuje:
  - `cli` — runtime: 1; TC/local: 0
- `cli` importuje:
  - `constants` — runtime: 1; TC/local: 0
  - `core` — runtime: 3; TC/local: 0
  - `pipeline` — runtime: 2; TC/local: 0
  - `sources` — runtime: 1; TC/local: 0
- `core` importuje:
  - `sources` — runtime: 4; TC/local: 0
- `pipeline` importuje:
  - `core` — runtime: 156; TC/local: 0
  - `readers` — runtime: 1; TC/local: 0
  - `sources` — runtime: 3; TC/local: 0
- `source_modules` importuje:
  - `core` — runtime: 22; TC/local: 0
  - `pipeline` — runtime: 202; TC/local: 1
  - `readers` — runtime: 1; TC/local: 0

### Poziom 2: podpakiety i moduły w `pipeline/`

Węzłami są podpakiety (katalogi) oraz pojedyncze moduły bezpośrednio
w `pipeline/`. Krawędzie liczone są bez importów wewnątrz jednego węzła.

- `derived_rows` importuje:
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `lifted_tables` — runtime: 1; TC/local: 0
  - `source_words` — runtime: 0; TC/local: 1
- `etymology_cleanup` importuje:
  - `constants` — runtime: 2; TC/local: 0
  - `form_cleanup` — runtime: 2; TC/local: 0
- `form_cleanup` importuje:
  - `constants` — runtime: 2; TC/local: 0
  - `sense_coverage` — runtime: 2; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `form_headers` importuje:
  - `form_cleanup` — runtime: 5; TC/local: 0
- `inflected_cleanup` importuje:
  - `form_cleanup` — runtime: 3; TC/local: 0
  - `sense_id` — runtime: 3; TC/local: 0
- `kaikki_deferral` importuje:
  - `etymology_cleanup` — runtime: 2; TC/local: 1
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `kaikki_en_cleanup` — runtime: 8; TC/local: 0
  - `pl_cleanup` — runtime: 3; TC/local: 0
  - `pl_compaction` — runtime: 3; TC/local: 0
  - `related_cleanup` — runtime: 1; TC/local: 0
  - `sense_id` — runtime: 1; TC/local: 1
  - `singleton_lists` — runtime: 0; TC/local: 1
  - `source_words` — runtime: 0; TC/local: 1
- `kaikki_en_cleanup` importuje:
  - `constants` — runtime: 1; TC/local: 0
  - `etymology_cleanup` — runtime: 1; TC/local: 2
  - `form_cleanup` — runtime: 1; TC/local: 1
- `nkjp_cleanup` importuje:
  - `item_deferral` — runtime: 1; TC/local: 0
  - `text_cleanup` — runtime: 1; TC/local: 0
- `obserwatorium_uw_cleanup` importuje:
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `item_deferral` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `pl_cleanup` importuje:
  - `constants` — runtime: 1; TC/local: 0
  - `etymology_cleanup` — runtime: 1; TC/local: 0
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `pl_compaction` — runtime: 1; TC/local: 0
  - `sense_coverage` — runtime: 2; TC/local: 0
  - `text_cleanup` — runtime: 1; TC/local: 0
- `plwordnet_cleanup` importuje:
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `plwordnet_relations` — runtime: 14; TC/local: 0
  - `plwordnet_writer_base` — runtime: 9; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
  - `text_cleanup` — runtime: 1; TC/local: 0
- `plwordnet_writer_base` importuje:
  - `constants` — runtime: 1; TC/local: 0
  - `plwordnet_relations` — runtime: 0; TC/local: 3
  - `singleton_lists` — runtime: 2; TC/local: 0
- `raw_sources` importuje:
  - `sample_words` — runtime: 3; TC/local: 0
  - `source_table_result` — runtime: 1; TC/local: 0
  - `stage_options` — runtime: 1; TC/local: 0
- `related_cleanup` importuje:
  - `constants` — runtime: 1; TC/local: 0
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `pl_cleanup` — runtime: 1; TC/local: 1
  - `sense_coverage` — runtime: 2; TC/local: 0
- `runner` importuje:
  - `constants` — runtime: 4; TC/local: 0
  - `raw_sources` — runtime: 2; TC/local: 0
  - `source_words` — runtime: 2; TC/local: 0
  - `stage_options` — runtime: 1; TC/local: 0
- `sample_words` importuje:
  - `constants` — runtime: 4; TC/local: 0
- `shared_cells` importuje:
  - `constants` — runtime: 1; TC/local: 0
  - `form_cleanup` — runtime: 1; TC/local: 0
- `singleton_lists` importuje:
  - `form_cleanup` — runtime: 0; TC/local: 2
  - `lifted_tables` — runtime: 5; TC/local: 0
- `source_registry` importuje:
  - `constants` — runtime: 2; TC/local: 0
  - `lifted_tables` — runtime: 1; TC/local: 0
  - `raw_sources` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 2; TC/local: 0
- `source_table_result` importuje:
  - `stage_result` — runtime: 1; TC/local: 0
- `source_words` importuje:
  - `ccpl_cleanup` — runtime: 5; TC/local: 2
  - `conditional_defaults` — runtime: 4; TC/local: 0
  - `constants` — runtime: 13; TC/local: 0
  - `derived_rows` — runtime: 9; TC/local: 0
  - `etymology_cleanup` — runtime: 28; TC/local: 1
  - `form_cleanup` — runtime: 41; TC/local: 5
  - `form_headers` — runtime: 12; TC/local: 0
  - `inflected_cleanup` — runtime: 6; TC/local: 1
  - `item_deferral` — runtime: 6; TC/local: 0
  - `kaikki_deferral` — runtime: 19; TC/local: 2
  - `kaikki_en_cleanup` — runtime: 46; TC/local: 0
  - `lifted_tables` — runtime: 11; TC/local: 4
  - `nkjp_cleanup` — runtime: 4; TC/local: 0
  - `obserwatorium_uw_cleanup` — runtime: 12; TC/local: 1
  - `pl_cleanup` — runtime: 22; TC/local: 0
  - `pl_compaction` — runtime: 2; TC/local: 0
  - `plwordnet_cleanup` — runtime: 11; TC/local: 0
  - `plwordnet_relations` — runtime: 1; TC/local: 1
  - `plwordnet_writer_base` — runtime: 2; TC/local: 0
  - `related_cleanup` — runtime: 15; TC/local: 0
  - `sample_words` — runtime: 4; TC/local: 0
  - `sense_id` — runtime: 18; TC/local: 0
  - `shared_cells` — runtime: 4; TC/local: 0
  - `singleton_lists` — runtime: 85; TC/local: 1
  - `source_table_result` — runtime: 1; TC/local: 0
  - `stage_options` — runtime: 1; TC/local: 0
  - `text_cleanup` — runtime: 5; TC/local: 1
  - `token_rows` — runtime: 0; TC/local: 2
  - `unisegments_cleanup` — runtime: 6; TC/local: 0
  - `word_extraction` — runtime: 3; TC/local: 1
- `token_rows` importuje:
  - `constants` — runtime: 4; TC/local: 0
  - `lifted_tables` — runtime: 1; TC/local: 0
- `word_extraction` importuje:
  - `conditional_defaults` — runtime: 2; TC/local: 0
  - `constants` — runtime: 4; TC/local: 0
  - `derived_rows` — runtime: 3; TC/local: 0
  - `etymology_cleanup` — runtime: 4; TC/local: 0
  - `form_cleanup` — runtime: 10; TC/local: 0
  - `form_headers` — runtime: 1; TC/local: 0
  - `inflected_cleanup` — runtime: 3; TC/local: 0
  - `kaikki_en_cleanup` — runtime: 7; TC/local: 0
  - `lifted_tables` — runtime: 5; TC/local: 1
  - `nkjp_cleanup` — runtime: 2; TC/local: 0
  - `obserwatorium_uw_cleanup` — runtime: 3; TC/local: 0
  - `pl_cleanup` — runtime: 2; TC/local: 0
  - `pl_compaction` — runtime: 2; TC/local: 0
  - `plwordnet_cleanup` — runtime: 4; TC/local: 0
  - `related_cleanup` — runtime: 3; TC/local: 0
  - `sense_id` — runtime: 4; TC/local: 0
  - `shared_cells` — runtime: 2; TC/local: 0
  - `singleton_lists` — runtime: 31; TC/local: 0
  - `token_rows` — runtime: 3; TC/local: 0
  - `unisegments_cleanup` — runtime: 2; TC/local: 0

### Cykle

Cykli importów wykonywanych przy uruchomieniu nie ma ani między pakietami
najwyższego poziomu, ani między węzłami `pipeline/`.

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
(`00a`, `00b`):
moduły późniejszego etapu mogą importować moduły wcześniejszych etapów;
import z etapu wcześniejszego do późniejszego jest wzbroniony.

Mapowanie etapów na pakiety (zgodne z `STAGE_SPECS` w
`src/polmorfex/pipeline/runner/constants.py`): `00a` -> `raw_sources`,
`00b` -> `source_words`.

Pozostałe podpakiety i moduły `pipeline/` są współdzielone i stanowią
warstwę niższą niż etapy: moduły etapów mogą je importować swobodnie; moduły
współdzielone nie importują modułów etapów. Importy między modułami
współdzielonymi są dozwolone, dopóki nie tworzą cykli (dziś cykli
brak).

Warstwa orkiestracji: `runner` może importować dowolny moduł
`pipeline/`; poza nim (i poza `cli` na poziomie 1) nic go nie
importuje.

Odchyłki obecne (wewnątrz `pipeline/`):

- `source_registry` (współdzielony) importuje `raw_sources` (etap
  `00a`) — warstwa współdzielona importuje etap.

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
- `source_registry` importuje `raw_sources` (etap `00a`): moduł
  współdzielony importuje etap (1 krawędź runtime). Decyzja: wymaga
  refaktoryzacji (proponowane nowe REF: wynieść wspólne typy/stałe do modułu
  współdzielonego poniżej etapów).
- `ccpl_table/constants.py` tworzy instancję `TOKEN_ROWS = TokenRows(...)`
  klasy z `pipeline/token_rows`. Decyzja: wymaga refaktoryzacji
  (proponowane nowe REF: przenieść instancję do `registry.py` pakietu
  `ccpl_table`).

### Importy wzajemne modułów w obrębie pakietu

Pary modułów z importami w obu kierunkach (jeden kierunek jest zwykle
lokalnym importem w funkcji, `# noqa: PLC0415`):

- `ccpl_table`: `functions` <-> `tokens`;
- `relation_partition`: `dataclasses` <-> `functions`;
- `word_extraction`: `dataclasses` <-> `raw_records`;
- `sources`: `dataclasses` <-> `manifest` (oraz lokalne importy
  `dataclasses` -> `download`).

Decyzja: akceptowalne do czasu zadań wydzielających klasy z
`dataclasses.py` (REF-223), które usuwają większość tych par;
pozostałe (`ccpl_table`) do ponownego
sprawdzenia po REF-223 i ewentualnego osobnego REF.

### Brak odchyleń

- Cykle na poziomie pakietów najwyższego poziomu: brak.
- Importy wsteczne między etapami względem `STAGES`: brak.
- Import `runner` spoza warstwy orkiestracji: tylko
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
