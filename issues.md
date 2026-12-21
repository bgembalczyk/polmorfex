# Otwarte sprawy

## Zadania refaktoryzacyjne dla innego agenta (2026-12-19)

Zadania zlecone przez użytkownika, jeszcze niewykonane. Każde ma analizę
zakresu i ryzyka, żeby wykonawca nie musiał jej powtarzać. Obowiązują
zasady z `AGENTS.md` (`ruff`, `mypy --strict`, hooki bez `--no-verify`,
commit po spójnym etapie, bez `git push`).

### REF-01 — `thinning_hash` do `core/io/functions.py`

- [x] Przenieść `thinning_hash` z
  `src/polmorfex/core/io/sampled_tsv_writer.py` do
  `src/polmorfex/core/io/functions.py`.

Analiza (stan `HEAD` po `37a1075`):

- Jedyne użycie: `SampledTsvWriter` w `sampled_tsv_writer.py` (wywołanie
  w metodzie liczącej klucz wiersza). Testy i inne moduły go nie importują,
  `core/io/__init__.py` go nie eksportuje.
- Brak ryzyka cyklu importów: `sampled_tsv_writer.py` już importuje z
  `functions.py` (`open_tsv`, `source_columns`), a `functions.py` nie
  importuje `sampled_tsv_writer.py`.
- Kroki:
  1. Wkleić funkcję bez zmian treści do `functions.py` i dodać tam
     `import hashlib`.
  2. W `sampled_tsv_writer.py` usunąć funkcję oraz `import hashlib` (po
     przeniesieniu nie ma w nim innych użyć `hashlib`; `heapq` zostaje) i
     dopisać `thinning_hash` do istniejącego importu z
     `polmorfex.core.io.functions`.
  3. Dopisać `thinning_hash` do importu i `__all__` w
     `core/io/__init__.py` (konwencja pakietów: publiczne funkcje są
     re-eksportowane).
  4. Uruchomić `ruff check --fix`, `ruff format`, `mypy --strict`, `pytest`.
- Nie wolno zmienić treści funkcji (`blake2b`, `digest_size=8`,
  `person=b"sample-thin"`, `key.lower()`): od niej zależy, które wiersze
  trafiają do śledzonych w Git `data/stages/**/sample_*.tsv`. Zmiana
  przesunęłaby próbki we wszystkich etapach.
- Weryfikacja: wartości sprzed zmiany to `thinning_hash("abc") ==
  9575687744027292866` (tyle samo dla `"Abc"`) i `thinning_hash("a\tb") ==
  13036235619596055690`. Warto dodać te dwie wartości jako test w
  `tests/test_core.py`, bo dziś nic nie przypina stabilności hasza. Po
  zmianie `git status data/stages` nie powinien pokazywać zmian w próbkach;
  pełny przebieg nie jest potrzebny, bo funkcja jest przenoszona dosłownie.
- Wiki: `agents/wiki/architektura.md` (sekcja „Zasady próbek”) wskazuje
  `sampled_tsv_writer.py` jako miejsce `thinning_hash`; po zmianie
  poprawić odnośnik na `core/io/functions.py` i zatwierdzić osobno przez
  `git -C agents`.

### REF-02 — `core/morphology/types.py` do `core/types.py`

- [x] Przenieść zawartość `src/polmorfex/core/morphology/types.py` (aliasy
  `Pair` i `Split` z komentarzem o pozycjach cięć) do nowego pliku
  `src/polmorfex/core/types.py` i usunąć `core/morphology/types.py`.

Analiza (stan `HEAD` po `075cbff`):

- `src/polmorfex/core/types.py` jeszcze nie istnieje, więc trzeba go
  utworzyć; docstring modułu np. „Type aliases shared by the core
  packages.” Plik nie ma importów, więc nie ma ryzyka cyklu.
- Importy ścieżki `polmorfex.core.morphology.types` są tylko dwa:
  `core/morphology/__init__.py` (re-eksport `Pair`, `Split`) i
  `core/morphology/functions.py` (blok `TYPE_CHECKING`). Obie linie
  zamienić na `polmorfex.core.types`.
- Pozostałe użycia (około 10 plików w `pipeline/`, m.in. `pipeline/types.py`,
  `word_relations`, `relation_partition`, `polish_wfn`,
  `derivational_segmentation`) importują `Pair`/`Split` z
  `polmorfex.core.morphology`. Re-eksport w `core/morphology/__init__.py`
  (z wpisami w `__all__`) zostawić, żeby ich nie ruszać; przepinanie ich na
  `polmorfex.core.types` jest opcjonalne i wykracza poza to zadanie.
- To ta sama zmiana konwencji, co `pipeline/types.py` (commit `1cc89e9`):
  aliasy w jednym pliku na poziomie nadrzędnym. W `core/` na razie tylko
  `morphology` ma `types.py`, więc nie ma innych aliasów do scalenia.
- Uwaga praktyczna: plik o nazwie `types.py` przesłania moduł `types` ze
  standardowej biblioteki, jeśli Python zostanie uruchomiony z katalogiem
  `src/polmorfex/core/` jako bieżącym lub skryptem z tego katalogu (błąd
  `cannot import name 'FunctionType' from 'types'`). Skrypty i `python`
  uruchamiać z korzenia repozytorium albo z `-I`; `uv run pytest` i
  `uv run mypy` działają normalnie.
- Weryfikacja: `ruff check --fix` (kolejność importów), `ruff format`,
  `mypy --strict src tests`, `pytest`. Aliasy nie zmieniają zachowania
  programu, więc przebieg potoku nie jest potrzebny.
- Wiki: w `agents/wiki/architektura.md` (opis pakietu `morphology/`)
  usunąć wpis o `morphology/types.py` i dodać
  [`core/types.py`](../../src/polmorfex/core/types.py) (aliasy `Pair`,
  `Split`) wśród plików `core/`; zatwierdzić osobno przez `git -C agents`.

### REF-03 — `SourceFlag` i `Capability` w `core/source_flags/enums.py`

- [x] Połączyć `src/polmorfex/core/source_flags/source_flag.py`
  (`SourceFlag`) i `src/polmorfex/core/source_flags/capability.py`
  (`Capability`) w jednym pliku
  `src/polmorfex/core/source_flags/enums.py`; usunąć oba stare pliki.

Analiza (stan `HEAD` po `d0be8a4`):

- `enums.py` jeszcze nie istnieje. Oba moduły są samodzielne (importują tylko
  `enum`: `IntEnum` w `source_flag.py`, `StrEnum` w `capability.py`), więc
  połączenie nie grozi cyklem. Nowy plik: docstring modułu, jeden
  `from enum import IntEnum, StrEnum`, potem klasy bez zmian treści (z
  komentarzami przy członkach `Capability` i docstringiem `SourceFlag`
  o tym, dlaczego to `IntEnum`, a nie `IntFlag`). Nazwa `enums` nie koliduje
  z modułem `enum` ze standardowej biblioteki.
- Importy ścieżek starych modułów występują tylko wewnątrz pakietu (poza
  nim nikt ich nie używa, testy importują z `polmorfex.core.source_flags`):
  - `__init__.py`: `capability` (`Capability`) i `source_flag`
    (`SourceFlag`),
  - `constants.py`: oba,
  - `functions.py`: `Capability` (importowany w czasie działania) i
    `SourceFlag` (w bloku `TYPE_CHECKING`),
  - `source_spec.py`: oba.
  Wszystkie zamienić na `polmorfex.core.source_flags.enums`; po
  `ruff check --fix` dwa importy z tego samego modułu w `__init__.py`,
  `constants.py` i `source_spec.py` powinny się scalić w jeden.
- `SourceSpec` (`source_spec.py`) zostaje osobno: to `dataclass`, nie enum,
  i zadanie go nie obejmuje.
- Do zachowania: `SourceFlag` ma zostać zwykłym `IntEnum` (maski są sumowane
  dziesiątki milionów razy jako `int`), a wartości bitów i kolejność członków
  nie mogą się zmienić; od nich zależą kolumny `in_<nazwa>` i maski w
  wynikach.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (m.in. `tests/test_source_registry.py`). To czysta zmiana
  położenia klas, więc przebieg potoku nie jest potrzebny.
- Wiki: w `agents/wiki/architektura.md` (opis pakietu `source_flags/`)
  zastąpić wpisy o `source_flag.py` i `capability.py` jednym o
  `enums.py` (`SourceFlag`, `Capability`); zatwierdzić osobno przez
  `git -C agents`.

### REF-04 — podział `detect_compounds`

- [x] Podzielić `detect_compounds` w
  `src/polmorfex/pipeline/compound_detection/functions.py` na mniejsze
  fragmenty.

Analiza (stan `HEAD` po `4ea9111`):

- Funkcja ma około 100 linii i robi pięć rzeczy po kolei: przygotowuje
  katalog wyjściowy, ładuje dane morfologiczne, buduje dwie konfiguracje
  łańcuchów (`-o-` i pozostałe interfiksy), przegląda posortowane słowa,
  a na końcu zapisuje trzy tabele i `SUMMARY.yaml` oraz składa wynik. Ma
  ponad 20 zmiennych lokalnych; samo przeglądanie słów jest krótkie.
- Najwięcej szumu dają dwa pomocnicze wyniki krotkowe:
  `load_morphology_data` zwraca 9-elementową krotkę, z której
  `detect_compounds` wyrzuca `_pref_splits` i `_known`, a
  `prepare_compound_detection` zwraca 4 ścieżki. Warto je zastąpić
  klasami danych w `compound_detection/dataclasses.py` (np.
  `MorphologyData` i ścieżki wyjściowe), tak jak w etapach 01, 02 i 04
  (commity `1cc89e9`, `706c95a`, `99ad805`).
- Proponowany podział, bez zmiany kolejności operacji:
  1. `scan_words(ordered, masks, index, configs, suf_splits)` — pętla po
     słowach, zwraca listy wierszy `-o-` i pozostałych;
  2. `write_compound_tables(...)` — trzy wywołania `write_tsv_summary`
     (`words`, `compounds_o`, `compounds_other`) ze wspólnym
     `TsvSampling(public_sources, opts.sample_modulus)` budowanym raz;
  3. `compound_summary(...)` — słownik do `SUMMARY.yaml`;
  4. `compound_detection_result(...)` — składanie
     `CompoundDetectionResult`.
  `detect_compounds` zostaje samą sekwencją tych kroków pod
  `@atomic_stage`.
- Drobne powtórzenie do rozważenia: `process_word_for_compounds` dwa razy
  wywołuje `find_filtered_chain` i dwa razy składa wiersz; można to zwinąć
  w jedną pomocniczą funkcję. Nie zmieniać przy tym `find_filtered_chain` ani
  `format_compound_row`.
- Nie zmieniać kolejności zapisu ani zawartości tabel: `words.tsv` jest
  zapisywany przed `compounds_o` i `compounds_other`, a katalog
  `deferred/` powstaje przy zapisie `compounds_other`. Stare pliki
  `compounds.tsv` i `compounds_other.tsv` (poza `deferred/`) są kasowane w
  `prepare_compound_detection` i tak ma zostać.
- Nowe funkcje dopisać do `__init__.py` pakietu (konwencja: publiczne
  funkcje są re-eksportowane i trafiają do `__all__`), nowe klasy danych do
  `compound_detection/dataclasses.py`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_compound_detection.py` obejmuje obie ścieżki).
  Etap 03c trwa poniżej sekundy, więc warto porównać wynik z istniejącym:
  uruchomić `detect_compounds` z `CompoundDetectionOptions(
  derivations_seg_dir=Path("data/stages/03b_segmentations"),
  word_relations_dir=Path("data/stages/02_word_relations"),
  output_dir=<nowy katalog poza repozytorium>)` i porównać pliki z
  `data/stages/03c_words/` przez `cmp`. Wszystkie tabele i próbki mają być
  identyczne; może się różnić tylko `SUMMARY.yaml` (ścieżki i wpis
  `pipeline_sources` dopisywany przez runner) oraz brakować
  `RUN_MANIFEST.yaml`.
- Wiki: dopisać nowy podział do opisu `compound_detection/` w
  `agents/wiki/architektura.md` i zatwierdzić osobno przez
  `git -C agents`.

### REF-05 — `compound_detection/__init__.py` bez importów spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/compound_detection/__init__.py`
  importy (i odpowiadające im wpisy w `__all__`) pochodzące spoza
  `src/polmorfex/pipeline/compound_detection/`.

Wykonano 2026-12-19: w `src/polmorfex/pipeline/__init__.py` import `Chain`
przepięty na `polmorfex.pipeline.types` (publiczne API `polmorfex.pipeline`
bez zmian), następnie usunięto z pakietu `compound_detection` re-eksporty
`COMPOUND_COLUMNS`, `PREFIX_SUFFIX_TABLE`, `PREFIX_TABLE`, `SUFFIX_TABLE`,
`Chain`, `ParentRel`. Weryfikacja: `ruff check --fix`, `ruff format`,
`mypy --strict src tests`, `pytest` (237 passed) oraz import pakietu
`polmorfex.pipeline` — wszystko przechodzi; `runner.py` i testy nie
importowały re-eksportów.

Analiza (stan `HEAD` po `315fe6e`):

- Importów spoza pakietu jest dwa bloki:
  - `from polmorfex.pipeline.constants import COMPOUND_COLUMNS,
    PREFIX_SUFFIX_TABLE, PREFIX_TABLE, SUFFIX_TABLE`,
  - `from polmorfex.pipeline.types import Chain, ParentRel`.
  Do usunięcia razem z sześcioma nazwami w `__all__` (`COMPOUND_COLUMNS`,
  `PREFIX_SUFFIX_TABLE`, `PREFIX_TABLE`, `SUFFIX_TABLE`, `Chain`,
  `ParentRel`). Importy wewnątrz pakietu (`dataclasses`, `functions`)
  zostają.
- Jedyny zewnętrzny użytkownik tych re-eksportów to
  `src/polmorfex/pipeline/__init__.py`, który importuje `Chain` z
  `polmorfex.pipeline.compound_detection` (i ma go w swoim `__all__`).
  Trzeba to przepiąć na `from polmorfex.pipeline.types import Chain`;
  publiczne API `polmorfex.pipeline.Chain` ma zostać bez zmian. Pozostałych
  pięciu nazw nikt spoza pakietu nie importuje z `compound_detection`
  (`runner.py` i `tests/test_compound_detection.py` biorą tylko
  `CompoundDetectionOptions`, `CompoundDetectionResult`,
  `detect_compounds`, `find_compound_chain`). `functions.py` pakietu
  importuje stałe i aliasy bezpośrednio z `polmorfex.pipeline.constants` i
  `polmorfex.pipeline.types`, więc nic w nim się nie zmienia.
- Kolejność kroków: najpierw zmienić import w `pipeline/__init__.py`, potem
  usunąć re-eksporty (odwrotnie przejściowo psuje import pakietu
  `polmorfex.pipeline`). Sprawdzić `grep -rn "compound_detection import"`
  w `src` i `tests`, czy nikt inny nie czyta tych nazw z pakietu.
- Zakres do rozważenia (poza tym zadaniem): ten sam wzorzec, czyli
  re-eksport z `polmorfex.pipeline.types`, `polmorfex.pipeline.constants`
  lub `core`, mają `__init__.py` pakietów `inflectional_segmentation`,
  `manual_segmentations`, `morph_inventory`, `morph_stats`, `polish_wfn`,
  `relation_partition`, `relations`, `word_relations` i `words`. Część z
  nich powstała przy scalaniu aliasów w commicie `1cc89e9`. Czy zrobić to
  samo tam, ustalić z zamawiającym; `tests/test_words.py` importuje `Facts`
  z `polmorfex.pipeline.words`, więc przy `words` potrzebna będzie
  poprawka testu.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest`; do tego `uv run python -c "import polmorfex.pipeline"`, bo
  przeoczony import zewnętrzny wyjdzie dopiero przy imporcie pakietu.
  Zmiana nie dotyka zachowania potoku, więc przebieg nie jest potrzebny.
- Wiki: sprawdzić w `agents/wiki/architektura.md`, czy opis
  `compound_detection/` nie wymienia re-eksportowanych nazw; zatwierdzić
  osobno przez `git -C agents`.

### REF-06 — podział `segment_derivations`

- [x] Podzielić `segment_derivations` w
  `src/polmorfex/pipeline/derivational_segmentation/functions.py` na
  prostsze elementy.

Analiza (stan `HEAD` po `1140d00`):

- Commit `2c26e62` już wydzielił z tej funkcji `write_deferred_tables`,
  `write_morph_tables`, `write_interfix_table`, `sort_words` i
  `collect_cuts`. Zostało jednak około 120 linii: otwarcie czterech
  writerów w jednym `ExitStack`, zebranie cięć, posortowanie słów, trzy
  wywołania zapisu, słownik `SUMMARY.yaml` (z zagnieżdżonymi słownikami i
  `**morph_summaries`) oraz składanie `DerivationalSegmentationResult`.
  Ponad 20 zmiennych lokalnych, a dwukrotnie liczone są te same wartości
  (`dict(sorted(sorted_out.ambiguous_reasons.items()))`,
  `len(sorted_out.several)`, `len(sorted_out.uncut)`).
- Proponowany podział, bez zmiany kolejności operacji:
  1. `open_segmentation_tables(stack, out, public_sources)` — tworzy
     writery `prefix`/`suffix`/`prefix_suffix` oraz `alternations`
     (zwraca słownik tabel i writer alternacji);
  2. `segmentation_summary(...)` — buduje słownik do `SUMMARY.yaml`;
  3. `segmentation_result(...)` — składa
     `DerivationalSegmentationResult`;
  4. `segment_derivations` zostaje sekwencją: przygotowanie wyjścia,
     `with ExitStack()` (otwarcie, `collect_cuts`, `sort_words`), zapisy
     tabel, summary, wynik.
- Sama `collect_cuts` (ok. 55 linii, dwie zagnieżdżone pętle) też jest
  kandydatem: pętla `for pairs in sources: for pair in pairs` ma gałąź
  zapisu alternacji, którą można wydzielić jako
  `write_alternation(alternations, pair, reason, modulus)`, a
  inicjalizację `CutSets(...)` z ośmioma argumentami zastąpić
  `field(default_factory=...)` w klasie `CutSets` albo małą fabryką.
  Zakres: zadanie dotyczy `segment_derivations`; `collect_cuts` ruszyć
  tylko wtedy, gdy sama zmiana tego wymaga.
- Wartości krotkowe (`write_deferred_tables` zwraca 4 podsumowania, a
  `segment_derivations` rozpakowuje je w nawiasie) warto zastąpić klasą
  danych w `derivational_segmentation/dataclasses.py`, jak w REF-04.
- Ważne przy przenoszeniu: `SampledTsvWriter.summary(out)` i `.rows` są
  wywoływane po zamknięciu `ExitStack`, więc podsumowania i liczniki
  budować dopiero po wyjściu z bloku `with`. Nie zmieniać kolejności
  zapisu tabel (prefiks/sufiks/prefiks+sufiks, potem deferred, tabele
  morfów, interfiksy) ani kluczy `SUMMARY.yaml`.
- Nowe funkcje i klasy dopisać do `__init__.py` pakietu (konwencja:
  publiczne API jest re-eksportowane).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_derivational_segmentation.py`). Etap 03b trwa
  ułamek sekundy, więc porównać wynik z istniejącym: uruchomić
  `segment_derivations` z `DerivationalSegmentationOptions(
  word_relations_dir=Path("data/stages/02_word_relations"),
  output_dir=<nowy katalog poza repozytorium>)` i porównać pliki z
  `data/stages/03b_segmentations/` przez `cmp` (tabele, próbki, katalogi
  `deferred/` i `linguistic/` mają być identyczne; może się różnić tylko
  `SUMMARY.yaml` — ścieżki i `pipeline_sources` z runnera — oraz brakować
  `RUN_MANIFEST.yaml`). Skrypt z wieloma procesami musi mieć osłonę
  `if __name__ == "__main__":`.
- Wiki: dopisać podział do opisu `derivational_segmentation/` w
  `agents/wiki/architektura.md` i zatwierdzić osobno przez
  `git -C agents`.

### REF-07 — podział `segment_inflections`

- [x] Podzielić `segment_inflections` w
  `src/polmorfex/pipeline/inflectional_segmentation/functions.py` na
  prostsze elementy.

Wykonano 2026-12-19: `segment_inflections` pozostaje sekwencją pod
`@atomic_stage`, a pięć faz wydzielono do nowych funkcji:
`load_inflection_inputs` (z dataclass `InflectionInputs` w
`dataclasses.py`), `build_contexts` (para kontekstów plus `prefixes` i
klityki do summary; dla nazw własnych użyta fabryka
`ProcessingContext.for_proper_names`), `process_all` (trzy pętle),
`write_count_tables` (pętla po czterech tabelach zliczeń) oraz
`inflection_summary`/`inflection_result`. Kolejność operacji, współdzielone
`tables`/`counters` i wywołanie `.summary(out)` po wyjściu z `ExitStack`
bez zmian; `process_pair` i reguły segmentacji nietknięte. Nowe nazwy
dopisano do re-eksportów i `__all__` w `__init__.py` pakietu.
`inflection_summary` ma celowany `# noqa: PLR0913` (10 parametrów;
precedens: `merge_polish_wfn`). Weryfikacja: `ruff check --fix`,
`ruff format`, `mypy --strict src tests`, `pytest` (237 passed) — wszystko
przechodzi. Porównania wyniku z `data/stages/03d_inflections/` nie można
być wykonać w tym checkoutcie: pełne wejście etapu 02 (`inflections.tsv`
itd.) nie istnieje lokalnie (tylko pliki `sample_*`), więc ten krok
pominięto.

Analiza (stan `HEAD` po `4bbe8e1`):

- Funkcja ma ponad 200 linii (od `segment_inflections` do końca pliku) i
  jest najdłuższą w etapach 03. Commit `2c26e62` wydzielił z niej
  `open_tables`, `process_pair`, `record_segmentation`,
  `process_uninflected_identities`, `group_paradigms` i `description`, ale
  zostało w niej pięć niezależnych faz:
  1. wczytanie wejść etapu 02 (`load_tagged_pairs` ×2, `group_paradigms` ×2,
     `load_active_deriv_words`, `load_identity_pos`, `read_source_masks`)
     i zbudowanie par cytatowych `citation_pairs` oraz
     `proper_citation_pairs`;
  2. wyliczenie danych pochodnych: `prefixes`, `verb_buckets`, klityki,
     `stems_by_lemma`, `proper_stems`, `adj_by_stem`, `base_cuts`;
  3. przetwarzanie: dwa konteksty `ProcessingContext` (zwykły i dla nazw
     własnych, z pustymi `prefixes`/klitykami/`base_cuts`), dwie pętle
     `process_pair` i `process_uninflected_identities`, wszystko w jednym
     `ExitStack` z tabelami;
  4. zapis tabel zliczeń: cztery prawie identyczne wywołania
     `write_count_table` (`prefixes`, `clitics`, `endings`, `stems`) z tym
     samym `TsvSampling(public_sources, opts.uninflected_sample_modulus)`
     oraz `removed/urls.tsv`;
  5. słownik `SUMMARY.yaml` (ok. 70 linii) i składanie
     `InflectionalSegmentationResult` (ok. 30 pól).
  Łącznie ponad 40 zmiennych lokalnych.
- Proponowany podział (każdy krok to osobna funkcja, `segment_inflections`
  zostaje sekwencją wywołań pod `@atomic_stage`):
  1. `load_inflection_inputs(opts)` zwracające klasę danych (np.
     `InflectionInputs`: `pairs`, `tags_by_pair`, `proper_pairs`,
     `paradigms`, `proper_paradigms`, `active_words`, `identity_pos`,
     `identity_sources`, `citation_pairs`, `proper_citation_pairs`) w
     `inflectional_segmentation/dataclasses.py`;
  2. `build_contexts(inputs, opts, tables, counters)` zwracające parę
     `ProcessingContext` (zwykły i dla nazw własnych) razem z danymi, które
     trafiają do summary (`prefixes`, klityki);
  3. `process_all(inputs, ctx, proper_ctx)` — trzy pętle przetwarzania;
  4. `write_count_tables(out, counters, public_sources, opts)` — pętla po
     czterech tabelach zliczeń zamiast czterech kopii wywołania
     (kolejność: `prefixes`, `clitics`, `endings`, `stems`; nazwy plików
     `PREFIXES_FILENAME`, `clitics.tsv`, `endings.tsv`, `STEMS_FILENAME`);
  5. `inflection_summary(...)` i `inflection_result(...)` — odpowiednio
     słownik do `SUMMARY.yaml` i wynik.
- Uwaga na kolejność i zakres `ExitStack`: zapisy `.summary(out)` i `.rows`
  tabel wolno wołać dopiero po wyjściu z bloku `with` (writery są wtedy
  zamknięte), a `write_count_table` ma być wywołane po przetworzeniu
  wszystkich par (liczniki są kompletne dopiero wtedy). Nie zmieniać
  kolejności: najpierw zwykłe pary i cytaty, potem nazwy własne, na końcu
  `process_uninflected_identities` (używa `ctx` zwykłego, nie
  `proper_ctx`); zmiana kolejności zmieniłaby np. kolejność wierszy w
  `propagated`.
- Współdzielone obiekty: `tables` i `counters` mają być jednymi
  instancjami dla obu kontekstów (teraz tak jest); nie kopiować.
- Zakres opcjonalny: `ProcessingContext` ma dziewięć pól, a dla nazw
  własnych sześć jest pustych; można dodać fabrykę
  `ProcessingContext.for_proper_names(...)`. Nie zmieniać przy tym
  `process_pair` ani reguł segmentacji.
- Nowe funkcje i klasy dopisać do `__init__.py` pakietu (konwencja:
  publiczne API jest re-eksportowane i trafia do `__all__`).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_inflectional_segmentation.py`). Etap 03d trwa
  ok. 30 s, więc warto porównać wynik z istniejącym: uruchomić
  `segment_inflections` z `InflectionalSegmentationOptions(
  word_relations_dir=Path("data/stages/02_word_relations"),
  derivations_seg_dir=Path("data/stages/03b_segmentations"),
  compounds_dir=Path("data/stages/03c_words"),
  output_dir=<nowy katalog poza repozytorium>)` i porównać pliki z
  `data/stages/03d_inflections/` przez `cmp` (tabele, próbki, `deferred/`,
  `linguistic/`, `removed/` mają być identyczne; może się różnić tylko
  `SUMMARY.yaml` — ścieżki i `pipeline_sources` z runnera — oraz brakować
  `RUN_MANIFEST.yaml`). Skrypt z wieloma procesami musi mieć osłonę
  `if __name__ == "__main__":`. Przy `cmp` pamiętać, że nowy katalog
  tymczasowy leży na tmpfs (pamięć); po porównaniu go usunąć.
- Wiki: dopisać podział do opisu `inflectional_segmentation/` w
  `agents/wiki/architektura.md` i zatwierdzić osobno przez
  `git -C agents`.

### REF-08 — `inflectional_segmentation/__init__.py` bez importów spoza pakietu

- [x] Usunąć z
  `src/polmorfex/pipeline/inflectional_segmentation/__init__.py` importy
  (i odpowiadające im wpisy w `__all__`) pochodzące spoza
  `src/polmorfex/pipeline/inflectional_segmentation/`.

Analiza (stan `HEAD` po `2bfa494`):

- Jedyny import spoza pakietu to
  `from polmorfex.pipeline.types import SlotKey, VerbBuckets` (dodany w
  commicie `2c26e62`, który przeniósł aliasy do `pipeline/types.py`). Do
  usunięcia razem z wpisami `"SlotKey"` i `"VerbBuckets"` w `__all__`.
  Pozostałe importy (`constants`, `dataclasses`, `functions` pakietu)
  zostają.
- Nikt nie czyta tych dwóch nazw z pakietu: `grep` po `src` i `tests` nie
  znajduje użyć `SlotKey` ani `VerbBuckets` poza definicją w
  `pipeline/types.py`, własnymi importami `functions.py` i
  `dataclasses.py` (oba biorą je bezpośrednio z `polmorfex.pipeline.types`)
  oraz tym `__init__.py`. Zewnętrzni użytkownicy pakietu
  (`pipeline/__init__.py`, `runner.py`, `tests/test_inflectional_segmentation.py`)
  importują tylko `InflectionalSegmentationOptions`,
  `InflectionalSegmentationResult` i `segment_inflections`. Dlatego, w
  odróżnieniu od REF-05, nie trzeba niczego przepinać.
- Wystarczy: usunąć blok importu i dwa wpisy `__all__`, potem
  `ruff check --fix` (RUF022 pilnuje porządku `__all__`).
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest`, oraz `uv run python -c "import polmorfex.pipeline"`. Zmiana nie
  dotyka zachowania potoku, więc przebieg nie jest potrzebny.
- Zakres: REF-05 i REF-08 to ten sam wzorzec w dwóch pakietach; wykonawca
  może zrobić oba w jednym commicie. Pozostałe pakiety z podobnymi
  re-eksportami wymienia REF-05.
- Wiki: sprawdzić w `agents/wiki/architektura.md`, czy opis
  `inflectional_segmentation/` nie wymienia `SlotKey` i `VerbBuckets` jako
  eksportów pakietu; zatwierdzić osobno przez `git -C agents`.

### REF-09 — `morph_inventory/__init__.py` bez importów spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/morph_inventory/__init__.py`
  importy (i odpowiadające im wpisy w `__all__`) pochodzące spoza
  `src/polmorfex/pipeline/morph_inventory/`.

Wykonano 2026-12-19: usunięto z pakietu `morph_inventory` re-eksporty
`IdentityMeta` i `InflMeta` (import z `polmorfex.pipeline.types` oraz wpisy
w `__all__`). Nikt nie importował ich z pakietu, więc niczego nie
przepinano. Weryfikacja: `ruff check --fix`, `ruff format`,
`mypy --strict src tests`, `pytest` (237 passed) oraz import pakietu
`polmorfex.pipeline` — wszystko przechodzi.

Analiza (stan `HEAD` po `d08677c`):

- Jedyny import spoza pakietu to
  `from polmorfex.pipeline.types import IdentityMeta, InflMeta` (dodany
  przy scalaniu aliasów w commicie `1cc89e9`). Do usunięcia razem z
  wpisami `"IdentityMeta"` i `"InflMeta"` w `__all__`. Importy z
  `constants`, `dataclasses` i `functions` pakietu zostają.
- Nikt nie czyta tych nazw z pakietu: poza `pipeline/types.py` występują
  tylko w `morph_inventory/constants.py`, `functions.py` i
  `dataclasses.py`, które importują je bezpośrednio z
  `polmorfex.pipeline.types`. Zewnętrzni użytkownicy pakietu
  (`pipeline/__init__.py`, `runner.py`, testy) biorą tylko
  `MorphInventoryOptions`, `MorphInventoryResult` i
  `build_morph_inventory` (testy dodatkowo `setup_fixture_stages` z
  `tests/test_morph_inventory.py`, co nie dotyczy pakietu). Nie trzeba
  niczego przepinać.
- Wystarczy usunąć blok importu i dwa wpisy `__all__`, potem
  `ruff check --fix` (RUF022 pilnuje porządku `__all__`).
- Poza zakresem: moduły pakietu (`dataclasses.py`, `functions.py`) nadal
  importują z innych pakietów (`morph_stats`, `manual_segmentations`,
  `core`); to normalne importy implementacji, nie re-eksporty w
  `__init__.py`, więc zadanie ich nie obejmuje.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (`tests/test_morph_inventory.py`), oraz
  `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku, więc przebieg nie jest potrzebny.
- Zakres: ten sam wzorzec co REF-05 i REF-08; wykonawca może zrobić wszystkie
  trzy w jednym commicie. Pozostałe pakiety z podobnymi re-eksportami
  wymienia REF-05.
- Wiki: sprawdzić w `agents/wiki/architektura.md`, czy opis
  `morph_inventory/` nie wymienia `IdentityMeta` i `InflMeta` jako
  eksportów pakietu; zatwierdzić osobno przez `git -C agents`.

### REF-10 — `morph_stats/__init__.py` bez importu spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/morph_stats/__init__.py` import
  (i odpowiadający mu wpis w `__all__`) pochodzący spoza
  `src/polmorfex/pipeline/morph_stats/`.

Wykonano 2026-12-19: usunięto z pakietu `morph_stats` re-eksport
`ExampleKey` (import z `polmorfex.pipeline.types` oraz wpis w `__all__`).
Nikt nie importował go z pakietu, więc niczego nie przepinano.
Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
`pytest` (237 passed) oraz import pakietu `polmorfex.pipeline` — wszystko
przechodzi.

Analiza (stan `HEAD` po `f6de5b3`):

- Jedyny import spoza pakietu to
  `from polmorfex.pipeline.types import ExampleKey` (dodany przy scalaniu
  aliasów w commicie `1cc89e9`). Do usunięcia razem z wpisem
  `"ExampleKey"` w `__all__`. Pozostałe importy (`constants`, `counters`,
  `dataclasses`, `functions`, `morph_collector`, `morph_recorder`,
  `morph_table_writer`) są z pakietu i zostają.
- Nikt nie czyta `ExampleKey` z pakietu: poza definicją w
  `pipeline/types.py` występuje tylko w `morph_stats/counters.py` i
  `morph_stats/dataclasses.py`, które importują go bezpośrednio z
  `polmorfex.pipeline.types`. Jedyny zewnętrzny użytkownik pakietu to
  `morph_inventory` (`dataclasses.py` w bloku `TYPE_CHECKING` i
  `functions.py`), który bierze `DerivationalSplits`, `DerivPosIndex`,
  `MorphCollector`, `MorphPiece`, `TypedSpan`, `WordRecord`,
  `build_lemma_spans` i `clip_spans`, czyli nazwy własne pakietu. Nie
  trzeba niczego przepinać.
- Wystarczy usunąć wiersz importu i wpis `__all__`, potem
  `ruff check --fix`.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest`, oraz `uv run python -c "import polmorfex.pipeline"`. Zmiana nie
  dotyka zachowania potoku, więc przebieg nie jest potrzebny.
- Zakres: ten sam wzorzec co REF-05, REF-08 i REF-09; wykonawca może zrobić
  je razem w jednym commicie. Pozostałe pakiety z takimi re-eksportami
  wymienia REF-05.
- Wiki: sprawdzić w `agents/wiki/architektura.md`, czy opis `morph_stats/`
  nie wymienia `ExampleKey` jako eksportu pakietu; zatwierdzić osobno przez
  `git -C agents`.

### REF-11 — `relations/__init__.py` bez importu spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/relations/__init__.py` import
  (i odpowiadające mu wpisy w `__all__`) pochodzący spoza
  `src/polmorfex/pipeline/relations/`.

Wykonano 2026-12-19: usunięto z pakietu `relations` re-eksporty `Key` i
`Outside` (import z `polmorfex.pipeline.types` oraz wpisy w `__all__`).
Nikt nie importował ich z pakietu, więc niczego nie przepinano. W
`agents/wiki/architektura.md` nie ma opisu wymieniającego `Key`/`Outside`
jako eksporty pakietu `relations/` — wiki bez zmian. Weryfikacja:
`ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`
(237 passed) oraz import pakietu `polmorfex.pipeline` — wszystko
przechodzi.

