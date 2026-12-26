# Audyt 00b → 00c: co etap 00c zachowuje

Ostatnia sekcja („Wynik po przebudowie”) opisuje stan po zmianie.

Stan bazowy z 2026-12-20, commit `1b87f1f` (przed przebudową modelu 00c).
Liczby pochodzą z `entries.parquet` każdego źródła (skrypt zliczający
wiersze, formy, lematy, niepuste kolumny i relacje).

## Stan bazowy 00c

| Źródło | Wiersze | Różne formy | Różne lematy | Relacje (`links`) |
| --- | ---: | ---: | ---: | ---: |
| ccpl | 791 977 | 38 976 | 18 844 | 0 |
| kaikki_enwiktionary | 2 094 485 | 1 189 228 | 95 240 | 164 730 |
| kaikki_plwiktionary | 2 092 716 | 993 755 | 101 339 | 441 373 |
| morphynet | 117 422 | 74 509 | 74 508 | 58 711 |
| nkjp1m | 1 215 875 | 124 258 | 50 228 | 0 |
| obserwatorium_uw | 2 184 | 2 148 | 2 148 | 8 104 |
| plwordnet | 429 650 | 131 944 | 131 943 | 485 125 |
| polimorf | 8 273 601 | 5 353 692 | 380 172 | 0 |
| polish_wfn | 262 887 | 261 222 | 0 | 189 217 |
| sgjp | 7 458 563 | 4 935 006 | 340 007 | 0 |
| unisegments_metamorphosis | 203 | 197 | 170 | 0 |
| wiktionary_prefixes | 659 | 659 | 0 | 0 |
| wiktionary_suffixes | 1 079 | 1 069 | 0 | 0 |

Wiersze `nkjp1m` i `polimorf` przeliczono 2026-12-25: `polimorf` nie ma
już duplikatów, a w `nkjp1m` lemat nie jest dzielony na `:` (4 672 lematy,
wcześniej ucięte) i 22 złe lematy są puste, bez `inflection`.

## Straty znalezione w audycie (przed zmianą)

Model `Entry` ma 14 spłaszczonych pól (`form`, `lemma`, `pos`,
`name_type`, `qualifiers`, `segmentation`, `affix`, `token`, `formation`,
`origin`, `links`, `inflection`, `base_pos`, `homonym`). Wielokrotne
wartości są sklejane znakiem `|`, a kolejność i powiązania między nimi
giną.

| Źródło | Kolumna 00b | Co robił 00c | Strata |
| --- | --- | --- | --- |
| ccpl | `lex.base`, `lex.ctag` | pierwsza analiza → `lemma`, `pos` | pozostałe analizy tokenu i powiązanie lematu z tagiem |
| ccpl | `segments` | nieczytana | oryginalne segmenty scalonych form z lematami i tagami |
| ccpl | `ns` | nieczytana | informacja o odstępach |
| nkjp1m | `sentence`, `token_index` | nieczytane | pozycja tokenu w zdaniu |
| nkjp1m | `nps` | nieczytana | informacja o odstępach |
| nkjp1m | `cposes`, `poses` | `poses` tylko zastępczo | gruba część mowy i klasa fleksyjna obok pełnego tagu |
| unisegments_metamorphosis | `annotation_json.UD_feats.*` | adapter prosi o nieistniejącą kolumnę `annotation_json`, cechy nie docierają | wszystkie 22 cechy UD |
| unisegments_metamorphosis | `upos` | skrócony do `N`/`J`/`R`/`V` | oryginalny UPOS |
| unisegments_metamorphosis | `annotation_json.segmentation` | nieczytana (04 czyta 00b wprost) | pozycje znaków morfów w 00c |
| wiktionary_* | `variants`, `kind`, `meaning_*`, `source_languages`, `etymology_pl` | nieczytane | warianty, rodzaj, znaczenia, etymologia, języki |
| wiktionary_* | afiks bez przykładów | brak wiersza | cały afiks |
| polish_wfn | `node_id`, `parent_id` | powiązanie po napisie słowa | rozróżnienie homografów w drzewach |
| plwordnet | identyfikatory, definicje, przykłady | nieczytane | identyfikatory jednostek, znaczeń i synsetów, definicje, przykłady |
| plwordnet | `SenseRelation`/`SynsetRelation` | 11 typów zmapowanych na 5 nazw | podtypy derywacji i relacji, kierunek |
| kaikki_* | `forms.tags`, `forms.raw_tags` | tylko jako kwalifikatory | pełne cechy fleksyjne formy |
| kaikki_* | `senses.*` | tylko kwalifikatory | znaczenia, identyfikatory, definicje, kategorie, `form_of`, `alt_of` |
| kaikki_* | `*_templates` | tylko etymologia → formacja | szablony odmiany i nagłówka z argumentami |
| kaikki_* | `derived`, `related` | `Entry(word)` bez cech | tagi i przypisanie do znaczeń |
| obserwatorium_uw | `fields.*`, `senses.*`, `tags.label` | tylko pochodzenie i dwa pola z odsyłaczami | informacje słowotwórcze, gramatyczne, rodzimość, znaczenia |
| sgjp, polimorf | `name_category`, `qualifier` | `nazwa_pospolita` → puste, `,` → `\|` | rozróżnienie `a,b` od `a\|b` i jawnej nazwy pospolitej |
| morphynet | wszystko | zachowane | brak |

