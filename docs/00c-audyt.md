# Audyt 00b → 00c: co etap 00c zachowuje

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
| nkjp1m | 1 215 875 | 124 259 | 50 195 | 0 |
| obserwatorium_uw | 2 184 | 2 148 | 2 148 | 8 104 |
| plwordnet | 429 650 | 131 944 | 131 943 | 485 125 |
| polimorf | 8 505 685 | 5 353 692 | 380 172 | 0 |
| polish_wfn | 262 887 | 261 222 | 0 | 189 217 |
| sgjp | 7 458 563 | 4 935 006 | 340 007 | 0 |
| unisegments_metamorphosis | 203 | 197 | 170 | 0 |
| wiktionary_prefixes | 659 | 659 | 0 | 0 |
| wiktionary_suffixes | 1 079 | 1 069 | 0 | 0 |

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