Analiza (stan `HEAD` po `4bb24fd`):

- Jedyny import spoza pakietu to
  `from polmorfex.pipeline.types import Key, Outside` (dodany przy
  scalaniu aliasów w commicie `1cc89e9`). Do usunięcia razem z wpisami
  `"Key"` i `"Outside"` w `__all__`. Importy z `constants`, `functions` i
  `relations` pakietu zostają.
- Nikt nie czyta `Key` ani `Outside` z pakietu: poza definicjami w
  `pipeline/types.py` występują tylko w `relations/functions.py` i
  `relations/relations.py`, które importują je bezpośrednio z
  `polmorfex.pipeline.types`. Zewnętrzni użytkownicy pakietu
  (`word_relations/functions.py`, `relation_tables/functions.py`,
  `tests/test_canonical_word.py`) biorą `build_relations`,
  `write_outside_log`, `Relations` i `entry_relations`, czyli nazwy własne
  pakietu. Nie trzeba niczego przepinać.
- Wystarczy usunąć wiersz importu i dwa wpisy `__all__`, potem
  `ruff check --fix`.
- Uwaga na nazwę: pakiet `relations` zawiera moduł `relations.py` z klasą
  `Relations`; to osobna sprawa i zadanie jej nie obejmuje.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (m.in. `tests/test_canonical_word.py` i
  `tests/test_base_lemmas_and_relations.py`), oraz
  `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku, więc przebieg nie jest potrzebny.
- Zakres: ten sam wzorzec co REF-05, REF-08, REF-09 i REF-10; wykonawca
  może zrobić je razem w jednym commicie. Pozostałe pakiety z takimi
  re-eksportami wymienia REF-05.
- Wiki: sprawdzić w `agents/wiki/architektura.md`, czy opis `relations/`
  nie wymienia `Key` i `Outside` jako eksportów pakietu; zatwierdzić
  osobno przez `git -C agents`.

### REF-12 — `word_relations/__init__.py` bez importu spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/word_relations/__init__.py` import
  (i odpowiadający mu wpis w `__all__`) pochodzący spoza
  `src/polmorfex/pipeline/word_relations/`.

Wykonano 2026-12-19: usunięto z pakietu `word_relations` re-eksport
`WorkerOutput` (import z `polmorfex.pipeline.types` oraz wpis w `__all__`).
Nikt nie importował go z pakietu, więc niczego nie przepinano. W
`agents/wiki/architektura.md` nie ma opisu wymieniającego `WorkerOutput`
jako eksport pakietu `word_relations/` — wiki bez zmian. Weryfikacja:
`ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`
(237 passed) oraz import pakietu `polmorfex.pipeline` — wszystko
przechodzi.

Analiza (stan `HEAD` po `43148c5`):

- Jedyny import spoza pakietu to
  `from polmorfex.pipeline.types import WorkerOutput` (dodany przy
  scalaniu aliasów w commicie `1cc89e9`, stoi na początku listy importów).
  Do usunięcia razem z wpisem `"WorkerOutput"` w `__all__`. Importy z
  `constants`, `dataclasses` i `functions` pakietu zostają.
- Nikt nie czyta `WorkerOutput` z pakietu: poza definicją w
  `pipeline/types.py` występuje tylko w `word_relations/functions.py`
  (blok `TYPE_CHECKING` i adnotacja wyniku `collect_pairs`), który importuje
  go bezpośrednio z `polmorfex.pipeline.types`. Zewnętrzni użytkownicy
  pakietu (`pipeline/__init__.py`, `runner.py`, `relations/functions.py`,
  `relation_tables/functions.py`, `tests/test_relations.py`,
  `tests/test_canonical_word.py`) importują nazwy własne pakietu
  (`WordRelationsOptions`, `WordRelationsResult`, `build_word_relations`,
  `WORKER_STATE`, `collect_pairs` itd.). Nie trzeba niczego przepinać.
- Wystarczy usunąć wiersz importu i wpis `__all__`, potem
  `ruff check --fix`.
- Poza zakresem: `word_relations/dataclasses.py` importuje z `polmorfex.core`
  (`Pair`, `canonical_word`), a `functions.py` z `readers` i innych pakietów.
  To zwykłe importy implementacji, nie re-eksporty w `__init__.py`, więc
  zadanie ich nie obejmuje.
- Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
  `pytest` (m.in. `tests/test_relations.py` i
  `tests/test_canonical_word.py`), oraz
  `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku, więc przebieg nie jest potrzebny.
- Zakres: ten sam wzorzec co REF-05, REF-08, REF-09, REF-10 i REF-11;
  wykonawca może zrobić je razem w jednym commicie. Pozostałe pakiety z
  takimi re-eksportami wymienia REF-05.
- Wiki: sprawdzić w `agents/wiki/architektura.md`, czy opis
  `word_relations/` nie wymienia `WorkerOutput` jako eksportu pakietu;
  zatwierdzić osobno przez `git -C agents`.

### REF-13 — `words/__init__.py` bez importu spoza pakietu

- [x] Usunąć z `src/polmorfex/pipeline/words/__init__.py` import
  (i odpowiadające mu wpisy w `__all__`) pochodzący spoza
  `src/polmorfex/pipeline/words/`.

Wykonano 2026-12-19: usunięto z pakietu `words` re-eksporty `Counts`,
`Facts` i `Removed` (import z `polmorfex.pipeline.types` oraz wpisy w
`__all__`). Jedynego zewnętrznego użytkownika (`tests/test_words.py`)
przepięto na `polmorfex.pipeline.types`; `Facts` trafił do bloku
`TYPE_CHECKING` zgodnie z regułami `TC` ruffa. W
`agents/wiki/architektura.md` opis `words/` już poprawnie umieszcza
aliasy `Facts`, `Counts`, `Removed` w `pipeline/types.py` i nie wymienia
ich jako eksportów pakietu — wiki bez zmian. Weryfikacja:
`ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`
(237 passed) oraz import pakietu `polmorfex.pipeline` — wszystko
przechodzi.

Analiza (stan `HEAD` po `e3e4bf7`):

- Jedyny import spoza pakietu to
  `from polmorfex.pipeline.types import Counts, Facts, Removed` (dodany
  przy scalaniu aliasów w commicie `1cc89e9`). Do usunięcia razem z
  wpisami `"Counts"`, `"Facts"` i `"Removed"` w `__all__`. Importy z
  `constants`, `dataclasses` i `functions` pakietu zostają.
- Tu, w odróżnieniu od REF-08..REF-12, jest jeden zewnętrzny użytkownik:
  `tests/test_words.py` importuje `Facts` z `polmorfex.pipeline.words`
  (`from polmorfex.pipeline.words import Facts, WordsOptions,
  collect_words`; `Facts` służy tylko do adnotacji zmiennych lokalnych).
  Trzeba go przepiąć na `from polmorfex.pipeline.types import Facts`;
  po `ruff check --fix` import prawdopodobnie przejdzie do bloku
  `TYPE_CHECKING` (reguły `TC`). To jedyna zmiana poza pakietem; kolejność
  ma znaczenie, bo odwrotnie test przestanie się importować.
- Pozostali użytkownicy pakietu biorą nazwy własne: `pipeline/__init__.py`
  i `runner.py` (`WordsOptions`, `WordsResult`, `collect_words`),
  `relations/functions.py` (`BUCKETS`, `bucket_of`),
  `tests/test_relations.py` (`WordsOptions`, `collect_words`). Wewnątrz
  pakietu `functions.py` i `dataclasses.py` importują `Counts`, `Facts` i
  `Removed` bezpośrednio z `polmorfex.pipeline.types`.
- Weryfikacja: `ruff check --fix`, `ruff format`,
  `mypy --strict src tests`, `pytest` (przede wszystkim
  `tests/test_words.py` i `tests/test_relations.py`), oraz
  `uv run python -c "import polmorfex.pipeline"`. Zmiana nie dotyka
  zachowania potoku, więc przebieg nie jest potrzebny.
- Zakres: ten sam wzorzec co REF-05 i REF-08..REF-12; wykonawca może zrobić
  je razem w jednym commicie. Z pakietów wymienionych w REF-05 zostają
  jeszcze `manual_segmentations`, `polish_wfn` i `relation_partition`
  (re-eksporty z `polmorfex.pipeline.types` lub `.constants`), do których
  nie ma osobnych zadań.
- Wiki: sprawdzić w `agents/wiki/architektura.md`, czy opis `words/`
  nie wymienia `Facts`, `Counts` i `Removed` jako eksportów pakietu (stary
  wpis o `words/types.py` jest już nieaktualny po `1cc89e9`, a jego
  poprawkę zawiera aktualna wersja pliku); zatwierdzić osobno przez
  `git -C agents`.

### REF-14..REF-19 — podział sześciu dużych modułów `pipeline/` na pakiety

Zlecenie: podzielić na moduły z osobnymi plikami dla stałych, funkcji
pomocniczych, klas danych, typów i każdej z klas (tak jak zrobiono dla
`words/`, `morph_stats/` itd.) pliki: `source_words.py` (942 linie),
`raw_sources.py` (680), `normalized_words.py` (465), `runner.py` (412),
`run_manifest.py` (334) i `parsed_sources.py` (264). Każdy plik `X.py`
staje się pakietem `pipeline/X/`, a `__init__.py` re-eksportuje to samo
publiczne API co dziś.

#### Wspólne ustalenia (dotyczą wszystkich sześciu zadań)

Analiza (stan `HEAD` po `3e9827f`):

- Kolejność prac od liści do korzenia, bo moduły zależą od siebie:
  `normalized_words` (REF-19) → `parsed_sources` (REF-18, importuje
  `normalize_words`) → `raw_sources` (REF-17, importuje `escape` z
  `parsed_sources`) → `source_words` (REF-14) → `run_manifest` (REF-16) →
  `runner` (REF-15, importuje wszystkie pozostałe). Każdy plik w osobnym
  commicie, żeby dało się je zrecenzować.
- Konwencja z `1cc89e9`: aliasy `type` idą do `pipeline/types.py`, a nie do
  `X/types.py`; stałe wspólne dla kilku pakietów do `pipeline/constants.py`;
  małe klasy danych do jednego `X/dataclasses.py`; klasy z logiką (metody)
  do osobnych plików; `__init__.py` re-eksportuje tylko nazwy własne pakietu
  (zob. REF-05 i REF-08..REF-13; nie dopisywać nowych re-eksportów z
  `pipeline.types` / `pipeline.constants`).
- Rejestry nie mogą leżeć w `constants.py`: `SOURCE_READERS`
  (`source_words`) i `ADAPTERS` (`normalized_words`) są słownikami
  odwołującymi się do funkcji (z `partial`), więc stałe zależałyby od
  funkcji, a funkcje od stałych (cykl). Umieścić je w osobnym
  `registry.py`, który importuje funkcje (wiki dopuszcza `registry.py` przy
  cyklach). Pozostałe stałe (`HEADERLESS` w `raw_sources` zależy tylko od
  `MORFEUSZ_COLUMNS`) mogą zostać w `constants.py`.
- Powtórzenia w tych sześciu plikach (do świadomej decyzji, nie do ślepego
  scalania): `ESCAPE`, `escape`, `unescape` są identyczne w `source_words.py`
  i `parsed_sources.py`; `json_text` występuje w `source_words.py` i
  `raw_sources.py` w dwóch wariantach (`raw_sources` używa
  `default=str`, więc scalenie zmieniłoby wynik); `XML_ID`, `tag_name` i
  `SAMPLE_MODULUS = 300` powtarzają się w kilku plikach. Przy okazji
  podziału wystarczy zostawić je w swoich pakietach; usunięcie duplikatów
  to osobne zadanie. Warto tylko zauważyć dziwną zależność wsteczną:
  `raw_sources` (etap 00a) importuje `escape` z `parsed_sources` (00c), a
  `manual_segmentations/functions.py` importuje `unescape` z
  `source_words`; po podziale importować z konkretnego pliku
  (`...parsed_sources.functions`), nie z `__init__.py`, jeśli unika to
  cykli.
- Testy łatają funkcje przez atrybuty modułu, co po podziale przestaje
  działać, jeśli nazwa jest szukana w innym module niż ten, który ją
  wywołuje. W `tests/test_run_manifest.py`: `runner.code_fingerprint`
  (`monkeypatch.setattr(runner, "code_fingerprint", ...)`),
  `runner.stage_parameters` i `source_words.export_source`. Po podziale
  zmienić cele na moduły, w których funkcja jest wywoływana
  (`polmorfex.pipeline.runner.functions`,
  `polmorfex.pipeline.source_words.functions`), a `export_source` i
  `export_source_words` zostawić w jednym pliku. Pozostałe testy importują
  nazwy z `polmorfex.pipeline.<pakiet>`; to API zostaje.
- Odcisk kodu (AUD-02): `run_manifest.code_fingerprint(stage)` liczy sumy
  SHA-256 plików wskazanych w `CODE_GROUPS`, a zapisane w
  `RUN_MANIFEST.yaml` odciski blokują wznowienie po zmianie kodu
  (`Code changed while running Stage X; rerun it`, `code mismatch`).
  Dlatego (a) `CODE_GROUPS` trzeba zaktualizować (zob. REF-16), bo wpis
  `"raw_sources.py"` itp. po zamianie na katalog wskaże nieistniejący plik i
  `compute_sha256` się wywali; (b) po każdej zmianie kodu zapisane
  `RUN_MANIFEST.yaml` w `data/stages/` przestają pasować, więc potok trzeba
  przeliczyć od etapu 00a, zanim ktoś wznowi go od środka; (c) nie edytować
  `src/` w trakcie przebiegu — uruchamiać go ze snapshotu
  (`git archive HEAD` lub osobny worktree, z bezwzględnymi
  `--sources-dir`, `--downloads-dir`, `--stages-dir`).
- Weryfikacja (każdy plik): `ruff check --fix`, `ruff format`,
  `mypy --strict src tests`, `pytest`, `import polmorfex.pipeline` i
  `uv run polmorfex --help` (CLI importuje `runner` i `source_words`).
  To czysta zmiana położenia kodu, więc na końcu całej serii uruchomić
  pełny potok (`run --all-sources`, ok. 10 min) i sprawdzić, że
  `git status data/stages` nie pokazuje zmian w śledzonych próbkach
  `sample_*.tsv` ani `sample_SUMMARY.yaml`. Dla poszczególnych plików
  wystarczą szybkie testy; etapy 00a–00c są najdłuższe, a ich próbki
  zależą od stałych `SAMPLE_MODULUS` (300) i funkcji kluczy, więc ich nie
  zmieniać.
- Wiki: `agents/wiki/architektura.md` wymienia te pliki jako „jeszcze
  niepodzielone”; po każdym zadaniu przenieść wpis do opisanej konwencji i
  zatwierdzić osobno przez `git -C agents`.

#### REF-19 — `normalized_words.py` (465 linii, etap 00c)

- [x] Podzielić na pakiet `pipeline/normalized_words/`.

Zawartość: aliasy `Row`, `Normalized`, `Adapter`, `RowAdapter` (4 `type`);
funkcje ogólne (`text`, `json_fields`, `records`, `adapt`, `tabular`);
adaptery źródeł (`morphynet`, `morfeusz`, `nkjp`, `kaikki`, `affix`,
`zabawa`, `borrowings`, `dog`, `uw`, `slang`, `vulgar`, `wfn`, `token`,
`youth`, `mtg`, `psych`, `element`, `korba`, `ccpl`, `plwn`,
`plwn_relations`); słownik `ADAPTERS` (ok. 45 linii) i `normalize_words`.

Proponowany układ:

- aliasy do `pipeline/types.py`. `Normalized` używa `Entry` z
  `polmorfex.readers` — w `types.py` tylko w bloku `TYPE_CHECKING`
  (aliasy `type` są leniwe);
- `functions.py` — pomocnicze `text`, `json_fields`, `records`, `adapt`,
  `tabular`;
- `adapters.py` — małe adaptery (do ok. 25 linii każdy); `korba.py`,
  `ccpl.py`, `plwn.py` — duże (`plwn` 70 linii, `plwn_relations` 25,
  `korba` 20, `ccpl` 23) mogą zostać w `adapters.py`, jeśli plik nie
  przekroczy ok. 300 linii, inaczej wydzielić `plwn.py`;
- `registry.py` — `ADAPTERS` i `normalize_words` (ta funkcja czyta
  `ADAPTERS`, więc musi być w jego module albo go importować; testy
  importują oba z `polmorfex.pipeline.normalized_words`).
- Nie ma tu klas ani stałych poza `ADAPTERS`, więc `constants.py` i
  `dataclasses.py` nie są potrzebne (nie tworzyć pustych plików).
- Zewnętrzni użytkownicy: `parsed_sources.py` (`normalize_words`),
  `tests/test_parsed_sources.py`, `test_source_registry.py`
  (`ADAPTERS`), `test_word_readers.py` (`normalize_words`).
- `CODE_GROUPS["00c"]` zawiera `"normalized_words.py"` — zob. REF-16.

#### REF-18 — `parsed_sources.py` (264 linie, etap 00c)

- [x] Podzielić na pakiet `pipeline/parsed_sources/`.

Zawartość: stałe (`KEY_COLUMNS`, `COLUMNS`, `PROVENANCE`, `ESCAPE`,
`SAMPLE_MODULUS`, `FILENAME`, `REQUIRES_REFRESH`), klasy danych
`ParsedSourcesOptions` i `ParsedSourcesResult`, funkcje `escape`,
`unescape`, `encode`, `decode`, `export`, `parse_sources`, `read`,
`parsed_word_inputs`.

Proponowany układ: `constants.py` (stałe; `COLUMNS` używa
`Entry._fields` z `polmorfex.readers`, więc import `Entry` zostaje w
`constants.py`), `dataclasses.py` (obie klasy), `functions.py` (reszta;
plik zostaje poniżej ok. 200 linii, więc dalszy podział na pliki nie jest
potrzebny).

- Importerzy: `words/functions.py`, `relations/functions.py`,
  `word_relations/functions.py` (`parsed_word_inputs`), `raw_sources.py`
  (`escape`), `runner.py`, `pipeline/__init__.py`, testy
  `test_parsed_sources.py`, `test_canonical_word.py`.
- `CODE_GROUPS` wymienia `"parsed_sources.py"` w grupach `00a`, `00c`,
  `01` i `02` — zob. REF-16.

#### REF-17 — `raw_sources.py` (680 linii, etap 00a)

- [x] Podzielić na pakiet `pipeline/raw_sources/`. (Wykonano 2026-12-19:
  pakiet `constants.py`, `dataclasses.py`, `tables.py`, `tabular.py`,
  `json_export.py`, `parquet_export.py`, `text_export.py`, `pdf_export.py`,
  `xml_export.py`, `functions.py` + `__init__.py` z pełnym re-eksportem
  publicznego API; `json_text` nie istnieje w `raw_sources.py` — wzmianka w
  wpisie nieaktualna; `CODE_GROUPS["00a"]` zaktualizowane na `"raw_sources"`.)

Zawartość: stałe (`SAMPLE_MODULUS`, `LEXICON_DEPTH`,
`LEXICON_RECORD_DEPTH`, `MORFEUSZ_REQUIRED_COLUMNS`, `MORFEUSZ_COLUMNS`,
`HEADERLESS`, `XML_ID`), klasy danych `RawSourcesOptions`,
`RawSourcesResult`, `Input`, klasa z logiką `Tables` (zapis tabel i
próbek jednego wejścia), oraz funkcje eksportu podzielone według formatu:
JSON (`json_text`, `tabular`, `json_records`, `json_table`,
`export_json`), Parquet (`export_parquet`), tekst (`text_lines`,
`export_text`), PDF (`pdf_command`, `export_pdf`), XML (`xml_name`,
`tag_name`, `xml_data`, `export_xml_archive`, `export_wordnet`), archiwa i
rozdzielanie (`export_zip`, `export_file`, `export`,
`export_raw_sources`).

Proponowany układ: `constants.py`; `dataclasses.py` (trzy klasy danych);
`tables.py` (`Tables`); `tabular.py` (`tabular`; wołają go `export_zip`
i `export_file`, więc nie może leżeć w pliku formatu, który te funkcje
importują); `json_export.py` (`json_text`, `json_records`, `json_table`,
`export_json`; `json_text` woła też `export_parquet`, więc `parquet_export.py`
importuje go stąd), `parquet_export.py`, `text_export.py`, `pdf_export.py`,
`xml_export.py` (każdy ze swoimi pomocnikami); `functions.py`
(`export_zip`, `export_file`, `export`, `export_raw_sources`, które
wybierają format i muszą importować pozostałe pliki, nie odwrotnie).

- Ostrożnie: `tag_name` (tu) i `tag_name` (`source_words.py`) są
  osobnymi kopiami; `json_text` ma tu wariant z `default=str`; nie
  scalać (zob. wspólne ustalenia).
- Importerzy: `pipeline/__init__.py`, `runner.py`, `tests/test_raw_sources.py`,
  `tests/test_word_readers.py`.
- `CODE_GROUPS["00a"]` zawiera `"raw_sources.py"` — zob. REF-16.

#### REF-14 — `source_words.py` (942 linie, etap 00b)

- [x] Podzielić na pakiet `pipeline/source_words/`.

Zawartość: stałe (`ESCAPE`, `TOKEN`, `BASE_COLUMNS`, `SAMPLE_MODULUS`,
`XML_ID`), klasy danych `SourceWordsOptions`, `SourceWordsResult`,
`Record`, `RawSource` (ma metody `columns` i `records`), klasa z logiką
`WordTable` (zapis jednej tabeli słów), funkcje ogólne (`escape`,
`unescape`, `json_text`, `cell_value`, `native_names`, `cells`,
`native_words`, `token_words`), pomocniki XML (`tag_name`, `children`,
`text`, `child_text`), czytniki źródeł (`nkjp`, `ccpl_nodes`,
`ccpl_tokens`, `ccpl_empty`, `ccpl`, `kaikki`, `korba`, `wordnet`, `wfn`,
`mtg`, `psych`, `youth`), alias `Extractor`, rejestr `SOURCE_READERS`
(ok. 45 linii) oraz `export_source` i `export_source_words`.

Proponowany układ: `constants.py`; `dataclasses.py` (cztery klasy
danych); `word_table.py` (`WordTable`); alias `Extractor` do
`pipeline/types.py`; `functions.py` (ogólne funkcje, `export_source`,
`export_source_words`); `xml_nodes.py` (pomocniki XML); czytniki według
źródła lub rodziny: `ccpl.py` (4 funkcje, ok. 125 linii), `korba.py`
(ok. 100 linii), `wordnet.py` (ok. 70 linii) i `readers.py` (`nkjp`,
`kaikki`, `wfn`, `mtg`, `psych`, `youth`); `registry.py` (`SOURCE_READERS`).

- Zależności: `registry.py` importuje czytniki, a `functions.py`
  (`export_source`) importuje `registry.py`; czytniki importują
  `functions.py` (`native_words`, `token_words`, `cells`) — to cykl, jeśli
  `native_words`/`token_words` zostaną razem z `export_source`. Rozwiązanie:
  `functions.py` zostaje tylko z funkcjami bez rejestru (`escape`, `cells`,
  `native_words` …), a `export_source`/`export_source_words` idą do
  `export.py`, który importuje `registry.py`.
- Test `tests/test_run_manifest.py` łata `source_words.export_source` — po
  podziale cel to moduł z `export_source_words` (`export.py`); uwzględnić.
- Importerzy: `runner.py`, `cli.py` (`SourceWordsOptions`,
  `export_source_words`), `manual_segmentations/functions.py`
  (`unescape`), testy (`SOURCE_READERS`, `RawSource` itd.).
- `CODE_GROUPS` wymienia `"source_words.py"` w grupach `00b` i `04`.

#### REF-16 — `run_manifest.py` (334 linie)

- [x] Podzielić na pakiet `pipeline/run_manifest/`. (Wykonano 2026-12-20:
  pakiet `constants.py` (`PACKAGE` na `parents[2]`), `dataclasses.py`
  (`StageSpec`), `run_ledger.py` (`RunLedger`), `functions.py` (11 funkcji)
  - `__init__.py` z pełnym re-eksportem publicznego API; dodano testy
  przypinające `PACKAGE` i istnienie każdego wpisu `CODE_GROUPS`; wpis
  `PACKAGE / "sources.py"` w `code_fingerprint` bez zmian — REF-23.)

Zawartość: stałe (`SCHEMA_VERSION`, `AFFIX_SOURCES`, `PACKAGE`,
`CODE_GROUPS`), klasa danych `StageSpec`, klasa z logiką `RunLedger`
(ok. 140 linii, siedem metod), funkcje (`value_digest`, `code_files`,
`code_fingerprint`, `runtime_fingerprint`, `stage_parameters`,
`manifest_fingerprints`, `source_fingerprints`, `output_hashes`,
`read_yaml`, `declared_outputs`, `raw_files`).

Proponowany układ: `constants.py`; `dataclasses.py` (`StageSpec`);
`run_ledger.py` (`RunLedger`); `functions.py` (reszta).

- Pułapka 1: `PACKAGE = Path(__file__).resolve().parents[1]` liczy ścieżkę
  względem pliku. Po przeniesieniu do `run_manifest/constants.py` plik leży
  o jeden poziom głębiej, więc trzeba `parents[2]`; błąd wyjdzie dopiero
  jako brakujące pliki w `code_fingerprint` lub `runtime_fingerprint`
  (`PACKAGE.parents[1]` wskazuje katalog z `pyproject.toml` i
  `uv.lock`), nie przy imporcie. Dodać test przypinający, że `PACKAGE`
  kończy się na `polmorfex` i że `PACKAGE.parents[1] / "pyproject.toml"`
  istnieje.
- Pułapka 2: `CODE_GROUPS` wymienia pliki, np. `"raw_sources.py"`,
  `"parsed_sources.py"`, `"source_words.py"`, `"normalized_words.py"`;
  `code_files` zwraca dla katalogu wszystkie `*.py`, a dla nieistniejącego
  pliku jedną nieistniejącą ścieżkę (a `compute_sha256` zgłosi błąd). Po
  podziale REF-14, REF-17..REF-19 zamienić te wpisy na nazwy pakietów
  (`"raw_sources"` itd.) w tym samym commicie, w którym dany plik zamienia
  się w pakiet. Warto dodać test, że każdy wpis `CODE_GROUPS` istnieje.
- Uwaga poza zakresem: `CODE_GROUPS` nie obejmuje m.in.
  `pipeline/constants.py` i `pipeline/types.py`, a `code_fingerprint`
  nie obejmuje samego `run_manifest` ani `runner`; zmiana tam nie
  unieważnia odcisków. To istniejąca luka, nie dotyczy podziału.
- Testy łatają `runner.code_fingerprint` i `runner.stage_parameters`,
  importowane do `runner` z `run_manifest` — zob. REF-15.
- Importerzy: `runner.py`, `tests/test_source_registry.py`
  (`AFFIX_SOURCES`), `tests/test_run_manifest.py` (`code_fingerprint`,
  `stage_parameters`).

#### REF-15 — `runner.py` (412 linii)

- [x] Podzielić na pakiet `pipeline/runner/`. (Wykonano 2026-12-20:
  pakiet `constants.py` (`STAGES`, `STAGE_DIRS`, `DEPENDENCIES`),
  `dataclasses.py` (`PipelineOptions`, `PipelineResult`),
  `protocols.py` (`StageResult`, `StageTask`), `stage_tasks.py`
  (`stage_tasks`), `functions.py` (`load_source_config`, `stage_range`,
  `execute`, `run_pipeline`) + `__init__.py` z re-eksportem publicznego
  API; łatanie `code_fingerprint`/`stage_parameters` przepięte na
  `runner.functions`; importy używane tylko w adnotacjach przeniesione
  do bloków `TYPE_CHECKING` (reguła ruff TC001; adnotacje leniwe w
  Pythonie 3.14).)

Zawartość: stałe (`STAGES`, `STAGE_DIRS`, `DEPENDENCIES`), klasy danych
`PipelineOptions` i `PipelineResult`, dwa `Protocol` (`StageResult`,
`StageTask`, dziś zdefiniowane w bloku `TYPE_CHECKING`), funkcje
`load_source_config`, `stage_tasks` (ok. 115 linii: buduje dziesięć
`partial` z opcjami wszystkich etapów), `stage_range`, `execute`,
`run_pipeline`.

Proponowany układ: `constants.py`; `dataclasses.py` (`PipelineOptions`,
`PipelineResult`); `protocols.py` (oba `Protocol`; to klasy, więc nie
`types.py`); `stage_tasks.py` (`stage_tasks`; funkcja ma jedną
odpowiedzialność, ale jest długa — kandydat na osobne zadanie podziału po
jednym `partial` na etap); `functions.py` (`load_source_config`,
`stage_range`, `execute`, `run_pipeline`).

- Kluczowe: testy łatają `runner.code_fingerprint` i
  `runner.stage_parameters`. Obie nazwy są importowane z `run_manifest`
  i wywoływane w `execute`, więc muszą zostać zaimportowane w pliku, w
  którym leży `execute`, a testy przepiąć na
  `polmorfex.pipeline.runner.functions`. Inaczej łatanie nie zadziała i
  test `test_changed_code_and_parameters_block_resume` przejdzie
  fałszywie albo padnie na komunikacie.
- Importerzy: `cli.py` (`STAGES`, `load_source_config`),
  `pipeline/__init__.py` (`PipelineOptions`, `PipelineResult`,
  `run_pipeline`), testy (`test_run_manifest.py`,
  `test_public_projection.py`, `test_manual_segmentations.py` —
  `DEPENDENCIES`, `STAGES`, `PipelineOptions`, `run_pipeline`;
  `test_source_registry.py`). `from polmorfex.pipeline import runner` w
  testach zadziała, bo `runner` będzie pakietem.
- Cykl importów: pakiet `runner` importuje wszystkie etapy, a
  `pipeline/__init__.py` importuje `runner`; nie dopisywać importów
  `runner` do pakietów etapów.

### REF-20..REF-25 — podział `readers/` , `sources.py` i `cli.py`

Zlecenie: (1) podzielić na moduły z osobnymi plikami dla stałych, funkcji
pomocniczych, klas danych, typów i każdej z klas pliki
`src/polmorfex/readers/base.py` (418 linii), `readers/texts.py` (148),
`readers/lexical.py` (1299), `src/polmorfex/sources.py` (415) i
`src/polmorfex/cli.py` (833); (2) przenieść z
`src/polmorfex/readers/__init__.py` całą zawartość inną niż importy i
eksporty do innych plików. Zadania: REF-20 `base`, REF-21 `texts`,
REF-22 `lexical`, REF-23 `sources`, REF-24 `cli`, REF-25 `readers/__init__`.

#### Wspólne ustalenia

Analiza (stan `HEAD` po `9bc2a6a`):

- Konwencja jak w REF-14..REF-19 i w pakietach etapów (commity
  `1cc89e9`, `6077c96`): plik `X.py` staje się pakietem `X/`, a
  `__init__.py` re-eksportuje to samo publiczne API; `constants.py` na
  stałe, `functions.py` na funkcje pomocnicze, `dataclasses.py` na małe
  klasy danych, jeden plik na klasę z logiką, aliasy `type` w pliku
  `types.py` na tym samym poziomie (dla `readers/` i `sources/` nowe
  `readers/types.py` i `sources/types.py`, bo dziś nie ma tam wspólnego
  pliku aliasów; dla `cli` — `cli/types.py`).
- Kolejność prac: REF-25 (mały, niezależny), potem REF-20 (`base`, od
  którego zależą `texts` i `lexical`), REF-21, REF-22, REF-23, REF-24.
  `sources.py` nie importuje niczego z `polmorfex`, więc można go robić
  niezależnie; `cli.py` jest liściem (importują go tylko `__main__.py` i
  testy), więc na końcu.
- Wejście CLI: `pyproject.toml` ma `polmorfex = "polmorfex.cli:main"`, a
  `__main__.py` importuje `from polmorfex.cli import main` — `main` ma
  zostać eksportowany z `cli/__init__.py`. Testy importują też
  `build_parser` i `chosen_sources`.
- Łatki w testach, które po podziale przestaną działać (lub, co gorsze,
  przejdą bez efektu):
  - `tests/test_golden.py`: `monkeypatch.setattr(reader_base,
    "MIN_PARALLEL_BYTES", 0)` (gdzie `reader_base` to
    `polmorfex.readers.base`). Stałą czyta `split_byte_ranges`; po podziale
    łatać moduł, w którym ta funkcja leży (np.
    `polmorfex.readers.base.functions.MIN_PARALLEL_BYTES`). Gdy test
    zostanie przy pakiecie, łatka nic nie zmieni, a test nadal przejdzie,
    tylko przestanie wymuszać podział pliku na fragmenty.
  - `tests/test_sources.py`: `monkeypatch.setattr("polmorfex.sources.
    download_file", ...)` (dwa razy). `download_file` woła `fetch_verified`
    (i dalej `sync_file`); łatać moduł z wywołującą funkcją, nie pakiet.
    Patche `urllib.request.urlopen` są stdlib i zostają.
- Odcisk kodu (`pipeline/run_manifest.py`): `code_fingerprint` hashuje
  `core/`, `readers/` i plik `sources.py` (`PACKAGE / "sources.py"`).
  `readers/` to katalog, więc nowe pliki zostaną uwzględnione same, ale po
  REF-23 wpis `sources.py` wskaże nieistniejący plik i `compute_sha256`
  zgłosi błąd; zmienić na `PACKAGE / "sources"` w tym samym commicie
  (zob. REF-16). Każda zmiana kodu unieważnia też zapisane
  `RUN_MANIFEST.yaml`, więc na końcu serii przeliczyć potok od 00a ze
  snapshotu i sprawdzić, że śledzone próbki w `data/stages` się nie
  zmieniły (jak w REF-14..REF-19).
- Importerzy spoza tych plików (nie zmieniać, zostaje re-eksport):
  `pipeline/normalized_words.py` (`readers.base`, `readers.lexical`,
  `readers.texts.MTG_METADATA`), `pipeline/source_words.py`
  (`readers.texts.wordpress_tokens`, `READERS_BY_ID`),
  `pipeline/raw_sources.py` (`readers.lexical.WFN_MEMBER`), `words/` i
  `relations/` (`coarse_pos`, `reader_inputs`), testy (`READERS`,
  `READERS_BY_ID`, `get_reader`, `reader_inputs`, `Entry`,
  `PolishWfnReader`, `readers.lexical` w `test_canonical_word.py`,
  `readers.base.Reader`). Dokładne nazwy sprawdzić `grep`em przed
  usunięciem pliku.
- Weryfikacja każdego zadania: `ruff check --fix`, `ruff format`,
  `mypy --strict src tests`, `pytest` (zwłaszcza
  `tests/test_word_readers.py`, `test_readers_package.py`,
  `test_sources.py`, `test_cli.py`, `test_golden.py`,
  `test_source_registry.py`), `import polmorfex.pipeline` i
  `uv run polmorfex --help`. Skrypty z wieloma procesami muszą mieć osłonę
  `if __name__ == "__main__":`.
- Wiki: opisy `readers/`, `sources.py` i `cli.py` w
  `agents/wiki/architektura.md` zaktualizować po każdym zadaniu i
  zatwierdzić osobno przez `git -C agents`.

#### REF-25 — treść `readers/__init__.py` do innych plików

- [x] Przenieść z `src/polmorfex/readers/__init__.py` wszystko poza
  importami i `__all__` do innych plików.

Wykonano 2026-12-20: utworzono `src/polmorfex/readers/registry.py`
(`READERS`, `READERS_BY_ID`, `get_reader`; komentarz o kolejności
zostawiony przy `READERS`) oraz `src/polmorfex/readers/functions.py`
(`reader_inputs`; importuje `READERS` z `registry` i `find_manifest` z
`polmorfex.sources`; kolejność iteracji po `READERS` bez zmian).
`readers/__init__.py` zawiera już tylko importy (z `base`, `functions`,
`lexical`, `registry`, `texts`) i `__all__`; publiczne API pakietu bez
zmian — usunięto wyłącznie nieużywany re-import `find_manifest`
(nie był w `__all__` i nikt nie importował go z `polmorfex.readers`).
Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
tests`, `pytest` (239 passed), `import polmorfex.pipeline` oraz
`polmorfex --help` — wszystko przechodzi.

Zawartość do przeniesienia (linie 70–137): blok `TYPE_CHECKING` z
`Path`, stała `READERS` (krotka 26 klas czytników, uporządkowana:
najwolniejsze źródła jednoplikowe najpierw, by workery były zrównoważone),
`READERS_BY_ID`, funkcje `get_reader` i `reader_inputs`.

- Proponowany układ: nowy `readers/registry.py` z `READERS`,
  `READERS_BY_ID` i `get_reader` (rejestr zależy od wszystkich klas
  czytników, więc nie jest to `constants.py`), a `reader_inputs` do
  `readers/functions.py`, który importuje `READERS` z `registry.py` oraz
  `find_manifest` z `polmorfex.sources`. Komentarz o kolejności zostaje
  przy `READERS`. Wariant prostszy: wszystkie cztery nazwy w
  `registry.py`.
- `__init__.py` zostaje z samymi importami (z `base`, `lexical`, `texts`,
  `registry`, `functions`) i `__all__`; API pakietu bez zmian.
- Cykle: `registry.py` importuje klasy z `lexical` i `texts`, a te z
  `base`; `functions.py` importuje `registry`; nic z tego nie importuje
  `readers/__init__.py`. Po REF-20..REF-22 importować z konkretnych
  plików, nie z `__init__`.
- Testy: `tests/test_readers_package.py` i `test_source_registry.py`
  importują z `polmorfex.readers`; pipeline (`words/`, `relations/`)
  używa `reader_inputs`, `source_words` — `READERS_BY_ID`. Nic do
  przepinania.
- `reader_inputs` czyta `sources_dir.glob(f"*/{id}/SOURCE.yaml")` i woła
  `reader_cls.from_manifest(...)`; przy przenoszeniu nie zmieniać kolejności
  iteracji po `READERS` (od niej zależy kolejność wejść i bilans workerów).

#### REF-20 — `readers/base.py` (418 linii)

- [x] Podzielić na pakiet `readers/base/`.

Wykonano 2026-12-20: `readers/base.py` (418 linii) podzielony na pakiet
`src/polmorfex/readers/base/` z pełnym re-eksportem publicznego API z
`__init__.py`: `constants.py` (16 stałych, w tym `MIN_PARALLEL_BYTES`,
`NOT_TEXT`, `TOKEN`), `types.py` (cztery aliasy; `Entry` w `TYPE_CHECKING`),
`entry.py` (`Entry`), `inflection_meta.py` (`InflectionMeta`), `tags.py`
(`*_meta`, `coarse_pos`, `is_base_participle_gerund_tag`,
`common_lemma_pos_flag`), `files.py` (`lines`, `find_tab_data_offset`,
`split_byte_ranges`, `declared_files`, `iter_tab_rows`), `functions.py`
(`plain_as_rich`, `single_word`, `joined`, `text_lines`, `cells`,
`variants`, `json_values`, `tokens`, `slang_headword`), `reader.py`
(`Reader`) i `slang_dictionary_reader.py` (`SlangDictionaryReader`).
Kod ciał funkcji bez zmian; `reader.py` importuje `files.py`, stałe nie
importują niczego (bez cykli). Importerzy (`texts`, `lexical`, `registry`,
`functions`, `pipeline/`) nietknięci — importują z `polmorfex.readers.base`
i dalej działa re-eksport. Łatka w `tests/test_golden.py` przepięta na
`polmorfex.readers.base.files.MIN_PARALLEL_BYTES` (moduł z
`split_byte_ranges`). Weryfikacja: `ruff check --fix`, `ruff format`,
`mypy --strict src tests`, `pytest` (239 passed), `import polmorfex.pipeline`
oraz `polmorfex --help` — wszystko przechodzi.

Zawartość: klasa `Entry` (NamedTuple, 20 linii, bez metod); aliasy
`EntryReader`, `Record`, `Parser`, `RichRecord`; ok. 17 stałych
(`MIN_PARALLEL_BYTES`, `TAB_*_COL`, `GER_TAG_MIN_PARTS`, `*_POS`, `*_QUALIFIERS`,
`NOT_TEXT`, `TOKEN`); `InflectionMeta` (flagi, 20 linii); funkcje
(`is_base_participle_gerund_tag`, `tag_pos_meta`, `common_lemma_pos_flag`,
`coarse_pos`, `qualifier_meta`, `tab_meta`, `iter_tab_rows`,
`plain_as_rich`, `lines`, `find_tab_data_offset`, `split_byte_ranges`,
`declared_files`, `single_word`, `joined`, `text_lines`, `cells`,
`variants`, `json_values`, `tokens`, `slang_headword`); klasy `Reader`
(4 metody) i `SlangDictionaryReader`.

Proponowany układ: `constants.py`; `types.py` (cztery aliasy; `Entry` w
`TYPE_CHECKING`); `entry.py` (`Entry`); `inflection_meta.py`
(`InflectionMeta`; jeśli powstanie `readers/enums.py`, tam); `functions.py`
(funkcje; można rozdzielić na `tags.py` — `*_meta`, `coarse_pos`,
`is_base_participle_gerund_tag`, `common_lemma_pos_flag` — i `files.py` —
`lines`, `find_tab_data_offset`, `split_byte_ranges`, `declared_files`,
`iter_tab_rows`); `reader.py` (`Reader`); `slang_dictionary_reader.py`
(`SlangDictionaryReader`, podklasa `Reader`).

- Cykle: `Reader` używa funkcji (`lines`, `split_byte_ranges`,
  `declared_files`), więc `reader.py` importuje `functions.py`, nie
  odwrotnie; stałe nie importują niczego. `Entry` jest używany przez
  wszystkie czytniki, więc zostaje eksportowany z `readers/__init__.py`.
- Łatka `MIN_PARALLEL_BYTES` w `tests/test_golden.py` — zob. wspólne
  ustalenia.
- Uwaga: `base.py` importuje `polmorfex.sources` (dwa miejsca); po REF-23
  nadal z `polmorfex.sources`.

#### REF-21 — `readers/texts.py` (148 linii)

- [x] Podzielić na pakiet `readers/texts/`.

Wykonano 2026-12-20: `readers/texts.py` (148 linii) podzielony na pakiet
`src/polmorfex/readers/texts/` z pełnym re-eksportem publicznego API z
`__init__.py`: `constants.py` (`MTG_ENTRY`, `MTG_METADATA`), `functions.py`
(`wordpress_tokens`) i po jednym pliku na klasę: `slangu_pl_reader.py`,
`ojikm_korpus_reader.py`, `psychatog_mtg_slang_reader.py`,
`mtg_sociolect_wojcik_reader.py`, `ban_pl_reader.py`, `eight_tags_reader.py`,
`polish_youth_slang_reader.py`. Kody ciał bez zmian; cienka podklasa
`SlanguPlReader` dostała własny plik zgodnie z konwencją `6077c96` (jedna
klasa — jeden plik). Cykl zachowany jak w analizie:
`psychatog_mtg_slang_reader.py` importuje `functions.py`, nie odwrotnie.
Importerzy nietknięci — importują z `polmorfex.readers.texts` i dalej
działa re-eksport: `registry.py`, `readers/__init__.py`,
`pipeline/source_words/readers.py`,
`pipeline/normalized_words/adapters.py`. Typy tylko adnotacyjne
(`Entry`, `Iterator`) pod `TYPE_CHECKING`, jak w pakiecie `base`.
Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src tests`,
`pytest` (239 passed) — wszystko przechodzi.

Zawartość: stałe `MTG_ENTRY` i `MTG_METADATA` (używana w
`pipeline/normalized_words.py`), funkcja `wordpress_tokens` (używana w
`pipeline/source_words.py`) oraz siedem klas czytników:
`SlanguPlReader` (podklasa `SlangDictionaryReader` bez metod),
`OjikmKorpusReader`, `PsychatogMtgSlangReader`,
`MtgSociolectWojcikReader`, `BanPlReader`, `EightTagsReader`,
`PolishYouthSlangReader`.

Proponowany układ: `constants.py` (`MTG_*`), `functions.py`
(`wordpress_tokens`), jeden plik na klasę (`slangu_pl_reader.py` itd.).
`wordpress_tokens` woła `PsychatogMtgSlangReader` (w `read`) oraz
`pipeline/source_words.py`, więc plik tej klasy importuje `functions.py`,
nie odwrotnie.
`SlanguPlReader` to 5-linijkowa podklasa `SlangDictionaryReader` (z
`readers/base`) bez metod; przy niej obowiązuje uwaga o cienkich
podklasach z REF-22.

- Uwaga co do sensu: przy klasach 5–20 linii osobne pliki dają więcej
  szumu niż pożytku, ale to jest konwencja repozytorium
  (`6077c96`: jedna klasa — jeden plik); jeśli wykonawca uzna inaczej,
  powinien to zgłosić zamawiającemu przed wykonaniem, nie samodzielnie
  łączyć.
- Zewnętrzni użytkownicy: `READERS` w `registry.py` (REF-25),
  `normalized_words`, `source_words`, testy.

#### REF-22 — `readers/lexical.py` (1299 linii)

- [x] Podzielić na pakiet `readers/lexical/`.

To największy plik w projekcie; zawiera 23 klasy czytników i dataclass `SourceInput`, 10 stałych
Kaikki, 6 stałych PLWN, 3 stałe UW, 5 stałych parserów i ok. 45 funkcji.
Zawartość według rodzin:

- Kaikki: stałe `KAIKKI_*`, `PL_LISTS`; funkcje `qualifiers`,
  `affix_kind`, `etymology`, `kaikki_links`, `kaikki_entries`,
  `kaikki_entry`; klasy `KaikkiReader`, `KaikkiPlWiktionaryReader` (7
  linii), `KaikkiEnWiktionaryReader` (6 linii);
- PlWordNet: stałe `PLWN_*`, funkcje `plwn_sense_relation`, `plwn_links`,
  `plwn_hypernym_links`, klasa `PlWordNetReader` (58 linii);
- zapożyczenia i afiksy: `loan_entries`, `it_borrowing_entries`,
  `wiktionary_affix_entries`; klasy `ZabawaEnglishLoansReader`,
  `ItEnglishBorrowingsReader`, `WiktionaryAffixReader`,
  `WiktionaryPrefixesReader`, `WiktionarySuffixesReader`,
  `OjikmSlownikReader`;
- UW, psy, wulgaryzmy: stałe `UW_*`, `CROSS_REFERENCE`, funkcje `uw_links`,
  `uw_entries`, `dog_name_entries`, klasy `ObserwatoriumUwReader`,
  `KlauzeDogNamesReader`, `BanPlVulgarismsReader`;
- CCPL: `ccl_token`, `ccl_document`, `CcplReader`;
- Polish WFN: `WFN_MEMBER`, `WFN_PARENT`, `PolishWfnReader`
  (`WFN_MEMBER` importuje `pipeline/raw_sources.py`);
- parsery formatów: stałe `UPOS`, `COMMON_NAME`, `TEI_NS`,
  `XML_ID_ATTR`, `KORBA_MORPH_SUFFIX`, funkcje `parse_morphynet`,
  `parse_metamorphosis`, `unisegments_pos`, `parse_*_rich`, `parse_tab*`,
  `parse_nkjp*`, `collect_korba_msds`, `parse_korba*`,
  `korba_segment_record`, słownik `RICH_PARSERS`;
- wejścia źródeł: `SourceInput` (dataclass z 4 metodami, 48 linii; to jedyna klasa danych w tym pliku),
  `split_input`, `split_zip_members`, `find_inputs`, `SourceInputReader`
  (3 metody), `MorphyNetReader`, `UnisegmentsMetamorphosisReader`,
  `TabReader`, `SgjpReader`, `PolimorfReader`, `Nkjp1mReader`,
  `KorbaReader`.

Proponowany układ: pakiet `readers/lexical/` z plikami
`constants.py` (wszystkie stałe powyższych rodzin, razem ok. 50 linii),
`functions.py` (funkcje pomocnicze rodzin Kaikki, PLWN, UW, CCPL i
zapożyczeń), `parsers.py` (funkcje `parse_*` i `RICH_PARSERS`, bo słownik
odwołuje się do funkcji — nie `constants.py`), `source_input.py`
(`SourceInput` ze `split_input`, `split_zip_members`, `find_inputs`) i po
jednym pliku na klasę czytnika (`kaikki_reader.py`,
`plwordnet_reader.py`, …, `korba_reader.py`). Cienkie podklasy bez metod
(`KaikkiPlWiktionaryReader`, `KaikkiEnWiktionaryReader`, `SgjpReader`,
`PolimorfReader`, `WiktionaryPrefixesReader`, `WiktionarySuffixesReader`,
`OjikmSlownikReader`) mają 5–7 linii każda; konwencja „jedna klasa — jeden
plik” oznaczałaby 7 plików po kilka linii, więc sensowniej trzymać każdą
z nich w pliku swojej klasy bazowej (np. `KaikkiReader`, `TabReader`,
`WiktionaryAffixReader`), ale ostateczna decyzja należy do zamawiającego.

- Cykle: czytniki importują funkcje pomocnicze, parsery i `SourceInput`;
  nic z tego nie importuje klas czytników. Klasy dziedziczą po `Reader`
  (`readers/base`) lub `SourceInputReader`, więc `SourceInputReader`
  musi powstać przed `MorphyNetReader`, `TabReader` itd.
- Importerzy: `normalized_words.py` (kilkanaście nazw: `parse_*`,
  `find_inputs`, `SourceInput` …), `raw_sources.py` (`WFN_MEMBER`),
  `tests/test_canonical_word.py` (`readers.lexical`).
- Przy podziale nie zmieniać kolejności iteracji ani wartości stałych
  (np. `KAIKKI_POS`, `KAIKKI_QUALIFIERS`, `UW_ORIGINS`): od nich zależą
  wyniki etapów 00a–02 i śledzone próbki.
- Zadanie jest duże; wykonawca może je rozbić na kilka commitów (jedna
  rodzina źródeł na commit), pod warunkiem że każdy commit przechodzi
  hooki.

#### REF-23 — `src/polmorfex/sources.py` (415 linii)

- [x] Podzielić na pakiet `src/polmorfex/sources/`. (Wykonano 2026-12-20:
  pakiet `types.py` (`StorageMode`), `constants.py`, `source_error.py`
  (`SourceError`), `dataclasses.py` (`SourceFile`, `SourceManifest`,
  `SyncResult`), `enums.py` (`SyncStatus`, jak w REF-03), `manifest.py`
  (8 funkcji), `download.py` (`fetch_verified` i `download_file` w jednym
  pliku) i `sync.py` (3 funkcje) - `__init__.py` z pełnym re-eksportem
  publicznego API i `__all__`; importy używane tylko w adnotacjach w
  blokach `TYPE_CHECKING` (ruff TC001/TC003); łatka w `test_sources.py`
  przepięta na `polmorfex.sources.download.download_file`; wpis
  `PACKAGE / "sources.py"` w `code_fingerprint` zmieniony na
  `PACKAGE / "sources"` w `run_manifest/functions.py` w tym samym
  commicie.)

Zawartość: alias `StorageMode`; stałe (`CHUNK_SIZE`, `TIMEOUT_SECONDS`,
`ALLOWED_SCHEMES`, `SHA256_RE`, `USER_AGENT`); klasy `SourceError`
(wyjątek), `SourceFile` i `SourceManifest` (dataclassy), `SyncStatus`
(`StrEnum`), `SyncResult` (dataclass); 21 funkcji.

Proponowany układ: `types.py` (`StorageMode`); `constants.py`;
`source_error.py` (`SourceError`); `dataclasses.py` (`SourceFile`,
`SourceManifest`, `SyncResult`); `sync_status.py` (`SyncStatus`; do
`enums.py`, jeśli powstanie, jak w REF-03); `manifest.py` (`require_str`,
`parse_checksums`, `parse_file_entry`, `load_manifest`,
`discover_manifests`, `find_manifest`, `resolve_file_path`,
`raw_source_path`); `download.py` (`compute_sha256`, `compute_digest`,
`source_request`, `download_file`, `latest_sha1`, `fetch_verified`,
`verify_file`, `is_valid`); `sync.py` (`select_manifests`, `sync_file`,
`sync_sources`).

- `compute_sha256` jest importowany z `polmorfex.sources` w ok. 20
  miejscach (core, pipeline, readers, testy); re-eksport w
  `sources/__init__.py` ma zostać.
- Łatki: zob. wspólne ustalenia (`download_file` łatany w `test_sources.py`
  przez ścieżkę `polmorfex.sources.download_file`). `fetch_verified` i
  `download_file` zostawić w jednym pliku, żeby łatka celowała w jeden
  moduł.
- Odcisk kodu: `PACKAGE / "sources.py"` w `code_fingerprint` zmienić na
  `PACKAGE / "sources"` (zob. wspólne ustalenia i REF-16); bez tego każdy
  przebieg `run` padnie na `compute_sha256`.
- `sources.py` nie importuje niczego z `polmorfex`, więc podział nie
  grozi cyklami; pamiętać, że `core/` i `readers/` zależą od `sources`,
  a nie odwrotnie, i tak ma zostać.

#### REF-24 — `src/polmorfex/cli.py` (833 linie)

- [x] Podzielić na pakiet `src/polmorfex/cli/`.

Zawartość (bez żadnych klas): alias `AddParser`; stałe `PATHS_NOTE`,
`DEFAULT_CONFIG`; `int_in_range` i pochodne `positive_int` (stała
tworzona z funkcji, więc leży w `functions.py`, nie w `constants.py`);
`chosen_sources`; 12 poleceń `cmd_*` (`cmd_sync`, `cmd_parse_sources`,
`cmd_raw_sources`, `cmd_source_words`, `cmd_words`, `cmd_base_lemmas`,
`cmd_word_relations` 45 linii, `cmd_segment_derivations`,
`cmd_detect_compounds`, `cmd_segment_inflections` 37 linii,
`cmd_morph_inventory`, `cmd_run`); wspólne parsery (`sources_dir_parser`,
`data_dirs_parser`, `selection_parser`, `parallel_stage_parser`,
`words_dir_argument`, `parsed_sources_argument`); cztery funkcje
dodające podkomendy (`add_sync_commands`, `add_lexicon_commands` 90
linii, `add_segmentation_commands` 107, `add_inventory_and_run_commands`
96); `build_parser` i `main`.

Proponowany układ: `types.py` (`AddParser`; może zostać w `parsers.py`,
bo jest tylko tam używany — sprawdzić); `constants.py`; `functions.py`
(`int_in_range`, `positive_int`, `chosen_sources`, `build_parser`,
`main`); `commands.py` (12 funkcji `cmd_*`); `arguments.py` (wspólne
parsery i argumenty); `subcommands/` albo cztery pliki z funkcjami
`add_*_commands` (każdy ok. 100 linii). Funkcje `add_*` przekazują
`set_defaults(func=cmd_*)`, więc zależność idzie `subcommands →
commands`, nigdy odwrotnie.

- `cli/__init__.py` eksportuje `main`, `build_parser`, `chosen_sources`,
  `DEFAULT_CONFIG` (to używają `__main__.py`, `pyproject.toml` i
  `tests/test_cli.py`, `test_source_registry.py`); nie dopisywać
  `STAGES` i innych importów z `pipeline` (zob. REF-05).
- `cli` importuje wszystkie etapy przy imporcie; nie zmieniać tego przy
  podziale (leniwe importy to osobna sprawa).
- Funkcje `add_*_commands` są długie z powodu powtarzanych
  `add_argument`; ich skracanie (np. tabela argumentów) jest poza
  zakresem tego zadania.
- Weryfikacja dodatkowa: `uv run polmorfex --help` i `--help` każdej
  podkomendy muszą dać taki sam tekst jak przed zmianą (zapisać wynik przed
  rozpoczęciem pracy i porównać `diff`em).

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

### REF-27 — alias `AddParser` z `cli/subcommands.py` do `cli/types.py`

Zgłoszone przez użytkownika 2026-12-20 w trakcie ręcznego przeglądu kodu.

- [x] Przenieść aliasy typów z `src/polmorfex/cli/subcommands.py` do nowego
  modułu `src/polmorfex/cli/types.py`. (Wykonano 2026-12-20: utworzono
  `cli/types.py` z `AddParser` (importy `argparse` i `Callable` pod
  `TYPE_CHECKING`); `subcommands.py` importuje alias z `polmorfex.cli.types`
  pod `TYPE_CHECKING` (używany tylko w adnotacjach); `cli/__init__.py`
  reeksportuje `AddParser` i dopisano je do `__all__` — jak `Chain` w
  `pipeline` i `StorageMode` w `sources`; wynik `polmorfex --help` bez
  zmian.)

Analiza (stan `HEAD` po scaleniu `opencode` do `master`, `6aca41f`):

- W `subcommands.py:49` jest jedyny alias typu: `type AddParser =
  Callable[..., argparse.ArgumentParser]`. Używają go cztery funkcje w tym
  samym pliku (`add_sync_commands`, `add_lexicon_commands`,
  `add_segmentation_commands`, `add_inventory_and_run_commands`); poza
  `subcommands.py` nikt go nie importuje (stan na `6aca41f`; sprawdzić
  `grep -rn AddParser src tests` przed zmianą).
- Konwencja pakietów w projekcie to osobny `types.py` na aliasy
  (`pipeline/types.py`, `sources/types.py`). `cli/` jej jeszcze nie
  stosuje.
- Kroki:
  1. Utworzyć `cli/types.py` z `AddParser`; importy `argparse` i
     `Callable` przenieść pod `TYPE_CHECKING`, bo alias `type` jest
     leniwy (tak jak dziś w `subcommands.py`).
  2. W `subcommands.py` usunąć definicję i zaimportować `AddParser` z
     `polmorfex.cli.types` (pod `TYPE_CHECKING`, jeśli `ruff` tego
     wymaga, bo jest używany tylko w adnotacjach).
  3. Sprawdzić `cli/__init__.py`: jeśli reeksportuje publiczne API,
     dodać `AddParser` do importów i `__all__` (tak jak w REF-24).
- Do zachowania: zachowanie CLI bez zmian (`polmorfex --help` i `python
  -m polmorfex --help` dają ten sam wynik przed i po).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
  tests`, `pytest`.
- Wiki: jeśli `agents/wiki/` wymienia układ `cli/`, dopisać `types.py`
  (osobny commit przez `git -C agents`).

### REF-28 — podział dużych funkcji `add_*_commands` w `cli/subcommands.py`

Zgłoszone przez użytkownika 2026-12-20 w trakcie ręcznego przeglądu kodu.
Zrobić **po REF-27** (ten sam plik; REF-27 zabiera z niego alias
`AddParser`).

- [x] Podzielić `add_lexicon_commands` na mniejsze, prostsze funkcje.
- [x] Podzielić `add_segmentation_commands` na mniejsze, prostsze
  funkcje.
- [x] Podzielić `add_inventory_and_run_commands` na mniejsze, prostsze
  funkcje.

Analiza (stan `HEAD` po `250a4f5`, `subcommands.py` ma 375 linii):

| Funkcja | Linie | Komendy |
| --- | --- | --- |
| `add_lexicon_commands` | 73–168 (ok. 96) | `raw-sources`, `source-words`, `normalize-sources`, `words`, `word-relations`, `base-lemmas` |
| `add_segmentation_commands` | 169–278 (ok. 110) | `segment-derivations`, `detect-compounds`, `segment-inflections` |
| `add_inventory_and_run_commands` | 279–375 (ok. 97) | `morph-inventory`, `run` |

- Każda z trzech funkcji jest długą sekwencją niezależnych bloków: blok
  tworzy jeden podparser (`add_parser(...)`), ustawia `set_defaults(
  handler=...)` i dodaje jego argumenty. Bloki nie dzielą stanu poza
  `add_parser`, więc podział jest mechaniczny.
- Dzisiejsza nazwa `add_inventory_and_run_commands` łączy dwie
  niezwiązane komendy (`morph-inventory` i `run`); to też powód do
  podziału.
- Powtórzone bloki argumentów: `--word-relations-dir`/`--stage02-dir`,
  `--derivations-dir`/`--stage03b-dir` i `--output-dir` występują w kilku
  komendach prawie bez zmian (np. w `detect-compounds` i
  `morph-inventory`). `cli/arguments.py` ma już takie pomocniki (np.
  `words_dir_argument`, `parsed_sources_argument`).
- Kroki (każdy krok to osobna, mała sesja agenta, jak przy REF-14):
  1. `add_lexicon_commands`: jedna funkcja na komendę
     (`add_raw_sources_command`, `add_source_words_command`, ...),
     z jednym `add_parser` na funkcję. `add_lexicon_commands` zostaje
     cienkim wywołaniem po kolei, żeby `cli/functions.py` (`build_parser`)
     nie zmieniał się.
  2. To samo dla `add_segmentation_commands` (3 komendy).
  3. Rozdzielić `add_inventory_and_run_commands` na
     `add_morph_inventory_command` i `add_run_command`; w
     `build_parser` wołać obie, a starą nazwę usunąć (jedyny
     użytkownik to `cli/functions.py:13,33`).
  4. Opcjonalnie: wspólne bloki argumentów (patrz wyżej) wyjąć do
     pomocników w `cli/arguments.py`. Robić tylko, jeśli kroki 1–3
     zostawią wyraźne duplikaty; inaczej pominąć i odnotować w
     commicie.
- Do rozstrzygnięcia przy kroku 1: po podziale `subcommands.py` urośnie
  (dochodzą sygnatury i docstringi), więc może przekroczyć ok. 400 linii.
  Jeśli tak, przenieść komendy do pakietu `cli/subcommands/` według grup
  (np. `lexicon.py`, `segmentation.py`, `inventory.py`), z `__init__.py`
  reeksportującym `add_*_commands`, jak w REF-24. Nie robić tego z góry.
- Do zachowania: `polmorfex --help`, `polmorfex <komenda> --help` dla
  każdej z 11 komend i aliasów (`stageXX`) bez zmian: wyjście przed i po
  porównać przez `cmp`; kolejność komend w `--help` musi zostać taka
  sama, bo zależy od kolejności wywołań `add_parser`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
  tests`, `pytest`; `ruff` ma limit 79 znaków (docstringi i komentarze 72).
- Wiki: jeśli `agents/wiki/` opisuje układ `cli/`, uzupełnić (osobny
  commit przez `git -C agents`).

### REF-29 — `positive_int` z `cli/helpers.py` do `cli/types.py`

Zgłoszone przez użytkownika 2026-12-20 w trakcie ręcznego przeglądu kodu.
Zrobić **po REF-27** (REF-27 tworzy `cli/types.py`).

- [x] Przenieść `positive_int` z `src/polmorfex/cli/helpers.py` do
  `src/polmorfex/cli/types.py`. (Wykonano 2026-12-20: przeniesiono obie
  funkcje — `int_in_range` i `positive_int` — zgodnie z zalecaną opcją 1;
  `arguments.py` i `subcommands.py` importują `positive_int` z
  `polmorfex.cli.types`; w `helpers.py` zostaje `chosen_sources`, a jego
  import `argparse` przeniesiono pod `TYPE_CHECKING` (używany tylko w
  adnotacji); komunikaty błędów `argparse` bez zmian; `grep -rn
  "positive_int\|int_in_range" src tests` potwierdza brak innych
  użytkowników.)

Analiza (stan `HEAD` po `df7c03f`):

- `positive_int` to nie alias typu, tylko wywoływalny obiekt:
  `positive_int = partial(int_in_range, low=1)` (`helpers.py:26`), używany
  jako `type=` w `argparse`. Polecenie użytkownika jest jednoznaczne
  (`types.py`), więc go wykonujemy; nazwa modułu pasuje tu tylko
  w sensie „typ argumentu `argparse`”.
- Zależność: `positive_int` wywołuje `int_in_range` z tego samego pliku.
  Są dwie drogi, do wyboru przy pracy:
  1. Przenieść do `types.py` oba: `int_in_range` i `positive_int`
     (czysta para, zero importów z `helpers.py`). **Zalecane**, bo
     `helpers.py` importuje `polmorfex.pipeline.runner`, a `types.py`
     nie powinien go ciągnąć.
  2. Przenieść tylko `positive_int` i zaimportować `int_in_range` z
     `helpers.py`; to zostawia w `types.py` import ciężkiego modułu.
- Użytkownicy `positive_int` (stan `df7c03f`): `cli/arguments.py:6,82`
  oraz `cli/subcommands.py:33,107,372`. W `helpers.py` zostaje tylko
  `chosen_sources` (importowany w `cli/commands.py` i `cli/__init__.py`).
  Zmienić te importy na `polmorfex.cli.types`. Sprawdzić
  `grep -rn "positive_int\|int_in_range" src tests` przed zmianą.
- Do zachowania: komunikaty błędów `argparse` bez zmian (`invalid
  integer: ...`, `... is out of range`) i zakres `--workers`.
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
  tests`, `pytest`.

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

### REF-30 — `SegmentationContext`

- [x] Rozszerzyć klasę `SegmentationContext` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`724c96f`: dodano `SegmentationContext.summary()` oraz
  `STAGE_DESCRIPTION` w `constants.py`.)

Zależności — REF-59, REF-58, REF-56.

- `segmentation_summary` (`functions.py:392`) zwraca duży
  słownik do YAML, a `SegmentationContext` ma 10 pól używanych
  podczas składania podsumowania i wyniku.
- Przenieść składanie sekcji do `SegmentationContext.summary`,
  korzystając z metod liczników, odłożonych tabel i writerów.
  Zachować typy wyjściowych danych i dokładną kolejność
  kluczy/tabel, a opis etapu wydzielić do istniejących stałych.
- Ograniczyć kontekst do rzeczywiście współdzielonego stanu,
  bez kolejnego pośredniego obiektu. Nie dublować liczników
  ani podsumowań. Zmienić wywołanie `write_summary_yaml`;
  składanie publicznego wyniku ma osobne issue.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-31 — `OutputTables`

- [x] Rozszerzyć klasę `OutputTables` w
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py`.

Zależności — REF-32.

Wykonano 2026-12-21. Fabryka `open_tables` przeniesiona jako
`OutputTables.open` (classmethod), wywoływana w `segment_inflections`;
z `inflection_summary` wydzielono metody `summary_tables`,
`summary_deferred` i `summary_linguistic`, zachowując kolejność tabel
i kluczy. Weryfikacja: `ruff check`, `ruff format`,
`mypy --strict src tests`, `pytest` (396 passed) — bez błędów.

- `functions.py:665` (`open_tables`) otwiera siedem writerów w
  `ExitStack`. Przenieść fabrykę jako `OutputTables.open`.
- Wydzielić metody podsumowujące własne tabele z
  `inflection_summary` (880), w tym tabele aktywne, kolejkę
  non-alpha i alternacje. Zachować kolejność tabel i kluczy.
- Wywołać fabrykę w `segment_inflections`; aktualizować istniejącą
  funkcję podsumowania, aby korzystała z metod. Liczniki i wejścia
  będą przenoszone w osobnych zadaniach.

Weryfikacja — `test_inflectional_segmentation.py`, `test_golden.py` (03d),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-32 — stałe z `inflectional_segmentation/dataclasses.py` do `constants.py` (etap 03d)

Zgłoszone przez użytkownika 2026-12-20 w trakcie ręcznego przeglądu kodu.
Zrobić **przed REF-31** (ten sam plik `dataclasses.py`). **Decyzja
użytkownika (2026-12-20): wariant 1** — zachować dzisiejsze wartości
(z `dataclasses.py`). Wartości w obu plikach się różnią, patrz niżej.

- [x] Przenieść stałe `DEFAULT_*` z
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py`
  (`:24-33`) do `src/polmorfex/pipeline/inflectional_segmentation/constants.py`.

Wykonano 2026-12-20 (wariant 1): w `constants.py` ustawiono wartości z
`dataclasses.py` (3, 2, 3, 10, 10, 5, 10, 10, 10), usunięto z
`dataclasses.py` blok 9 duplikatów z komentarzem „copied from constants.py
to avoid circular import” i dodano zwykły import tych stałych z
`constants.py` (używane w wartościach domyślnych pól). Domysły
`InflectionalSegmentationOptions()` bez zmian — przypięte asercją
`test_options_defaults_unchanged` w
`tests/test_inflectional_segmentation.py`. Weryfikacja: `ruff check --fix`,
`ruff format`, `mypy --strict src tests`, `pytest` (295 testów) — bez błędów.

Analiza (stan `HEAD` po `f22a3c7`):

- `dataclasses.py` ma blok 9 stałych `DEFAULT_*`, opisany komentarzem
  „copied from constants.py to avoid circular import”. `constants.py`
  ma **te same nazwy z innymi wartościami**:

| Stała | `dataclasses.py` (używana) | `constants.py` (nieużywana) |
| --- | --- | --- |
| `DEFAULT_MIN_PREFIX_LEMMAS` | 3 | 100 |
| `DEFAULT_MIN_STEM_LENGTH` | 2 | 2 |
| `DEFAULT_MIN_ADVERB_STEM_LENGTH` | 3 | 3 |
| `DEFAULT_SEGMENTATION_MODULUS` | 10 | 1500 |
| `DEFAULT_PROPAGATED_MODULUS` | 10 | 300 |
| `DEFAULT_ADVERB_MODULUS` | 5 | 50 |
| `DEFAULT_UNINFLECTED_MODULUS` | 10 | 25 |
| `DEFAULT_ALTERNATION_MODULUS` | 10 | 500 |
| `DEFAULT_NON_ALPHA_MODULUS` | 10 | 10 |

- Używane są wartości z `dataclasses.py`: to z nich korzysta
  `InflectionalSegmentationOptions` (`:138-148`), a runner tworzy
  `InflectionalSegmentationOptions(...)` bez nadpisywania tych pól
  (`pipeline/runner/stage_tasks.py:157`). Stałe z `constants.py` nie są
  nigdzie importowane (`functions.py` i `__init__.py` importują stamtąd
  tylko kolumny i `MAX_*`/`MIN_*`).
- Wartości z `constants.py` (100, 1500, 300, ...) są **pierwotne**: tak
  wyglądał moduł przed podziałem (`e50e16a`, 2026-12-18), a kopia z innymi
  wartościami pojawiła się w `2c26e62` (2026-12-19, „consolidate
  dataclasses and types”). Efekt: domyślne parametry etapu 03d zmieniły
  się po cichu (np. próg prefiksu z 100 na 3 lemmaty, moduł próbki z
  1500 na 10).
- Komentarz o cyklu importów jest nieprawdziwy: `constants.py` niczego
  nie importuje, więc `dataclasses.py` może z niego importować bez cyklu.
  Analogiczny komentarz „Local type aliases to avoid circular imports” jest
  też w `compound_detection/dataclasses.py:17` (sprawdzić osobno).

Warianty rozważone (wybrany: **1**):

  1. **Zachować dzisiejsze zachowanie.** W `constants.py` ustawić wartości
     z `dataclasses.py` (3, 2, 3, 10, 10, 5, 10, 10, 10), usunąć duplikat,
     `dataclasses.py` importuje z `constants.py`. Wynik etapu bez zmian
     (`data/stages` identyczne bajt w bajt); refaktoryzacja czysta.
     **WYBRANY** (decyzja użytkownika 2026-12-20): REF nie zmienia wyniku.
  2. *(odrzucony, na razie nie robić)* **Przywrócić pierwotne wartości**
     (100, 1500, 300, 50, 25, 500).
     To zmienia domyślne parametry etapu 03d, więc zmienia jego wyniki i
     próbki w `data/stages/03d_inflections` (i etapy zależne: `04`).
     Wymaga przeliczenia etapów 03d i 04 (nie całego potoku) oraz
     osobnego commita z danymi. Robić jako osobne zadanie, nie w ramach
     tej refaktoryzacji.

- Kroki (jedna mała sesja): w `constants.py` zastąpić 6 różniących się
  wartości z tabeli tymi z `dataclasses.py` (`DEFAULT_MIN_STEM_LENGTH`,
  `DEFAULT_MIN_ADVERB_STEM_LENGTH` i `DEFAULT_NON_ALPHA_MODULUS` mają już
  te same: 2, 3 i 10), usunąć blok z komentarzem
  z `dataclasses.py`, dodać import tych stałych z `constants.py`
  (jeśli `ruff` wymaga, pod zwykłym importem, bo są używane w
  wartościach domyślnych pól, nie tylko w adnotacjach). Nie zmieniać
  adnotacji `: int` na stałych bez potrzeby. W komentarzu przy stałych w
  `constants.py` nie wspominać o cyklu importów.
- Do zachowania: `InflectionalSegmentationOptions()` ma te same wartości
  domyślne co przed zmianą (dodać asercję w teście albo sprawdzić
  ręcznie); `data/stages/03d_inflections` i etapy zależne identyczne
  bajt w bajt (`cmp` po uruchomieniu etapu 03d osobno).
- Weryfikacja: `ruff check --fix`, `ruff format`, `mypy --strict src
  tests`, `pytest`.
- Wiki: jeśli `agents/wiki/` podaje domyślne parametry etapu 03d,
  sprawdzić, czy zgadzają się z wybranym wariantem (osobny commit przez
  `git -C agents`).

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

### REF-35 — `BoundaryAcc`

- [x] Rozszerzyć klasę `BoundaryAcc` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`.
  (`BoundaryAcc.expand`; `expand_boundary_state` deleguje do metody.)

- `expand_boundary_state` (`functions.py:114`) dopisuje
  granice do czterech kolekcji akumulatora, odczytując indeks.
  Przenieść jako metodę `BoundaryAcc.expand(state, index)`.
- Aktualizować wywołanie w `collect_boundaries`; zachować
  reguły cięć prefiksowych/sufiksowych, listę następnych stanów
  i kolejność jej budowy.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
identyczne TSV, `SUMMARY.yaml` i CLI.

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

- [ ] Rozszerzyć klasę `UpstreamContext` w
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py`.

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

- [ ] Rozszerzyć klasę `Annotation` w
  `src/polmorfex/pipeline/manual_segmentations/annotation.py`.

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

### REF-43 — `SourceFile`

- [x] Rozszerzyć klasę `SourceFile` w
  `src/polmorfex/sources/dataclasses.py`.

- `manifest.py:54`, `parse_file_entry` → fabryka
  `SourceFile.from_mapping`. `download.py:112,136,100`,
  `verify_file`, `is_valid`, `fetch_verified` →
  metody weryfikacji i pobierania tego pliku.
- Zachować publiczne funkcje delegujące, błędy rozmiaru
  i hashów, SHA-1/SHA-256, weryfikację przed atomowym
  zastąpieniem oraz testy z `monkeypatch` na `download_file`.
  Generyczne `download_file`, `compute_digest`,
  `source_request` i `latest_sha1` pozostają funkcjami.

Weryfikacja — `test_sources.py`, `test_source_registry.py`, `test_word_readers.py`, `test_run_manifest.py`.

### REF-44 — `SourceInput`

- [x] Rozszerzyć klasę `SourceInput` w
  `src/polmorfex/readers/lexical/source_input/source_input.py`.

Zależności — REF-90.

- `split_input` (88) i `split_zip_members` (108)
  budują listy instancji; przenieść do fabryk
  `from_packed` oraz `from_zip_members`.
- `find_inputs` (136) nadal koordynuje wybór źródeł,
  parserów i liczby workerów. Zachować re-eksporty,
  wywołania w `source_input_reader.py`, offsety
  SGJP/PoliMorf, walidację i round-robin KORBA.

Numery linii w tym wpisie pochodzą sprzed podziału REF-95..REF-133; po nim szukać funkcji po nazwie.

Weryfikacja — `test_word_readers.py`, `test_korba_layers.py`.

### REF-45 — `RawSource`

- [x] Rozszerzyć klasę `RawSource` w
  `src/polmorfex/pipeline/word_extraction/raw_source.py`.

Zależności — REF-91.

- Klasa ma już `columns`, `ordered_files`, `records`.
  Przenieść `mergeable` (`source_words.py:130`) do
  metody sprawdzającej zgodność schematów.
- W `table_rows` (149) wydzielić bazową iterację
  nad wskazanymi plikami/tabelą jako metodę `RawSource`,
  współdzieląc ją z `records` i fabryką `Record`.
  Zachować kolejność plików, klucze próbek i numerację
  zdań/rekordów.
- Klasa jest współdzielona z `parsed_sources/` i
  ekstraktorami 00c. Uniknąć zależności zwrotnej od
  `source_words.py`; wybór ekstraktora, zapis i scalanie
  tabel pozostają funkcjami.

Numery linii w tym wpisie pochodzą sprzed podziału REF-95..REF-133; po nim szukać funkcji po nazwie.

Weryfikacja — `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_parsed_sources.py`; identyczne 00b i 00c.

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

- [ ] Rozszerzyć klasę `TableInfo` w
  `src/polmorfex/core/io/table_info.py`.

- `core/io/functions.py:47`, `table_info(path, rows)`
  oblicza hash i tworzy obiekt trzech pól. Przenieść
  do fabryki `TableInfo.from_file(path, rows)`.
- Przepiąć wywołania w `relation_tables/functions.py`,
  zachować publiczną funkcję jako delegację i użyć
  istniejącego `sources.compute_sha256`.

Weryfikacja — `test_core.py`, `test_public_projection.py`, `test_base_lemmas_and_relations.py`, `test_golden.py`.

### REF-48 — `FilterRule`

- [ ] Rozszerzyć klasę `FilterRule` w
  `src/polmorfex/core/filters/rules.py`.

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

- [ ] Rozszerzyć klasę `PipelineOptions` w
  `src/polmorfex/pipeline/runner/dataclasses.py`.

- `stage_range` (`runner/functions.py:59`) czyta
  `from_stage` i `to_stage`; przenieść do metody
  `PipelineOptions.stage_range()` korzystającej ze
  `STAGES` z constants.py.
- Zachować inkluzywny zakres, aliasy, błędy i delegujące
  dotychczasowe API. `stage_tasks`, `execute` oraz
  `run_pipeline` pozostają koordynacją etapów.

Weryfikacja — `test_cli.py`, `test_run_manifest.py`, `test_stage_boundaries.py`.

### REF-50 — `InflectionInputs`

- [x] Rozszerzyć klasę `InflectionInputs` w
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py`.

Zależności — REF-31.

Wykonano 2026-12-21. `load_inflection_inputs` przeniesiona jako
`InflectionInputs.load` (classmethod z lokalnym importem funkcji
etapu); sekcja `upstream_stage` z `inflection_summary` wydzielona
do `InflectionInputs.upstream_summary(infl_path)` razem z odciskiem
SHA-256 i licznikami par (w tym osobne pary cytowania nazw własnych).
Wywołania w `segment_inflections` i podsumowaniu zaktualizowane,
eksport `load_inflection_inputs` usunięty. Weryfikacja: `ruff check`,
`ruff format`, `mypy --strict src tests`, `pytest` (396 passed) —
bez błędów.

- `load_inflection_inputs` (`functions.py:719`) ładuje Stage 02,
  paradygmaty, aktywne słowa i pary cytowania do 10 pól.
  Zastąpić przez `InflectionInputs.load(opts)`.
- Przenieść sekcję `upstream_stage` z `inflection_summary` (880)
  do `upstream_summary(infl_path)`, razem z odciskiem wejścia
  i licznikami par. Zachować osobne pary cytowania nazw własnych.
- Zaktualizować wywołania w `segment_inflections` i podsumowaniu.

Weryfikacja — `test_inflectional_segmentation.py`, `test_golden.py` (03d),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-51 — `BuildCounters`

- [x] Rozszerzyć klasę `BuildCounters` w
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py`.

Zależności — REF-50.

Wykonano 2026-12-21. `record_clean_counters` i `write_count_tables`
przeniesione jako metody `BuildCounters` obok `record_morph`
(z zachowaniem masek źródeł, liczników i próbek wszystkich czterech
tabel zliczeń); sekcja `stats` z `inflection_summary` wydzielona do
`BuildCounters.stats_summary(tables)` (14 pozycji w dotychczasowej
kolejności, w tym zagnieżdżone posortowane liczniki; liczby wierszy
z obiektu tabel), a posortowane powody lingwistyczne do
`BuildCounters.linguistic_reasons()`. Wywołania w `record_segmentation`,
`segment_inflections` i `inflection_summary` podpięte do metod
(także dla nazw własnych), eksporty starych funkcji usunięte.
Weryfikacja: `ruff check`, `ruff format`, `mypy --strict src tests`,
`pytest` (396 passed) — bez błędów.

- `record_clean_counters` (`functions.py:485`) i
  `write_count_tables` (838) → metody obok `record_morph`.
  Zachować maski źródeł, liczniki i próbki wszystkich czterech
  tabel zliczeń.
- Z `inflection_summary` (880) wydzielić sekcję statystyk
  liczników i powodów lingwistycznych, np. `stats_summary(tables)`.
  Zachować 14 pozycji i ich kolejność, w tym zagnieżdżone
  posortowane liczniki. Liczby wierszy dostarcza obiekt tabel.
- Podpiąć metody do istniejącego kodu zapisu i podsumowania,
  zachowując wyniki także dla nazw własnych.

Weryfikacja — `test_inflectional_segmentation.py`, `test_golden.py` (03d),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-52 — `ProcessingContext`

- [x] Rozszerzyć klasę `ProcessingContext` w
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py`.

Zależności — REF-51, REF-50, REF-31.

- `write_propagated` (460), `record_segmentation` (512),
  `process_pair` (552) i `process_uninflected_identities` (623)
  z `functions.py` → metody korzystające z własnych pól, tabel
  oraz metod liczników.
- `build_contexts` (768) → fabryka budująca kontekst; usunąć
  pięcioelementową krotkę z dwóch kontekstów i trzech list
  odkrytych prefiksów/klityk. Zbudować kontekst nazw własnych
  przez istniejące `for_proper_names`, a prefiksy, `cond_clitics`
  i `person_clitics` odczytywać z właściwego kontekstu.
- `process_all` (816) → metoda koordynująca trzy pętle, z
  wykorzystaniem zwykłego i właściwego kontekstu nazw własnych.
  Zachować sortowanie i rozpoznawanie przysłówków.
- Dodać metodę sekcji odkrytych prefiksów/klityk. Połączyć metody
  sekcji z wcześniejszych zadań w zapis `SUMMARY.yaml`.
  Usunąć `inflection_summary` (880) z dziesięcioma argumentami
  i `# noqa: PLR0913`. Zachować kolejność kluczy, również sekcji
  `removed`. Czyste algorytmy, m.in. `base_stem`, `match_clitic`
  i `peel_clitics`, pozostają funkcjami.
- Przepiąć `segment_inflections` i aktualizować eksporty.

Weryfikacja — `test_inflectional_segmentation.py`, `test_golden.py` (03d),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-53 — `InflectionalSegmentationResult`

- [x] Rozszerzyć klasę `InflectionalSegmentationResult` w
  `src/polmorfex/pipeline/inflectional_segmentation/dataclasses.py`
  (`from_run`; `inflection_result` pozostaje delegujący).

Zależności — REF-52.

- `inflection_result` (`functions.py:953`) przepisuje 28 pól
  z tabel, liczników i ścieżek do wyniku. Przenieść składanie
  do fabryki `InflectionalSegmentationResult.from_run`.
- Użyć w `segment_inflections` metod gotowych klas. Zachować
  wszystkie pola i ich typy, w tym 19 odwołań `result.*` w CLI,
  pomiar czasu oraz wywołania runnera i testów.

Weryfikacja — `test_inflectional_segmentation.py`, `test_golden.py` (03d),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-54 — `Pair`

- [x] Rozszerzyć klasę `Pair` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`d36a2d1`: `Pair.from_table` z delegującym `affixed_pairs`.)

