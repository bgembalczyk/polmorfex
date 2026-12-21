# polmorfex

## Źródła danych

Zewnętrzne zasoby morfologiczne dla języka polskiego są przechowywane osobno
dla każdego źródła w [`data/sources/`](data/sources/README.md) w grupach
`lexical/` (metadane gramatyczne, morfologiczne lub słowotwórcze) i `texts/`
(teksty i zasoby bez analizy gramatycznej czy słowotwórczej), wraz z
plikami metadanych `SOURCE.yaml` (pochodzenie, commit/wersja, licencja,
cytowanie i sumy kontrolne).

Zbiory zewnętrzne pobierz lokalnie i zweryfikuj ich sumy kontrolne poleceniem:

```sh
uv run polmorfex fetch
```

Pełne wyniki od etapu 02 korzystają także z
[Polish Word-Formation Network](https://ufal.mff.cuni.cz/derinet)
(Mateusz Lango, [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)).
Tabele prefiksów i sufiksów pochodzą z
[angielskiego](https://en.wiktionary.org/wiki/Category:Polish_prefixes)
i polskiego Wikisłownika (CC BY-SA 4.0).
Etapy 01 i 02 (`relations.tsv`) korzystają ponadto ze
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
`polmorfex run` zapisuje w `RUN_MANIFEST.yaml` (poza Gitem) odciski źródeł,
kodu, środowiska i parametrów oraz SHA-256 plików wyniku, a przed każdym
etapem sprawdza, czy jego zależności są kompletne i aktualne. Jednoczesny
zapis do tych samych katalogów jest blokowany.

Wiersz próbki musi mieć co najmniej jedno źródło ze znaną licencją
dopuszczającą modyfikację i redystrybucję w dowolnym celu. Sprawdzane są
identyfikatory SPDX w manifestach `SOURCE.yaml`. W próbce podawane są
tylko źródła spełniające ten warunek, zgodnie z
[definicją otwartości](https://opendefinition.org/od/). Stałe zdefiniowane
w projekcie (np. interfiksy) też są publiczne i mają źródło `polmorfex`.
W Stage 04 wiersz trafia do próbki tylko wtedy, gdy każdy fakt, na którym
opiera się jego rozkład (np. cięcie lematu), ma wsparcie w otwartym
źródle; dotyczy to także przykładów i źródeł w tabelach morfów. Stage 04
sprawdza kolejność i unikalność kluczy wejść złączenia fleksji i liczy
niespójności w sekcji `integrity` pliku `SUMMARY.yaml`.
Tabele do 1000
wierszy danych włącznie zawierają w próbce wszystkie takie wiersze.
Powyżej tego progu próbkę wybiera hasz BLAKE2b słowa wiersza (w tabelach
morfów: morfu), jeden moduł `SAMPLE_MODULUS` (16384) we wszystkich
etapach 00a–04
([`constants.py`](src/polmorfex/core/constants.py),
[`sampling.py`](src/polmorfex/core/sampling.py)). Dzięki temu te same
słowa są w próbkach wszystkich etapów i widać, co się z nimi dzieje
od rekordu źródła do tabel morfów. W 00a i 00b rekord jest w próbce, gdy
choć jedno z jego słów (hasło, a w korpusach token; dla
`wiktionary_*` także warianty i przykłady) wpada do próbki
([`sample_words.py`](src/polmorfex/pipeline/sample_words.py)). Rekord
bez słowa (synset wordnetu) wybiera hasz jego `id`. Próbka większej
tabeli jest dopełniana do 100 wierszy słowami o najmniejszym haszu.

- **00a — źródła surowe (`data/stages/00a_raw_sources/`)** (`raw-sources`,
  alias `stage00a`): eksport wszystkich plików zadeklarowanych w manifestach
  w formacie właściwym danemu źródłu. Katalog `<id>/<nazwa pliku>/` zawiera
  pliki JSONL, ich publiczne próbki i, zależnie od formatu, dodatkowe pliki.
  Każda linia JSONL jest obiektem reprezentującym jeden rekord źródłowy.
  Zachowywane są wszystkie kolumny słowników, znaczenia i zagnieżdżone pola
  JSON, wszystkie anotacje XML, metadane Parquet.
  Dwie wersje CCPL są eksportowane osobno. KORBA zachowuje wszystkie warstwy
  TEI, w tym alternatywne interpretacje, segmentację i tekst. Słowosieć
  zachowuje jednostki leksykalne, sensy, synsety i wszystkie typy relacji.
  Dokumenty XML mają drzewa JSON, a wydzielone zdania, segmenty i bloki
  tekstu są dostępne przez `record_path`. Niepoprawny XML zachowywany jest
  jako tekst wraz z błędem parsera. Zagnieżdżone pola, listy i typy JSON
  są zachowane bezpośrednio, przy czym brak klucza różni się od `null`.
  Tabulatory i znaki nowej linii są kodowane zgodnie z JSON.
  `SUMMARY.yaml` podaje liczby
  rekordów oraz rzeczywiste i deklarowane sumy kontrolne plików wejściowych.
  [Próbki i podsumowanie](data/stages/00a_raw_sources/sample_SUMMARY.yaml).
  Pliki referencyjne (licencje, README, PDF) nie są eksportowane; dane
  czytane są z plików tabelarycznych i tekstowych obok nich.
  Etap 00a uruchamia się samodzielnie.
- **00b — tabele źródeł (`data/stages/00b_source_words/`)**
  (`source-words`, alias `stage00b`): bezstratna kopia 00a w postaci
  tabel TSV. Dla każdej tabeli 00a powstaje `<źródło>/<tabela>.tsv`
  (przy kilku plikach źródła o różnych kolumnach
  `<źródło>/<plik>/<tabela>.tsv`) oraz
  `sample_<tabela>.tsv`. Jeden wiersz to jeden rekord 00a, w tej samej
  kolejności, z kolumnami 00a (bez dodatkowych kolumn z numerem rekordu
  lub plikiem); wyjątkiem są CCPL i NKJP1M, które mają wiersz na token
  (NKJP1M ma pierwsze kolumny `sentence` i `token_index`, CCPL nie, zob.
  niżej). Wartości zagnieżdżone są zwartym JSON-em w
  komórce, pozostałe tekstem z ucieczką znaków sterujących, a brak
  klucza pustą komórką. Nic nie jest pomijane ani interpretowane.
  `SUMMARY.yaml` ma ten sam układ co w 00a (`columns`, `json_columns`). Każde źródło można przeliczyć osobno, np.
  `uv run polmorfex stage00b --source nkjp1m`.
  Wyjątek: tabela CCPL ma `record` rozbity na kolumny według tagów pod
  zdaniem (`orth`, `lex.*` dla zawartości tokenów, `segments`, `ns`), a
  tokeny dokumentów z błędem parsowania są odzyskiwane po jednym i mają
  zwykłe wiersze (bez `chunk`, `parse_error` i `raw_xml`), a kolumny `member`, `layer`,
  `node_path` i `tag` nie są zachowywane. Tokeny jednej formy czasownika
  (`kupiła` + `m`, `chciał` + `by`, `chciał` + `by` + `m`) są scalane w
  jeden wiersz z tagiem SGJP, a ich pierwotne tokeny zostają w
  `segments`
  ([`ccpl_table/`](src/polmorfex/pipeline/ccpl_table/__init__.py)).
  Tabela KORBA jest podzielona według `layer` na trzy tabele
  (`ann_morphosyntax`, `ann_segmentation`, `text`) i ma kolumnę
  `member`, która rozróżnia dokumenty; 00c paruje wiersze
  morfosyntaktyczne i segmentacji tego samego dokumentu.
  Tabele `kaikki_enwiktionary` i `kaikki_plwiktionary` nie mają list
  relacji `synonyms`, `antonyms`, `hypernyms` i `hyponyms` (ani
  `holonyms`, `meronyms` i kluczy nieczytanych przez 00c); 00c nie
  dostaje z nich relacji znaczeniowych.
  Tabele CCPL i NKJP1M mają wiersz na token: w NKJP1M `sentence` to
  numer rekordu (zdania) w 00a, liczony od 1 po wszystkich plikach
  źródła, a `token_index` numer tokenu w zdaniu; komórki zdania, które
  nie należą do tokenu, ma dodatkowy wiersz bez `token_index`. Etap 00c czyta
  wiersze tokenów wprost, numerując rekord wartością `sentence`
  ([`token_rows/`](src/polmorfex/pipeline/token_rows/__init__.py)); układ opisuje
  w `SUMMARY.yaml` klucz `token_rows`.
  Tabele `kaikki_enwiktionary`, `kaikki_plwiktionary`, `korba`,
  `obserwatorium_uw` i `unisegments_metamorphosis` mają klucze JSON jako
  kolumny `kolumna.klucz` (lista wartości dla listy obiektów; w
  obserwatorium pola `fields` są rozbite po etykietach, a w
  UniSegments cechy UD po nazwach cech), a `ccpl`, `kaikki_*`, `korba`,
  `nkjp1m`, `obserwatorium_uw`, `polish_wfn`, `unisegments_metamorphosis`
  i oba słowniki afiksów Wikisłownika nie mają części kolumn 00a
  ([`lifted_tables/`](src/polmorfex/pipeline/lifted_tables/__init__.py)); opis
  w [`docs/00b-kolumny.md`](docs/00b-kolumny.md).
  Kolumny z listami JSON, w których udział wierszy z listą wieloelementową
  jest mniejszy niż 1% (`ccpl`: `lex.base`, `lex.ctag`;
  `kaikki_enwiktionary`: `head_templates.name`, `head_templates.args`,
  `inflection_templates.name`, `inflection_templates.args`, oraz
  aktywne kolumny znaczeń `senses.glosses`, `senses.tags`, `senses.id`,
  `senses.categories.name`, `senses.form_of.word`;
  `kaikki_plwiktionary`: `etymology_texts`; `unisegments_metamorphosis`:
  aktywne kolumny
  `annotation_json.UD_feats.*` — 2/200 wierszy klitykowych), są upraszczane
  przez usunięcie zewnętrznej listy przy zachowaniu typu jedynego elementu
  ([`singleton_lists.py`](src/polmorfex/pipeline/singleton_lists.py),
  metadane `unwrapped_lists` w `SUMMARY.yaml`). Wiersze zawierające listę
  wieloelementową w przynajmniej jednej z tych kolumn trafiają raz do
  `deferred/<źródło>/<tabela>.tsv` (wraz z próbką
  `deferred/<źródło>/sample_<tabela>.tsv`) z oryginalnymi kolumnami oraz
  `defer_reason` i `defer_columns`, a etap 00c je pomija i bezstratnie
  odtwarza listy z kolumn aktywnych. Analogicznie dla kolumn o ponad 99%
  wynullowaniu (`kaikki_enwiktionary`, `kaikki_plwiktionary`,
  `obserwatorium_uw`, `plwordnet`, `unisegments_metamorphosis`) wiersze z
  wartością trafiają do `deferred/<źródło>/<tabela>.tsv`, a same kolumny są
  usuwane z tabeli aktywnej (`dropped_sparse_columns` w `SUMMARY.yaml`).
  W CCPL ta sama reguła obejmuje wszystkie cztery kolumny `segments.*`,
  aby tymczasowo odłożyć scalone formy czasowników wraz z ich segmentami,
  a w `kaikki_enwiktionary` także `categories.name`, górnopoziomowe i
  znaczeniowe `derived.*`/`related.*`, `senses.alt_of.*`,
  `etymology_templates.args.*` poza `1`–`3`/`text`/`tree`,
  `head_templates.args.*` poza `1` i `2`, wszystkie
  `inflection_templates.args.*`, `forms.raw_tags` oraz
  `senses.categories.parents`, `senses.categories.orig`,
  `senses.categories.langcode`, `senses.topics`, `senses.qualifier`,
  `senses.form_of.extra`, `senses.raw_tags` i `senses.senseid`, a w
  `kaikki_plwiktionary` kolumny `categories.parents`,
  `senses.categories.parents`, `related.raw_tags`,
  `senses.categories.orig`, `forms.raw_tags`, `raw_tags`,
  `senses.form_of.word` i `senses.raw_tags`, a w `obserwatorium_uw`
  także `fields.Warianty.{text,html}`,
  `fields.Informacja o przyczynie umieszczenia jednostki w słowniku.{text,html}`,
  `fields.Informacja gramatyczna.{text,html}`,
  `fields.Informacja o wartościowaniu.html`,
  `senses.fields.{Informacja gramatyczna,Wymowa,Kolokacje}.{text,html}`
  oraz `senses.tags.label`. W `obserwatorium_uw` usuwane są ponadto
  dokładne duplikaty wierszy (`deduplicated_rows`), stała kolumna
  `dataset` jest zapisana w `constant_columns`, pierwszy poziom
  `senses.*` jest rozpakowywany (wiersze wieloznaczeniowe trafiają do
  `deferred/`, wiersze bez znaczeń zostają), pola `senses.fields.*` są
  rozbijane według etykiet (`unwrapped_labelled`), wszystkie aktywne
  kolumny `.html` trafiają do tabeli towarzyszącej
  `obserwatorium_uw/html_fields.tsv` (`companion_tables`, łączonej
  strumieniowo po `record_row` w 00c), a etykiety w `tags.label` są
  normalizowane element po elemencie do słownika
  `obserwatorium_uw/tags_labels.tsv` (`dictionary_columns`,
  `element_wise: true`).
  Dodatkowo wiersze bez wypełnionej choćby jednej z wymaganych kolumn
  (`required_columns` w `SUMMARY.yaml`; w `kaikki_enwiktionary`:
  `head_templates.name`, `head_templates.args.1`, `senses.tags`,
  `senses.categories.name`; w `kaikki_plwiktionary`:
  `pos_title`; w `obserwatorium_uw`: `headword`, `tags.label`) trafiają
  do `deferred/` (`missing_required_column`), a same kolumny pozostają w
  tabeli aktywnej. W `kaikki_plwiktionary` wiersze, w których kolumny
  `categories.{name,kind,source,orig}` odbiegają od stałej kategorii
  indeksowej (`["Polski (indeks)"]`, `["other"]`, `["w"]`,
  `["polski (indeks)"]`), trafiają do `deferred/` (`non_constant_column`),
  a same cztery stałe kolumny są usuwane z aktywnego TSV i zapisywane raz
  w `SUMMARY.yaml` (`constant_columns`, razem ze stałą kolumną
  `dataset: kaikki_plwiktionary`) z bezstratnym odtwarzaniem w 00c.
  Ponadto w `kaikki_plwiktionary` kolumna `pos` jest odtwarzana z
  `pos_title` (`mapped_columns`), `senses.categories.{kind,source}` są
  odtwarzane ze struktury `senses.categories.name`
  (`shape_constant_columns`), wszystkie aktywne kolumny `senses.*` mają
  rozpakowany pierwszy poziom (wiersze wieloznaczeniowe trafiają do
  `deferred/`), a `senses.glosses` jest rozpakowane dwupoziomowo do
  wartości skalarnej (`unwrapped_list_depths`), z aktywnych
  `senses.categories.name` usuwane są dwie kategorie techniczne
  (`Cudzysłowy w parametrze „hasło”`, `Zerwane miękkie przekierowania`),
  dokładne duplikaty elementów w `forms.*` i `related.*` są usuwane z
  zachowaniem kolejności pierwszych wystąpień (`deduplicated_lists`),
  jednolite listy `forms.sense_index` są upraszczane do pojedynczej
  wartości (`collapsed_uniform_lists`), a powtarzalne listy `forms.tags`
  są normalizowane do słownika
  `kaikki_plwiktionary/forms_tags_schemas.tsv` (`dictionary_columns`).
  W `kaikki_enwiktionary`
  pomijane są dodatkowo nieczytane przez 00c kolumny metadanych kategorii
  (`senses.categories.{kind,source,_dis}`), a osiem technicznych kategorii
  administracyjnych Wikisłownika (`Pages using etymon with no ID`,
  `Pages with 1 entry`, `Pages with entries`, `Polish entries referencing
  missing etymons`, `Polish entries with incorrect language header`,
  `Polish links with manual fragments`, `Polish links with redundant alt
  parameters`, `Polish links with redundant wikilinks`) jest usuwanych z
  aktywnej kolumny `senses.categories.name` (`filtered_values` w
  `SUMMARY.yaml`; wiersze w `deferred/` zachowują oryginał). Pomijane są
  również `etymology_text`, `etymology_templates.args.{text,tree}` oraz
  `senses.glosses`. Ponadto aktywna kolumna `senses.form_of.word` jest
  rozpakowywana dwupoziomowo do wartości skalarnej
  (`unwrapped_list_depths`), aktywne wpisy form fleksyjnych (z niepustym
  `senses.form_of.word` i bez etymologii, list `forms.*` oraz
  `inflection_templates.name`) są wydzielane do osobnej, węższej tabeli
  `kaikki_enwiktionary/inflected_forms.tsv` (10 kolumn), podczas gdy
  lematy i pozostałe wpisy zostają w `kaikki_enwiktionary/records.tsv`
  (19 kolumn). W `records.tsv` błędnie zinterpretowane formy
  (`error-unrecognized-form`) trafiają do osobnej tabeli
  `deferred/kaikki_enwiktionary/forms.tsv` (z zachowaniem `record_row`,
  `form_index`, wszystkich właściwości i nagłówków tabel fleksyjnych),
  jednolite listy `forms.source` są upraszczane do pojedynczej wartości
  (`collapsed_uniform_lists`), a powtarzalne listy `forms.tags` są
  normalizowane do słownika
  `kaikki_enwiktionary/forms_tags_schemas.tsv` (`dictionary_columns`);
  etap 00c odczytuje obie aktywne tabele i bezstratnie odtwarza
  przekształcone kolumny.
- **00c — znormalizowane źródła (`data/stages/00c_normalized_sources/`)**
  (`normalize-sources`, alias `stage00c`): osobny `entries.parquet` dla
  każdego źródła, przed scalaniem i filtrowaniem słów. Zachowuje formę,
  lemat, tagi, kwalifikatory, segmentacje, formanty, relacje, powtórzenia
  i kolejność rekordów. Jawny schemat Arrow przechowuje `links` jako
  listę struktur, a `inflection` jako strukturę z listą lematów, maską
  metadanych i tagiem. Obok tych pól są zagnieżdżone kolumny z pełną
  informacją źródła: `analyses` (każda analiza z lematem, homonimem,
  UPOS, tagiem i cechami), `parts` (segmenty scalonych form CCPL),
  `context` (zdanie, pozycja, odstępy), `morphs` (pozycje znaków
  morfów), `senses`, `templates`, `etymology`, `relations` (rodzaj,
  nazwa w źródle, kierunek, znaczenie, identyfikatory), `node`
  (identyfikatory drzewa WFN i plWordNet), `affix_info` (warianty,
  znaczenia, etymologia afiksu), `fields`, `labels` oraz
  `source_category` i `source_qualifiers` (oryginalne wartości, gdy
  normalizacja gubi rozróżnienie). Schemat wynika z adnotacji typów
  ([`nested_columns.py`](src/polmorfex/pipeline/nested_columns.py)),
  a zestawienie strat i zysków jest w
  [`docs/00c-audyt.md`](docs/00c-audyt.md). Dla każdego źródła powstaje publiczna próbka
  `sample_entries.tsv`, a wspólny `SUMMARY.yaml` podaje liczby rekordów
  i kolumny każdej tabeli. Obowiązkowe są tylko `form`, `token`,
  `form_key`, `sources`, `source_table` i `source_field`; każda inna
  kolumna jest w tabeli i w jej próbce tylko wtedy, gdy ma wartość w
  choć jednym wierszu źródła (np. CCPL ma 9 z 19 kolumn, a
  `wiktionary_prefixes` 7). Brakująca kolumna ma dla etapów 01 i 02
  wartość domyślną pola `Entry`
  ([`parsed_parquet.py`](src/polmorfex/pipeline/parsed_parquet.py)).
  Etapy 01 i 02 czytają potrzebne kolumny Parquet w grupach wierszy.
  Starszy format `entries.tsv` nie jest obsługiwany. Po zmianie kodu
  zarządzany `run` weryfikuje
  manifesty i wskazuje etapy wymagające przebudowy.
  00c korzysta wyłącznie z tabel etapu 00b i manifestów licencji. Na
  początku każdego źródła wyciąga z nich słowa
  ([`word_extraction.py`](src/polmorfex/pipeline/word_extraction.py)):
  natywne hasła, formy, relacje do słów lub wystąpienia korpusowe, z
  polami źródła, a dla tekstów z indeksem i zakresem znaków tokenu.
  Pusty wpis zachowuje rekord bez słowa. Tymczasowa tabela słów nie
  jest zachowywana. Pola `source_table` i
  `source_field` wskazują tabelę i pole pierwotnego rekordu. Forma i lemat zostają takie, jak podało źródło; obok są `homonym`
  (część lematu po `:`, np. `zamek:s1`) oraz kontrolne `form_key` i
  `lemma_key`, czyli kanoniczny klucz słowa
  ([`canonical_word`](src/polmorfex/core/morphology/functions.py): NFC,
  bez znaków niewidocznych, małe litery), którego używają wszystkie etapy.
- **01 — lista słów (`data/stages/01_words/`)** (`words`, alias `stage01`):
  każdy unikatowy zapis (małymi literami) ze wszystkich źródeł z
  `data/sources/` (słowników i tekstów), z połączonymi metadanymi w
  `words.tsv`
  ([`sample_words.tsv`](data/stages/01_words/sample_words.tsv),
  [`sample_SUMMARY.yaml`](data/stages/01_words/sample_SUMMARY.yaml)).
  Jedna kolumna na rodzaj informacji, wartości łączone `|`: `sources`,
  `lemma_in` (źródła, które podają słowo jako lemat), `lemmas`, `pos`
  (pełne tagi Morfeusza; samo `N`/`J`/`R`/`V`, gdy żadne źródło nie ma
  pełnego), `name_types`, `qualifiers`, `segmentations` (UniSegments),
  `affixes` (formanty: MorphyNet, Wikisłowniki, nazwy ras psów),
  `formations` (baza i formanty z etymologii angielskiego Wikisłownika,
  np. `słowo+-nik`), `origin` (kod języka, z którego zapożyczono),
  `homonyms` (lemat z numerem homonimu), `source_pos` (części mowy w
  zapisie źródła, np. UPOS), `casing` i `freq` (wystąpienia w korpusach). Segmenty aglutynacyjne
  (`m`, `śmy`) nie są słowami i nie trafiają na listę. Z tekstów brane są
  słowa, bez adresów, wzmianek `@konto` i wyrazów z gwiazdką; ze słowników
  hasła i formy, bez definicji i przykładów. `SUMMARY.yaml` podaje liczbę
  słów z każdego źródła (`per_source`) i znanych tylko z niego
  (`only_in_source`). Tabele morfologiczne etapów 02–04 korzystają
  z lematów 6 źródeł, a ogólne relacje etapu 02 z całej listy słów.

  Z listy usuwane są (z zapisem w `removed/`) adresy, e-maile i wzmianki
  `@konto`, kody i identyfikatory (`tl-wn322g`, `top10`), liczby z
  jednostką (`200m`), liczby rzymskie, człony z łącznikiem na brzegu
  (`krwio-`), wpisy wielowyrazowe oraz znaki spoza alfabetu łacińskiego.
  Zostają liczby z końcówką (`10-latek`, `5ty`) i leetspeak (`p0lski`).
  Kody, adresy, liczby z jednostką i liczby rzymskie nie są usuwane, gdy
  podaje je słownik. Logi adresów i kodów mogą zawierać dane osobowe, więc
  nie trafiają do próbek.

  BAN-PL wymaga hasła do archiwum: autorzy podają je w `data/README.md`
  repozytorium zbioru, a czytnik bierze je z pliku
  `data/downloads/texts/ban_pl/password.txt`. Hasło ma powstrzymywać
  automatyczne pobieranie, zwłaszcza do trenowania modeli językowych.
  Słowa tego zbioru nie trafiają do próbek w Git.
- **02 — relacje słów (`data/stages/02_word_relations/`)** (`word-relations`, alias `stage02`):
  rozłączne tabele par na bazie lematów z listy słów etapu 01
  (kolumna `lemma_in`, 6 źródeł lematów), wzbogacone o frekwencje
  NKJP1M i pełne tagi gramatyczne:
  - `inflections.tsv` — jednoznaczne, nietożsamościowe pary fleksyjne
    wyrazów pospolitych (próbka [`sample_inflections.tsv`](data/stages/02_word_relations/sample_inflections.tsv)),
  - `proper_name_inflections.tsv` — jednoznaczne, niekolidujące pary fleksyjne
    nazw własnych (próbka [`sample_proper_name_inflections.tsv`](data/stages/02_word_relations/sample_proper_name_inflections.tsv)),
  - `identity_forms.tsv` — formy tożsamościowe `word == base_lemma` z grubym
    POS (próbka [`sample_identity_forms.tsv`](data/stages/02_word_relations/sample_identity_forms.tsv)),
  - `derivations.tsv` — czyste pary słowotwórcze z MorphyNet i Polish WFN
    (próbka
    [`sample_derivations.tsv`](data/stages/02_word_relations/sample_derivations.tsv)),
  - `ambiguous.tsv` — pary obecne jednocześnie w źródłach fleksyjnych
    i słowotwórczych (próbka [`sample_ambiguous.tsv`](data/stages/02_word_relations/sample_ambiguous.tsv)),
  - `relations.tsv` — osobno od tabel powyżej, wszystkie relacje między
    dowolnymi dwoma słowami z etapu 01, ze wszystkich źródeł z `lexical/`:
    kolumny `word`, `other`, `relation`, `sources`, `detail` (nazwa relacji
    w źródle, np. `plwordnet:diminutive`, `plwordnet:simple_aspect_pi`,
    `kaikki_enwiktionary:alt_of`). Rodzaje: `inflection`
    (forma → lemat), `derivation` (pochodne → baza, z MorphyNet, Polish WFN,
    etymologii i list Wiktionary, nazw psów, Słowosieci), `family` (słowa
    pokrewne), `synonym`, `antonym`, `hypernym` (słowo → nadrzędne), `variant`
    (warianty zapisu) i `see_also` (odsyłacze UW). Rodzaje bez kierunku
    zapisane są raz, w kolejności alfabetycznej. Etapy 03 i 04 jej nie
    czytają. Liczby słów z relacją, rodzajów i źródeł są w
    `sample_SUMMARY.yaml` (próbka
    [`sample_relations.tsv`](data/stages/02_word_relations/sample_relations.tsv)).
    Relacje ze słowem spoza listy etapu 01 trafiają do `removed/`,
  - oraz [`sample_SUMMARY.yaml`](data/stages/02_word_relations/sample_SUMMARY.yaml), kolejki
    `deferred/` (m.in. formy dawne — w tym wszystkie pary wyłącznie z KORBA —
    oraz gwarowe, rzadkie i kolidujące nazwy własne),
    `linguistic/` (konflikty morfów/POS oraz wielolematowe homografy) i trwałe
    odrzuty w `removed/`.
- **03a — lematy bazowe (`data/stages/03a_base_lemmas/`)** (`base-lemmas`, alias `stage03a`):
  słowa z etapu 01, które źródła lematów (w tym KORBA) podają jako lematy
  (`lemmas.tsv`,
  [`sample_lemmas.tsv`](data/stages/03a_base_lemmas/sample_lemmas.tsv),
  [`sample_SUMMARY.yaml`](data/stages/03a_base_lemmas/sample_SUMMARY.yaml)).
- **03b — segmentacja słowotwórcza (`data/stages/03b_segmentations/`)** (`segment-derivations`, alias `stage03b`):
  cięcie par z `derivations.tsv` i `ambiguous.tsv` po jawnych afiksach (bez
  oboczności) na `prefix_segmentations.tsv`, `suffix_segmentations.tsv`,
  `prefix_suffix_segmentations.tsv` i `no_cut.tsv`, listy morfów
  ([`sample_prefixes.tsv`](data/stages/03b_segmentations/sample_prefixes.tsv),
  [`sample_suffixes.tsv`](data/stages/03b_segmentations/sample_suffixes.tsv),
  [`sample_stems.tsv`](data/stages/03b_segmentations/sample_stems.tsv),
  [`sample_interfixes.tsv`](data/stages/03b_segmentations/sample_interfixes.tsv)) oraz
  [`sample_SUMMARY.yaml`](data/stages/03b_segmentations/sample_SUMMARY.yaml). Cięcia
  wielokrotne są odkładane do `deferred/several_cuts.tsv` (próbka
  [`sample_several_cuts.tsv`](data/stages/03b_segmentations/deferred/sample_several_cuts.tsv)),
  niecięte słowa bazowe znane tylko z Polish WFN do
  `deferred/wfn_only_bases.tsv` (próbka
  [`sample_wfn_only_bases.tsv`](data/stages/03b_segmentations/deferred/sample_wfn_only_bases.tsv)),
  a oboczności i niejednoznaczne cięcia do `linguistic/`.
- **03c — złożenia (`data/stages/03c_words/`)** (`detect-compounds`, alias `stage03c`):
  lista słów z etapu 03b oraz złożenia z interfiksami zgodne z granicami
  morfologicznymi 03b/02: [`sample_compounds_o.tsv`](data/stages/03c_words/sample_compounds_o.tsv)
  (wrostek `-o-`) i [`deferred/sample_compounds_other.tsv`](data/stages/03c_words/deferred/sample_compounds_other.tsv)
  ([`sample_SUMMARY.yaml`](data/stages/03c_words/sample_SUMMARY.yaml)).
- **03d — segmentacja fleksyjna (`data/stages/03d_inflections/`)** (`segment-inflections`, alias `stage03d`):
  segmentacja bezobocznościowa z `inflections.tsv`, `proper_name_inflections.tsv`
  i `identity_forms.tsv` z wykrywaniem prefiksów (`nie+`, `naj+`), separatorów
  ortograficznych (`-`, `'`, `’`), klityk czasownikowych (`+by`, `+m`, `+ś`,
  `+em`, `+eś`, `+śmy`, `+ście`), przysłówków odprzymiotnikowych oraz
  propagacją cięć 03b/03c (`propagated_segmentations.tsv`,
  [`sample_SUMMARY.yaml`](data/stages/03d_inflections/sample_SUMMARY.yaml)).
- **04 — inwentarz morfów (`data/stages/04_morphs/`)** (`morph-inventory`, alias `stage04`):
  ujednolicona tabela rozkładów obsługiwanych słów (`word_morphs.tsv`, próbka
  [`sample_word_morphs.tsv`](data/stages/04_morphs/sample_word_morphs.tsv))
  oraz bogate tabele typów morfów (`prefixes.tsv`, `suffixes.tsv`,
  `interfixes.tsv`, `separators.tsv`, `clitics.tsv`, `endings.tsv`, `stems.tsv`,
  `morph_roles.tsv`) i [`sample_SUMMARY.yaml`](data/stages/04_morphs/sample_SUMMARY.yaml).
  Ręczne granice morfów (źródła z możliwością `boundaries`, dziś
  Metamorphosis; czytane z etapu 00c) trafiają jawnie do
  `manual_segmentations.tsv`: lista segmentów, części mowy i cechy UD, przedziały Unicode, etykiety, źródło, annotator, alternatywne
  analizy, porównanie z rozkładem heurystycznym oraz podział `eval`/`train`
  po rodzinach lematów (bez przecieku). Adnotacje, których nie da się
  przenieść, dostają przyczynę odłożenia, a `SUMMARY.yaml` zawiera pokrycie
  per źródło. `--without-manual-segmentations` pomija tę ścieżkę.

Uruchomienie całego potoku albo poszczególnych kroków:

```sh
uv run polmorfex run
uv run polmorfex run --from-stage 02 --to-stage 03d
uv run polmorfex run --config pipeline.yaml --from-stage 00 --to-stage 04

# lub pojedyncze kroki (aliasy `stage*` odpowiadają numerom etapów):
uv run polmorfex raw-sources # samodzielny etap 00a
uv run polmorfex source-words # samodzielny etap 00b
uv run polmorfex normalize-sources # czyta Stage 00b
uv run polmorfex words
uv run polmorfex word-relations
uv run polmorfex base-lemmas
uv run polmorfex segment-derivations
uv run polmorfex detect-compounds
uv run polmorfex segment-inflections
uv run polmorfex morph-inventory
```

Domyślnie `run` wykonuje etapy 00a–04, korzystając z lokalnych plików.
Pobieranie (`fetch`) jest osobną komendą. Granice zakresu są włączne;
`00` oznacza grupę 00a–00c, a `03` grupę 03a–03d. Wznowienie korzysta
z zapisanych wyników wymaganych etapów i sprawdza zgodność listy źródeł.

Domyślnie `run`, `raw-sources` i `normalize-sources` korzystają ze wszystkich
zadeklarowanych źródeł poza wyłączonymi w `DISABLED_BY_DEFAULT`
([`core/source_flags/`](src/polmorfex/core/source_flags/constants.py)); ten
sam wybór oznacza jawna flaga `--all-sources`. Opcja `--config` pozwala
wskazać plik z listą `sources` (np. [pipeline.yaml](pipeline.yaml) dla
minimalnego podzbioru morfologicznego). Polecenia `fetch` i `verify` biorą
wszystkie zadeklarowane źródła, dopóki nie podamy `--config` albo `--source`.
Każde źródło ma wpis w rejestrze
([`core/source_flags/`](src/polmorfex/core/source_flags/constants.py)):
jego możliwości (słowa, słowniki, lematy, fleksja, derywacja, relacje,
granice morfów, frekwencje, listy afiksów), bit w maskach i zgodę na
próbki. Manifest bez wpisu w rejestrze oraz nieznany identyfikator
zatrzymują polecenie, zanim cokolwiek zostanie zapisane. Do niezależnych
eksperymentów można używać osobnego `--stages-dir`. Po ukończeniu potoku
CLI wypisuje czas każdego wykonanego etapu.

## Pre-commit (obowiązkowy)

Każdy commit i push przechodzi przez [pre-commit](https://pre-commit.com/)
(`.pre-commit-config.yaml`): higiena plików, wykrywanie sekretów i kluczy prywatnych
(`detect-private-key`, gitleaks), `pyupgrade`, `ruff check` + `ruff format`, `mypy --strict`,
`codespell`, `typos`, `yamllint --strict`, walidacja `compose.yaml`, `markdownlint-cli2`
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
