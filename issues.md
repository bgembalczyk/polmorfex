# Otwarte sprawy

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