- `affixed_pairs` (`functions.py:66`) tworzy parę na podstawie
  wiersza relacji. Przenieść do fabryki/iteratora `Pair.from_table`
  lub klasycznej fabryki pojedynczej pary.
- Zachować obliczanie `split`, maskę źródeł, błędy typów afiksu
  i kolejność wierszy. Algorytmy `split_prefix` oraz
  `split_suffix` pozostają w warstwie morfologii.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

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

### REF-56 — `SortContext`

- [x] Rozszerzyć klasę `SortContext` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`0f04a51`: `SortContext.create`, `classify_direct_word`,
  `sort_words`, `write_morph_tables`.)

Zależności — REF-36; REF-55 jeżeli zostanie wprowadzona.

- Przenieść `classify_direct_word` (`functions.py:98`) do
  metody obok `record_morph`. `sort_words` (264) tworzy
  kontekst, lecz pętla odczytuje jego tabele, liczniki i `out`
  z zewnątrz; przenieść pętlę do metody przyjmującej `CutSets`.
- Przenieść `write_morph_tables` (206) jako metodę korzystającą
  z własnych liczników/masek morfów. Utrzymać kontekst dostępny
  po zapisie aktywnych tabel, bez ponownego zliczania.
- Zachować klasyfikację konfliktów, kolejność sortowania,
  normalizację źródeł i statystyki. Jeśli powstanie wspólny
  obiekt tabel, użyć go w kontekście.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-57 — `SortedOutputs`

- [x] Rozszerzyć klasę `SortedOutputs` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`0f04a51`: `write_several`, `write_ambiguous`, `write_uncut`.)

Zależności — REF-56.

- `write_deferred_tables` (`functions.py:159`) odczytuje
  `several`, `ambiguous` i `uncut`. Przenieść operacje
  piszące te trzy kolekcje do metod `SortedOutputs`, zwracających
  ich rzeczywiste podsumowania.
- Zachować zapis `wfn_only_bases` jako osobny krok, ponieważ
  zbiór WFN pochodzi ze zbierania cięć. Składanie wszystkich
  czterech podsumowań należy do REF-58.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-58 — `DeferredSummaries`

- [x] Rozszerzyć klasę `DeferredSummaries` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`7bc8d44`: `DeferredSummaries.write` i `summary_tables`.)

Zależności — REF-57.

- W `functions.py:159`, `write_deferred_tables` składa
  cztery podsumowania po zapisie kolekcji. Dodać fabrykę
  `DeferredSummaries.write` wykorzystującą metody
  `SortedOutputs` i zapis listy WFN.
- Zwracać sekcję własnych tabel w kolejności dotychczasowej
  `segmentation_summary` (392): ambiguous, several, no_cut,
  wfn_only_bases. Przepiąć odczyt podsumowań w kontekście.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-59 — `SegmentationCounts`

- [x] Rozszerzyć klasę `SegmentationCounts` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`7bc8d44`: `SegmentationCounts.from_outputs` i `summary_fields`.)

Zależności — REF-36, REF-57.

- Końcówka `segment_derivations` (`functions.py:460`) składa
  pięć pól z liczników cięć i `SortedOutputs`. Dodać
  `SegmentationCounts.from_outputs`, zachowując sortowanie
  liczników powodów i liczbę odłożonych/brakujących cięć.
- Dodać metody sekcji liczników używanych w
  `segmentation_summary` (392) i `segmentation_result` (435).
  Wykorzystywać te same liczby i słowniki w obu miejscach.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-60 — `DerivationalSegmentationResult`

- [x] Rozszerzyć klasę `DerivationalSegmentationResult` w
  `src/polmorfex/pipeline/derivational_segmentation/dataclasses.py`.
  (`724c96f`: `DerivationalSegmentationResult.from_run`.)

Zależności — REF-30.

- `segmentation_result` (`functions.py:435`) tworzy wynik
  o 14 polach z kontekstu i czasu. Przenieść do fabryki
  `DerivationalSegmentationResult.from_run`, korzystającej
  z przygotowanych podsumowań i liczników.
- Zastąpić wywołanie w `segment_derivations`; zachować
  wszystkie pola publicznego wyniku, ich typy oraz
  odwołania w CLI, runnerze i testach.

Weryfikacja — `test_derivational_segmentation.py`, `test_golden.py` (03b),
identyczne TSV, `SUMMARY.yaml` i CLI.

### REF-61 — `Boundaries`

- [x] Rozszerzyć klasę `Boundaries` w
  `src/polmorfex/pipeline/compound_detection/dataclasses.py`.
  (`Boundaries.valid_chain_end`, `Boundaries.interfix_allowed`;
  wyszukiwanie łańcucha korzysta z metod.)

Zależności — REF-35.

- Przenieść `valid_chain_end` (`functions.py:204`) oraz
  `interfix_allowed` (234) do metod tej niemutowalnej klasy.
  Własne granice, cięcia wewnętrzne i sufiksy odczytywać
  przez `self`.
- Przepiąć wyszukiwanie łańcucha, zachowując wszystkie warunki
  dopuszczenia końca oraz zakaz błędnego początku interfiksu.

Weryfikacja — `test_compound_detection.py`, `test_golden.py` (03c),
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

- [ ] Rozszerzyć klasę `TypedSpan` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`.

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

- [ ] Rozszerzyć klasę `RoleStats` w
  `src/polmorfex/pipeline/morph_stats/dataclasses.py`.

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

- [ ] Rozszerzyć klasę `InflSegRow` w
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py`.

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

- [ ] Rozszerzyć klasę `MorphInventoryResult` w
  `src/polmorfex/pipeline/morph_inventory/dataclasses.py`.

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

### REF-90 — `SourceManifest`

- [x] Rozszerzyć klasę `SourceManifest` w
  `src/polmorfex/sources/dataclasses.py`.

Zależności — REF-43.

- `manifest.py:105,164`, `load_manifest` i
  `resolve_file_path` → `load` oraz `resolve_file`.
  `declared_files` (`readers/base/files.py:92`) →
  metoda rozwiązująca ścieżki plików według sufiksu.
- `sync_file` (`sync.py:39`) → metoda manifestu korzystająca
  z metod `SourceFile`; zachować wybór algorytmu, statusy
  git/local/external. Wykorzystać metody ścieżek w
  `manifest_fingerprints` i `source_fingerprints`
  z `pipeline/run_manifest/functions.py:81,91` bez
  przenoszenia polityki odcisków przebiegu do manifestu.
- Zachować delegujące API, kontrolę wyjścia poza katalog,
  błędy i obsługę plików brakujących. Wyszukiwanie i
  synchronizacja kolekcji manifestów pozostają funkcjami.

Weryfikacja — `test_sources.py`, `test_source_registry.py`, `test_word_readers.py`, `test_run_manifest.py`.

### REF-91 — `Record`

- [x] Rozszerzyć klasę `Record` w
  `src/polmorfex/pipeline/word_extraction/dataclasses.py`.

- `cells` (249) → `Record.values_for(columns)`
  (nazwa `cells` jest polem). `read_raw_records` (131)
  → fabryka iteratora w klasie lub jej delegujące API.
- Zachować brakujące wartości, poprzednią obsługę JSONL
  i TSV, rekonstrukcję kolumn i tablic oraz numer rekordu.
  Specyficzne dla źródeł funkcje CCPL/KORBA pozostają
  w adapterach.

(Wykonano 2026-12-21: `Record.values_for(columns)` oraz
fabryka `Record.read(path, file, table, summary)` delegująca
do `read_raw_records`; `RawSource.records` i
`source_words.table_rows` korzystają z fabryki, funkcja
`cells` z `native.py` usunięta, a jej wywołania przepięte
na metodę.)

Numery linii w tym wpisie pochodzą sprzed podziału REF-95..REF-133; po nim szukać funkcji po nazwie.

Weryfikacja — `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_parsed_sources.py`; identyczne 00b i 00c.

### REF-92 — `Reshape`

- [x] Rozszerzyć klasę `Reshape` w
  `src/polmorfex/pipeline/source_words/reshape.py`.
  (Wykonano 2026-12-21: `lifted` stało się fabryką
  `Reshape.lifted`; obliczanie kolumn/opisu (`export_columns`,
  `describe`) i przekształcanie rekordów (`rows_for`) przeniesione
  do metod klasy; splitter tworzy się raz na tabelę w `table_rows`,
  stan splittera i klucz próbki bez zmian; `export_table` i
  `export_source` nadal zarządzają zapisem.)

Zależności — REF-45.

- `lifted` (`source_words.py:67`) → fabryka
  `Reshape.lifted`.
- `table_rows` (149) i `export_table` (198) pobierają
  splitter, opis kolumn, tokeny i podział. Przenieść
  obliczanie opisu/kolumn i przekształcenie rekordów
  do metod klasy. Splitter ma powstawać raz na tabelę,
  zachować jego stan i identyczny klucz próbki.
- Obsłużyć źródła bez `Reshape`. `export_table` i
  `export_source` (263) nadal zarządzają zapisem.
  Dostosować ścieżki przy realizacji REF-14, jeżeli
  wcześniej powstanie pakiet `source_words/`.

Numery linii w tym wpisie pochodzą sprzed podziału REF-95..REF-133; po nim szukać funkcji po nazwie.

Weryfikacja — `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_parsed_sources.py`; identyczne 00b i 00c.

### REF-93 — `TsvSampling`

- [ ] Rozszerzyć klasę `TsvSampling` w
  `src/polmorfex/core/io/tsv_sampling.py`.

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

- [ ] Rozszerzyć klasę `StageSpec` w
  `src/polmorfex/pipeline/run_manifest/dataclasses.py`.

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

### REF-95 — `token_rows.py` → pakiet `token_rows/`

- [x] Zamienić `src/polmorfex/pipeline/token_rows.py` w pakiet `src/polmorfex/pipeline/token_rows/` bez
  dzielenia treści (jak REF-14a). (Wykonano 2026-12-20: `git mv` do
  `token_rows/functions.py` bez zmian kodu, tylko konwencjonalny docstring
  modułu zamiast przeniesionego; docstring przeniesiony do `__init__.py`
  z re-eksportem i `__all__` (`INDEX`, `RECORD`, `SUMMARY_KEY`, `TokenRows`,
  `refuse`); `CODE_GROUPS`: `"token_rows.py"` → `"token_rows"` w 00b, 00c
  i 04; link w README na pakiet; ruff, mypy --strict i 295 testów czyste.)

- Utworzyć `token_rows/functions.py` z całą dotychczasową treścią pliku
  (bez zmian kodu) oraz `token_rows/__init__.py`, który re-eksportuje
  dokładnie to samo publiczne API co dziś, z `__all__` (tylko nazwy własne
  pakietu, bez nowych re-eksportów z `pipeline.types` ani
  `pipeline.constants`). Docstring modułu przenieść do `__init__.py`.
- `CODE_GROUPS` w `pipeline/run_manifest/constants.py`: `"token_rows.py"` → `"token_rows"` w grupach `00b`, `00c` i `04`. Wpis
  z `.py` po zamianie wskazuje nieistniejący plik i `compute_sha256`
  się wywali.
- Importerzy do sprawdzenia (`grep -rn "token_rows" src tests`): `word_extraction.py:23`, `source_words.py:39`, `ccpl_table.py:24`, `tests/test_token_rows.py:20` (importują `INDEX`, `RECORD`, `TokenRows`).
  Testy łatają atrybuty modułu: celem `monkeypatch` ma być moduł, w którym
  funkcja jest wywoływana (po zamianie `token_rows.functions`).
- Kolejne issue tej grupy wydzielają z `functions.py` po jednym module.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_token_rows.py`, `test_source_words.py`, `test_korba_layers.py`; 00b i 00c identyczne.

### REF-96 — `token_rows/constants.py`

- [x] Wydzielić stałe `SUMMARY_KEY`, `RECORD` i `INDEX`
  (`token_rows.py:24-26`) do `src/polmorfex/pipeline/token_rows/constants.py`.
  (Wykonano 2026-12-20: wartości bez zmian; `functions.py` importuje je z
  `constants.py`, a `__init__.py` re-eksportuje `INDEX` i `RECORD` —
  `SUMMARY_KEY` używany jest tylko wewnątrz pakietu, więc zniknął z
  re-eksportu; ruff, mypy --strict i 295 testów czyste.)

Zależności — REF-95.

- Wydzielić tylko te trzy stałe napisowe; `functions.py` importuje je z
  `constants.py`, a `__init__.py` re-eksportuje `INDEX` i `RECORD`
  (używają ich `word_extraction.py` i `tests/test_token_rows.py`).
- Wartości bez zmian: `"token_rows"`, `"sentence"`, `"token_index"` są
  zapisane w `SUMMARY.yaml` etapu 00b i nazwach kolumn.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_token_rows.py`, `test_source_words.py`, `test_korba_layers.py`; 00b i 00c identyczne.

### REF-97 — `token_rows/token_rows.py` (`TokenRows`)

- [x] Wydzielić klasę `TokenRows` (`token_rows.py:36`, ok. 100 linii) do
  `src/polmorfex/pipeline/token_rows/token_rows.py`.
  (Wykonano 2026-12-20: treść klasy bez zmian; `refuse` zostaje w
  `functions.py` i klasa importuje go stamtąd; `__init__.py` re-eksportuje
  `TokenRows`; importery nie wymagały zmian; ruff, mypy --strict i 295
  testów czyste.)

Zależności — REF-96.

- Klasa ma metody (`columns_of`, `describe`, fabryka `from_summary`,
  `explode`, `listed`, `marked`), więc leży w osobnym pliku (konwencja
  REF-17..REF-24). W `functions.py` zostaje `refuse` (`:29`), z którego
  klasa korzysta; importować go z `functions.py` (nie z `__init__.py`).
- Zależności `TokenRows` od `lifted_tables.json_text` zostają bez zmian
  (po REF-98..REF-104 importować z odpowiedniego modułu pakietu
  `lifted_tables`).
- `__init__.py` re-eksportuje `TokenRows`; `ccpl_table`, `source_words`,
  `word_extraction` i testy importują `TokenRows` z `pipeline.token_rows`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_token_rows.py`, `test_source_words.py`, `test_korba_layers.py`; 00b i 00c identyczne.

### REF-98 — `lifted_tables.py` → pakiet `lifted_tables/`

- [x] Zamienić `src/polmorfex/pipeline/lifted_tables.py` w pakiet `src/polmorfex/pipeline/lifted_tables/` bez
  dzielenia treści (jak REF-14a).
  (Wykonano 2026-12-20: `git mv` do `lifted_tables/functions.py` bez zmian
  kodu, konwencjonalny docstring modułu; `__init__.py` z przeniesionym
  docstringiem i re-eksportem wszystkich 46 publicznych nazw z `__all__`
  (tylko nazwy własne pakietu); `CODE_GROUPS`: `"lifted_tables.py"` →
  `"lifted_tables"` w grupach 00b, 00c i 04; importery i testy bez zmian —
  `source_words.py` używa atrybutów pakietu (`lifted_tables.LIFTS`,
  `lifted_tables.splitter`), a testy nie łatają atrybutów tego modułu;
  ruff, mypy --strict (221 plików) i 295 testów czyste.)

- Utworzyć `lifted_tables/functions.py` z całą dotychczasową treścią pliku
  (bez zmian kodu) oraz `lifted_tables/__init__.py`, który re-eksportuje
  dokładnie to samo publiczne API co dziś, z `__all__` (tylko nazwy własne
  pakietu, bez nowych re-eksportów z `pipeline.types` ani
  `pipeline.constants`). Docstring modułu przenieść do `__init__.py`.
- `CODE_GROUPS` w `pipeline/run_manifest/constants.py`: `"lifted_tables.py"` → `"lifted_tables"` w grupach `00b`, `00c` i `04`. Wpis
  z `.py` po zamianie wskazuje nieistniejący plik i `compute_sha256`
  się wywali.
- Importerzy do sprawdzenia (`grep -rn "lifted_tables" src tests`): `token_rows.py:19` (`json_text`), `word_extraction.py:18`, `source_words.py:38` (`lifted_tables.LIFTS`, `splitter`), `manual_segmentations/functions.py:18` (`SEPARATOR`, `escape`, `join_object`, `part`), `tests/test_source_words.py:15`.
  Testy łatają atrybuty modułu: celem `monkeypatch` ma być moduł, w którym
  funkcja jest wywoływana (po zamianie `lifted_tables.functions`).
- Plik ma 861 linii; ok. 370 z nich to tablice kluczy źródeł (REF-99, REF-100).
- Kolejne issue tej grupy wydzielają z `functions.py` po jednym module.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_manual_segmentations.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-99 — `lifted_tables/constants.py`

- [x] Wydzielić stałe do `src/polmorfex/pipeline/lifted_tables/constants.py`.
  (Wykonano 2026-12-20: dziewięć stałych ogólnych (`SEPARATOR`..`ESCAPED_KEY`)
  i siedem stałych pojedynczych źródeł (`XML_NS`, `NKJP_NS`,
  `KORBA_ATTRIBUTES`, `KORBA_CHILDREN`, `OBSERVATORIUM_LABELS`,
  `OBSERVATORIUM_SKIP`, `UD_FEATURES`) przeniesione bez zmian wartości;
  `functions.py` importuje je z `constants.py`, a `__init__.py` re-eksportuje
  je pod nowym adresem (z `SEPARATOR` dla `manual_segmentations`). Aliasy
  `Keys` i `Splitter` przeniesione do `pipeline/types.py` (konwencja
  `1cc89e9`) i zniknęły z `__all__` pakietu (nikt ich spoza pakietu nie
  używa). Tablice Kaikki zostają w `functions.py` do REF-100. ruff,
  mypy --strict (222 plików) i 295 testów czyste.)

Zależności — REF-98.

- Stałe ogólne (`lifted_tables.py:46-54`): `SEPARATOR`, `GROUP_SEPARATOR`,
  `FEATURE_SEPARATOR`, `LISTS_KEY`, `OBJECTS_KEY`, `FEATURES_KEY`,
  `LABELLED_KEY`, `LABEL_VALUES`, `ESCAPED_KEY`.
- Stałe pojedynczych źródeł z końca pliku (`:488-569`): `XML_NS`,
  `NKJP_NS`, `KORBA_ATTRIBUTES`, `KORBA_CHILDREN`,
  `OBSERVATORIUM_LABELS`, `OBSERVATORIUM_SKIP`, `UD_FEATURES`.
  Tablice Kaikki (`:570-808`) idą osobno (REF-100).
- Aliasy `Keys` i `Splitter` (`:56-57`) przenieść do
  `pipeline/types.py` (konwencja `1cc89e9`: aliasy `type` nie leżą w
  pakietach); importować je tam, gdzie są używane.
- `__init__.py` re-eksportuje `SEPARATOR` (używa go
  `manual_segmentations/functions.py`) oraz pozostałe nazwy publiczne.
- Wartości bez zmian: klucze `*_KEY` trafiają do `SUMMARY.yaml` etapu
  00b.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_manual_segmentations.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-100 — `lifted_tables/kaikki_keys.py`

- [x] Wydzielić tablice kluczy Kaikki (`lifted_tables.py:570-808`) do
  `src/polmorfex/pipeline/lifted_tables/kaikki_keys.py`.
  (Wykonano 2026-12-20: sześć tablic (`KAIKKI_EN_LISTS`, `KAIKKI_PL_LISTS`,
  `KAIKKI_EN_SKIP`, `KAIKKI_PL_SKIP`, `KAIKKI_EN_DROP`, `KAIKKI_PL_DROP`)
  przeniesione 1:1 — kolejność kluczy bez zmian, potwierdzone `diff`em z
  blokiem z `git show HEAD:...`; `functions.py` importuje je z
  `kaikki_keys.py`, a `__init__.py` przestał je re-eksportować (nikt
  spoza pakietu ich nie używa). ruff, mypy --strict (223 plików) i 295
  testów czyste.)

Zależności — REF-99.

- Nazwy: `KAIKKI_EN_LISTS`, `KAIKKI_PL_LISTS`, `KAIKKI_EN_SKIP`,
  `KAIKKI_PL_SKIP`, `KAIKKI_EN_DROP`, `KAIKKI_PL_DROP` (ok. 240 linii
  danych). To jedyne duże zbiory danych w pliku, a każdy opisuje jedno
  źródło (wiktionary EN/PL), więc nie należą do `constants.py`.
- Kolejność kluczy w tuplach i słownikach musi zostać bez zmian: kolejność
  kolumn trafia do 00b/00c i do `SUMMARY.yaml`.
- Importuje je tylko `LIFTS` (REF-104), a `kept_keys` dostaje je jako
  argumenty. Nie re-eksportować w `__init__.py` (nikt spoza pakietu
  ich nie używa; sprawdzić `grep -rn KAIKKI_ src tests`).

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_manual_segmentations.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-101 — `lifted_tables/spread.py`

- [x] Wydzielić funkcje rozkładające komórki na kolumny kluczy
  (`lifted_tables.py:223-348`) do `src/polmorfex/pipeline/lifted_tables/spread.py`.

Zależności — REF-99.

- Funkcje: `spread_list`, `check_labelled`, `spread_labelled`,
  `spread_features`, `spread_object`. Używa ich metoda `Lift.spread`, więc
  moduł musi powstać przed `lift.py` (REF-103).
- Importy z `functions.py`: `part`, `refuse`, `escape`/`unescape`,
  `json_text`; stałe z `constants.py`. Nie importować z `lift.py` (cykl).
- Zachować komunikaty błędów (`refuse`), kolejność kluczy i obsługę
  `null`/brakujących kluczy; to samo wejście ma dać te same komórki.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_manual_segmentations.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-102 — `lifted_tables/join.py`

- [x] Wydzielić funkcje składające komórki z powrotem
  (`lifted_tables.py:349-487`) do `src/polmorfex/pipeline/lifted_tables/join.py`.

Zależności — REF-99.

- Funkcje: `original_columns`, `lifted_columns`, `join_cells`,
  `join_column`, `join_labelled`, `join_features`, `join_list`,
  `join_object`. To strona etapu 00c: `manual_segmentations/functions.py`
  importuje `join_object`, a `parsed_sources` przez `word_extraction`.
- `__init__.py` re-eksportuje wszystkie nazwy publiczne (zwłaszcza
  `join_object`), żeby importy z `pipeline.lifted_tables` działały.
- Nie importować z `lift.py` (cykl); używa tylko `functions.py` i
  `constants.py`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_manual_segmentations.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-103 — `lifted_tables/lift.py` (`Lift`)

- [x] Wydzielić klasę `Lift` (`lifted_tables.py:90-222`) do
  `src/polmorfex/pipeline/lifted_tables/lift.py`.

Zależności — REF-101.

- Klasa ma metody (`keys_of`, `leaves_of`, `columns_of`,
  `json_columns_of`, `describe`, `split_cells`, `spread`), więc leży w
  osobnym pliku. Importuje funkcje `spread_*` z `spread.py` oraz `part` z
  `functions.py`.
- `LIFTS` (`:818`) tworzy instancje `Lift`; zostaje do REF-104.
  Do tego czasu `functions.py` importuje `Lift` z `lift.py`, a `LIFTS` i
  `splitter` zostają tam, gdzie są.
- `__init__.py` re-eksportuje `Lift`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_manual_segmentations.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-104 — `lifted_tables/registry.py` (`LIFTS`, `splitter`)

- [x] Wydzielić rejestr `LIFTS` i `splitter`
  (`lifted_tables.py:818-861`) do `src/polmorfex/pipeline/lifted_tables/registry.py`.

Zależności — REF-103, REF-100.

- Rejestr nie może leżeć w `constants.py`: tworzy `Lift(...)`, a
  `Lift` używa stałych (cykl). `kept_keys` (`:809`) zostaje w
  `functions.py` i jest importowane do rejestru.
- Zachować klucze `LIFTS` (dziewięć źródeł) i ich kolejność: porządek
  kolumn zależy od definicji, a `source_words.py` iteruje po
  `lifted_tables.LIFTS`.
- `__init__.py` re-eksportuje `LIFTS` i `splitter`
  (`source_words.py` używa `lifted_tables.LIFTS` i `lifted_tables.splitter`).

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_manual_segmentations.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-105 — `ccpl_table.py` → pakiet `ccpl_table/`

- [x] Zamienić `src/polmorfex/pipeline/ccpl_table.py` w pakiet `src/polmorfex/pipeline/ccpl_table/` bez
  dzielenia treści (jak REF-14a). (Wykonano 2026-12-20: `git mv` do
  `ccpl_table/functions.py` bez zmian kodu, tylko konwencjonalny docstring
  modułu zamiast przeniesionego; docstring przeniesiony do `__init__.py`
  z re-eksportem i `__all__` (18 nazw własnych pakietu, bez `TokenRows`
  z `token_rows`); `CODE_GROUPS`: `"ccpl_table.py"` → `"ccpl_table"` w 00b;
  ruff, mypy --strict i 295 testów czyste. Zgłoszenie: `word_extraction.py`
  (w 00c i 04) importuje `build_token` z `ccpl_table`, a `CODE_GROUPS`
  wymienia pakiet tylko w 00b, więc odcisk kodu 00c/04 nie wykryje w nim
  zmian; link w `README.md` do `ccpl_table.py` wymaga aktualizacji na
  pakiet.)

- Utworzyć `ccpl_table/functions.py` z całą dotychczasową treścią pliku
  (bez zmian kodu) oraz `ccpl_table/__init__.py`, który re-eksportuje
  dokładnie to samo publiczne API co dziś, z `__all__` (tylko nazwy własne
  pakietu, bez nowych re-eksportów z `pipeline.types` ani
  `pipeline.constants`). Docstring modułu przenieść do `__init__.py`.
- `CODE_GROUPS` w `pipeline/run_manifest/constants.py`: `"ccpl_table.py"` → `"ccpl_table"` w grupie `00b`. Wpis
  z `.py` po zamianie wskazuje nieistniejący plik i `compute_sha256`
  się wywali.
- Importerzy do sprawdzenia (`grep -rn "ccpl_table" src tests`): `source_words.py:38` (`ccpl_table.COLUMNS`, `JSON_COLUMNS`, `TOKEN_ROWS`, `split_record`), `word_extraction.py:17` (`build_token`), `tests/test_token_rows.py:9`, `tests/test_source_words.py:9`.
  Testy łatają atrybuty modułu: celem `monkeypatch` ma być moduł, w którym
  funkcja jest wywoływana (po zamianie `ccpl_table.functions`).
- Uwaga: `CODE_GROUPS` wymienia `ccpl_table.py` tylko w `00b`, a `word_extraction.py` (etap 00c) importuje `build_token` z tego modułu. Sprawdzić, czy `00c` i `04` też powinny go wymieniać (odcisk kodu nie wykryje zmian w nim); zmianę zgłosić, nie robić po cichu.
- Kolejne issue tej grupy wydzielają z `functions.py` po jednym module.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_token_rows.py`, `test_source_words.py`; 00b i 00c identyczne.