Straty z wcześniejszych próśb o usunięcie kolumn z 00b (nie są
odwracane): `kaikki_*` listy `synonyms`, `antonyms`, `hypernyms`,
`hyponyms`, `nkjp1m` identyfikatory `nkjp_*` i `split`, `ccpl` zdania i
`ann`, `unisegments_metamorphosis` `PPM` i `annot_name`.

## Nowy model 00c

`Entry` zachowuje 14 pierwszych, spłaszczonych pól (kolejność bez zmian,
żeby działały czytniki pozycyjne) i dostaje 14 pól zagnieżdżonych.
Schemat Parquet jest wyprowadzany z adnotacji typów
(`nested_columns.py`), więc zagnieżdżone struktury (listy struktur) nie
są ręcznie opisywane drugi raz. Kolumna zagnieżdżona jest zapisywana
tylko wtedy, gdy ma wartość w którymś wierszu, a próbka `.tsv` pokazuje
ją jako JSON bez pustych kluczy.

| Pole | Typ | Zawartość |
| --- | --- | --- |
| `analyses` | lista `Analysis` | lemat, homonim, UPOS, tag, gruba część mowy, cechy (`Feature`), kwalifikatory; każda analiza osobno, bez sklejania |
| `parts` | lista `Part` | segmenty scalonej formy z offsetami, odstępem i analizami każdego |
| `context` | `Context` | zdanie, pozycja tokenu, odstępy przed i po |
| `morphs` | lista `Morph` | tekst, początek, koniec i dokładne pozycje znaków morfu |
| `senses` | lista `Sense` | identyfikator, numer, definicje, etykiety, kwalifikatory, kategorie, tematy, `form_of`, `alt_of`, przykłady, synset |
| `templates` | lista `Template` | szablon odmiany lub nagłówka z argumentami |
| `etymology` | lista `Etymology` | tekst, odnośniki, języki |
| `relations` | lista `Relation` | słowo, drugie słowo, rodzaj, nazwa w źródle, kierunek, znaczenie, identyfikatory, opisy |
| `node` | `Node` | identyfikator węzła i rodzica (WFN), identyfikator jednostki (plWordNet) |
| `affix_info` | `AffixInfo` | nazwa, rodzaj, warianty, znaczenia, języki, etymologia, przykłady, edycje |
| `fields`, `labels` | listy par | pola i etykiety obserwatorium UW |
| `source_category`, `source_qualifiers` | tekst | oryginalna wartość, gdy normalizacja traci rozróżnienie |

