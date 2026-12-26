# polmorfex

## Źródła danych

Zewnętrzne zasoby morfologiczne dla języka polskiego są przechowywane osobno
dla każdego źródła w [`data/sources/`](data/sources/README.md) w grupach
`lexical/` (metadane gramatyczne, morfologiczne lub słowotwórcze) i `texts/`
(teksty i zasoby bez analizy gramatycznej czy słowotwórczej), wraz z
plikami metadanych `SOURCE.yaml` (pochodzenie, commit/wersja, licencja,
cytowanie i sumy kontrolne).

Zbiory zewnętrzne trzeba pobrać ręcznie do `data/downloads/` (adresy i sumy
są w `SOURCE.yaml`, zob. [`data/sources/README.md`](data/sources/README.md)).

Źródłem jest także
[Polish Word-Formation Network](https://ufal.mff.cuni.cz/derinet)
(Mateusz Lango, [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)).
Tabele prefiksów i sufiksów pochodzą z
[angielskiego](https://en.wiktionary.org/wiki/Category:Polish_prefixes)
i polskiego Wikisłownika (CC BY-SA 4.0).
Korzystamy ponadto ze
[Słowosieci (plWordNet 5.0)](https://slowosiec.pl)
([plWordNet License](data/sources/lexical/plwordnet/LICENSE.txt),
dystrybucja [CLARIN-PL](https://hdl.handle.net/11321/1019)):

- Ewa Rudnicka, Bartłomiej Alberski, Maciej Piasecki (2025), *plWordNet
  5.0–challenges of a life-long wordnet development process*, GWC 2025,
  s. 162–170.
- Maciej Piasecki, Agnieszka Dziob, Arkadiusz Janz, Jan Kocoń, Tomasz
  Naskręt, Marcin Oleksy, Ewa Rudnicka, Tomasz Walkowiak, Jan Wieczorek,
  Krzysztof Hwaszcz (2025), *CLARIN-PL: A user centred language technology
  infrastructure*, Language Resources & Evaluation 59, s. 4493–4528,
  <https://doi.org/10.1007/s10579-025-09839-y>.

## Etapy budowy zbioru (`data/stages/`)

Każdy etap zapisuje lokalnie pełne tabele i `SUMMARY.yaml`. Dotyczy to
również kolejek `deferred/`, `linguistic/` i raportów `removed/`.
W Gicie znajdują się próbki `sample*.tsv`, `sample*.jsonl` i ich indeksy
`sample_SUMMARY.yaml`. Kolejne etapy czytają pełne tabele.

Etap publikuje wynik atomowo: buduje go w ukrytym katalogu
`.polmorfex-<etap>-pending` i dopiero po ukończeniu podmienia katalog
etapu, więc przerwane uruchomienie zostawia poprzednią kompletną wersję.
Jednoczesny zapis do tych samych katalogów jest blokowany. `polmorfex run`
nie sprawdza, czy wyniki wcześniejszych etapów są aktualne: przy
`--from-stage` użytkownik sam za to odpowiada.

Wiersz próbki musi mieć co najmniej jedno źródło ze znaną licencją
dopuszczającą modyfikację i redystrybucję w dowolnym celu. Sprawdzane są
identyfikatory SPDX w manifestach `SOURCE.yaml`. W próbce podawane są
tylko źródła spełniające ten warunek, zgodnie z
[definicją otwartości](https://opendefinition.org/od/). Stałe zdefiniowane
w projekcie (np. interfiksy) też są publiczne i mają źródło `polmorfex`.
Tabele do 1000
wierszy danych włącznie zawierają w próbce wszystkie takie wiersze.
Powyżej tego progu próbkę wybiera hasz BLAKE2b słowa wiersza,
jeden moduł `SAMPLE_MODULUS` (16384) we wszystkich
etapach 00a–00b
([`constants.py`](src/polmorfex/core/constants.py),
[`sampling.py`](src/polmorfex/core/sampling.py)). Dzięki temu te same
słowa są w próbkach wszystkich etapów i widać, co się z nimi dzieje
od rekordu źródła dalej. W 00a i 00b rekord jest w próbce, gdy
choć jedno z jego słów (hasło, a w korpusach token; dla
`wiktionary_*` także warianty i przykłady) wpada do próbki
([`sample_words.py`](src/polmorfex/pipeline/sample_words.py)). Rekord
bez słowa (synset wordnetu) wybiera hasz jego `id`. Próbka większej
tabeli jest dopełniana do 100 wierszy słowami o najmniejszym haszu.

- **00a — źródła surowe (`data/stages/00a_raw_sources/`)**: eksport wszystkich plików zadeklarowanych w manifestach
  w formacie właściwym danemu źródłu. Katalog `<id>/<nazwa pliku>/` zawiera
  pliki JSONL, ich publiczne próbki i, zależnie od formatu, dodatkowe pliki.
  Każda linia JSONL jest obiektem reprezentującym jeden rekord źródłowy.
  Zachowywane są wszystkie kolumny słowników, znaczenia i zagnieżdżone pola
  JSON, wszystkie anotacje XML, metadane Parquet.
  Dwie wersje CCPL są eksportowane osobno. Słowosieć zachowuje jednostki
  leksykalne, sensy, synsety i wszystkie typy relacji.
  Dokumenty XML mają drzewa JSON, a wydzielone zdania, segmenty i bloki
  tekstu są dostępne przez `record_path`. Niepoprawny XML zachowywany jest
  jako tekst wraz z błędem parsera. Zagnieżdżone pola, listy i typy JSON
  są zachowane bezpośrednio, przy czym brak klucza różni się od `null`.
  Tabulatory i znaki nowej linii są kodowane zgodnie z JSON.
  `SUMMARY.yaml` podaje liczby rekordów i kolumny każdej tabeli.
  [Próbki i podsumowanie](data/stages/00a_raw_sources/sample_SUMMARY.yaml).
  Pliki referencyjne (licencje, README, PDF) nie są eksportowane; dane
  czytane są z plików tabelarycznych i tekstowych obok nich.
  Etap 00a uruchamia się samodzielnie.
- **00b — tabele źródeł (`data/stages/00b_source_words/`)**
  tabele 00a zapisane jako TSV bez tego,
  co odczyt potrafi odtworzyć. Znaczenie każdej kolumny, reguły odtwarzania
  i powody odłożenia opisuje [`docs/00b-kolumny.md`](docs/00b-kolumny.md).
  - Wiersz tabeli głównej to jeden rekord 00a, a w `ccpl` i `nkjp1m` jeden
    token. Główna jest `<źródło>/records.tsv` (w `plwordnet`:
    `lexical_entries.tsv` i `synsets.tsv`); `kaikki_enwiktionary`,
    `obserwatorium_uw` i `wiktionary_suffixes` mają obok niej osobne tabele
    form lub odesłań. Każda tabela ma publiczną próbkę `sample_<tabela>.tsv`.
  - Wartości nie są interpretowane, ale układ jest zwarty: klucze JSON są
    kolumnami, listy jednoelementowe są rozpakowane, powtarzalne wartości
    trafiają do słowników (`*_schemas.tsv`, `lexemes.tsv`), a stałe i reguły
    do `SUMMARY.yaml`. `sgjp` i `polimorf` nie mają wierszy wynikających
    z innych. Pełne wiersze odtwarza odczyt
    ([`word_extraction/`](src/polmorfex/pipeline/word_extraction/)).
  - `deferred/<źródło>/` zawiera dane odłożone, z kolumnami `defer_reason`
    i `defer_columns`: całe rekordy (`ccpl`, `kaikki_*`, `obserwatorium_uw`,
    `unisegments_metamorphosis`) albo pojedyncze elementy (`kaikki_*`,
    `plwordnet`, `nkjp1m`, `wiktionary_*`, `unisegments_metamorphosis`).
    Są to m.in. dane zepsute, hasła z wieloma znaczeniami, wartości z kolumn
    prawie pustych oraz interpunkcja i nazwy własne z `ccpl`; odczyt tabel
    do nich nie sięga.
  - Części pól 00a, których nie czyta żaden etap, 00b nie zachowuje.
    W `kaikki_*` nie ma też list relacji znaczeniowych (`synonyms`,
    `antonyms`, `hypernyms`, `hyponyms`). Komplet danych jest w 00a.
  - Tokeny jednej formy czasownika w CCPL (`kupiła` + `m`, `chciał` + `by`)
    są scalane w jeden wiersz z tagiem SGJP; te wiersze są na razie
    w `deferred/`
    ([`source_modules/ccpl/table/`](src/polmorfex/source_modules/ccpl/table/__init__.py)).

Uruchomienie całego potoku albo poszczególnych kroków:

```sh
uv run polmorfex run
uv run polmorfex run --to-stage 00a
uv run polmorfex run --from-stage 00b
```

Etapy 00c (znormalizowane źródła), 01, 02, 03a, 03b, 03c, 03d, 04 są poza
`master`, na gałęziach `stage/00c_normalized_sources`, `stage/01_words`,
`stage/02_word_relations`, `stage/03a_base_lemmas`,
`stage/03b_segmentations`, `stage/03c_words`, `stage/03d_inflections`,
`stage/04_morphs`. Scalenie `stage/00c_normalized_sources`
do `master` przywraca 00c. Gałęzie etapów 01–04 powstały, gdy 00c było
jeszcze na `master`, więc Git uznaje jego usunięcie za nowszą zmianę i samo
ich scalenie go nie przywraca: przed `stage/01_words` lub wyższą trzeba
scalić `stage/00c_normalized_sources`. Gałęzie 01–04 nie mają też
późniejszych porządków z `master`, więc ich scalenie wymaga rozwiązania
konfliktów.

Narzędzie do benchmarkowania potoku jest na gałęzi `feature/benchmark`.
Manifesty przebiegu (`RUN_MANIFEST.yaml`) i hashe plików etapów są na gałęzi
`feature/manifests`.

Domyślnie `run` wykonuje etapy 00a–00b, korzystając z lokalnych plików.
Granice zakresu są włączne; `00` oznacza grupę 00a–00b. Wznowienie korzysta
z zapisanych wyników wymaganych etapów.

`run` korzysta ze wszystkich zadeklarowanych źródeł poza wyłączonymi w
`DISABLED_BY_DEFAULT`
([`core/source_flags/`](src/polmorfex/core/source_flags/constants.py)).
Każde źródło ma wpis w rejestrze
([`core/source_flags/`](src/polmorfex/core/source_flags/constants.py)):
jego możliwości (słowa, słowniki, lematy, fleksja, derywacja, relacje,
frekwencje, listy afiksów), bit w maskach i zgodę na
próbki. Manifest bez wpisu w rejestrze oraz nieznany identyfikator
zatrzymują polecenie, zanim cokolwiek zostanie zapisane. Do niezależnych
eksperymentów można używać osobnego `--stages-dir`. Po ukończeniu potoku
CLI wypisuje czas każdego wykonanego etapu.

## Pre-commit (obowiązkowy)

Każdy commit i push przechodzi przez [pre-commit](https://pre-commit.com/)
(`.pre-commit-config.yaml`): higiena plików, wykrywanie sekretów i kluczy prywatnych
(`detect-private-key`, gitleaks), `pyupgrade`, `ruff check` + `ruff format`, `mypy --strict`,
`codespell`, `typos`, `yamllint --strict`, `import-linter` (kierunek importów), walidacja `compose.yaml`, `markdownlint-cli2`
oraz sprawdzenie zgodności `uv.lock`. Przy pushu uruchamiany jest dodatkowo `pytest`.

```sh
uv sync
hooks_dir="$(git rev-parse --path-format=absolute --git-common-dir)/quality-hooks"
mkdir -p "$hooks_dir"
install -m 755 .githooks/prepare-commit-msg .githooks/pre-push "$hooks_dir"
git config --local core.hooksPath "$hooks_dir"
uv run pre-commit run --all-files
```

Reguły ruff (`select = ["ALL"]`) obowiązują bez wyjątków dla kodu aplikacji; w `ignore`
zostały tylko reguły wykluczające się nawzajem lub kolidujące z formatterem (oraz `CPY`).
Hook `prepare-commit-msg` uruchamia kontrolę również dla
`git commit --no-verify`. Lokalny hook `pre-push` blokuje zwykły push,
gdy kontrola zawiedzie. Do egzekwowania kontroli na serwerze potrzebna jest
ochrona gałęzi z wymaganym statusem CI.