### REF-106 — `ccpl_table/constants.py`

- [x] Wydzielić stałe (`ccpl_table.py:26-52`) do
  `src/polmorfex/pipeline/ccpl_table/constants.py`.

Wykonano 2026-12-20: stałe przeniesione bez zmian do
`src/polmorfex/pipeline/ccpl_table/constants.py` (instancja `TOKEN_ROWS`
tworzona z importowanego `TokenRows`, bez cyklu); `functions.py`
importuje je z `constants`, a `__init__.py` re-eksportuje `COLUMNS`,
`JSON_COLUMNS`, `TOKEN_ROWS` i pozostałe nazwy publiczne. Bramki:
`ruff check --fix`, `ruff format`, `mypy --strict src tests`,
`pytest` (295 passed), `polmorfex --help`.

Zależności — REF-105, REF-97.

- Stałe: `SENTENCE_COLUMNS`, `COLUMNS`, `JSON_COLUMNS`, `TOKEN_COLUMNS`,
  `TOKEN_ROWS` (instancja `TokenRows`, importowana z pakietu
  `token_rows`, bez cyklu), `LISTED`, `NS`, `ERROR_KEYS`, `RECORD_KEYS`,
  `CHILD_KEYS`, `TOKEN_KEYS`, `DISAMBIGUATED`.
- `__init__.py` re-eksportuje `COLUMNS`, `JSON_COLUMNS`, `TOKEN_ROWS`
  (używa ich `source_words.py`) i pozostałe nazwy publiczne.
- Kolejność kolumn bez zmian; trafia do 00b/00c.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_token_rows.py`, `test_source_words.py`; 00b i 00c identyczne.

### REF-107 — `ccpl_table/tokens.py`

- [x] Wydzielić funkcje tokenów (`ccpl_table.py:67-152`) do
  `src/polmorfex/pipeline/ccpl_table/tokens.py`.

Wykonano 2026-12-20: `blank`, `text_of`, `split_token` i `build_token`
przeniesione bez zmian do `src/polmorfex/pipeline/ccpl_table/tokens.py`;
`functions.py` zostaje z `json_text`, `check` i `split_record`, a
`split_record` importuje `split_token` lokalnie (unikł cyklu
`functions` ↔ `tokens`; `tokens` importuje `check` z góry).
`__init__.py` re-eksportuje te same nazwy. Bramki: `ruff check --fix`,
`ruff format`, `mypy --strict src tests`, `pytest` (295 passed),
`polmorfex --help`.

Zależności — REF-106.

- Funkcje: `blank`, `text_of`, `split_token`, `build_token`. W
  `functions.py` zostają `json_text`, `check` i `split_record`
  (rekord zdania), które wołają funkcje tokenów.
- `build_token` jest importowany spoza pakietu przez
  `word_extraction.py` (etap 00c); `__init__.py` re-eksportuje go.
- Zachować komunikaty błędów `check` i brak zmian w kolejności kluczy
  tokena.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_token_rows.py`, `test_source_words.py`; 00b i 00c identyczne.

### REF-108 — `word_extraction.py` → pakiet `word_extraction/`

- [x] Zamienić `src/polmorfex/pipeline/word_extraction.py` w pakiet `src/polmorfex/pipeline/word_extraction/` bez
  dzielenia treści (jak REF-14a). (Wykonano 2026-12-20: `git mv` do
  `word_extraction/functions.py` bez zmian kodu, tylko konwencjonalny
  docstring modułu; docstring przeniesiony do `__init__.py` z re-eksportem
  i `__all__` (wszystkie nazwy własne modułu, w tym `Extractor`);
  `CODE_GROUPS`: `"word_extraction.py"` → `"word_extraction"` w 00b, 00c
  i 04; importerzy nie wymagali zmian (brak monkeypatchy tego modułu);
  ruff, mypy --strict i 295 testów czyste.)

- Utworzyć `word_extraction/functions.py` z całą dotychczasową treścią pliku
  (bez zmian kodu) oraz `word_extraction/__init__.py`, który re-eksportuje
  dokładnie to samo publiczne API co dziś, z `__all__` (tylko nazwy własne
  pakietu, bez nowych re-eksportów z `pipeline.types` ani
  `pipeline.constants`). Docstring modułu przenieść do `__init__.py`.
- `CODE_GROUPS` w `pipeline/run_manifest/constants.py`: `"word_extraction.py"` → `"word_extraction"` w grupach `00b`, `00c` i `04`. Wpis
  z `.py` po zamianie wskazuje nieistniejący plik i `compute_sha256`
  się wywali.
- Importerzy do sprawdzenia (`grep -rn "word_extraction" src tests`): `source_words.py:40`, `parsed_sources/functions.py:51` (`RawSource`, `extract_words`), `manual_segmentations/functions.py:47` (`unescape`), `tests/test_word_readers.py:22`, `tests/test_source_registry.py:31` i `tests/test_parsed_sources.py:23` (`SOURCE_READERS`), `tests/test_korba_layers.py:13` (`korba_documents`), `tests/test_token_rows.py:21`, `tests/test_source_words.py:26`, `tests/test_run_manifest.py:43`.
  Testy łatają atrybuty modułu: celem `monkeypatch` ma być moduł, w którym
  funkcja jest wywoływana (po zamianie `word_extraction.functions`).
- Plik ma 891 linii; po całej grupie (REF-108..REF-123) w `functions.py` zostaje `extract_words`. Zależy od `token_rows`, `lifted_tables` i `ccpl_table` (importuje `json_text`, `build_token`, `INDEX`, `RECORD`), więc robić po ich grupach.
- Kolejne issue tej grupy wydzielają z `functions.py` po jednym module.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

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

### REF-110 — `word_extraction/cells.py`

- [x] Wydzielić funkcje komórek (`word_extraction.py:49-80`) do
  `src/polmorfex/pipeline/word_extraction/cells.py`.

Zależności — REF-109.

- Funkcje: `escape`, `unescape`, `json_text`, `cell_value`. Używają ich
  prawie wszystkie ekstraktory, więc moduł musi powstać pierwszy po
  `constants.py`.
- `manual_segmentations/functions.py:47` importuje `unescape` z
  `pipeline.word_extraction`; `__init__.py` re-eksportuje `unescape`
  (i `escape`, `json_text`, `cell_value`).
- `json_text` jest też w `lifted_tables` i `ccpl_table`; to osobne
  duplikaty (inne warianty w `raw_sources`), nie scalać.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-111 — `word_extraction/dataclasses.py` (`Record`)

- [x] Wydzielić klasę `Record` (`word_extraction.py:82`) do
  `src/polmorfex/pipeline/word_extraction/dataclasses.py`.

  (Wykonano 2026-12-20: klasę `Record` przeniesiono do
  `word_extraction/dataclasses.py`; `functions.py` importuje ją z
  `dataclasses.py`, a `__init__.py` re-eksportuje `Record` z
  `dataclasses.py`. ruff, mypy --strict i 379 testów czyste.)

Zależności — REF-109.

- `Record` to mała klasa danych bez logiki (`file`, `table`, `number`,
  `cells`), więc idzie do `dataclasses.py` (konwencja: małe klasy danych
  w jednym pliku). REF-91 rozszerzy ją o metody.
- `__init__.py` re-eksportuje `Record`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-112 — `word_extraction/raw_records.py`

- [x] Wydzielić czytanie rekordów (`word_extraction.py:131-182`) do
  `src/polmorfex/pipeline/word_extraction/raw_records.py`.

  (Wykonano 2026-12-20: `read_raw_records` i `native_columns` przeniesione
  do `word_extraction/raw_records.py`; `functions.py` importuje je z
  `raw_records.py` (`Record` został tylko w adnotacjach, więc
  TYPE_CHECKING), a `__init__.py` re-eksportuje obie funkcje z
  `raw_records.py`. Zachowane: strumieniowe czytanie, obsługa `.useg`
  i `annotation_json`, numeracja rekordów od 1. ruff, mypy --strict
  i 379 testów czyste.)

Zależności — REF-110, REF-111.

- Funkcje: `read_raw_records` (JSONL i dawny TSV do komórek 00b) oraz
  `native_columns`. Używa ich `RawSource.records` (REF-113) i
  `source_words.py` (`read_raw_records`).
- Importuje `INDEX` i `RECORD` z pakietu `token_rows` (używa ich przy
  rozbijaniu zdań na tokeny).
- Zachować strumieniowe czytanie (nie materializować pliku), obsługę
  `.useg` i `annotation_json` oraz numerację rekordów od 1.
- `__init__.py` re-eksportuje `read_raw_records` i `native_columns`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-113 — `word_extraction/raw_source.py` (`RawSource`)

- [x] Wydzielić klasę `RawSource` (`word_extraction.py:92-130`) do
  `src/polmorfex/pipeline/word_extraction/raw_source.py`.

  (Wykonano 2026-12-20: klasę `RawSource` przeniesiono do
  `word_extraction/raw_source.py`; `functions.py` importuje ją z
  `raw_source.py`, a `__init__.py` re-eksportuje `RawSource` z
  `raw_source.py`. Zachowane: `READERS_BY_ID` jako źródło kolejności
  plików i brak zależności od `source_words`. ruff, mypy --strict
  i 379 testów czyste.)

Zależności — REF-112.

- Klasa ma metody (`columns`, `ordered_files`, `records`), więc leży w
  osobnym pliku. Jest współdzielona z `parsed_sources` (etap 00c) i
  ekstraktorami; nie wprowadzać zależności od `source_words`.
- Zachować `READERS_BY_ID` jako źródło kolejności plików. REF-45
  rozszerzy tę klasę o metody; po tym issue edytuje się już
  `word_extraction/raw_source.py`.
- `__init__.py` re-eksportuje `RawSource`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-114 — `word_extraction/word_table.py` (`WordTable`)

- [x] Wydzielić klasę `WordTable` (`word_extraction.py:183-240`) do
  `src/polmorfex/pipeline/word_extraction/word_table.py`.

Zależności — REF-109, REF-110, REF-111.

- Klasa zapisuje `words.tsv` i próbkę (`start`, `write`) przez
  `SampledTsvWriter`; używa `BASE_COLUMNS`, `SAMPLE_MODULUS`, `escape` i
  `Record`.
- Zachować walidację duplikatów kolumn, szerokość wiersza i jawny
  `public_sources=0`.
- `__init__.py` re-eksportuje `WordTable`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-115 — `word_extraction/xml_nodes.py`

- [x] Wydzielić funkcje węzłów XML (`word_extraction.py:324-348`) do
  `src/polmorfex/pipeline/word_extraction/xml_nodes.py`.

  (Wykonano 2026-12-20: `tag_name`, `children`, `text` i `child_text`
  przeniesione do `word_extraction/xml_nodes.py`; `functions.py`
  importuje `child_text`, `children` i `text` z `xml_nodes.py`, a
  `__init__.py` re-eksportuje wszystkie cztery nazwy z `xml_nodes.py`.
  `raw_sources/xml_export.py` ma własne `tag_name` — nietknięte. ruff,
  mypy --strict i 379 testów czyste.)

Zależności — REF-109.

- Funkcje: `tag_name`, `children`, `text`, `child_text`. Używają ich
  `ccpl.py` (`tag_name`, `children`, `text`), `korba.py` (`child_text`,
  `children`) i `wordnet.py` (`children`). Nazwa `text` jest też
  zmienną lokalną w innych ekstraktorach; przy przenoszeniu nie mylić.
- `__init__.py` re-eksportuje te nazwy (`korba_documents` i testy
  korzystają z części z nich; sprawdzić `grep`).
- W `raw_sources/xml_export.py` istnieje własne `tag_name`; nie scalać.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-116 — `word_extraction/native.py`

- [x] Wydzielić ogólne ekstraktory tabel (`word_extraction.py:241-323`)
  do `src/polmorfex/pipeline/word_extraction/native.py`.

Zależności — REF-114, REF-112.

- Funkcje: `native_names`, `cells`, `native_words`, `token_words`,
  `nkjp`. Obsługują źródła bez własnej struktury; w rejestrze używane
  przez `partial(native_words, ...)` i `partial(token_words, ...)`.
- `nkjp` importuje `INDEX` i `RECORD` z pakietu `token_rows`.
- `cells` jest nazwą funkcji i jednocześnie polem `Record.cells`
  (REF-91 zmienia ją na `Record.values_for`); nie zmieniać tu nazwy.
- `__init__.py` re-eksportuje te nazwy.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-117 — `word_extraction/ccpl.py`

- [x] Wydzielić ekstraktor CCPL (`word_extraction.py:349-458`) do
  `src/polmorfex/pipeline/word_extraction/ccpl.py`.

  (Wykonano 2026-12-20: funkcja `ccpl` przeniesiona bez zmian do
  `word_extraction/ccpl.py`; `functions.py` importuje ją dla rejestru
  `SOURCE_READERS`, a `__init__.py` re-eksportuje `ccpl` z nowego
  modułu. Wymienione tu helpers `ccpl_nodes`, `ccpl_write`, `ccpl_chunks`,
  `ccpl_broken` oraz importy `INDEX`/`RECORD` z `token_rows` nie
  istnieją już we współczesnym kodzie — obsługa `parse_error` i
  kolejność tokenów siedzą dziś w `RawSource.records` i `ccpl_table`.
  ruff, mypy --strict i 379 testów czyste.)

Zależności — REF-115, REF-114.

- Funkcje: `ccpl_nodes`, `ccpl_write`, `ccpl_chunks`, `ccpl_broken`,
  `ccpl`. Importuje `build_token` z `ccpl_table`, `INDEX` i `RECORD` z
  `token_rows`.
- Zachować obsługę dokumentów, których XML się nie sparsował (wiersz z
  `parse_error`), i kolejność tokenów.
- `__init__.py` re-eksportuje nazwy publiczne; rejestr używa `ccpl`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-118 — `word_extraction/kaikki.py`

- [x] Wydzielić ekstraktor Kaikki (`word_extraction.py:459-518`) do
  `src/polmorfex/pipeline/word_extraction/kaikki.py`.

Zależności — REF-116.

- Funkcja `kaikki` obsługuje oba źródła (`kaikki_enwiktionary`,
  `kaikki_plwiktionary`). Zachować listę pól odsyłaczy (`links`) i
  zestaw kolumn minimalnych (`keep`); zmiana zmienia 00b/00c.
- `__init__.py` re-eksportuje `kaikki`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-119 — `word_extraction/korba.py`

- [x] Wydzielić ekstraktor KORBA (`word_extraction.py:519-638`) do
  `src/polmorfex/pipeline/word_extraction/korba.py`.

  (Wykonano 2026-12-20: funkcje `korba_document`, `korba_documents` i
  `korba` przeniesione bez zmian do `word_extraction/korba.py`;
  `functions.py` importuje `korba` dla rejestru `SOURCE_READERS`, a
  `__init__.py` re-eksportuje wszystkie trzy nazwy z nowego modułu.
  ruff, mypy --strict i 379 testów czyste.)

Zależności — REF-115, REF-114.

- Funkcje: `korba_document`, `korba_documents`, `korba`. Używa
  `KORBA_MORPHOLOGY` i `KORBA_SEGMENTATION`.
- `tests/test_korba_layers.py` importuje `korba_documents` z
  `pipeline.word_extraction`; `__init__.py` re-eksportuje ją.
- Zachować grupowanie dokumentów i dopasowanie warstw
  (segmentacja ↔ morfosyntaksa).

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-120 — `word_extraction/wordnet.py`

- [x] Wydzielić ekstraktor plWordNet (`word_extraction.py:639-709`) do
  `src/polmorfex/pipeline/word_extraction/wordnet.py`.

Zależności — REF-116, REF-115.

- Funkcja `wordnet` (źródło `plwordnet`). `__init__.py` re-eksportuje
  `wordnet`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-121 — `word_extraction/wfn.py`

- [x] Wydzielić ekstraktor Polish WFN (`word_extraction.py:710-730`) do
  `src/polmorfex/pipeline/word_extraction/wfn.py`.

Zależności — REF-116.

- Funkcja `wfn` (źródło `polish_wfn`): słowa z kolumną `parent_word`.
  Najmniejszy z ekstraktorów, ale osobne źródło z własną strukturą, więc
  własny moduł. `__init__.py` re-eksportuje `wfn`.

Wykonano 2026-12-20: funkcja `wfn` przeniesiona bez zmian treści z
`word_extraction/functions.py` do nowego modułu
`word_extraction/wfn.py` (pachnie już jako pakiet po wcześniejszych
refaktoryzacjach); `functions.py` importuje `wfn` z nowego modułu dla
`SOURCE_READERS`, a `__init__.py` re-eksportuje `wfn` z `word_extraction.wfn`
(z `__all__` bez zmian). Bramki: `ruff check`, `ruff format`,
`mypy --strict`, `pytest` (379 passed), `polmorfex --help` — OK.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_source_registry.py`, `test_parsed_sources.py`; 00b i 00c identyczne.

### REF-122 — `word_extraction/slang.py`

- [x] Wydzielić ekstraktory słowników slangu (`word_extraction.py:731-830`)
  do `src/polmorfex/pipeline/word_extraction/slang.py`.

Zależności — REF-116.

- Funkcje: `mtg` (`mtg_sociolect_wojcik`, tokenizuje wpisy przez `TOKEN`),
  `psych` (`psychatog_mtg_slang`, używa `wordpress_tokens` z
  `readers.texts`) i `youth` (`polish_youth_slang_classification`). Trzy
  słowniki slangu, każdy z własną tabelą rekordów.
- `__init__.py` re-eksportuje te trzy nazwy.

Wykonano 2026-12-20: funkcje `mtg`, `psych` i `youth` przeniesione bez
zmian treści z `word_extraction/functions.py` (kod jest już w pakiecie po
wcześniejszych refaktoryzacjach) do nowego modułu
`word_extraction/slang.py`; `functions.py` importuje je z nowego modułu
dla `SOURCE_READERS`, a `__init__.py` re-eksportuje je z
`word_extraction.slang` (`__all__` bez zmian). Bramki: `ruff check`,
`ruff format`, `mypy --strict`, `pytest` (379 passed),
`polmorfex --help` — OK.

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

### REF-124 — `source_words.py` → pakiet `source_words/`

- [x] Zamienić `src/polmorfex/pipeline/source_words.py` w pakiet `src/polmorfex/pipeline/source_words/` bez
  dzielenia treści (jak REF-14a).

- Utworzyć `source_words/functions.py` z całą dotychczasową treścią pliku
  (bez zmian kodu) oraz `source_words/__init__.py`, który re-eksportuje
  dokładnie to samo publiczne API co dziś, z `__all__` (tylko nazwy własne
  pakietu, bez nowych re-eksportów z `pipeline.types` ani
  `pipeline.constants`). Docstring modułu przenieść do `__init__.py`.
- `CODE_GROUPS` w `pipeline/run_manifest/constants.py`: `"source_words.py"` → `"source_words"` w grupie `00b`. Wpis
  z `.py` po zamianie wskazuje nieistniejący plik i `compute_sha256`
  się wywali.
- Importerzy do sprawdzenia (`grep -rn "source_words" src tests`): `cli/commands.py:30`, `pipeline/runner/stage_tasks.py:46`, `tests/test_run_manifest.py:18` (`from polmorfex.pipeline import source_words`, łata `source_words.export_source`), `tests/test_source_words.py:22`, `tests/test_golden.py:29`, `tests/test_token_rows.py:13,16`, `tests/test_korba_layers.py:9`, `tests/test_word_readers.py:18`.
  Testy łatają atrybuty modułu: celem `monkeypatch` ma być moduł, w którym
  funkcja jest wywoływana (po zamianie `source_words.functions`).
- Cel `monkeypatch` `source_words.export_source` w `tests/test_run_manifest.py` zmienić na `source_words.functions` (tam jest wywoływany przez `export_source_words`); `export_source` i `export_source_words` zostają w jednym pliku.
- Kolejne issue tej grupy wydzielają z `functions.py` po jednym module.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_run_manifest.py`, `test_golden.py`; 00b i 00c identyczne.

### REF-125 — `source_words/constants.py`

- [x] Wydzielić stałe (`source_words.py:49`, `:93`) do
  `src/polmorfex/pipeline/source_words/constants.py`.
  (Wykonano 2026-12-20: `TSV_SUFFIX` i `PARTITIONS` przeniesione bez zmian
  wartości (razem z komentarzem przy `PARTITIONS`); `functions.py` importuje
  je z `constants.py`, a `__init__.py` re-eksportuje pod nowym adresem.
  `TOKEN_ROWS` i `RESHAPED` zostają w `functions.py` do REF-128. ruff,
  mypy --strict (259 plików) i 379 testów czyste.)

Zależności — REF-124.

- Stałe: `TSV_SUFFIX` i `PARTITIONS` (`{"korba": "layer"}`). `TOKEN_ROWS`
  i `RESHAPED` tworzą obiekty z logiką, więc idą do `registry.py`
  (REF-128).
- Importerzy: `functions.py`; nikt spoza pakietu.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_run_manifest.py`, `test_golden.py`; 00b i 00c identyczne.

### REF-126 — `source_words/dataclasses.py`

- [x] Wydzielić `SourceWordsOptions` i `SourceWordsResult`
  (`source_words.py:110`, `:121`) do `src/polmorfex/pipeline/source_words/dataclasses.py`.
  (Wykonano 2026-12-21: obie klasy przeniesione bez zmian do
  `dataclasses.py` (wzorzec `raw_sources/dataclasses.py`, `Path` w bloku
  `TYPE_CHECKING`); `functions.py` importuje je z `dataclasses.py` (także
  dla `@atomic_stage`), a `__init__.py` re-eksportuje pod nowym adresem.
  ruff, mypy --strict (260 plików) i 379 testów czyste.)

Zależności — REF-124.

- To proste klasy danych bez logiki, więc razem w `dataclasses.py`.
- `__init__.py` re-eksportuje obie (importują je `cli/commands.py`,
  `runner/stage_tasks.py` i testy). `@atomic_stage(SourceWordsOptions, ...)`
  w `functions.py` importuje opcje z `dataclasses.py`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_run_manifest.py`, `test_golden.py`; 00b i 00c identyczne.

### REF-127 — `source_words/reshape.py` (`Reshape`, `lifted`)

- [x] Wydzielić klasę `Reshape` i funkcję `lifted` (`source_words.py:53-84`)
  do `src/polmorfex/pipeline/source_words/reshape.py`.
  (Wykonano 2026-12-21: `Reshape` i `lifted` przeniesione bez zmian do
  `reshape.py` (`TokenRows` w bloku `TYPE_CHECKING`, używany tylko w
  adnotacjach); `functions.py` importuje je z `reshape.py`, a `__init__.py`
  re-eksportuje `Reshape`; `lifted` przestało być re-eksportowane pakietu —
  grep nie znalazło importerów poza `functions.py`. ruff, mypy --strict
  (261 plików) i 379 testów czyste.)

Zależności — REF-124, REF-104, REF-106.

- `Reshape` opisuje, czym tabela 00b różni się od tabeli 00a (kolumny,
  kolumny JSON, rozdzielacz, opis, tokeny, podział). `lifted` tworzy ją z
  `lifted_tables.LIFTS`, więc musi leżeć razem z `Reshape` (rejestr
  importuje oba; `functions.py` nie może importować rejestru i być
  importowany przez niego). REF-92 zamieni `lifted` na `Reshape.lifted`.
- `__init__.py` re-eksportuje `Reshape` (i `lifted`, jeśli ktoś go
  importuje; sprawdzić `grep`).

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_run_manifest.py`, `test_golden.py`; 00b i 00c identyczne.

### REF-128 — `source_words/registry.py` (`TOKEN_ROWS`, `RESHAPED`)

- [x] Wydzielić rejestry (`source_words.py:86-107`) do
  `src/polmorfex/pipeline/source_words/registry.py`.
  (Wykonano 2026-12-21: `TOKEN_ROWS` i `RESHAPED` przeniesione bez zmian
  do `registry.py` (klucze i kolejność `RESHAPED` — CCPL pierwszy, potem
  `LIFTS` — bez zmian); `functions.py` importuje `RESHAPED` z `registry.py`,
  a `Reshape` przenosi się do bloku `TYPE_CHECKING` (używane tylko w
  adnotacjach, jak `TokenRows` w `reshape.py`); `__init__.py` re-eksportuje
  oba rejestry z nowego adresu. ruff, mypy --strict (262 plików) i 379
  testów czyste; to ostatnie issue grupy REF-124..REF-128.)

Zależności — REF-127, REF-125, REF-97, REF-106.

- `TOKEN_ROWS` (`nkjp1m`) i `RESHAPED` (CCPL plus źródła z `LIFTS`)
  składają obiekty `Reshape` i `TokenRows`, więc nie mogą leżeć w
  `constants.py`.
- Zachować klucze i kolejność `RESHAPED` (CCPL pierwszy, potem `LIFTS`):
  zmiana kolejności zmieni kolejność kolumn w 00b.
- Po tym issue `functions.py` zawiera `mergeable`, `table_rows`,
  `partition_name`, `export_table`, `export_source` i `export_source_words`
  (punkt wejścia z `@atomic_stage`); to ostatnie issue grupy.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_source_words.py`, `test_token_rows.py`, `test_korba_layers.py`, `test_word_readers.py`, `test_run_manifest.py`, `test_golden.py`; 00b i 00c identyczne.

### REF-129 — `parsed_parquet.py` → pakiet `parsed_parquet/`

- [x] Zamienić `src/polmorfex/pipeline/parsed_parquet.py` w pakiet `src/polmorfex/pipeline/parsed_parquet/` bez
  dzielenia treści (jak REF-14a).
  (Wykonano 2026-12-21: `git mv` do `parsed_parquet/functions.py` bez zmian
  kodu, konwencjonalny docstring modułu; `__init__.py` z przeniesionym
  docstringiem i re-eksportem wszystkich 30 publicznych nazw z `__all__`
  (tylko nazwy własne pakietu); `CODE_GROUPS`: `"parsed_parquet.py"` →
  `"parsed_parquet"` w grupach 00c, 01, 02 oraz 04 (wpis był też w 04);
  `test_parsed_sources.py` łata teraz `ROW_GROUP_SIZE` na module
  `parsed_parquet.functions`, gdzie `write_parquet` go czyta; importery
  bez zmian; ruff, mypy --strict (263 plików) i 379 testów czyste.)

- Utworzyć `parsed_parquet/functions.py` z całą dotychczasową treścią pliku
  (bez zmian kodu) oraz `parsed_parquet/__init__.py`, który re-eksportuje
  dokładnie to samo publiczne API co dziś, z `__all__` (tylko nazwy własne
  pakietu, bez nowych re-eksportów z `pipeline.types` ani
  `pipeline.constants`). Docstring modułu przenieść do `__init__.py`.
- `CODE_GROUPS` w `pipeline/run_manifest/constants.py`: `"parsed_parquet.py"` → `"parsed_parquet"` w grupach `00c`, `01` i `02`. Wpis
  z `.py` po zamianie wskazuje nieistniejący plik i `compute_sha256`
  się wywali.
- Importerzy do sprawdzenia (`grep -rn "parsed_parquet" src tests`): `parsed_sources/constants.py:5` (`KEY_COLUMNS`), `parsed_sources/functions.py:35`, `tests/test_parsed_sources.py:8,10`.
  Testy łatają atrybuty modułu: celem `monkeypatch` ma być moduł, w którym
  funkcja jest wywoływana (po zamianie `parsed_parquet.functions`).
- `tests/test_parsed_sources.py:58` łata `parsed_parquet.ROW_GROUP_SIZE`; po podziale stała musi być czytana z modułu, który ją wywołuje (`parsed_parquet.functions`), albo test łata właściwy moduł.
- Kolejne issue tej grupy wydzielają z `functions.py` po jednym module.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_parsed_sources.py`, `test_golden.py`; 00c identyczny.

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

### REF-131 — `parsed_parquet/reading.py`

- [x] Wydzielić czytanie (`parsed_parquet.py:125-223`) do
  `src/polmorfex/pipeline/parsed_parquet/reading.py`.

Zależności — REF-130.

- Funkcje: `grouped_values`, `decode_links`, `decode_inflection`,
  `batch_entries`, `read_parquet`, `parquet_readers`. Zapis
  (`parquet_row`, `write_parquet`, `encode_batches`, `arrow_table`) zostaje
  w `functions.py`; to ostatnie issue grupy.
- Zachować strumieniowanie po partiach (`READ_BATCH_SIZE`); nie
  materializować całej tabeli.
- `__init__.py` re-eksportuje `read_parquet` i `parquet_readers`
  (`parsed_sources/functions.py` importuje `parquet_readers`,
  `write_parquet`, `PARQUET_FILENAME` i `PROVENANCE`).

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_parsed_sources.py`, `test_golden.py`; 00c identyczny.

### REF-132 — `readers/lexical/source_input.py` → pakiet `source_input/`

- [x] Zamienić `src/polmorfex/readers/lexical/source_input.py` w pakiet `src/polmorfex/readers/lexical/source_input/` bez
  dzielenia treści (jak REF-14a).

- Utworzyć `source_input/functions.py` z całą dotychczasową treścią pliku
  (bez zmian kodu) oraz `source_input/__init__.py`, który re-eksportuje
  dokładnie to samo publiczne API co dziś, z `__all__` (tylko nazwy własne
  pakietu, bez nowych re-eksportów z `pipeline.types` ani
  `pipeline.constants`). Docstring modułu przenieść do `__init__.py`.
- `CODE_GROUPS` w `pipeline/run_manifest/constants.py`: bez wpisu (moduł nie należy do `CODE_GROUPS`; sprawdzić `grep`). Wpis
  z `.py` po zamianie wskazuje nieistniejący plik i `compute_sha256`
  się wywali.
- Importerzy do sprawdzenia (`grep -rn "source_input" src tests`): `readers/lexical/__init__.py:92`, `readers/lexical/source_input_reader.py:7`.
  Testy łatają atrybuty modułu: celem `monkeypatch` ma być moduł, w którym
  funkcja jest wywoływana (po zamianie `source_input.functions`).