Kierunek relacji (`Relation.direction`): `forward` – para (słowo, drugie)
tak, jak wynika z hasła; `reverse` – odwrotnie; `symmetric` – bez
kierunku.

## Wynik po przebudowie

Pełny przebieg `polmorfex run --all-sources` od 00a do 04 zakończył się
bez błędów. Poprzednie kolumny i `links` są **identyczne** jak przed
zmianą dla każdego źródła (formy, lematy i relacje bez zmian), a nowe
informacje leżą w kolumnach zagnieżdżonych.

### Liczby przed i po

| Źródło | Wiersze przed → po | Nowe kolumny (wiersze z wartością) |
| --- | --- | --- |
| ccpl | 791 977 → 791 977 | `analyses` 791 962 (2 104 tokeny z >1 analizą), `parts` 9 158, `context` 791 977 |
| nkjp1m | 1 215 875 → 1 215 875 | `analyses` 1 215 875, `context` 1 215 875 (zdanie, pozycja, odstępy) |
| unisegments_metamorphosis | 203 → 203 | `analyses` 203 (cechy UD w 189), `morphs` 203 |
| kaikki_enwiktionary | 2 094 485 → 2 104 505 | `analyses` 2 037 061, `senses` 199 163, `templates` 198 808, `etymology` 94 197, `relations` 40 698 |
| kaikki_plwiktionary | 2 092 716 → 2 106 122 | `analyses` 1 664 749, `senses` 126 465, `etymology` 48 219, `relations` 87 815 |
| wiktionary_prefixes | 659 → 976 | `affix_info` 317, `relations` 659 |
| wiktionary_suffixes | 1 079 → 4 540 | `affix_info` 3 461, `relations` 1 079 |
| obserwatorium_uw | 2 184 → 2 184 | `senses` 1 813, `etymology` 546, `relations` 1 745, `fields` 1 784, `labels` 2 181 |
| plwordnet | 429 650 → 815 964 | `analyses` 196 526, `senses` 427 973, `relations` 441 300, `node` 427 973 |
| polish_wfn | 262 887 → 262 887 | `node` 262 887 (rodzic w 189 217) |
| sgjp | 7 458 563 → 7 458 563 | `source_category` 1 526 639, `source_qualifiers` 33 184 |
| polimorf | 8 273 601 → 8 273 601 | `source_category` 1 725 490 |
| morphynet | 117 422 → 117 422 | bez zmian (nic nie ginęło) |

Nowe wiersze: hasła wielowyrazowe Kaikki (10 020 EN, 13 406 PL, jako
wiersze bez formy z analizą `form=fraza`), wiersze samych relacji i
synsetów plWordNet (386 314) oraz wiersze afiksów (317 + 3 461) wraz z
przykładami. Formy wielowyrazowe (659 757 EN, 691 294 PL) są zachowane
jako `Analysis(form=fraza)` na haśle, a nie osobnymi wierszami, żeby
nie zalać etapu 01.

Rozmiar `00c_normalized_sources`: 228 MB → 367 MB (Kaikki EN 22 → 67 MB,
PL 24 → 62 MB, plWordNet 9 → 57 MB).

### Co z tego czytają etapy 01–04

| Etap | Co czyta | Skutek (przed → po) |
| --- | --- | --- |
| 01 | wszystkie `analyses` i `homonym` | nowe kolumny `homonyms` (37 073 słów) i `source_pos` (1 651 170 słów); lematy z wielu analiz: słów z >1 lematem 323 688 → 323 698; `words.tsv` 5 598 171 → 5 598 172 wierszy |
| 02 | `analyses` | relacja `inflection` dla każdego lematu analizy (CCPL dopisuje swoje źródło do 124 wierszy `relations.tsv`) |
| 02 | `relations` | nowa kolumna `detail` w `relations.tsv` z nazwą relacji w źródle (np. `plwordnet:diminutive` 3 150, `feminine` 3 481, `augmentative` 792, `simple_aspect_pi` 5 763, `secondary_aspect_pi` 1 972, `young` 74, `derivation` 26 567; Kaikki `related`/`alt_of`/`derived`; UW `Odsyłacze`, `Warianty`); 347 681 wierszy ma szczegół |
| 02 | `affix_info` | afiksy z list Wiktionary czytane z 00c (nie z surowych `.tsv`), a warianty zaufanego afiksu są zaufane; 73 246 → 73 251 derywacji (np. `alkoholog`, `dermatolog`, `ichtiolog`, `patolog` przez wariant `-olog`, `lumpeks`), WFN odroczone 140 275 → 140 270 |
| 03a–03d | pośrednio przez 02 | 5 nowych derywacji zmienia `stems`, `suffixes`, `suffix_segmentations`, `no_cut`, `wfn_only_bases`, `propagated_segmentations`, `words` |
| 04 | `morphs`, `analyses` z 00c (zamiast 00b) | `manual_segmentations.tsv` ma kolumnę `features` (UD, 187 z 201 wierszy); pozostałe 16 kolumn tej tabeli identyczne jak przed zmianą; tabele morfów różnią się tylko przez 5 nowych derywacji |

Etapy 03a–03d nie czytają kolumn zagnieżdżonych bezpośrednio: pracują
na listach lematów (01) i relacjach (02). Dane słowotwórcze i
gramatyczne docierają do nich przez 02, tak jak wcześniej.

### Pozostałe straty (świadome)

- Listy Kaikki `synonyms`, `antonyms`, `hypernyms`, `hyponyms` (także
  w znaczeniach), identyfikatory `nkjp_*` i `split` NKJP, zdania i `ann`
  CCPL, `PPM` i `annot_name` UniSegments oraz pola redakcyjne UW zostały
  usunięte z 00b na wcześniejsze prośby. Nie odwracałem tego; można je
  przywrócić jedną zmianą `kaikki_keys.py` i przebudową od 00b.
- Przywrócone w 00b tylko klucze, które 00c teraz czyta: identyfikatory
  i `senseid`, `qualifier`, `topics` znaczeń Kaikki, `sense` w `derived`
  i `related`, `etymology_links` EN, `categories` PL.
- Kaikki: `sense_ids` mają tylko 879 z 199 163 znaczeń EN (tyle ich
  jest w 00b).
- 00b nie ma szablonów Kaikki PL (tylko EN), więc 00c ich nie ma.

## Pełne zachowanie informacji Kaikki EN i PL (2026-12-20, gałąź `Antigravity`)

Rozszerzono normalizację `kaikki_enwiktionary` i `kaikki_plwiktionary` w
[`rich/`](../src/polmorfex/source_modules/_families/kaikki/rich/) i
[`entries.py`](../src/polmorfex/source_modules/_families/kaikki/entries.py)
(commit `5fb92be`), eliminując utratę informacji morfologicznych,
fleksyjnych i słowotwórczych względem aktywnego 00b (`0` utraconych
wystąpień dla wszystkich badanych kategorii):

- **Afiksy (`prefix`, `suffix`, `interfix`):** przywrócono 901 haseł EN
  (7 125 form) i 311 haseł PL (3 083 form) jako rekordy z `form=""`,
  `affix_info` (`AffixInfo`), `analyses`, `senses`, `templates`,
  `etymology`, `relations` i `labels` (pomijane pozostają tylko
  `punct`, `symbol`, `character`).
- **Powiązania form niefleksyjnych z hasłem nadrzędnym (EN: 46 930):**
  każda forma otrzymuje typowaną relację w `relations` (`inflection`,
  `aspect`, `derivation` — m.in. `forms:diminutive`, `forms:augmentative`,
  `forms:feminine`, `forms:masculine`, `forms:adjective`, `forms:adverb`,
  `forms:demonym` — oraz `variant`: `forms:alternative`,
  `forms:historical`, `forms:regional`, `forms:abbreviation`,
  `forms:canonical`) wraz ze wszystkimi oryginalnymi tagami.