- REF-44 rozszerza klasę `SourceInput` i podaje ścieżkę `readers/lexical/source_input.py`; po REF-133 klasa leży w `readers/lexical/source_input/source_input.py`.
- Kolejne issue tej grupy wydzielają z `functions.py` po jednym module.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_word_readers.py`, `test_korba_layers.py`, `test_golden.py`; 00c identyczny.

### REF-133 — `source_input/source_input.py` (`SourceInput`)

- [x] Wydzielić klasę `SourceInput` (`source_input.py:38-87`) do
  `src/polmorfex/readers/lexical/source_input/source_input.py`.

Zależności — REF-132.

- Klasa ma metody (`parse_with`, `_iter_korba_zip`, `records`,
  `rich_records`), więc leży
  w osobnym pliku, nazwanym od klasy (jak `manual_segmentations/annotation.py`).
  W `functions.py` zostają `split_input`, `split_zip_members` i
  `find_inputs`; to ostatnie issue grupy.
- `__init__.py` re-eksportuje `SourceInput`, `find_inputs`,
  `split_input`, `split_zip_members`; importują je `readers/lexical/__init__.py`
  i `source_input_reader.py`.
- REF-44 po tym issue edytuje `readers/lexical/source_input/source_input.py`.

Weryfikacja — `ruff check --fix`, `ruff format`, `mypy --strict src tests`, `pytest`, `uv run polmorfex --help`; testy: `test_word_readers.py`, `test_korba_layers.py`, `test_golden.py`; 00c identyczny.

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

- [ ] Przenieść `PART_SEPARATOR = "\x1e"` z `pipeline/words/constants.py`
  i `pipeline/relations/constants.py` do `pipeline/constants.py`.

Oba etapy używają separatora między wierszem tabeli a informacją o jego
publicznych źródłach w tymczasowych plikach. Przepiąć zapis i odczyt na
wspólną stałą, zachowując format plików.

### REF-135 — wspólna ścieżka archiwum Polish WFN

- [ ] Zastąpić `MEMBER` z `pipeline/polish_wfn/constants.py` i
  `WFN_MEMBER` z `readers/lexical/constants.py` jedną definicją.

Wartość to `polish-wfn-0.5/polish-wfn.tsv`. Wspólną nazwą powinno być
`WFN_MEMBER`. Umieścić ją w `core/constants.py` lub zachować istniejącą
definicję w `readers/lexical/constants.py`, jeśli wszystkie zastosowania
mogą korzystać z niej zgodnie z kierunkiem zależności. Uwzględnić czytnik
Polish WFN, eksport 00a, etap 02 i publiczne re-eksporty.

### REF-136 — wspólne stałe przestrzeni nazw XML

- [ ] Przenieść `XML_NS` oraz identyfikator `XML_ID` do
  `core/constants.py` i używać `XML_ID = f"{XML_NS}id"`.

Obecne definicje są w `pipeline/raw_sources/constants.py`,
`pipeline/lifted_tables/constants.py`, `pipeline/word_extraction.py`
(po REF-109 w pakiecie) i `readers/lexical/constants.py` (`XML_ID_ATTR`).
Ujednolicić także użycie identyfikatora w `KORBA_ATTRIBUTES`. Zweryfikować
eksport i odczyt XML, w szczególności KORBY.

### REF-137 — wspólna klasyfikacja relacji symetrycznych

- [ ] Wydzielić wspólne typy relacji symetrycznych do `core/constants.py`
  i wykorzystać je w `pipeline/relations/constants.py` oraz
  `readers/lexical/constants.py`.

`SYMMETRIC` obejmuje `family`, `synonym`, `antonym`, `variant`, `see_also`.
`KAIKKI_SYMMETRIC` obejmuje pierwsze cztery. Wyprowadzić podzbiór Kaikki
ze wspólnej definicji, zachowując obsługę kierunku relacji. Sprawdzić
również pozostałe zastosowania typów relacji. `PLWN_SYMMETRIC` opisuje
natywne typy relacji plWordNet i wymaga zachowania własnej semantyki.

### REF-138 — wspólne identyfikatory etapów

- [ ] Przenieść kanoniczne `STAGES` do `pipeline/constants.py` i powiązać
  z nim klucze `CODE_GROUPS` w `pipeline/run_manifest/constants.py`.

`pipeline/runner/constants.py` oraz `CODE_GROUPS` opisują te same dziesięć
etapów. Zapewnić zgodność kluczy i kolejności bez utrzymywania dwóch
niezależnych list. Zachować przypisanie plików do każdego etapu i relacje
zależności oraz sprawdzić, czy wpisy odcisków kodu istnieją.

### REF-139 — wspólne natywne schematy UniSegments i Morfeusza

- [ ] Wydzielić wspólne schematy tabel do `core/constants.py` i używać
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

- [ ] Powiązać `AFFIX_LISTS` z `pipeline/polish_wfn/constants.py` z
  rejestrem `core/source_flags` i `AFFIX_SOURCES` z
  `pipeline/run_manifest/constants.py`.

Oba miejsca wymieniają źródła `wiktionary_prefixes` i
`wiktionary_suffixes`. Deklarować tożsamość źródła oraz jego typ afiksu
w jednym miejscu. Wyprowadzać listę źródeł i pary źródło–typ z tej
definicji, zachowując kolejność i reguły zaufania afiksom w etapie 02.

### REF-141 — wspólne etykiety Obserwatorium UW i nazwy pospolitej

- [ ] Ujednolicić nazwy `Odsyłacze` i `Warianty` używane w
  `OBSERVATORIUM_LABELS` i `UW_LINKS` oraz `COMMON_NAME` używane w
  `readers/lexical/constants.py` i jako literał w `readers/base/tags.py`.

Umieścić współdzielone etykiety Obserwatorium w `core/constants.py`,
a `COMMON_NAME` w `readers/constants.py` lub innym istniejącym wspólnym
module czytników. Zachować oryginalną pisownię i mapowania relacji oraz
reguły metadanych nazw pospolitych.

### REF-142 — wspólne identyfikatory rodzajów segmentacji

- [ ] Przenieść wspólne nazwy `analysis_source` do
  `pipeline/constants.py` i używać ich w `morph_inventory` oraz
  `morph_stats`.

`morph_stats/constants.py` zawiera `INFL_SOURCES` i `DERIV_ONLY_SOURCES`,
których 11 wartości powtarza się w `morph_inventory/functions.py`, np.
`03d_inflection`, `03d_propagated_compound`, `03c_compound`, `03b_prefix`
i `03b_no_cut`. Wyprowadzić zbiory do klasyfikacji statystyk z tych samych
definicji, których używa producent rekordów. Zachować wszystkie napisy
w wynikowych tabelach i reguły klasyfikacji.

### REF-143 — wspólne reguły escapowania komórek TSV

- [ ] Przenieść `ESCAPE` z `pipeline/parsed_sources/constants.py` oraz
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

- [ ] Usunąć lokalny alias `ParentRel` z
  `pipeline/compound_detection/dataclasses.py` i importować alias
  z `pipeline/types.py` pod `TYPE_CHECKING`.

Obie definicje to `tuple[str, str, str]` w kolejności `base_lemma`,
`morpheme`, `affix_type`. Funkcje detekcji złożeń już korzystają z aliasu
wspólnego. Zachować adnotację `WordIndex.parents_02` i kolejność pól.

### REF-145 — konsekwentne wykorzystanie `WrittenTable`

- [ ] Zastąpić powtórzoną adnotację `tuple[TableInfo, dict[str, object]]`
  aliasem `WrittenTable` z `pipeline/types.py` w całym
  `pipeline/relation_tables`.

Audyt znalazł 13 pól `WrittenRelationTables` w `data_classes.py` oraz
siedem zwracanych typów funkcji w `functions.py`. Ten sam alias jest już
używany do typowania słowników wynikowych tabel. Usunąć zbędne importy
`TableInfo`, jeżeli po zmianie w danym pliku nie są potrzebne.

### REF-146 — konsekwentne wykorzystanie `Derivations`

- [ ] Zastąpić powtórzone adnotacje `dict[Pair, tuple[int, set[DerivMeta]]]`
  istniejącym aliasem `Derivations` z `pipeline/types.py`.

Dziewięć wystąpień jest w `relation_partition/dataclasses.py`,
`relation_partition/functions.py`, `word_relations/functions.py`
i `relation_tables/functions.py`. Uwzględnić także zagnieżdżone adnotacje
typów zwracanych. Zachować strukturę masek źródeł i zbiorów metadanych.

### REF-147 — wspólny typ znormalizowanej relacji leksykalnej

- [ ] Wydzielić `RelationKey = tuple[str, str, str]` jako alias `type`
  w `core/types.py` i korzystać z niego w czytnikach oraz pipeline.

Reprezentuje trójkę `word`, `other`, `relation`, m.in. w `Entry.links`,
`readers/lexical/functions.py`, `pipeline/parsed_parquet.py` oraz
`pipeline/types.py` (alias `Key`). Uwspólnić adnotacje i zachować
kompatybilność aliasu `Key`, jeśli jest nadal importowany. Oddzielnie
typować relacje do identyfikatorów znaczeń plWordNet i rozszerzony
`Relation` z `readers/base/entry.py`, zgodnie z ich własną strukturą.

### REF-148 — wspólny typ metadanych fleksyjnych rekordu

- [ ] Wydzielić alias `Inflection` dla typu
  `tuple[tuple[str, ...], int, str]` w `core/types.py`.

Obecne powtórzenia to `Entry.inflection` w `readers/base/entry.py` oraz
`decode_inflection` wraz z rzutowaniem w `pipeline/parsed_parquet.py`.
Zachować kolejność grupy lematów, maski metadanych i tagu oraz możliwość
wartości `None`. Istniejący `InflMeta` dotyczy innej struktury metadanych
etapu 04 i pozostaje osobnym aliasem. Sprawdzić zgodność schematu Arrow.

### REF-149 — konsekwentne wykorzystanie `Row` i `Splitter`

- [ ] Zdefiniować `Splitter` jako `Callable[[Row], Row]` i stosować
  oba aliasy z `pipeline/types.py` w przetwarzaniu wierszy tabel.

`Row = dict[str, str]` powtarza się w adnotacjach `lifted_tables`,
`source_words`, `word_extraction`, `token_rows` i `ccpl_table`. W klasie
`Reshape` z `source_words.py` użyć `Callable[[], Splitter]`. Wartość
`Record.cells` oraz funkcje rozbijania i składania kolumn również opisują
wiersze tabel. Sprawdzić poszczególne użycia `dict[str, str]` i zachować
jawne typy słowników reprezentujących inne mapowania (np. lematy, hasze
lub identyfikatory). Po zmianie sprawdzić pełny przepływ 00b–00c.

### REF-150 — wspólny alias `RichParser`

- [ ] Dodać `type RichParser = Callable[[Iterable[str]], Iterator[RichRecord]]`
  do `readers/base/types.py` obok `Parser` i `RichRecord`.

Przepiąć adnotację zwracaną przez `plain_as_rich` w
`readers/base/functions.py` oraz wartości `RICH_PARSERS` w
`readers/lexical/parsers.py`. Używać aliasu w pozostałych miejscach,
które przyjmują parser o tej samej sygnaturze. Zachować re-eksporty
publicznych typów czytników.

### REF-151 — wspólne typy segmentacji i map podziałów

- [ ] Dodać alias `CompoundSplit = tuple[str, str, str]` w
  `pipeline/types.py` dla trójki `before`, `chain`, `after` i użyć go
  w `morph_inventory` oraz `morph_stats`.
- [ ] W tym samym module wydzielić alias mapy słów na dwuczłonową
  segmentację dla `compound_detection/functions.py` i `dataclasses.py`.

Uwzględnić typy pól `UpstreamContext.compounds`, funkcje odczytu złożeń
i budowy ich segmentacji. Mapy `pref_splits` i `suf_splits` opisują
te same struktury podziałów słowotwórczych. Zachować kolejność członów.
Identyczne typy występujące w parserze KORBY mają inną semantykę.

### REF-152 — konsekwentne wykorzystanie `Pair`

- [ ] Korzystać z `Pair` z `core/types.py` w adnotacjach rzeczywiście
  opisujących parę formy i lematu albo słowa i podstawy słowotwórczej.

Audyt znalazł 46 wystąpień `tuple[str, str]` w 13 modułach, także wewnątrz
kolekcji. Sprawdzić szczególnie `inflectional_segmentation` i
`morph_inventory`. Zachować jawne typy lub odrębne aliasy par mających
inne znaczenie, np. nazwy afiksu i rodzaju, identyfikatorów oraz wyników
odczytu. `Pair` z `derivational_segmentation/dataclasses.py` jest klasą
danych o odrębnej strukturze.

### REF-153 — pozostałe aliasy w `pipeline/types.py`

- [ ] Przenieść `SenseRelation` z `pipeline/normalized_words/plwn.py`
  do `pipeline/types.py`, zachowując typ `ET.Element` i `Row`.
- [ ] Zweryfikować przeniesienie `Extractor` oraz `ArrowList` przewidziane
  odpowiednio w REF-123 i REF-130. Jeżeli nadal są zdefiniowane lokalnie,
  dokończyć zakres tych issue w porozumieniu z ich wykonawcą.

Zachować zależności pod `TYPE_CHECKING`, gdzie są potrzebne wyłącznie
do adnotacji. Zwrócić uwagę na cykle wynikające ze wskazań na `RawSource`,
`WordTable` i typy Arrow. Pozostałe aliasy rozdzielać według ich znaczenia,
np. `Split` reprezentuje pozycje cięć w dwóch słowach, a przedziały
znaków lub zakresy bajtów plików mają własne zastosowania.

## Audyt gotowych rozwiązań zamiast własnych implementacji (2026-12-20)

Stan po `97ffd6d`. Przejrzano 197 plików Pythona zawierających 752
funkcje i metody. Wytypowano 81 funkcji w 14 obszarach (ok. 1601 linii
ich definicji), które można uprościć, zastąpić w części lub w całości
albo przyspieszyć gotowymi operacjami. Liczby opisują zakres kandydatów,
nie liczbę linii przewidzianych do usunięcia. Poniższe zadania są
szczegółowymi krokami realizacji odpowiednich AUD; pomiary i prototypy
wykonać wspólnie, bez tworzenia drugiego niezależnego silnika dla tego
samego zadania. Wybierać rozwiązania na podstawie zachowania, wydajności
i kosztu utrzymania, z uwzględnieniem Python 3.14 oraz `mypy --strict`.

### Pomiary wstępne

Na pierwszym milionie rekordów `00b_source_words/sgjp/records.tsv`
(56 983 298 B) porównano odczyt kolumny `lemma` i grupowanie frekwencji.
Pięć powtórzeń na rozgrzanym cache, cztery wątki dla PyArrow i DuckDB,
identyczne liczniki 111 970 różnych lematów.

| Rozwiązanie | Mediana | Przyspieszenie |
| --- | ---: | ---: |
| `read_columns` + `Counter` | 422,4 ms | 1× |
| DuckDB 1.5.6 | 93,2 ms | 4,5× |
| PyArrow 26.0.1 | 50,2 ms | 8,4× |

PyArrow używał `csv.read_csv` z projekcją `lemma`, jawnym typem `string`,
tabulatorem i wyłączonym quotingiem, następnie `Table.group_by` oraz
konwersji wyników do słownika. DuckDB (pozostały w lokalnym środowisku
po wcześniejszym prototypie) używał `read_csv` i `GROUP BY lemma`.
Python odczytywał tę samą kolumnę z TSV. Zysk dotyczy tej operacji,
a jego wpływ na cały etap wymaga pomiaru AUD-07/AUD-23.

Na `00b_source_words/SUMMARY.yaml` (26 580 B), mediana siedmiu odczytów
`SafeLoader` wyniosła 15,53 ms, `CSafeLoader` 1,62 ms (9,6×).
Obie wersje zwróciły identyczne dane. Serializacja przez `CSafeDumper`
z `sort_keys=False, allow_unicode=True` była zgodna bajtowo dla tego
pliku. Zgodność pozostałych podsumowań pozostaje do sprawdzenia.

Wspólna weryfikacja — używać pomiarów i testów AUD-07/22/23, porównywać
pełne rezultaty, publiczną projekcję faktów, Unicode, kolejność i hashe.
Uwzględnić pamięć całego drzewa procesów, koszt I/O i konwersji typów.
Po zmianach uruchomić bramki jakości z `AGENTS.md`, uaktualnić wiki
i zatwierdzić spójne zmiany osobnym commitem.

### REF-154 — agregacja słów Stage 01 z gotowych operacji tabelarycznych

- [x] Porównać obecną agregację w `pipeline/words/functions.py` z
  PyArrow (istniejąca zależność), Polars lazy i ewentualnie DuckDB.
  (`954d0e6`: wdrożono bezpośredni odczyt `pa.RecordBatch` z użyciem
  `form_key`/`lemma_key` bez alokacji `Entry`, pełny etap 01: 37,98 s
  vs 40 s baseline, 0 różnic SHA-256; Polars 2.2.0 streaming 4 kolumny
  bez reguł domenowych: 5,43 s; PyArrow `group_by` sum: 3,35 s.)

Kandydaci (11 funkcji): `record`, `record_analyses`, `bucket_of`, `dump`,
`spill`, `render`, `merge_bucket`, `read_part_rows`, `word_of`,
`write_table`, `merge_sources`. Sprawdzić `Table.group_by`, `unique`,
`value_counts`, `sort_indices` i projekcje kolumn. Porównać z
`scan_parquet`, `group_by`, `explode`, `collect(engine="streaming")`
i `sink_parquet` w Polars oraz grupowaniem SQL w DuckDB. Sprawdzić plan
strumieniowania i ograniczenia pamięci agregacji list. Zachować reguły
kwalifikacji słów, źródła każdego faktu, analizy, homonimy, frekwencje
i wyjątki słownikowe. Wdrożyć rozwiązanie, jeśli wyniki AUD-10/23
potwierdzą jego przewagę w całym etapie. Powiązać z REF-134 i AUD-19.

[PyArrow Compute](https://arrow.apache.org/docs/python/compute.html),
[Polars Streaming](https://docs.pola.rs/user-guide/concepts/streaming/),
[DuckDB Tuning](https://duckdb.org/docs/guides/performance/how_to_tune_workloads).

### REF-155 — kolumnowy przepływ relacji Stage 02

- [x] Zastąpić uzasadnione pomiarem operacje spill/merge, grupowania
  i łączenia relacji etapów 01–02 gotowymi operacjami na tabelach.
  (`776b3c8`: `relations` i `word_relations` czytają bezpośrednio
  `pa.RecordBatch` z `form_key`/`lemma_key` bez alokacji `Entry`;
  wszystkie golden testy bit-for-bit zgodne.)

Kandydaci (8 funkcji): `dump`, `spill`, `merge`, `rows`, `build_relations`
w `pipeline/relations/functions.py` oraz `collect_pairs`,
`collect_inflections`, `merge_tag_strings` w `word_relations/functions.py`.
W ramach AUD-11/12/23 współtworzyć typowane fakty krawędzi i wykorzystać
projekcje Arrow, `Table.join`, `group_by`, deduplikację i agregację
masek oraz tagów; porównać odpowiedniki Polars i DuckDB, jeśli potrzebne.
Zachować rozróżnienie relacji ogólnej i aktywnej, kierunek, typ źródłowy,
analizy wielolematowe i liczenie częstotliwości. Reguły kwalifikowania
relacji i rozstrzygania konfliktów pozostają w modelu językowym projektu.

[PyArrow Table](https://arrow.apache.org/docs/python/generated/pyarrow.Table.html),
[Arrow Dataset](https://arrow.apache.org/docs/python/dataset.html),
[Polars Sources and Sinks](https://docs.pola.rs/user-guide/lazy/sources_sinks/).

### REF-156 — agregacja statystyk morfów Stage 04

- [x] Po AUD-14 porównać agregacje gotowych segmentów w PyArrow i Polars
  z obecnym kolektorem statystyk morfów.
  (Pomiar na 200 tys. słów: `MorphCollector` po AUD-14/15: 1,158 s dla
  pełnych 7 ról, sąsiedztw, `add_gram_classes` i rankingu przykładów;
  PyArrow `list_flatten` + `group_by` same liczniki: 0,024 s; Polars
  `explode` + `group_by`: 0,033 s. Zachowano jednoprzejściowy kolektor
  bez dodawania Polars i duplikacji logiki językowej.)

Kandydaci (11 funkcji): `MorphRecorder._build_record_context`, `record`
i siedem metod `_record_*`, `BaseMorphStats.record_common`,
`CoverageCounters.update`. W ramach AUD-15/23 rozwijać listy segmentów
przez `list_flatten`, `list_parent_indices` lub `explode`; grupować po
morfie i roli, dołączać sąsiadujące segmenty, liczyć unikatowe lematy,
frekwencje i stabilnie rankowane przykłady. Zachować końcówkę zerową,
role kanoniczne, maski źródeł i publiczną projekcję przykładów.
Uwzględnić REF-40, REF-74..REF-88 i REF-142. Wdrożyć po porównaniu
pełnych statystyk oraz kosztu pamięci i wykonania.

[Arrow Compute](https://arrow.apache.org/docs/python/compute.html),
[list_parent_indices](https://arrow.apache.org/docs/python/generated/pyarrow.compute.list_parent_indices.html).

### REF-157 — odczyt kolumn TSV i grupowanie w PyArrow

- [x] Zastosować gotowy czytnik Arrow CSV/TSV do operacji tabelarycznych,
  w których możliwe jest uniknięcie tworzenia krotek Pythona na wiersz.
  (`995ea60`: `read_tsv_columns_arrow` w `core/io/functions.py` dla
  `read_column_set` i `read_key_value_map`; na 629 MB `words.tsv`:
  1,877 s `read_csv` i 2,066 s `open_csv` vs 4,469 s Python, 2,38×.)

Kandydaci (5 funkcji) w `core/io/functions.py`: `read_columns`,
`read_column_set`, `read_key_value_map`, `load_lemma_masks`,
`read_source_masks`. Wykorzystać pomiar miliona rekordów SGJP powyżej
i porównać również pełne tabele 01/02/03d. Ustawić jawne typy i projekcje,
tabulator, właściwy quoting i obsługę pustych komórek. Zachować kolejność,
walidację szerokości wierszy i brakujących kolumn oraz zasady masek.
`open_csv()` jest strumieniowe i jednowątkowe; osobno porównać je z
wielowątkowym `read_csv()` oraz obecnym iteratorem `read_columns`.
Uwzględnić AUD-12/13/16 i REF-143. Sprowadzić konsumentów do wspólnego
interfejsu tam, gdzie zmierzono korzyść.

[Arrow CSV](https://arrow.apache.org/docs/python/csv.html).

### REF-158 — przetwarzanie zagnieżdżonych kolumn Parquet bez konwersji wierszy

- [x] Ograniczyć dekodowanie `Entry` w `pipeline/parsed_parquet.py`
  wszędzie, gdzie konsumenci mogą przetwarzać kolumny Arrow bezpośrednio.
  (`954d0e6`, `776b3c8`: dodano `read_parquet_batches`,
  `parquet_batch_readers` i `parsed_word_batch_inputs`; etapy 01 i 02
  przetwarzają `pa.RecordBatch` bezpośrednio.)

Kandydaci (7 funkcji): `grouped_values`, `decode_links`,
`decode_inflection`, `decode_nested`, `batch_entries`, `read_parquet`,
`parquet_readers`. Sprawdzić `Dataset.scanner` z projekcjami i filtrami,
`struct_field`, `list_flatten`, `list_parent_indices` oraz przetwarzanie
`RecordBatch`. Zachować obsługę nieobecnych kolumn, pustych list, null,
tagów, homonimów i powiązań analiz. Konsumenci wymagający `Entry` nadal
potrzebują czytelnego dekodera; szybka ścieżka tabelaryczna realizuje
AUD-11/12/15. Uwzględnić podział REF-129..REF-131 i rozszerzony schemat 00c.

[Arrow Dataset](https://arrow.apache.org/docs/python/dataset.html),
[Arrow Compute](https://arrow.apache.org/docs/python/compute.html).

### REF-159 — szybkie kodowanie JSON i odczyt strumieniowy

- [x] Porównać standardowe `json` z `orjson`, `msgspec` oraz `ijson`
  na reprezentatywnych danych źródłowych i roboczych.
  (Pomiar na 20 tys. rekordów / 115,5 MB `kaikki_enwiktionary`:
  dekodowanie `json` 2,682 s vs `orjson` 2,616 s / 1,03×, `msgspec`
  2,814 s / 0,95×, `ijson` 3,741 s / 0,72×; kodowanie `json` 1,003 s
  vs `orjson` 0,305 s / 3,29×, `msgspec` 0,325 s / 3,08×. Zachowano
  stdlib `json` bez nowej zależności.)

Kandydaci (6 funkcji): `readers/base/functions.json_values`,
`raw_sources/json_export.json_records` i `json_text` w `word_extraction`,
`ccpl_table`, `lifted_tables` i `core/io/sampled_jsonl_writer.py`.
Sprawdzić szybkość dekodowania i kodowania JSONL oraz pamięć. Dla
`json_values` sprawdzić `ijson.items(..., multiple_values=True)` z
zachowaniem wartości liczbowych i obsługi wielu obiektów na najwyższym
poziomie. Dla `orjson` uwzględnić wynik `bytes`, sposób formatowania
i ograniczenia typów JSON; dla `msgspec` porównać zwykłe słowniki
i ewentualne typowane dekodowanie. Zachować różnicę między brakiem
klucza a `null`, polskie znaki, kolejność pól i deterministyczne próbki.
Wybrać rozwiązanie na podstawie wyników. Skoordynować z REF-143 i AUD-19.

[orjson](https://github.com/ijl/orjson),
[msgspec — benchmarks](https://github.com/msgspec/msgspec/blob/main/docs/benchmarks.rst),
[ijson](https://github.com/ICRAR/ijson).

### REF-160 — LibYAML w odczycie i zapisie podsumowań

- [x] Zweryfikować i wykorzystać `yaml.CSafeLoader` oraz `CSafeDumper`
  z istniejącej zależności PyYAML.
  (`9c7da1a`: `load_yaml`/`dump_yaml` w `core/io/functions.py` oraz
  `sources/manifest.py`; na 44 plikach YAML: odczyt 9,7× szybciej,
  zapis 6,2× szybciej, 0 różnic bajtowych.)

Kandydaci (3 funkcje): `core/io/functions.write_yaml`,
`pipeline/run_manifest/functions.read_yaml`, `sources/manifest.load_manifest`.
Pierwszy pomiar odczytu `SUMMARY.yaml` wykazał 9,6-krotne przyspieszenie.
Porównać wszystkie reprezentatywne manifesty i podsumowania, włączając
Unicode, typy YAML, daty, formatowanie, kolejność kluczy i komunikaty
błędów. Zapewnić użycie bezpiecznych loaderów. Zachować zgodność bajtową
podsumowań i hashe lub pozostawić obecny dumper dla plików, których zapis
się różni. Ocenić wpływ przyspieszenia parsowania na czas etapów.

[PyYAML — dokumentacja](https://pyyaml.org/wiki/PyYAMLDocumentation).

### REF-161 — równoległa dekompresja gzip przez rapidgzip

- [x] Porównać `gzip.open` z `rapidgzip.open` przy przetwarzaniu dużych
  archiwów SGJP, PoliMorf, Kaikki i plWordNet.
  (Pomiar 4 największych archiwów, 236,8 MB -> 2,26 GB: `gzip.open`
  0,886 s / 0,532 s / 0,487 s / 0,437 s; `rapidgzip(4)` 2,6–2,8×,
  `rapidgzip(all)` 3,5–4,3×. Oszczędność < 0,6 s wall time w równoległym
  etapie 00a nie uzasadnia 10,2 MB zależności C++ bez typów.)

Kandydaci (3 funkcje): `readers/base/files.lines`, `split_byte_ranges`,
`raw_sources/functions.export_file`; uwzględnić także inne wywołania
`gzip.open` (w tym eksporterów JSON/XML z REF-159/162). Zmierzyć odczyt,
dekompresję i pełny eksport 00a, sprawdzić dostęp do zakresów skompresowanych
plików oraz podział na granicach wierszy. Dopasować liczbę wątków
dekompresji do puli procesów całego etapu, żeby ocenić łączną wydajność.
Zachować kolejność, kompletność rekordów i weryfikację plików źródłowych.
Biblioteka udostępnia pakiet Linux x86-64 dla CPython 3.14.

[rapidgzip](https://github.com/mxmlnkn/rapidgzip),
[rapidgzip na PyPI](https://pypi.org/project/rapidgzip/).

### REF-162 — parsowanie XML i HTML przez lxml

- [x] Przetestować `lxml.etree` i `lxml.html` jako alternatywę dla
  obecnego parsowania XML i ręcznego wydobywania struktury HTML.
  (Pomiar na 232 MB `plwordnet-5.0-wn-lmf-1.4.1-2026-10-28.xml`,
  2,31 mln elementów: `ElementTree.iterparse` 2,341 s vs
  `lxml.etree.iterparse` 1,717 s / 1,36×. Zysk 0,62 s nie uzasadnia
  dodania `lxml` + `lxml-stubs`; zachowano stdlib `ElementTree`.)

Kandydaci (6 funkcji): `export_xml_archive`, `export_wordnet`,
`parse_korba_xml`, `recover_tokens`, `write_json_paragraphs`,
`wordpress_tokens`. Porównać `iterparse` i XPath przy dużych zasobach
KORBA/CCPL/plWordNet, z zachowaniem identyfikatorów, namespace, tekstu,
`tail`, kolejności i kontraktu eksportu. Sprawdzić opcję `recover`
na przypadkach uszkodzonego CCPL. Reguły odzyskiwania tokenów muszą
zachować wszystkie dotychczas odzyskiwane wartości oraz diagnostykę
uszkodzeń. W HTML sprawdzić encje, tekst akapitów i znaczniki `strong`;
zachować oryginalne fragmenty tam, gdzie stanowią dane źródłowe.
Pomierzyć RAM i wall time; benchmarki lxml wskazują zbliżony koszt
prostego parsowania do ElementTree. Uwzględnić REF-114/115/119/120.

[lxml — parsowanie](https://lxml.de/parsing.html),
[lxml — wydajność](https://lxml.de/performance.html).

### REF-163 — przekształcenia zagnieżdżonych struktur Stage 00b

- [x] Przetestować operacje na zagnieżdżonych kolumnach Arrow lub Polars
  dla generycznej części spłaszczania i składania struktur 00b.
  (Pomiar 50 tys. obiektów JSON: `lifted_tables.spread_object` 0,133 s
  vs `json.loads` + Arrow `struct_field` + serializacja TSV 0,116 s,
  bez obsługi rozróżnienia brak klucza vs `null`/`""`/`{}`/`[]`.
  Zachowano `lifted_tables`.)

Kandydaci (8 funkcji): `spread_list`, `spread_labelled`, `spread_features`,
`spread_object`, `join_labelled`, `join_features`, `join_list`,
`join_object` w `pipeline/lifted_tables/functions.py`. Sprawdzić typy
`struct`/`list`, `unnest`, `explode`, pola struktur i rekonstrukcję list
z indeksami rodziców. Zachować rozróżnienie pomiędzy brakiem pola, null,
pustą listą i pustym tekstem oraz powiązania między kluczami i pozycjami
elementów. Uwzględnić podziały REF-101..REF-104; po zmianie porównać pełne
tabele 00b/00c i publiczne próbki. Większą zmianę formatu roboczego ocenić
na podstawie rzeczywistego wpływu na dalsze etapy.

[Arrow Compute](https://arrow.apache.org/docs/python/compute.html),
[Polars Streaming](https://docs.pola.rs/user-guide/concepts/streaming/).

### REF-164 — wektorowe operacje tekstowe i długość wspólnego prefiksu

- [x] Zmierzyć operacje tekstowe w PyArrow Compute oraz długość
  wspólnego prefiksu przy użyciu `rapidfuzz.distance.Prefix.similarity`.
  (`3ba82fe`: `pc.utf8_lower` niezgodne dla `İ`/`ΟΣ`; dodano szybką
  ścieżkę Unicode NFC w `canonical_word` (1,46×, 0 różnic na całym
  Unicode); `lcp_len` 22 ms vs `rapidfuzz` 9 ms na 200 tys. par —
  zachowano stdlib Python.)

Kandydaci (5 funkcji) w `core/morphology/functions.py`: `clean`,
`clean_word`, `canonical_word`, `is_word`, `lcp_len`. Arrow oferuje
`utf8_lower`, `utf8_normalize`, zastępowanie regex i badanie znaków.
W lokalnym porównaniu `utf8_lower("İ")` daje `i`, a Python `i̇`;
dla `ΟΣ` Arrow daje `οσ`, a Python `ος`. Zachować projektową semantykę
`canonical_word`, w tym NFC, znaki niewidoczne, przycinanie i małe litery,
testować Unicode oraz zgodność kluczy na całych źródłach. `lcp_len` ma
mało wywołań w kodzie; ocenić koszt konwersji i wywołań natywnych w
przypadkach rzeczywiście mierzonych w profilu. Wdrożyć szybsze,
równoważne operacje po testach `test_canonical_word.py` i golden.

[Arrow Compute](https://arrow.apache.org/docs/python/compute.html),
[RapidFuzz Prefix](https://rapidfuzz.github.io/RapidFuzz/reference/distance/Prefix.html).

### REF-165 — indeks wyszukiwania tematów, afiksów i klityk

- [x] Po pomiarach AUD-07/21 porównać obecne wyszukiwanie kandydatów
  na morfemy z MARISA Trie oraz automatem Aho–Corasick.
  (Pomiar 150 tys. tematów, 50 tys. zapytań, 238 890 trafień: `set`
  0,039 s vs `marisa_trie` budowa 0,018 s + `prefixes` 0,027 s =
  0,045 s. Zachowano `set` bez nowej zależności.)

Kandydaci (3 funkcje): `find_filtered_chain` i `build_chain_configs`
w `compound_detection/functions.py` oraz `match_clitic` w
`inflectional_segmentation/functions.py`. `marisa_trie.Trie.prefixes`
pozwala wyszukiwać pasujące tematy bez sprawdzania każdego podciągu,
a `pyahocorasick` może indeksować wiele wzorców naraz. Zmierzyć czas
budowy indeksów, dopasowań, pamięć i wpływ na cały etap. Utrzymać
lingwistyczne ograniczenia algorytmu, remisy, interfiksy i granice.
Uwzględnić REF-35, REF-61..REF-67 i REF-52. Oba pakiety mają koła dla
CPython 3.14 na Linuksie; wybór uzależnić od pomiarów.

[MARISA Trie](https://marisa-trie.readthedocs.io/en/latest/tutorial.html),
[pyahocorasick](https://pyahocorasick.readthedocs.io/en/latest/index.html).

### REF-166 — gotowe operacje grafowe dla rodzin i zależności

- [x] Porównać własne operacje grafowe z dostępnymi implementacjami
  Union-Find, spójnych składowych i sortowania topologicznego.
  (`be2978c`: wdrożono `graphlib.TopologicalSorter` ze stdlib w
  `runner/constants.py:validate_stage_specs`; zachowano prosty
  Union-Find w `manual_segmentations/functions.py`.)

Kandydaci (3 funkcje): `manual_segmentations/functions.lemma_families`,
`runner/functions.execute`, `RunLedger.check_dependencies`. Dla rodzin
porównać `networkx.utils.UnionFind` i, jeśli skala uzasadnia, SciPy
`sparse.csgraph.connected_components`. Zachować najmniejszy lemat jako
jednoznaczną nazwę rodziny oraz dokładny podział train/eval. Dla runnera
sprawdzić standardowy `graphlib.TopologicalSorter` (bez nowej zależności)
przy wspólnym opisie DAG z AUD-20 i REF-138. Zachować walidację manifestów,
kolejność etapów, zakresy, blokady oraz publikację. Przy niewielkim koszcie
i czytelności obecnego Union-Find pozostawienie go jest uzasadnione.

[NetworkX Union-Find](https://networkx.org/documentation/stable/_modules/networkx/utils/union_find.html),
[SciPy connected_components](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csgraph.connected_components.html),
[Python graphlib](https://docs.python.org/3.14/library/graphlib.html).

### REF-167 — gotowe mechanizmy buforowania i równoległości

- [x] Sprawdzić użycie `Executor.map(buffersize=..., chunksize=...)`
  z Python 3.14 oraz natywnego przetwarzania Arrow w pipeline.
  (`d51a6d7`: dodano `buffersize` (domyślnie `workers * 2`) w
  `core/parallel.py:parallel_map` z użyciem Python 3.14 `Executor.map`.)

Kandydaci (2 funkcje): `core/parallel.parallel_map` i
`pipeline/parsed_parquet.encode_batches`. Porównać bez ograniczeń
buforowania oraz z kontrolowanym buforem i odpowiednim chunkowaniem;
zachować kolejność wyników, inicjalizację workerów, błędy i ścieżkę
jednoprocesową. Sprawdzić łączny koszt serializacji obiektów i wykorzystanie
wątków Arrow przy odczycie i zapisie batchy. Uwzględnić interakcję puli
Python z innymi silnikami (rapidgzip, Arrow, Polars/DuckDB). Wyniki
porównywać w benchmarkach AUD-07/09 z uwzględnieniem AUD-11 i REF-158.

[Python concurrent.futures](https://docs.python.org/3.14/library/concurrent.futures.html).

## Rozszerzenie zastosowania wybranych rozwiązań po REF-154–167 (2026-12-20)

Stan po `9c57d84`. Analiza całego `src/polmorfex/` i `tests/` pod kątem
dalszego wykorzystania rozwiązań sprawdzonych i wdrożonych w
`REF-154`–`REF-167` (PyArrow CSV/TSV, PyArrow `RecordBatch`/Parquet/IPC,
LibYAML `CSafeLoader`/`CSafeDumper`, szybka ścieżka Unicode NFC,
`graphlib.TopologicalSorter`, `Executor.map(buffersize=...)` z Python
3.14) — bez dodawania nowych zewnętrznych zależności.

### REF-168 — strumieniowy `read_tsv_batches_arrow` dla `read_source_masks` i etapów 03b–04

- [x] Dodać strumieniowy `read_tsv_batches_arrow` oparty o
  `pyarrow.csv.open_csv` w `core/io/functions.py` i przenieść na niego
  wielokolumnowe odczyty TSV.
  (`10041f1`: `read_tsv_batches_arrow` i przełączenie `read_columns` na
  `open_csv`; na 629 MB `words.tsv` 2 kolumny: 1,091 s vs 3,001 s
  Python = 2,75× szybciej przy stałym RAM.)

Po `REF-157` z Arrow CSV korzystają tylko `read_column_set` i
`read_key_value_map`, natomiast ok. 25 wywołań `read_columns` nadal
parsuje miliony wierszy w Pythonie (`split_tsv_line`):
`core/io/functions.py:read_source_masks`,
`inflectional_segmentation/functions.py` (`load_identity_forms`,
`load_inflections`, `load_proper_name_inflections`, `load_chain_splits`),
`compound_detection/functions.py`,
`derivational_segmentation/functions.py` oraz
`morph_inventory/functions.py` (~14 wywołań). `open_csv` zachowuje stały,
niski narzut RAM (jak `read_columns`) przy ~2× szybszym parsowaniu C++
i ścisłej walidacji szerokości wiersza.

### REF-169 — odczyt tabel Stage 00b przez PyArrow CSV w `word_extraction`

- [x] Zmierzyć i wdrożyć `pyarrow.csv.open_csv` (z `quote_char=False`
  i projekcją kolumn) w odczycie wielomilionowych tabel TSV Stage 00b
  w `pipeline/word_extraction/raw_records.py`.
  (`413eac9`: `_read_tsv_records` oparte o `read_tsv_batches_arrow`;
  na 452,7 MB `00b/sgjp/records.tsv` / 7,46 mln wierszy: 4,744 s vs
  5,358 s Python = 1,13× szybciej.)

Etap 00c czyta dziesiątki milionów wierszy TSV (SGJP, PoliMorf, NKJP1M,
CCPL, Kaikki) pętlą Pythona po liniach. Przeniesienie odczytu na
`open_csv` (z zachowaniem semantyki pustych komórek, ucieczek znaków
i walidacji nagłówka) ujednolici warstwę TSV z `core/io` i ograniczy
koszt parsowania tekstu w 00b → 00c.

### REF-170 — bezpośredni odczyt `pa.RecordBatch` w pozostałych konsumentach 00c

- [x] Przenieść `manual_segmentations/functions.py:read_annotations` na
  `parsed_word_batch_inputs` i uprościć nieużywane ścieżki `EntryReader`
  w `relations/functions.py` oraz `word_relations/functions.py`.
  (`2d3d39f`: `read_annotations` czyta `pa.RecordBatch` przez
  `_AnnotationRow`; zachowano `collect_pairs` używane przez testy.)

Po `REF-154`/`REF-155`/`REF-158` główne ścieżki Stage 01 i 02 nie
tworzą już obiektów `Entry`, jednak `read_annotations` nadal korzysta z
`parsed_word_inputs` (dla kolumn `form`, `lemma`, `segmentation`, `pos`,
`links`), a w `relations` i `word_relations` pozostały pomocnicze ścieżki
`EntryReader` (`spill`, `collect_inflections`, `collect_pairs`).
Ujednolicenie ograniczy duplikację i pozostawi `batch_entries` wyłącznie
dla testów i kontraktów.

### REF-171 — kolumnowy spill Arrow IPC / Feather zamiast `pickle`

- [x] Porównać i zastąpić `pickle.dump`/`pickle.load` w
  `pipeline/bucket_spill.py` i `word_relations/functions.py`
  (`write_inflection_spill`) formatem Arrow IPC (LZ4) dla jednorodnych
  kubełków relacji i fleksji.
  (`4c55da4`: `write_bucket_tables`/`iter_bucket_tables` i Arrow IPC
  LZ4 w `relations` oraz `word_relations`; na 500 tys. krotek: 0,313 s
  vs 0,575 s `pickle` = 1,84× szybciej, 9,6 MB vs 15,6 MB = -38,5%
  dysku, usunięto `pickle` i `S301` z obu modułów.)

Obecnie Stage 01 i Stage 02 zapisują dziesiątki milionów krotek przez
`pickle` (wymagając `# noqa: S301`, wysokiego kosztu serializacji Pythona
i większego I/O). Zapis kolumnowy w Arrow IPC (LZ4) z istniejącej
zależności `pyarrow` eliminuje `pickle`, zmniejsza obciążenie dysku
i umożliwia wektorowe scalanie/sortowanie kubełków.