- **Jednowyrazowe formy haseł wielowyrazowych (550 EN, 794 PL):**
  emitowane jako rekordy słów z pełnym hasłem nadrzędnym w `relations` i
  `Feature("parent", title)` w `analyses` (bez zaśmiecania lematów 01).
- **Struktura tabel fleksyjnych (EN: 88 348 nagłówków tabel, 1 774 011
  form):** nagłówki `table-tags`/`inflection-template`/`class` zapisane
  jako `Template(kind="inflection_table", ...)`, a przypisanie form do
  tabel (`table_id`, `table_index`, `table_template`, `table_tags`,
  `table_class`) w `Analysis.features`.
- **Kategorie, relacje wielowyrazowe i dopiski `extra`:** kategorie
  głównego poziomu (4 541 EN, 130 455 PL) w `Entry.labels` i
  `Entry.fields`; wielowyrazowe cele `derived` (13 945 EN) i `related`
  (2 736 EN, 88 737 PL) w `Entry.relations`; dopiski `form_of.extra`
  (2 812 EN) i `alt_of.extra` (2 507 EN) w `Sense.fields`.
- Rozmiar Parquet 00c: `kaikki_enwiktionary` 83,16 MB (`2 090 806`
  wierszy), `kaikki_plwiktionary` 74,40 MB (`2 107 227` wierszy).

## Hasła wielowyrazowe Obserwatorium UW (2026-12-20)

W 00b jest 2 903 haseł, a wcześniej do 00c trafiało 2 184. Funkcja
`uw_entries` odrzucała 719 haseł wielowyrazowych, ponieważ `single_word`
zwraca dla nich pusty wynik. Po poprawce wszystkie 2 903 hasła mają
wiersz w `entries.parquet`; 719 wierszy ma `form=""`, pusty `lemma`
i oryginalną frazę w `Analysis.form`, tak jak Kaikki.

Znaczenia, etymologia, pola (w tym „Informacja słowotwórcza”), etykiety
i relacje `see_also` oraz `variant` fraz pozostają w 00c. Relacje fraz
są przechowywane w zagnieżdżonym `relations`, a płaskie `links` dotyczą
haseł jednowyrazowych, dzięki czemu etap 02 nie tworzy par słów z fraz.
Wszystkie 2 184 dotychczasowe wiersze mają identyczne wartości.

### Weryfikacja etapów 01–04

Przebudowa wyłącznie UW w kopii reflink danych i porównanie SHA-256
wszystkich tabel TSV i Parquet (w tym próbek i raportów) dało:

| Etap | Poprzednie tabele | Identyczne | Różnice |
| --- | ---: | ---: | --- |
| 01 | 24 | 24 | nowy `lemma_index.parquet` (AUD-12, `bdb3835`) |
| 02 | 48 | 47 | `removed/relation_outside_word_list.tsv` |
| 03a | 2 | 2 | — |
| 03b | 24 | 24 | — |
| 03c | 6 | 6 | — |
| 03d | 24 | 24 | nowy `typed_segments.parquet` (AUD-14, `da2c513`) |
| 04 | 20 | 20 | — |

Różnica w raporcie 02 to usunięcie 37 odrzuconych relacji Kaikki EN
z pustym `word` przez istniejący REF-155 (`776b3c8`), niezależna od UW.
Projekcje UW w 01 (`facts`, `counts`) i klucze relacji w 02 są
identyczne; 963 dodatkowe szczegóły `relations` nie mają dopasowania
do kluczy relacji z poprzedniego 02. Wszystkie aktywne tabele TSV
01–04 są identyczne.

Polecenie `run --from-stage 01` odrzuciło kopię z powodu różnicy
odcisku kodu 00a po scaleniu gałęzi. Wykonano indywidualne funkcje
etapów na tej samej kopii, bez modyfikacji manifestów w głównym drzewie.
Pierwsze 04 ujawniło błąd czytnika `typed_segments.parquet`; poprawka
`57f227b` umożliwiła scalenie strumieni według metadanych pliku
i ponowiony etap 04 wygenerował identyczne tabele.