### REF-172 — kolumnowy indeks Stage 02 (`inflections.parquet`) dla 03d i 04

- [x] Zbadać emisję kompaktowego artefaktu Parquet obok
  `02_word_relations/inflections.tsv` (analogicznie do `lemma_index.parquet`
  z AUD-12 i `typed_segments.parquet` z AUD-14).
  (Pomiar na 325,3 MB / 4,37 mln wierszy `02/inflections.tsv`: po
  `REF-168` `open_csv` czyta plik w 0,641 s; zapis Zstd Parquet kosztuje
  0,735 s / 19 MB, a odczyt 0,301 s — bilans netto +0,395 s. Nie
  dodawano nadmiarowego artefaktu Parquet.)

Najcięższym pozostałym plikiem TSV czytanym przez kolejne etapy jest
`02_word_relations/inflections.tsv` (wraz z `proper_name_inflections.tsv`
i `identity_forms.tsv` — łącznie ~5,5 mln wierszy czytanych w 03d i w
ścieżkach zapasowych 04). Zapis Zstd Parquet z projekcją kolumn
`(word, base_lemma, pos, tags, sources, nkjp1m_freq)` przyspieszy start
etapu 03d bez zmiany formatu publicznych tabel TSV.

### REF-173 — szybka ścieżka `unicodedata.is_normalized("NFC")` w `clean` i `clean_word`

- [x] Rozszerzyć optymalizację NFC z `REF-164` na `clean()` i
  `clean_word()` w `core/morphology/functions.py`.
  (`7b01e79`: szybka ścieżka NFC i ASCII; na 360 tys. par wywołań:
  0,083 s vs 0,159 s = 1,92× szybciej przy pełnej zgodności.)

`clean()` wywoływane jest dziesiątki milionów razy (dla `pos`,
`qualifiers`, `name_type`, `homonym`, `tag`, `origin`, `affix` oraz w
`clean_word` przy wyliczaniu `casing` każdego słowa w Stage 01) i zawsze
uruchamia `unicodedata.normalize("NFC", ...)`, regex `INVISIBLE.sub` oraz
`" ".join(text.split())`. Szybka ścieżka dla czystych napisów ASCII/NFC
bez spacji brzegowych, podwójnych spacji i znaków niewidocznych
wyeliminuje miliony alokacji list i wywołań regex przy 100% zgodności
Unicode.

### REF-174 — `ThreadPoolExecutor.map(buffersize=2)` w `encode_batches` i `chunksize` w `parallel_map`

- [x] Zastąpić ręczny lookahead `pending = pool.submit(...)` w
  `pipeline/parsed_parquet.py:encode_batches` wywołaniem
  `pool.map(arrow_table, batches, buffersize=2)` z Python 3.14 oraz
  udostępnić `chunksize` w `core/parallel.py:parallel_map`.
  (`31a9c24`: zastąpiono 11-liniową pętlę w `encode_batches` przez
  `pool.map(..., buffersize=2)` oraz dodano `PoolOptions` z
  `buffersize` i `chunksize` w `core/parallel.py`.)

Ręczna pętla lookaheadu w `encode_batches` duplikuje wbudowany mechanizm
ograniczonego bufora `Executor.map(buffersize=...)` z Python 3.14.
Dodatkowo zmierzenie `chunksize` (np. przez opcjonalny obiekt konfiguracji
dla zachowania limitu `PLR0913`) może zmniejszyć narzut IPC przy
przetwarzaniu dziesiątek drobnych kubełków i zakresów row-groupów.

### REF-175 — ujednolicenie odczytu i zapisu YAML w `tests/` na LibYAML

- [x] Zastąpić pozostałe 40 wywołań `yaml.safe_load` / `yaml.safe_dump`
  w `tests/` funkcjami `load_yaml` / `dump_yaml` z `polmorfex.core.io`.
  (Przełączono wszystkie 16 plików testowych oraz rozszerzono
  `load_yaml` o `str | bytes`.)

Po `REF-160` cały kod produkcyjny w `src/` korzysta z LibYAML
(`CSafeLoader` 9,7× / `CSafeDumper` 6,2×). Przeniesienie testów
integracyjnych na te same helpery skróci czas uruchamiania `pytest`
i ujednolici obsługę YAML w całym repozytorium.

### REF-176 — `graphlib.TopologicalSorter` w grafach słowotwórczych Stage 03a/03b

- [x] Zbadać zastąpienie ręcznych pętli wykrywania cykli i porządkowania
  łańcuchów derywacyjnych w `derivational_segmentation` (03b) oraz
  `base_lemmas` (03a) przez `graphlib.TopologicalSorter` ze stdlib.
  (Weryfikacja kodu: `base_lemmas` i `derivational_segmentation`
  przetwarzają płaskie zbiory bez przechodzenia grafu/cykli; jedyny
  DAG w `src/` jest już w `runner/constants.py` z `REF-166`.)

Po wdrożeniu `TopologicalSorter` w `runner/constants.py` (`REF-166`)
warto sprawdzić, czy jawne sortowanie topologiczne (lub detekcja cykli
`CycleError`) uprości i przyspieszy budowanie łańcuchów `word → base`
w 03a/03b przy zachowaniu dotychczasowych reguł rozstrzygania cykli.

## Audyt wiki agentów (2026-12-20)

Stan audytu: główne repozytorium `b3426b5`, repozytorium `agents/`
`42bb930`. Sześć stron wiki miało 2 914 linii, 19 845 słów i 381
odnośników względnych, z których 54 prowadziły do 38 nieistniejących
ścieżek. `architektura.md` i `etapy-i-decyzje.md` zajmowały około 76%
objętości. Wzajemne odnośniki między sześcioma stronami były kompletne.

Zakres prac: `agents/wiki/`, z uwzględnieniem `AGENTS.md`. Wiki ma być
aktualnym źródłem wiedzy roboczej. Zachować udokumentowane decyzje,
uzasadnienia, pomiary i identyfikatory commitów w historii. Stan kodu,
źródeł i backlogu sprawdzić ponownie przed każdą zmianą. Zatwierdzać
zmiany wiki osobno w `git -C agents`, zgodnie z jej hookami. Zachować
transkrypty `agents/sessions/` bajt w bajt. W razie zmian instrukcji
zatwierdzić je osobno w głównym repozytorium.

### WIKI-01 — Aktualizacja indeksu wiki (P0)

- [x] Przebudować `agents/wiki/README.md` tak, aby stanowił aktualną mapę
  wiedzy i punkt wejścia do zadania agenta.
- Dodać nawigację według etapów i tematów oraz wskazania, które strony
  czytać przy zmianach źródeł, algorytmów, schematów i narzędzi.
- Uzupełnić odnośniki do `docs/00b-kolumny.md`, `docs/00c-audyt.md`,
  `issues.md`, `AGENTS.md` i katalogu `agents/sessions/` (obecny link do
  katalogu prowadzi do jednego starego transkryptu).
- Poprawić opis liczby źródeł i aktualnej numeracji etapów. Po wykonaniu
  kolejnych zadań WIKI utrzymywać indeks w zgodzie z nową strukturą.

Kryterium ukończenia — wszystkie strony wiki mają wpis w indeksie,
aktualne odnośniki i krótką informację o przeznaczeniu.

Wykonano 2026-12-20 w `agents/` (commit `6b444b4`, `6a661c2`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-02 — Aktualny stan i archiwum decyzji (P0/P1)

- [x] Oddzielić obowiązujące zasady projektu od historii decyzji,
  zastąpionych rozwiązań i zakończonych eksperymentów.
- Zweryfikować aktualne nazwy etapów z `core/paths.py`, DAG z
  `pipeline/runner/constants.py`, zasady próbek z `core/constants.py`,
  publikację plików z `.gitignore` i źródła z ich rejestrem.
- Poprawić m.in. nieaktualne nazwy 01 i 03a–03c, moduł próbek 100
  zamiast 16 384, twierdzenie o przechowywaniu pełnych `SUMMARY.yaml`
  w Gicie, dawny odczyt segmentacji ręcznych z 00b i opis pól
  pochodzenia 00c. Zweryfikować wartości względem stanu przy realizacji.
- Zachować historyczne decyzje, daty, commity, uzasadnienia i powiązania.
  Oznaczyć status decyzji oraz wskazać decyzję ją zastępującą.

Kryterium ukończenia — aktualna dokumentacja jest spójna z kodem, a
zastąpione reguły i historyczne wyniki są dostępne w archiwum.

Wykonano 2026-12-20 w `agents/` (commit `73e718e`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-03 — Dokumentacja poszczególnych etapów (P1)

- [x] Rozdzielić treść `etapy-i-decyzje.md` na aktualne strony etapów
  00a, 00b, 00c, 01, 02, 03a, 03b, 03c, 03d i 04.
- Dla każdego etapu opisać cel, wejścia, wyjścia, kanoniczne ścieżki,
  schemat, algorytm, filtry, zależności, CLI, testy i ograniczenia.
- Powiązać strony z aktualnymi modułami, dokumentacją schematów oraz
  właściwymi decyzjami historycznymi. Uaktualnić indeks i odnośniki.
- Wykorzystać rozdzielenie historii z WIKI-02 zamiast kopiować całą
  chronologię na każdą stronę.

Kryterium ukończenia — opis każdego z dziesięciu etapów pozwala ustalić
jego aktualny kontrakt i miejsce w pipeline bez odczytu całej historii.

Wykonano 2026-12-20 w `agents/` (commit `5e6a2dd`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-04 — Uproszczenie mapy architektury (P1)

- [x] Przebudować `architektura.md` na aktualną mapę odpowiedzialności
  pakietów, kontraktów oraz kierunków zależności.
- Zastąpić długi katalog przenoszenia pojedynczych funkcji, klas i
  stałych krótkimi opisami aktualnych pakietów i ich publicznego API.
- Zachować ważne decyzje o refaktoryzacji w historii z odpowiednimi
  commitami. Zweryfikować aktualne ścieżki modułów, w tym pakiety
  `readers`, `core`, `pipeline`, `sources` i `cli`.
- Zachować aktualny DAG, zasady determinizmu, izolacji etapów,
  próbkowania i zarządzania artefaktami, odsyłając do stron etapów.

Kryterium ukończenia — mapa odpowiada aktualnemu układowi kodu,
umożliwia znalezienie implementacji i zawiera odnośniki do jej historii.

Wykonano 2026-12-20 w `agents/` (commit `9175637`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-05 — Pełny katalog źródeł (P2)

- [x] Uzupełnić `zrodla-danych.md` na podstawie wszystkich manifestów
  `data/sources/*/*/SOURCE.yaml` oraz rejestru źródeł.
- Dla każdego źródła wskazać identyfikator, przeznaczenie, możliwości,
  status aktywności, format, licencję, dopuszczalność publikacji próbek,
  czytniki, znane ograniczenia i odnośnik do manifestu.
- Rozróżnić źródła domyślnej konfiguracji, dostępne przez
  `run --all-sources` i dopuszczane przez jawną konfigurację. W dniu
  audytu istniało 26 manifestów, z czego 13 źródeł wyłączono domyślnie.
- Powiązać katalog z `data/sources/README.md` i zachować historię
  odzyskania lub ponownego zrzutu danych.

Kryterium ukończenia — katalog obejmuje każde źródło z rejestru i ma
zgodne z manifestami, działające odnośniki oraz aktualny status.

Wykonano 2026-12-20 w `agents/` (commit `a9cc02a`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-06 — Mapa przepływu informacji (P2)

- [x] Udokumentować przepływ informacji źródłowej od 00a przez 00b i
  00c do konsumentów w etapach 01–04.
- Dla istotnych kategorii danych wskazać reprezentację wejściową,
  transformacje, reprezentację w 00c, faktycznego konsumenta oraz
  informacje odkładane, świadomie pomijane lub jeszcze niewykorzystywane.
- Ująć dane fleksyjne, morfologiczne, słowotwórcze, relacje, przykłady,
  etymologię, cechy UD, segmentacje, afiksy i metadane pochodzenia.
- Uwzględnić rozpakowywanie struktur, list i obiektów JSON oraz kolejki
  `deferred/`, `removed/` i `linguistic/`. Oprzeć szczegółowy opis
  kolumn na `docs/00b-kolumny.md` i `docs/00c-audyt.md`.

Kryterium ukończenia — mapa pozwala prześledzić każdy istotny rodzaj
informacji ze źródła do wyjścia oraz wskazuje potwierdzone straty.

Wykonano 2026-12-20 w `agents/` (commit `1b2d0fb`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-07 — Naprawa odnośników (P0)

- [x] Usunąć wszystkie niedziałające odnośniki względne do plików,
  katalogów i nagłówków wiki.
- Audyt wykazał 54 uszkodzone wystąpienia odnośników do 38 różnych
  ścieżek (4 w architekturze, 41 w etapach, 2 w otwartych sprawach,
  7 w źródłach danych). Ponowić pomiar na aktualnych stronach.
- Poprawić odnośniki po przeniesieniu źródeł do `lexical/` i `texts/`,
  zmianie numeracji etapów oraz rozbiciu modułów na pakiety.
- Historyczne odnośniki opatrzyć właściwym commitem i ścieżką z epoki.
  Dla lokalnych artefaktów wyraźnie wskazać ich etap oraz ścieżkę;
  pełne pliki wynikowe mogą nie istnieć w czystym checkoutcie.

Kryterium ukończenia — lokalne odnośniki do aktualnej dokumentacji i
kodu są poprawne, a historyczne lub lokalne artefakty opisane czytelnie.

Wykonano 2026-12-20 w `agents/` (commit `e8438c4`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-08 — Uporządkowanie otwartych spraw (P2)

- [x] Przejrzeć `otwarte-sprawy.md` i uzgodnić aktualne zadania z
  `issues.md` (kanonicznym backlogiem projektu).
- Przenieść zakończone zadania, rozwiązane błędy i stare eksperymenty
  do historii, a pomiary do miejsca wskazanego w WIKI-10.
- Zachować otwarte decyzje językowe, niepotwierdzone hipotezy oraz
  obserwacje niezbędne przy realizacji poszczególnych zadań.
- Linkować do identyfikatora issue zamiast duplikować jego stan lub
  listę kroków. Zaktualizować stare stwierdzenia po weryfikacji kodu.

Kryterium ukończenia — aktualna lista nie zawiera zakończonych spraw
jako otwartych, a status zadań ma jedno źródło w `issues.md`.

Wykonano 2026-12-20 w `agents/` (commit `f8ddca2`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-09 — Dokumentacja algorytmów językowych (P2)

- [x] Opracować aktualne opisy lematyzacji i homonimii, rozpoznawania
  fleksji i derywacji, segmentacji, złożeń, oboczności, klityk,
  klasyfikacji afiksów oraz konfliktów między źródłami.
- Dla każdego algorytmu opisać wejścia i wyjścia, reguły decyzyjne,
  priorytety, przypadki brzegowe, przykłady i znane ograniczenia.
- Wskazać rzeczywiste funkcje i odpowiednie testy oraz powiązania ze
  stronami etapów i źródeł. Opisy zasad odróżnić od pomysłów i hipotez.
- Wykorzystać istniejące decyzje projektowe i przykłady, sprawdzając
  ich aktualność względem implementacji.

Kryterium ukończenia — opisy umożliwiają zrozumienie reguł językowych
bez konieczności rekonstruowania ich z historii commitów.

Wykonano 2026-12-20 w `agents/` (commit `197a543`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-10 — Archiwum pomiarów wydajności (P3)

- [x] Zebrać pomiary rozproszone w `architektura.md`, `etapy-i-decyzje.md`,
  `otwarte-sprawy.md` i `narzedzia-i-jakosc.md` na dedykowanej stronie.
- Dla każdego pomiaru podać datę, commit, konfigurację źródeł, wersje
  narzędzi i środowisko, liczbę workerów, wielkość danych, czas,
  zużycie pamięci (jeśli zmierzone), metodę i punkt odniesienia.
- Oznaczyć wyniki sprzed zmian schematów lub algorytmów jako historyczne.
  Brakujące metadane oznaczyć jako nieznane, bez odtwarzania ich z pamięci.
- Powiązać porównania z AUD-07, AUD-22, AUD-23 i odpowiednimi REF, w tym
  z pomiarami gotowych rozwiązań z REF-154–167.

Kryterium ukończenia — pomiary zachowują kontekst, pozwalają ocenić
porównywalność wyników i wskazują właściwe zadania optymalizacyjne.

Wykonano 2026-12-20 w `agents/` (commit `926900a`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-11 — Aktualizacja procedur roboczych (P3)

- [x] Przebudować `narzedzia-i-jakosc.md` na aktualny przewodnik pracy
  z repozytorium. Zweryfikować polecenia względem CLI i konfiguracji.
- Opisać uruchamianie pojedynczych etapów i podzbiorów źródeł,
  wznowienie pipeline, walidację manifestów i diagnostykę przerwanego
  przebiegu, odzyskanie plików oraz różnicę między `fetch` i `run`.
- Uporządkować pracę równoległą, izolowane worktree, kontrolę cudzych
  zmian i commitowanie z obowiązkowymi hookami. Usuwanie oczekujących
  katalogów wynikowych opisywać z uwzględnieniem trwających przebiegów.
- Usunąć z głównego przewodnika dawne, jednorazowe instrukcje scalania
  gałęzi i opisy stanu worktree, zachowując je w historii.

Kryterium ukończenia — procedury są wykonywalne na bieżącym kodzie,
zgodne z `AGENTS.md` i odsyłają do aktualnej konfiguracji jakości.

Wykonano 2026-12-20 w `agents/` (commit `4ad360c`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-12 — Metadane aktualności stron (P3)

- [x] Ustalić spójny, prosty format metadanych każdej aktualnej strony:
  data ostatniej weryfikacji, commit kodu i pliki będące podstawą opisu.
- Zaktualizować zasady wiki w indeksie i dokumentować weryfikację przy
  zmianach. Dla archiwum zachować datę i commit historycznej decyzji.
- Oznaczać, które opisy wymagają ponownego sprawdzenia po zmianie
  wskazanych modułów, schematów, źródeł lub konfiguracji.
- Utrzymywać metadane w sposób, który nie wymaga przepisywania całej
  wiki przy każdym commicie niezwiązanym z danym tematem.

Kryterium ukończenia — agent może ustalić podstawę aktualności każdej
strony i szybko odnaleźć właściwe miejsca w kodzie lub konfiguracji.

Wykonano 2026-12-20 w `agents/` (commit `e7d6e78`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

### WIKI-13 — Automatyczna kontrola jakości wiki (P3)

- [x] Dodać lekką, powtarzalną kontrolę poprawności wiki preferując
  istniejące narzędzia i mechanizmy Git.
- Sprawdzać lokalne odnośniki, nagłówki, wzajemne powiązania stron,
  indeks, metadane aktualności oraz zgodność nazw etapów i źródeł z
  kanonicznymi rejestrami. Uwzględniać historyczne commity i ignorowane
  artefakty lokalne przy sprawdzaniu odnośników.
- Zapewnić możliwość uruchomienia kontroli dla całej wiki i wykrycie
  błędu przed zatwierdzeniem zmian. Udokumentować polecenie.
- Ograniczyć zakres do `agents/wiki/`; nie formatować ani nie modyfikować
  zapisów w `agents/sessions/`. Zachować obowiązkową kontrolę sekretów.

Kryterium ukończenia — kontrola przechodzi dla poprawnego stanu wiki
oraz wykrywa przykładowy błędny link lub brak zgodności ze schematem.

Wykonano 2026-12-20 w `agents/` (commit `da16bad`); kryterium ukończenia
zweryfikowano ponownie na kodzie `9c57d84` (`check.py`: 0 błędów).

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

### P0 — poprawność, zależności i pochodzenie danych

- [x] **AUD-01 — Połączyć 00a → 00b → 00c.**
  [`raw_sources.py`](src/polmorfex/pipeline/raw_sources.py),
  [`source_words.py`](src/polmorfex/pipeline/source_words.py),
  [`parsed_sources.py`](src/polmorfex/pipeline/parsed_sources.py),
  [`readers/lexical.py`](src/polmorfex/readers/lexical.py).
  `parse_sources` wywołuje `reader_inputs` na oryginalnych plikach.
  Zbudować adaptery normalizujące rekordy 00b, z kluczem pochodzenia
  `(source, file, table, row, field)`, a w przypadku informacji relacyjnych
  zachować potrzebne pola 00a. Pilotaż na SGJP i MorphyNet, następnie pozostałe
  źródła. Zaakceptować po zgodności z golden testami, przy braku odczytu
  archiwum przez 00c i sprawdzalnej zgodności rekordów ze źródłem.
  **Wdrożenie 2026-12-18:** `normalized_words.py` obsługuje wszystkie 26
  zarejestrowanych źródeł. 00c odczytuje native `words.tsv` z 00b i zachowuje
  pochodzenie z 00a w czterech dodatkowych kolumnach. Runner wymaga 00b.
  Testy porównują adaptery z dotychczasowymi czytnikami i golden hashami.
  Dla pięciu źródeł z `pipeline.yaml` uzyskano identyczną projekcję
  7 577 926 wcześniejszych rekordów 00c i 144 identyczne hashe tabel/próbek
  01–04. Przebieg 00c–04 z istniejącego 00b (16 workerów, bez katalogu
  pobrań) trwał 234,46 s; samo 00c 46,59 s. Wzrost czasu 00c wynika m.in.
  z większego wejścia i zapisu pochodzenia; optymalizacja formatu pozostaje
  zadaniem AUD-08. Starsze 00b CCPL, plWordNet i Psychatog wymagają ponownego
  eksportu ze względu na dodatkowe metadane. Pozostałe źródła sprawdzono
  na fixture, bez pobierania ich kompletnych archiwów.
- [x] **AUD-02 — Jednoznaczna identyfikacja i unieważnianie etapów.**
  [`runner.py`](src/polmorfex/pipeline/runner.py),
  [`core/io/`](src/polmorfex/core/io/__init__.py).
  `pipeline_sources` kontroluje listę ID, ale nie wersje danych, parametrów,
  kodu i konkretnych wejść. Po przebudowie 00c z tymi samymi ID można użyć
  starego 01 i uzyskać niespójny 02. `prepare_output_dir` usuwa podsumowanie,
  pozostawiając stare pliki. 00b publikuje podsumowanie po każdym źródle.
  Zapisywać manifest wykonania zawierający odciski wejść, wersję schematu,
  parametry, stan ukończenia i hashe wyników. Publikować atomowo cały wynik,
  blokować równoległy zapis do tego samego katalogu i sprawdzać kompletność
  przed wznowieniem. Test przerwania i ponownego uruchomienia.
  **Wdrożenie 2026-12-18:** każdy z 10 etapów (`@atomic_stage` w
  [`core/io/publication.py`](src/polmorfex/core/io/publication.py)) buduje
  wynik w ukrytym katalogu `.polmorfex-<etap>-pending` i publikuje go
  atomowo przez `renameat2(RENAME_EXCHANGE)`; przerwanie zostawia poprzednią
  kompletną wersję, a ślad po nim jest usuwany przy następnym uruchomieniu.
  Rodzice katalogów wejść i wyjścia są blokowani przez `flock`, a wyjście
  nakładające się na wejście jest odrzucane. Runner zapisuje w
  `RUN_MANIFEST.yaml` ([`run_manifest.py`](src/polmorfex/pipeline/run_manifest.py))
  wersję schematu, stan, ID i hashe manifestów źródeł, kod etapu, środowisko
  (Python, `pyyaml`, `pyarrow`, `pyproject.toml`, `uv.lock`), parametry,
  odciski zależności i SHA-256 każdego pliku wyniku. Przed uruchomieniem
  etapu sprawdza przechodnio tożsamość i bajty zależności, a w 00a także
  hashe plików źródłowych. `prepare_output_dir` nie kasuje już
  podsumowania, bo stara wersja zostaje nietknięta do czasu wymiany. Przy
  bezpośrednim uruchomieniu etapu poza runnerem manifest nie powstaje, więc
  dalszy `run` żąda ponownego uruchomienia takiego etapu. Istniejące katalogi
  `data/stages/*` z przebiegów sprzed zmiany nie mają manifestu i wymagają
  przebudowy. Testy: `tests/test_run_manifest.py` oraz
  `test_interrupted_build_keeps_previous_generation`.
- [x] **AUD-03 — Ujednolicić konfigurację źródeł i ich możliwości.**
  [`core/source_flags/`](src/polmorfex/core/source_flags/__init__.py),
  [`readers/__init__.py`](src/polmorfex/readers/__init__.py),
  [`source_words.py`](src/polmorfex/pipeline/source_words.py),
  [`polish_wfn.py`](src/polmorfex/pipeline/polish_wfn.py).
  26 identyfikatorów czytników i tylko 7 flag morfologicznych. Wybór źródła
  do 00c/01 nie gwarantuje wykorzystania jego adnotacji w 02/04. Listy
  Wiktionary są w 01 jako przykłady, a klasyfikacja afiksów WFN ponownie
  czyta ich natywne TSV. Powiązać wpis rejestru źródła z manifestem,
  możliwościami (lematy, fleksja, derywacja, granice, frekwencja), legalnością
  próbki i adapterami. Konfiguracja powinna mieć zastosowanie także do
  pojedynczego etapu oraz opcjonalnego `fetch`/`verify`. Użyć tego samego
  mechanizmu selekcji i sprawdzać nieobsługiwane źródła przed wykonaniem.
  Testy włączenia/wyłączenia każdego rodzaju danych; brak ukrytych wejść.
  **Wdrożenie 2026-12-18:** rejestr `SOURCES` w
  [`core/source_flags/constants.py`](src/polmorfex/core/source_flags/constants.py)
  ma wpis (`SourceSpec`) dla każdego z 26 źródeł: możliwości (`Capability`:
  słowa, słowniki, lematy, fleksja, derywacja, relacje, granice, frekwencje,
  listy afiksów), bit `SourceFlag` i zgodę na próbki. Z niego pochodzą
  `LEMMA_SOURCES`, `INFLECTION_SOURCES`, `NEVER_SAMPLED`, `DICTIONARIES`
  (01), `RELATION_SOURCES` i `AFFIX_SOURCES` (manifest wykonania), więc
  żaden etap nie ma własnej listy identyfikatorów. `select_sources` jest
  jedynym wyborem dla `run`, 00a, 00c, `fetch` i `verify`: odrzuca nieznane
  ID i manifesty bez wpisu w rejestrze przed zapisem czegokolwiek (`run`
  nie tworzy nawet katalogu etapów). `--config`/`--all-sources` działają też
  w samodzielnych `raw-sources` i `normalize-sources` (domyślnie
  `pipeline.yaml`), a w `fetch`/`verify` są opcjonalne obok `--source`.
  Test spójności porównuje rejestr z czytnikami, adapterami 00c, czytnikami
  00b i manifestami z `data/sources`. Testy kluczowych rodzajów danych
  uruchamiają potok do Stage 02 dla pięciu wyborów źródeł i sprawdzają, że
  tabele, flagi `in_*` i kolumny `sources` zawierają wyłącznie dane źródeł
  wybranych, a listy afiksów są czytane tylko z wybranych. Niezmienione:
  00b przetwarza wszystko, co wyeksportowało 00a (`--source` oznacza tam
  częściowy reeksport), a klasyfikacja afiksów WFN nadal czyta natywne TSV
  list Wiktionary; jest to jawne wejście (`AFFIX_LISTS`) śledzone w manifeście
  wykonania. Włączenie ich do 00c wymaga kolumn `kind` i `sources` w rekordach
  (zob. AUD-04/AUD-08). Możliwość `boundaries` (Metamorphosis) jest
  zadeklarowana; wykorzystuje ją Stage 04 (AUD-04).
- [x] **AUD-04 — Wykorzystać bezpośrednio już oznaczone granice morfów.**
  `UnisegmentsMetamorphosisReader.parse_entries` zapisuje `segmentation`,
  a `words._record` agreguje ją do `segmentations`. Stage 04 składa cięcia
  heurystycznie z relacji i wyników 03b–03d; brak jawnej ścieżki przenoszącej
  ręczny rozkład do wyniku. Analiza formacji i inne typy relacji z Kaikki
  oraz Słowosieci trafiają do `relations.tsv`, ale nie wszystkie do aktywnych
  par. Zachować listę segmentów, przedziały Unicode, etykiety, źródło,
  confidence i powiązane alternatywne analizy. Rozdzielić dane ręcznie
  oznaczone do ewaluacji na podstawie decyzji o leakage (rodziny lematów).
  Test porównujący konkretne ręczne segmentacje z wynikiem i raport pokrycia
  per źródło oraz przyczyna odłożenia każdej adnotacji.

  Wdrożenie 2026-12-18: Stage 04 ma jawną ścieżkę
  [`manual_segmentations`](src/polmorfex/pipeline/manual_segmentations/).
  Czyta natywne tabele 00b źródeł z możliwością `boundaries` (obecnie
  Metamorphosis; opcja `source_words_dir`, CLI `--source-words-dir`,
  `--without-manual-segmentations`) i zapisuje `manual_segmentations.tsv`
  (+ próbkę publiczną zgodną z licencją). Wiersz zawiera listę segmentów,
  przedziały Unicode każdego segmentu (`0:4+4:6`, przy segmentach
  nieciągłych `0:2,3:4`), etykiety (z klucza `type`, jeśli źródło go ma),
  źródło, rodzaj adnotacji z rejestru (`manual`), annotatora, confidence
  (jeśli źródło go podaje; `PPM` to częstość, nie pewność), alternatywne
  analizy tej samej formy oraz heurystyczny rozkład Stage 04 z jego
  pochodzeniem. Status każdej adnotacji to `agrees`, `differs`,
  `no_heuristic` albo `deferred`; adnotacja odłożona (`invalid_annotation_json`,
  `no_spans`, `spans_not_a_partition`, `text_differs_from_spans`) ma
  w kolumnie `reason` swoją przyczynę i nie jest przenoszona. `SUMMARY.yaml`
  zawiera `manual_segmentations` z pokryciem per źródło (łącznie,
  przeniesione, przyczyny odłożenia, statusy, podział na zbiory).
  Podział eval/train jest deterministyczny po rodzinie lematów (formy
  dzielące lemat, także przez wielolematowe `chcieć|by|być`, zawsze
  w jednym zbiorze; 1/5 rodzin do `eval`), a raport sprawdza, że żaden
  lemat nie leży po obu stronach. Dane ręczne nie zmieniają `word_morphs`
  ani tabel ról; manifest wykonania zależy teraz także od 00b. Nic jeszcze
  nie uczy się na tych danych – podział jest przygotowany pod ewaluację.
  Niezrobione: raport pokrycia relacji Kaikki/Słowosieci, które trafiają
  do `relations.tsv`, ale nie do aktywnych par (wymaga osobnej decyzji,
  zob. AUD-08); etykiety typów morfów (Metamorphosis ich nie ma).
- [x] **AUD-05 — Ujednolicić semantykę normalizacji słowa i relacji.**
  `words.clean_word` (czyszczenie, sufiksy), `relations._word` i
  `word_relations._collect_pairs` (osobne `strip/lower` i weryfikacja
  lematów) mogą różnie interpretować wejście. Zaprojektować jeden kanoniczny
  klucz w 00c, zachować oryginalną formę i homonim, rozważyć NFC z testami
  znaków łączących, tabulatorów, ukośników, `+` i pustych pól. Zmiany
  pokrycia dokumentować przed zmianą golden hashy. Sprawdzić również
  wiele lematów i UPOS w UniSegments (obecnie `UPOS.get(upos)` dla całego
  pola z potencjalnym `|`).

  Wdrożenie 2026-12-18: jedna funkcja
  [`canonical_word`](src/polmorfex/core/morphology/functions.py) (NFC,
  usunięcie znaków niewidocznych, zwinięcie białych znaków i tabulatorów,
  odcięcie `{{…` i doklejonej interpunkcji `GLUED`, `lower()`, ponowne NFC;
  pusty klucz, gdy brak litery) zastąpiła siedem rozbieżnych miejsc:
  `words.clean_word` + `lower()`, `relations.as_word`, `lemma.strip().lower()`
  w `collect_pairs`, `PairAccumulator.record`, `load_morphynet_derivations`,
  `parsed_wfn_links` i `polish_wfn.read_links`. `clean`/`clean_word` oraz
  stałe `INVISIBLE`/`GLUED` przeniesiono do `core/morphology`; kopie
  w `words`/`relations` usunięto. Test `tests/test_canonical_word.py` podaje
  ten sam zestaw wejść (NFD/NFC, tab, nowa linia, miękki łącznik, `/`, `+`,
  `|`, puste i same spacje, liczby) słowom, relacjom, parom fleksyjnym
  i MorphyNet i wymaga identycznego klucza. Decyzje: `lower()`, nie
  `casefold()`; `/` obcinany tylko na końcu (`i/lub` zostaje); `+` i `|`
  zostają w kluczu, ale nowa reguła Stage 01 `reserved_character`
  usuwa takie słowa jawnie (raport `01/removed/reserved_character.tsv`),
  zamiast gubić je po cichu; lemat niebędący słowem nadal powoduje
  odrzucenie pary i jest wymieniony w raporcie odrzuceń.
  00c: `Entry` ma pole `homonym` (SGJP/PoliMorf `zamek:s1`, NKJP), tabela
  `entries.tsv` zachowuje formę i lemat bez zmian i dodaje `homonym`,
  `form_key`, `lemma_key` (wymaga przebudowy starych `00c_*`). Dalsze
  etapy nadal liczą klucz z formy (kolumny kluczy są kontrolne), a homonim
  nie rozróżnia słów od Stage 01 wzwyż. UniSegments: UPOS dzielony po `|`
  i przypisywany lematom po kolei (`VERB|AUX|AUX` → `V` dla każdego); jeden
  UPOS obejmuje wszystkie lematy, niezgodna liczba daje brak POS. Zachowanie
  wielu lematów pinują testy: para jest zachowana tylko, gdy wszystkie
  lematy są na liście Stage 01.
  Pokrycie przed zmianą golden hashy: na fixtures zmieniły się tylko
  kolumna `pos` formy `chciałabym` (pusta → `V`), nowy plik
  `01/removed/reserved_character.tsv` i podsumowania; zbiory wierszy
  `01/removed`, `02/removed` i wszystkie tabele 03a–04 są bez zmian. Na
  pełnych SGJP (7 458 563 wierszy) i PoliMorf (8 505 685) klucze form
  i lematów nie zmieniły się względem reguły Stage 01; względem
  reguły par fleksyjnych zmienił się jeden lemat (`tłumaczył(a)` →
  `tłumaczył(a`, już tak liczony w Stage 01), a w PoliMorf jedna forma ze
  `+` (`P+R`) trafia teraz do `reserved_character`. NKJP1M, KORBA,
  MorphyNet, WFN i Wiktionary nie były mierzone na pełnych danych.
- [x] **AUD-06 — Ochrona sortowania, kluczy i licencji na granicach etapów.**
  `morph_inventory._iter_inflection_stream` stosuje join po dwóch
  posortowanych strumieniach, a brak dopasowania daje `_EMPTY_INFL`.
  Weryfikować monotoniczność, unikatowość wymaganych kluczy, przynależność
  lematów, rekonstrukcję powierzchni z segmentów oraz liczyć brakujące
  rekordy. `SampledTsvWriter` i publiczne maski są istotnym mechanizmem
  projektu. Po zmianie silnika danych zachować projekcję publiczną per
  fakt, nie tylko per słowo. Dodać test konfliktu źródła publicznego
  i niepublicznego; próbki nie mogą zawierać metadanych niepublicznych.

  Wdrożenie 2026-12-18 (najpierw test czerwony, potem poprawka):
  `tests/test_public_projection.py` uruchamia cały potok na słowie
  `kotek`, które jest w SGJP (otwarte), a jego cięcie `kot+ek` zna tylko
  zamknięte Polish WFN. Przed poprawką `04/sample_word_morphs.tsv` i
  `04/sample_stems.tsv` pokazywały to cięcie (wiersz przechodził po bicie
  `sgjp`, a `morphs`/`analysis_source`/przykłady pochodziły z WFN). Teraz
  `WordRecord.facts` niesie maski źródeł faktów, na których opiera się
  analiza (cięcie lematu z kolumn `sources` tabel 03b/03c, informacja
  fleksyjna), a wiersz trafia do próbki tylko wtedy, gdy każdy fakt ma
  wsparcie publiczne (`shown_mask`). To samo dotyczy przykładów i masek
  źródeł tabel morfów oraz kolumny `heuristic` w
  `sample_manual_segmentations.tsv` (pełna tabela zachowuje wszystko).
  Granica: wsparcie cięcia to suma źródeł wierszy 03b/03c danego słowa,
  nie pojedynczej relacji. Tagi i `nkjp1m_freq` pochodzą z źródeł
  fleksyjnych; test przypina, że wszystkie są otwarte (dodanie zamkniętego
  źródła fleksyjnego wymaga osobnej projekcji).
  Granice etapów: `require_order` (`core/io`) wymaga ściśle rosnących kluczy
  obu wejść złączenia fleksji (`03d/*inflection_segmentations`,
  `02/*inflections`) oraz wyniku `heapq.merge`; nieposortowane wejście lub
  powtórzony klucz zatrzymuje etap z numerem wiersza (strumień relacji jest
  doczytywany do końca, bo samo złączenie nie widzi nieposortowanego
  ogona). Liczone, nie przerywające, w sekcji `integrity` pliku
  `04/SUMMARY.yaml` (z trzema przykładami): `missing_inflection_row` /
  `missing_proper_inflection_row` (brak wiersza relacji, dawniej ciche
  `EMPTY_INFL`), `missing_identity_form`, `lemma_not_in_base_lemmas`,
  `surface_differs_from_word` (morfy nie składają się na słowo) oraz
  `duplicate_key:<tabela>` w słownikach (03a, identity_forms, tabele
  cięć, złożenia), które dotąd nadpisywały duplikaty po cichu. Pełny
  przebieg na danych lokalnych (SGJP, PoliMorf, MorphyNet, Metamorphosis,
  listy Wiktionary; 281 s) przeszedł bez zatrzymania, a `integrity` jest
  puste. Na fixtures zmienił się tylko hash `04/SUMMARY.yaml`; próbki bez
  zmian. Niezrobione: projekcja per pojedyncza relacja zamiast per słowo
  (wymaga niesienia masek w 03b); obliczenie masek faktów dla przysłówków
  nie uwzględnia źródła samej derywacji przysłówka; zamknięte WFN nie było
  w wyborze źródeł przebiegu pełnego (test kanarkowy pokrywa je na
  fixtures).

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

### P2 — SOLID, DRY, YAGNI, KISS i utrzymanie

- [x] **AUD-17 — Single Responsibility / rozdzielenie obliczeń od zapisu.**
  W dużej części objęte podziałami pakietów REF-04..REF-25 oraz planem
  REF-30..REF-94. Po wdrożeniu właściwych REF i zmian kontraktu AUD-11..15
  przeprowadzić końcowy przegląd odpowiedzialności w 02, 03d i 04.
  Sprawdzić, czy pozyskiwanie paradygmatów, odkrywanie reguł, cięcie pary,
  agregowanie i zapisywanie mają czytelne granice oraz pozwalają testować
  algorytmy niezależnie od zapisu. Pozostałe problemy opisać konkretnie
  i poprawić zachowując publiczne wejścia etapów.
- [x] **AUD-18 — Open/Closed i Dependency Inversion w adapterach źródeł.**
  AUD-03 scentralizował możliwości i wybór źródeł, a rozszerzone `Entry`
  i schemat Parquet zapewniają typowane analizy, morfy i relacje.
  Pozostały niezależne rejestry `READERS`, `SOURCE_READERS`, `HEADERLESS`,
  `LIFTS` i `ADAPTERS`. Po podziałach REF-95..REF-133 i ujednoliceniu
  schematów oraz źródeł afiksów (REF-139/140) sprawdzić, czy jedna
  deklaracja źródła może wiązać jego możliwości z odpowiednimi adapterami
  bez wprowadzania zależności `core` → `pipeline`. Wspólne rejestracje
  powinny mieć kontrolę kompletności. Sprawdzić równoważność czytników
  kompresowanych, nieskompresowanych i normalizacji z 00b (LSP) oraz
  wykorzystywać projekcje kolumn i typowane fakty wymagane przez danego
  konsumenta (ISP). Dalsze abstrakcje rozważać przy aktualnym zastosowaniu.
- [x] **AUD-19 — DRY w serializacji, filtrach i propagacji.**
  Powtórzenia separatorów, schematów, escapowania i typów obejmują już
  REF-134..REF-153. Po tych zadaniach sprawdzić pozostałe funkcje JSON/TSV
  w eksporcie źródeł, z uwzględnieniem rzeczywistych różnic formatów.
  `words` i `relations` nadal mają podobne mechanizmy spill/merge; zakres
  konsolidacji zależy od wyników AUD-10/11. 03b/03c/04 ponownie odczytują
  i interpretują podobne tabele cięć; rozwiązywać to przy AUD-14/15.
  Przejrzeć pozostałe wspólne operacje filtrowania i propagacji. Przed
  konsolidacją porównać różnice w publicznych próbkach i regułach językowych.
- [x] **AUD-20 — KISS/YAGNI w orkiestracji i konfiguracji.**
  Runner i CLI podzielono na pakiety, a `44860b1` usunął alternatywną
  ścieżkę bezpośredniego czytania źródeł przez 01/02. Po REF-49, REF-94
  i REF-138 sprawdzić, czy `STAGES`, `STAGE_DIRS`, `DEPENDENCIES` i
  `stage_tasks` można zastąpić jedną deklaracją etapów z zależnościami po
  nazwach. Zachować zakresy etapów, blokady, manifesty i warunki aktualności
  z AUD-02. W CLI przejrzeć pozostałe powtórzenia argumentów oraz użycie
  historycznych aliasów przed ich ewentualnym wycofaniem. Usunąć
  `src/main.py` (szablon IDE), uporządkować nieaktualne nazwy etapów
  w dokumentacji i wiki. Zachować prostą lokalną orkiestrację.
- [x] **AUD-21 — Algorytm złożeń po pomiarze wydajności.**
  Zadanie warunkowe po AUD-07 oraz REF-35 i REF-61..REF-67. Historyczny
  czas 03c wynosił 0,56 s, więc najpierw ustalić aktualny udział tego etapu.
  `compound_detection.collect_boundaries` wykonuje przejścia po grafie
  dla każdego słowa, a `find_filtered_chain` szuka ścieżek,
  po `o` i innych interfiksach. Rekurencja bada podciągi i składa krotki.
  Profilować na długich słowach i danych z rosnącą liczbą złożeń.
  Jeżeli koszt uzasadnia optymalizację, przetestować trie/prefiksowe
  indeksowanie tematów albo DP z pamięcią
  stanów zawierających potrzebny kontekst granic. Zachować rozstrzygnięcia
  remisów, wykluczenia morfologiczne oraz bieżący wynik na golden fixtures.
  Jeśli zysk w całym przebiegu jest mały, utrzymać czytelny Python.
- [x] **AUD-22 — Odtwarzalność wydajności i testy kontraktów.**
  Istnieją golden hashe dla kompresji i liczby workerów, testy granic
  etapów, projekcji publicznej, manifestów oraz struktury i zachowania
  wzbogaconych danych źródłowych (`test_rich_sources.py`,
  `test_nested_columns.py`). Uzupełnić je o testy niezmienników między
  00c a 01–04: powiązania lemat–analiza–tag, wielokrotne analizy i
  homonimy, frekwencje tokenów, kierunki i pochodzenie relacji,
  warianty afiksów, ręczne granice segmentów, rekonstrukcję słowa oraz
  publiczną projekcję faktów. Uwzględnić planowane nowe granice danych
  AUD-11..15. Przygotować powtarzalne uruchamianie benchmarku AUD-07
  i porównań AUD-23, z zapisem parametrów i wersji danych. Używać małego,
  deterministycznego fixture w CI oraz lokalnego pełnego zestawu w
  osobnych pomiarach wydajności z ustaloną po pomiarze tolerancją.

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

### Błędy (`sources.py`)

- [x] `id: ../../esc` w manifeście wychodzi poza `downloads_dir`, bo kontrola
  ścieżki liczy bazę już z `source_id` (`:133-140`). Wymagać
  `id == manifest_path.parent.name`; wykryje to też powtórzone `id`.
- [x] Po błędzie SHA-256 zły plik zostaje pod docelową ścieżką (`:240-241`),
  a etapy czytają go bez sprawdzania. Weryfikować `.part`, potem `replace`.
- [x] Nieistniejący `sources_dir` daje `[]` (`:123`), więc `verify` kończy się
  sukcesem bez sprawdzenia czegokolwiek. Rzucać `SourceError`, gdy brak
  manifestów.
- [x] Zepsuty YAML rzuca `ParserError` (`:98`), a CLI łapie tylko
  `SourceError`. To samo z `OSError` i błędami sieci (`:170`). Opakować
  w `SourceError`.
- [x] `sha256: zz` przechodzi parsowanie (`:59`). Walidować
  `re.fullmatch(r"[0-9a-f]{64}", ...)`.
- [x] `urlopen` bez `timeout` może wisieć bez końca (`:170`).

### Reużywalność i podział (`sources.py`)

- [x] Etapy omijają manifesty: `stages/common.py`
  i `stages/stage02_word_relations.py` mają na sztywno nazwy plików
  (np. `sgjp-20261115.tab.gz`). Użyć `load_manifest` i `resolve_file_path`,
  zachowując obsługę rozpakowanych `.tab` i `.jsonl`.
- [x] `compute_sha256` i `_CHUNK_SIZE` są zduplikowane w `stages/common.py`.
  Zostawić jedną wersję.
- [x] `sync_sources` filtruje, pobiera, weryfikuje i formatuje napisy.
  Wydzielić `select_manifests(manifests, ids)` i `sync_file(...) -> Status`
  (`StrEnum`: `OK`, `CACHED`, `DOWNLOADED`); teksty raportu składać w CLI.
- [ ] Opcjonalnie, gdy moduł urośnie: podział na `manifest.py` (model
  i parsowanie) oraz `fetch.py` (sieć i weryfikacja).
  Odłożone: `sources.py` ma 305 linii, podział nic teraz nie daje.

### Współczesny Python (`sources.py`)

- [x] `type StorageMode = Literal["git", "external"]` (PEP 695) albo `StrEnum`.
- [x] `hashlib.file_digest(handle, "sha256")` zamiast własnej pętli.
- [x] `shutil.copyfileobj(response, output)` zamiast pętli w `download_file`.
- [x] `urlopen(url, timeout=60)` bez osobnego `Request` (jeden `noqa` mniej).

### Drobne (`sources.py`)

- [x] Plik z cache jest hashowany dwa razy (`:228-229`). Sprawdzić rozmiar,
  potem hashować raz.
- [ ] `if item.url is None` (`:234`) to w praktyce martwy kod, służy tylko
  zawężeniu typu.
  Odłożone: warunek zawęża typ dla `mypy`; bez niego trzeba
  rozbić `SourceFile` na dwie klasy.
- [x] `except Exception` nie sprząta `.part` po Ctrl-C.

### Testy do dopisania (`sources.py`)

- [x] Zły `id`, zepsuty YAML, brak katalogu, zły format SHA-256, nieudane
  pobranie nie zostawia pliku.

### Czego nie dodawać (`sources.py`)

Pydantic, `Protocol` dla downloadera, hierarchii klas. Ręczna walidacja
wystarczy po dokręceniu.

## `src/polmorfex/__init__.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`.

### Błędy (`__init__.py`)

- [x] Błędy etapów kończą się tracebackiem (`stage01`, `stage02`, `graphs`);
  `SourceError` jest łapany tylko dla `fetch` i `verify` (`:221-280`). Łapać
  `SourceError`, `OSError` i `ValueError` w jednym miejscu w `main`.
- [x] `--workers -3` jest przyjmowane i po cichu zamieniane na 1. Dodać typ
  `positive_int`. To samo dla `--top-paradigms` i `--expand-multilevel`
  (patrz sekcja `stage02_graphs.py`).
- [x] `--port 99999` kończy się `OverflowError` z tracebackiem. Walidować
  zakres 0-65535.
- [x] `verify --sources-dir <nieistniejący>` kończy się kodem 0 bez żadnego
  komunikatu. Przyczyna i poprawka w `sources.py` (sekcja wyżej).

### Podział (`__init__.py`)

- [x] `__init__.py` to całe CLI i importuje wszystkie etapy, więc
  `import polmorfex.sources` ładuje też `networkx`, `rustworkx`, `ipysigma`
  i `IPython` (ok. 295 ms, z czego samo `sources` ok. 37 ms). Przenieść CLI do
  `cli.py`, w `__init__.py` zostawić docstring, a w `pyproject.toml` ustawić
  `polmorfex = "polmorfex.cli:main"`.
- [x] Drabinę `if args.command == ...` zastąpić funkcjami `_cmd_fetch`,
  `_cmd_stage01` itd. podpiętymi przez `set_defaults(handler=...)`.
- [x] `--sources-dir` i `--downloads-dir` są zdefiniowane dwa razy. Wydzielić
  parser nadrzędny i użyć `parents=[...]`.
- [x] `_DEFAULT_SOURCES_DIR` i `_DEFAULT_DOWNLOADS_DIR` powielają stałe
  z `stages/common.py`. Zostawić jedną definicję w lekkim module.

### Drobne (`__init__.py`)

- [x] `--serve` i `--serve-only` powinny być w grupie wzajemnie wykluczającej.
- [x] `graph_res`, `res02`, `result`: ujednolicić nazwy.
- [x] `build_stage02` dostaje `workers` obok `Stage02Options`, a
  `build_stage02_graphs` wszystko w opcjach. Ujednolicić.
- [x] Brak `__main__.py`, więc `python -m polmorfex` nie działa.
- [x] Domyślne ścieżki są względne wobec katalogu roboczego. Napisać to
  w `--help`.

### Testy do dopisania (`__init__.py`)

- [x] CLI nie ma testów. Dodać: parsowanie podkomend, złe `--workers`
  i `--port`, brak danych wejściowych daje `error: ...` i kod 1.

### Czego nie dodawać (`__init__.py`)

`click`, `typer`, klas komend, rejestru pluginów. `argparse` wystarczy.

## `stages/stage02_word_relations.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`.

### Błędy (`stages/stage02_word_relations.py`)

- [x] Rozpakowane `.jsonl` są dzielone przez `str.splitlines()` (`:227`),
  który tnie też na U+2028 wewnątrz napisu JSON. Ten sam rekord przechodzi
  z `.gz`, a z `.jsonl` daje `JSONDecodeError`. Dzielić tylko po `\n`. To samo
  w `:177` i w `common.py` (`:262`, `:324`). Nie sprawdzono, czy U+2028
  występuje w prawdziwych danych (brak ich w `data/downloads`).
- [x] Wyniki są zapisywane nieatomowo. Przerwany przebieg zostawia mieszankę
  nowych i starych tabel oraz stary `SUMMARY.yaml`. Pisać do katalogu
  tymczasowego i podmienić na końcu (albo najpierw usuwać `SUMMARY.yaml`).
  Częściowo: przerwany przebieg nie zostawia już `SUMMARY.yaml`; tabele
  nadal mogą być wymieszane.
- [x] Ustalone (2026-12-14): para tożsamościowa nie liczy się jako drugi
  lemat. Dla `rad`→`rad` i `rad`→`rada` druga para zostaje w `inflections`.
  Zachowanie bez zmian, utrwalone testem i komentarzem.

### Wydajność (z lektury kodu, nie mierzone) (`stages/stage02_word_relations.py`)

- [x] `handle.read(end - start)` z `decode` i `splitlines` (`:176`, `:226`)
  trzyma w pamięci cały fragment w kilku kopiach; przy 1-3 procesach to cały
  plik `.tab`. Czytać linia po linii.
- [x] `lemmas.tsv` jest czytany dwa razy (`:988` i `_init_allowed_lemmas`),
  w każdym procesie ponownie.

### Reużywalność (`stages/stage02_word_relations.py`)

- [x] Parsery źródeł i `_build_tasks` są napisane drugi raz względem
  `common.py`. Wydzielić `stages/readers.py`: po jednej funkcji na format,
  zwracającej `(forma, lemat)`, używanej przez etapy 01 i 02.
- [x] `_run_task` i krotki `tuple[object, ...]` z łańcuchem `isinstance`
  (`:324-353`) są zbędne. Zadanie jako `functools.partial` funkcji modułowej
  da się przekazać do procesu i nie gubi typów. Nie wiązać w nim `allowed`,
  bo zbiór lematów byłby serializowany dla każdego zadania: zostawić
  `initializer` i przekazywać `allowed` przy wywołaniu w procesie.
- [x] `_format_sources` (`:389`) jest identyczne w `common.py`,
  a `in_pair_sample(w, l, m)` to `in_canary_sample(f"{w}\t{l}", m)`.
- [x] Filtrowanie i zapis `removed/` (`:429-497`) powiela
  `common._apply_filters`.
- [x] Pięć funkcji zapisu tabel (`:512-884`) różni się głównie kolumnami.
  Jedna `write_table(path, columns, rows)` i jedna funkcja opisu pliku
  (`bytes`, `sha256`, `rows`).

### Podział i typy (`stages/stage02_word_relations.py`)

- [x] Plik ma 1159 linii. Po wydzieleniu czytników podzielić resztę na
  zbieranie, partycjonowanie i zapis.
- [x] `DerivMeta` i `DeferredRow` jako `NamedTuple` zamiast `meta[0..3]`
  i rozpakowania `_, _, _, _`.
- [x] `dict[str, object]` w opisach tabel wymusza `str(summary["sha256"])`
  (`:1124-1128`). Użyć `TypedDict` lub dataclass.
- [x] `Stage02Result` ma 22 pola. Wprowadzić dataclass `TableInfo` (`path`,
  `rows`, `sha256`) i po jednym typowanym polu na tabelę. Zmienia to CLI
  i testy.
- [x] Przed zmianą nazw uwzględnić zależności: `stage02_graphs.py` importuje
  `DEFAULT_OUTPUT_DIR`, a testy `Stage02Options`, `build_stage02`
  i `in_pair_sample`.
- [x] `build_stage02` (`:976-1131`) liczy, zapisuje i buduje `SUMMARY`.
  Rozdzielić.
- [x] `main()` i `__main__` (`:1134-1159`) powielają wypisywanie z CLI.
  Usunąć.

### Kolejność prac (`stages/stage02_word_relations.py`)

1. Test zgodności: skróty SHA-256 wszystkich plików wyjściowych na fixture.
2. Poprawki błędów.
3. `readers.py`, potem wspólny zapis, na końcu podział pliku.

### Czego nie dodawać (`stages/stage02_word_relations.py`)

pandas, polars, klas bazowych czytników ani rejestru pluginów.

## `stages/stage02_graphs.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`.

### Błędy (`stages/stage02_graphs.py`)

- [x] `--word` jest po cichu ignorowane, gdy lemat słowa nie należy do
  szkieletu ani do `top_paradigms`. Trafia do `expanded` (`:391-397`), ale
  żadna pętla rysująca go nie obejmuje (`:523`, `:532`). Sprawdzone:
  `--word domu` przy `top_paradigms=1`. Na prawdziwych danych (4,8 mln par,
  120 paradygmatów) dotyczy to większości słów. Dopisać takie lematy do
  `standalone_paradigms` poza limitem i ostrzegać, gdy słowa nie ma w TSV.
  Test tego nie łapie, bo `dom` mieści się w top 10.
- [x] Ujemne `top_paradigms` usuwa wszystkie paradygmaty, a
  `expand_multilevel=-1` działa jak `[:-1]`, czyli „wszystkie bez
  ostatniego” (`:399`, `:405`).

### Wydajność (`stages/stage02_graphs.py`)

- [x] `_cycle_edges_rx` (`:149-157`) wylicza wszystkie cykle proste, co jest
  wykładnicze (graf pełny: 9 węzłów 0,18 s, 11 węzłów 18,5 s; to najgorszy
  przypadek, nie obserwacja z danych). Krawędź leży na cyklu, gdy oba końce
  są w tej samej silnie spójnej składowej:
  `rx.strongly_connected_components`, koszt liniowy, ten sam wynik na 300
  losowych grafach bez pętli własnych.
- [x] `lemma_to_comp` (`:387-389`) tworzy zbiór dla każdego węzła, więc koszt
  rośnie kwadratowo ze składową (4000 węzłów: 0,35 s). Mapować węzeł na
  indeks składowej.
- [x] `inflections.tsv` jest czytany 3-4 razy. Połączyć przebieg dla
  `focus_words` ze zbieraniem form (nie mierzone).

### Ograniczenia (`stages/stage02_graphs.py`)

- [ ] HTML pobiera `require.js` i `html-manager@^1.0.1` (wersja nieprzypięta)
  z CDN, więc wymaga internetu. Rozważyć serwowanie ich lokalnie, jak
  `ipysigma.js`.
  Odłożone: wymaga dołączenia cudzych plików JS do repozytorium, czyli
  decyzji o licencjach i rozmiarze.
- [x] Graf derywacji pomija pary z `ambiguous.tsv` i `deferred/`, a graf
  fleksji pary wielolematowe. Opisać to lub dodać.

### Reużywalność i podział (`stages/stage02_graphs.py`)

- [x] Kolumny są czytane pozycyjnie, a nagłówek pomijany bez sprawdzenia.
  `_SOURCE_SHORT` (`meta`) to osobne nazewnictwo źródeł. Brać nazwy z kolumn
  `in_*` w nagłówku.
- [x] Dwa bloki `Sigma(...)` po ok. 25 linii i dwa razy `selected = next(...)`
  zastąpić jedną funkcją z parametrami stylu.
- [x] Podzielić moduł: wczytywanie, układ, renderowanie, serwer HTTP. Po
  wydzieleniu serwera `--serve-only` nie musi ładować `networkx`
  i `rustworkx` (patrz sekcja `__init__.py`). Wypisywanie z
  `serve_graphs_directory` przenieść do CLI.
- [ ] `graphs/` leży w katalogu wyjściowym etapu 02. Podmiana całego
  katalogu (propozycja atomowego zapisu) by go usunęła.
  Odłożone: nie dotyczy, dopóki nie ma podmiany całego katalogu.
- [x] Drobne: POS węzła zależy od kolejności wierszy (`:125-134`).

### Kolejność prac (`stages/stage02_graphs.py`)

1. Test i poprawka `--word`.
2. Silnie spójne składowe zamiast wyliczania cykli.
3. Parsowanie po nagłówku, wspólna funkcja `Sigma`, wydzielenie serwera.

### Czego nie dodawać (`stages/stage02_graphs.py`)

Własnej abstrakcji nad bibliotekami grafów, zmiany biblioteki wizualizacji,
budowania JS.

## `stages/stage01_base_lemmas.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`. Sam plik (63 linie) jest
czytelny; błędów w nim nie znaleziono.

### Do poprawy w pliku (`stages/stage01_base_lemmas.py`)

- [x] `main()` i `__main__` (`:48-63`) powielają wypisywanie z CLI. Usunąć,
  jak w etapie 02.
- [x] Nazwa `lemmas.tsv` (`:38`) jest powtórzona na sztywno w
  `stage02_word_relations.py` (`:987`). Wydzielić `LEMMAS_FILENAME`.
- [x] Opis (`:30-35`) ma na sztywno „all 5 imported Polish datasets” i trafia
  do `SUMMARY.yaml`. Liczbę brać z `len(SOURCE_BITS)`.
- [x] `build_stage01` bierze pięć osobnych argumentów, a etapy 02 i grafy
  klasę opcji. Ujednolicić.

### Zbędna ogólność w `common.py` (`stages/stage01_base_lemmas.py`)

Etap 01 to jedyny użytkownik `build_vocabulary_stage`, więc poniższe jest
nieużywane w `src` i `tests`:

- [x] tryb `mode="words"` i parametr `include_forms` we wszystkich parserach,
- [x] `extra_removed` i `upstream_stage`,
- [x] `StageWriteRequest` jako osobny etap przekazywania do
  `write_stage_outputs`.

Usunąć przed wydzieleniem `stages/readers.py`; czytniki i tak mają zwracać
`(forma, lemat)`.

### Czego nie dodawać (`stages/stage01_base_lemmas.py`)

Klasy bazowej etapu ani rejestru etapów.

## `stages/common.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`. Duplikaty parserów,
`compute_sha256`, `_format_sources`, U+2028 i zbędna ogólność są opisane
w sekcjach etapów 01 i 02.

### Błędy i kruchość (`stages/common.py`)

- [x] `load_stage_tsv` (`:593-622`) nie sprawdza nagłówka. Plik z kolumnami
  `x`, `y` daje po cichu `{'foo': 0}`; za krótki wiersz daje `IndexError`.
- [x] Uszkodzony wiersz źródła daje `IndexError` bez nazwy pliku i numeru
  linii (`parts[1]`, `:230`, `:268`, `:293`). Zgłaszać błąd z tym
  kontekstem.
- [x] Zapis wyników etapu 01 jest nieatomowy (`:681-756`), tak jak w etapie
  02. Przerwany przebieg nie zostawia już `SUMMARY.yaml`; tabele nadal mogą
  być wymieszane.

### Nazwy i maski źródeł (`stages/common.py`)

- [x] Kolumna nazywa się `in_metamorphosis`, a źródło
  `unisegments_metamorphosis`, więc „fallback” (`:610-614`) jest w praktyce
  główną ścieżką.
- [x] Zastąpić `BIT_*` i `SOURCE_BITS` przez `enum.IntFlag` z nazwą kolumny.
  Z niego generować nagłówki i wiersze (`:506-516`, `:646-654`).
- [x] Stage 02 używa z `load_stage_tsv` tylko kluczy i liczności (`:988`,
  `:1076` w `stage02_word_relations.py`), więc odczyt masek można usunąć.
- [x] `_mask_label` (`:489`) i `_format_sources` (`:502`) robią niemal to
  samo z innym separatorem i kolejnością.

### Wydajność i współczesny Python (z lektury kodu, nie mierzone) (`stages/common.py`)

- [x] `list(pool.map(...))` (`:486`) i `exact_seen` trzymają naraz wszystkie
  zbiory z procesów. Scalać wyniki z iteratora, bez `list`.
- [x] `os.process_cpu_count()` zamiast `os.cpu_count()` (`:784`); liczbę
  procesów ustalać w jednym miejscu dla obu etapów.

### Testy (`stages/common.py`)

- [x] Testy nigdy nie dzielą pliku na więcej niż jeden fragment, bo fixture
  są mniejsze niż `_MIN_PARALLEL_BYTES` (4 MB). Dodać test
  `split_byte_ranges` z obniżonym progiem. Sam podział przeszedł 500
  losowych prób.

### Podział (`stages/common.py`)

- [x] Rozdzielić na: `sources_flags.py` (`IntFlag`), `filters.py`,
  `sampling.py`, `readers.py` (parsery i podział na fragmenty),
  `output.py` (zapis TSV, `removed/`, `SUMMARY.yaml`).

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
