# Etap 00b: co zawiera każda kolumna

Opis tabel w `data/stages/00b_source_words/` według stanu z 2026-12-20
(14 źródeł, 15 tabel). Etap 00b nie interpretuje danych: każda tabela jest
kopią tabeli z etapu 00a, jeden wiersz na rekord, w tej samej kolejności
(wyjątki: `ccpl` i `nkjp1m` mają wiersz na token).
Tabele 12 źródeł mają jednak inne kolumny niż w 00a: bez części kolumn
(`kaikki_enwiktionary`, `kaikki_plwiktionary`, `nkjp1m`,
`obserwatorium_uw`, `polimorf`, `polish_wfn`, `wiktionary_prefixes`,
`wiktionary_suffixes`), z kluczami JSON jako kolumnami (`kaikki_*`,
`obserwatorium_uw`), z cechami we własnych kolumnach
(`unisegments_metamorphosis`) albo z rozbitym
rekordem i wierszem na token (`ccpl`, `nkjp1m`). Zob. opisy źródeł niżej. Wartości kolumn pochodzą z
oryginalnych źródeł, a liczby i odsetki z pomiaru na danych (dla dużych
tabel z próbki co n-tego wiersza, oznaczone „ok.”).

## Wspólne zasady

- **Numer rekordu.** Tabela nie ma kolumny z numerem rekordu: wiersz
  *n* tabeli (bez nagłówka) to rekord *n* tabeli 00a, w tej samej
  kolejności. Tabele ze zmienionymi kolumnami mają tę samą liczbę wierszy w tej
  samej kolejności. Wyjątkiem jest `polimorf` (bez duplikatów i wierszy
  `:neg`, zob. niżej) oraz `ccpl` i `nkjp1m`: mają wiersz na
  token, więc ta reguła dla nich nie obowiązuje (zob. następny punkt).
  Tabela `sgjp` nie ma wierszy, które wynikają z innych (zob. jej opis).
- **Wiersze tokenów (`ccpl`, `nkjp1m`).** `nkjp1m` ma na początku
  kolumnę `sentence` (numer rekordu, czyli zdania, w tabeli 00a,
  liczony od 1 po wszystkich plikach źródła) i `token_index` (numer
  tokenu w zdaniu od 1); `ccpl` ich nie ma, a wiersze zdania stoją
  tylko obok siebie w kolejności tokenów. Komórki tokenu to wartości
  JSON (np. `"Kot"`, `false`), a kolumny wspólne dla zdania (`dataset`,
  w NKJP1M też `id`) są powtórzone w każdym wierszu. Komórki, które
  należą do zdania, a nie do tokenu, ma dodatkowy wiersz zdania z pustym
  `token_index` (tylko w tabelach z numerami), ale tylko wtedy, gdy
  zdanie ma takie komórki albo nie ma tokenów. Etap 00c czyta te wiersze
  wprost, bez składania ich w zdanie (`SUMMARY.yaml` ma klucz
  `token_rows` z polem `numbered`); numerem rekordu jest dla niego
  `sentence`, a bez niego kolejny numer wiersza.
- **Jedna tabela z kilku plików.** Źródło, którego pliki mają te same
  kolumny (CCPL: dwa archiwa), ma jedną tabelę z wierszami plik po pliku.
- **`dataset`** jest ostatnią kolumną każdej tabeli i zawsze zawiera
  identyfikator źródła. Kolumny nie ma, gdy stałą
  wartość podaje `constant_columns` w `SUMMARY.yaml` (np. `sgjp`, `polimorf`).
- **Typ komórki.** Typ w tabelach jest typem wartości, którą komórka
  zapisuje. W kolumnach typu *tekst* komórka zawiera zwykły tekst, a
  znaki sterujące, cudzysłów i ukośnik są zapisane jak w JSON-ie (`\t`,
  `\n`, `\"`, `\\`). W kolumnach typu *liczba całkowita* komórka zawiera
  same cyfry (z `-` przy liczbie ujemnej). W kolumnach *JSON* komórka
  zawiera zwarty tekst JSON (tekst w cudzysłowie, liczba, lista lub
  obiekt); typ po przecinku opisuje wartość, a w listach typ elementów,
  np. `lista tekstów`, `lista list tekstów` albo `lista (tekst lub
  `null`)`, gdy część elementów to `null`. W kolumnach `kolumna.klucz`
  `null` oznacza, że obiekt nie miał tego klucza.
- **Pusta komórka** w kolumnie JSON oznacza, że rekord w 00a nie miał
  tego klucza. Wartość `null` jest zapisana jako `null`. W kolumnach
  tekstowych pusta komórka to pusty tekst. Brak klucza w kolumnie
  tekstowej nie wystąpił w żadnej tabeli.
- **Typ liczb.** TSV nie ma typów: liczba z 00a (np. `position` w
  plWordNet, `node_id` w polish_wfn) jest w komórce cyframi. Typ *liczba
  całkowita* w tabelach znaczy, że wszystkie niepuste komórki kolumny są
  takimi liczbami (sprawdzone na danych).
- **Próbki** `sample_<tabela>.tsv` mają dodatkową ostatnią kolumnę
  `sources` z identyfikatorem źródła. Dla źródeł bez publicznej licencji
  pliki próbek są puste.
- **Układ plików.** Źródło z jednym plikiem ma `<źródło>/<tabela>.tsv`
  (np. `sgjp/records.tsv`). `plwordnet` ma dwie tabele, a `ccpl` jedną
  wspólną dla obu archiwów.
- **Rozpakowywanie jednoelementowych list JSON, pojedynczych obiektów i
  `deferred/`.** Kolumny list JSON o udziale list wieloelementowych
  wśród niepustych list ściśle poniżej 1% (`ccpl`: `lex.base`,
  `lex.ctag`; `kaikki_enwiktionary`: `head_templates.name`,
  `head_templates.args`, `inflection_templates.name`,
  `inflection_templates.args`) mają w tabelach aktywnych usuniętą
  zewnętrzną listę przy zachowaniu typu JSON elementu (pusta lista
  pozostaje `[]`, brak wartości pustą komórką; wykaz w
  `unwrapped_lists` w `SUMMARY.yaml`). Powstałe po rozpakowaniu
  pojedyncze obiekty JSON (`head_templates.args` — 55 kluczy,
  `inflection_templates.args` — 70 kluczy) są dodatkowo rozbijane na
  kolumny kluczy (`unwrapped_objects` w `SUMMARY.yaml`). Wiersze z
  listą wieloelementową w co najmniej jednej z kolumn z
  `unwrapped_lists` są przenoszone raz do
  `deferred/<źródło>/<tabela>.tsv` (z próbką
  `deferred/<źródło>/sample_<tabela>.tsv`), zachowując wszystkie
  oryginalne kolumny (przed rozpakowaniem list i obiektów) oraz
  kolumny `defer_reason` i `defer_columns`. Etap 00c pomija
  `deferred/` i bezstratnie odtwarza obiekty z `unwrapped_objects`
  oraz listy z `unwrapped_lists`.

Źródła wyłączone domyślnie (`DISABLED_BY_DEFAULT`) nie mają tabel w 00b,
dopóki nie wskaże się ich w `--config`.

## Słowniki fleksyjne

### sgjp (`sgjp/records.tsv`, 5 708 373 wiersze, i 3 tabele pomocnicze)

Słownik gramatyczny języka polskiego: jedna forma wyrazu na wiersz. Tabela
nie ma wierszy, które wynikają z innych (niżej). Etap 00c dostaje z niej
wszystkie 7 458 563 wiersze 00a, więc nie obowiązuje tu reguła, że wiersz
*n* to rekord *n* tabeli 00a.

`records.tsv`:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Forma wyrazu, np. `Anatolkom`, `Jaworach`. |
| `lexeme_id` | liczba całkowita | Numer wiersza w `lexemes.tsv`. |
| `tag` | liczba całkowita | `tag_id` z `tags_schemas.tsv`. |

`lexemes.tsv` (409 506 wierszy; klucz `shared_cells` w `SUMMARY.yaml`):

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexeme_id` | liczba całkowita | Numer kolejny od 1. |
| `lemma` | tekst | Lemat bez dodatku po dwukropku, np. `Bedra`. |
| `homonym` | tekst | Dodatek SGJP po dwukropku (kod homonimu i klasy fleksyjnej), np. `Sm1`, `Sm1_pt`. Pusty, gdy lemat nie ma homonimów. Odczyt skleja go z lematem (`Bedra:Sm1`). |
| `name_category` | tekst | Kategoria nazwy, np. `nazwisko`, `imię`, `nazwa_geograficzna\|nazwisko`. Pusta i `-` mają znaczenie zależne od tagu (niżej). |
| `qualifier` | tekst | Kwalifikator użycia, np. `daw.`, `przest.`, `rzad.`, `pot.`. Wartości łączy przecinek, a w 1 085 wierszach źródła `\|`. |

Kluczem jest cała czwórka, bo formy jednego lematu mogą mieć różne
kwalifikatory.

`tags_schemas.tsv` (509 tagów): `tag_id` i `tag`, zwykły tekst, np.
`subst:pl:dat:m1`. Nie ma w niej tagów, które mają tylko wiersze pominięte.

`derived_rows_exceptions.tsv` (164 wiersze): `record_row` (numer wiersza
podstawowego w `records.tsv`) i `tag` formy, której źródło nie ma, choć
tworzy ją reguła.

Co odtwarza odczyt, według reguł z `SUMMARY.yaml`:

- `dataset` (`constant_columns`) ma zawsze wartość `sgjp`.
- `name_category` (`conditional_defaults`): przy tagach `subst` i `depr`
  pusta komórka to `nazwa_pospolita`, a `-` to brak kategorii w źródle (170
  wierszy zaimków, np. `kto`). Przy innych tagach pusta komórka to brak
  kategorii. Eksport przerywa dosłowne `-` w źródle i kategoria przy innym
  tagu.
- Wiersze `:neg` (`derived_row_families`, `negation`, 853 404 wiersze):
  każdy wiersz z tagiem `…:aff` ma też wiersz z `nie` przed formą i tagiem
  `…:neg`. Wiersz bez pary przerywa eksport.
- Osobowe formy `praet` i `cond` (`personal_past`, 896 786 wierszy): forma
  podstawowa z końcówką. Tag podstawowy to
  `praet:<liczba>:<rodzaj>:<aspekt>`, czasem z `:agl` lub `:nagl`.

| Tag wynikowy | Dopisek do formy | Z jakich wierszy |
| --- | --- | --- |
| `praet:…:ter:<aspekt>` | brak | bez `:agl` |
| `cond:…:ter:<aspekt>` | `by` | bez `:agl` |
| `cond:sg:…:pri`, `sec` | `bym`, `byś` | bez `:agl` |
| `cond:pl:…:pri`, `sec` | `byśmy`, `byście` | bez `:agl` |
| `praet:sg:m1.m2.m3:pri`, `sec` | `em`, `eś` | bez `:nagl` |
| `praet:sg:f`/`n:pri`, `sec` | `m`, `ś` | bez `:nagl` |
| `praet:pl:…:pri`, `sec` | `śmy`, `ście` | bez `:nagl` |

Wiersze odtworzone mają pozostałe komórki wiersza podstawowego, stoją zaraz
po nim i mają jego numer. Wyjątki od reguł form osobowych są dwojakie, a ich
liczby są w `SUMMARY.yaml`: 164 formy, których źródło nie ma
(`exceptions`, np. `dnieć` w 1. i 2. osobie), i 12 wierszy źródła z innym
kwalifikatorem niż wiersz podstawowy (`rows_without_base`, np. `mdliłom`),
które są zwykłymi wierszami `records.tsv`.

### polimorf (`polimorf/records.tsv`, 7 401 844 wiersze)

PoliMorf (SGJP z Morfologikiem). Tabele są skrócone, a odczyt etapu 00b
(`RawSource`, `read_raw_records`) oddaje kolumny z 00a: `form`, `lemma`,
`tag`, `name_category`, `qualifier` i `dataset`, w 8 273 601 wierszach.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Forma wyrazu. |
| `lexeme_id` | liczba całkowita | Numer wiersza w `lexemes.tsv`. |
| `tag` | liczba całkowita | `tag_id` z `tags_schemas.tsv`. |

`lexemes.tsv` (428 831 wierszy) ma każdą trójkę `lemma`,
`name_category`, `qualifier` raz:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexeme_id` | liczba całkowita | Kolejny numer od 1. |
| `lemma` | tekst | Lemat, bez dodatków po dwukropku (inaczej niż w `sgjp`). |
| `name_category` | tekst | Kategoria nazwy, także złożona (`nazwa_pospolita\|nazwa_firmy`). Znaczenie pustej komórki i `-` zależy od tagu wiersza (niżej). |
| `qualifier` | tekst | Kwalifikator użycia; `\"` to cudzysłów zapisany jak w JSON-ie. |

`tags_schemas.tsv` (607 wierszy) ma kolumny `tag_id` i `tag`; tag jest
zwykłym tekstem, nie JSON-em.

Wiersz *n* tabeli nie jest rekordem *n* z 00a. Reguły są w `SUMMARY.yaml`
tej tabeli i stamtąd bierze je odczyt:

- `constant_columns`: `dataset` ma zawsze wartość `polimorf`.
- `deduplicated_rows`: 232 084 pełne duplikaty pominięte; zostaje
  pierwsze wystąpienie. Wiersze różniące się kwalifikatorem lub kategorią
  nie są duplikatami.
- `row_compaction.default_values`: przy tagach `subst` i `depr` pusta
  `name_category` oznacza `nazwa_pospolita`, a `-` brak kategorii w
  źródle (192 wiersze, głównie zaimki). Przy innych tagach pusta
  komórka to brak kategorii. Dosłowne `-` w źródle albo kategoria przy
  innym tagu przerywa eksport.
- `row_compaction.derived_rows`: 871 757 wierszy `:neg` nie jest
  zapisanych. Odczyt dodaje po każdym wierszu `:aff` wiersz z formą
  `nie` + `form` i tagiem `:neg`. `:neg` bez `:aff` albo `:aff` bez
  `:neg` przerywa eksport. Przymiotniki i przysłówki na `nie-` z własnym
  lematem są zwykłymi wierszami.
- `row_compaction.lexemes`: opis `lexemes.tsv` i kolejność kolumn źródła.

## Słowotwórstwo i morfologia

### morphynet (`morphynet/records.tsv`, 58 711 wierszy)

Pary derywacyjne z MorphyNet.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `source_word` | tekst | Słowo bazowe, np. `pisać`. |
| `target_word` | tekst | Słowo pochodne. |
| `source_pos` | tekst | Część mowy słowa bazowego w oznaczeniach MorphyNet: `N`, `V`, `J`, `R`, `U` itd. |
| `target_pos` | tekst | Część mowy słowa pochodnego (te same oznaczenia). |
| `morpheme` | tekst | Formant użyty w derywacji, np. `owy`, `ka`, `anie`, `ość` (ok. 440 różnych). |
| `affix_type` | tekst | `suffix` (ok. 87%) lub `prefix`. |
| `dataset` | tekst | `morphynet`. |

### polish_wfn (`polish_wfn/records.tsv`, 262 887 wierszy)

Polska sieć słowotwórcza 0.5: drzewo „słowo pochodzi od słowa”. Z pliku
źródłowego nie zachowano dwóch kolumn bez nazwy, `field_3` (kopii
`word`) i `field_4` (zawsze pustej).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `node_id` | liczba całkowita | Numer węzła (liczba), unikalny w pliku. |
| `word` | tekst | Słowo tego węzła. Cztery słowa zaczynają się od `+` (elementy złożeń). |
| `parent_id` | liczba całkowita | `node_id` słowa, od którego pochodzi to słowo. Puste (ok. 28%), gdy słowo jest korzeniem. |
| `dataset` | tekst | `polish_wfn`. |

### unisegments_metamorphosis (`unisegments_metamorphosis/records.tsv`, 198 wierszy)

Ręczna segmentacja morfologiczna form (UniSegments 1.5). Z 200 rekordów
00a dwa formy z kilku tokenów (`chciałabym`, `miałam`) są w
`deferred/unisegments_metamorphosis/records.tsv` z kolumnami
`annotation_json.*` i oryginalnymi wartościami
(`multi_element_list`). Pozostałe wiersze mają kolejność z 00a.
Komórki to zwykły tekst, pusta komórka oznacza brak cechy.

| Kolumna | Zawartość |
| --- | --- |
| `form` | Segmentowana forma, np. `angela`, `nim`. |
| `lemma` | Lemat. |
| `upos` | Część mowy w Universal Dependencies (`NOUN`, `VERB`, `ADJ`, `DET` itd.). |
| `segmentation` | Morfy rozdzielone ` + `, np. `angel + a`. |
| `gender` | UD `Gender` z `Animacy`: `Masc.Hum`, `Masc.Inan`, `Fem`, `Neut`. |
| `aspect`, `case`, `degree`, `number`, `person`, `pron_type` | Cechy UD `Aspect`, `Case`, `Degree`, `Number`, `Person`, `PronType`. |
| `other_feats` | Pozostałe cechy w zapisie UD (`PrepCase=Pre\|Variant=Long`), alfabetycznie bez względu na wielkość liter; niepusta w 17 wierszach. |

Czego tabela nie zawiera (kod:
[`unisegments_cleanup.py`](../src/polmorfex/pipeline/unisegments_cleanup.py);
odczyt włącza klucz `compacted_features` w `SUMMARY.yaml`):

- `dataset` jest stałą (`constant_columns`).
- `annotation_json.segmentation.span` to kolejne indeksy znaków od 0
  według długości morfów w `segmentation`; morfy złączone dają `form`.
- `Voice`, `VerbForm`, `Tense` i `Mood` wynikają z pierwszej pasującej
  reguły (cecha z `other_feats` ma pierwszeństwo):

| Warunek | `Voice`, `VerbForm`, `Tense`, `Mood` |
| --- | --- |
| brak `Aspect` | żadnej z tych cech |
| jest `Person`, `Aspect=Imp` | `Act`, `Fin`, `Pres`, `Ind` |
| jest `Person`, `Aspect=Perf` | `Act`, `Fin`, `Fut`, `Ind` |
| jest `Gender` | `Act`, `Fin`, `Past`, `Ind` |
| forma kończy się na `ąc` | `Act`, `Conv`, `Pres`, bez `Mood` |
| pozostałe | `Act`, `Inf`, bez `Tense` i `Mood` |

Reguły są dopasowane do tych danych, a nie do polszczyzny (nie obejmują
np. trybu rozkazującego). Zapis sprawdza dla każdego wiersza, że odczyt
odtwarza pełne cechy i spany; inaczej wiersz trafia do `deferred/`
(`unrestorable_features`, `segmentation_span_mismatch`,
`inconsistent_animacy` dla `Animacy` bez `Masc` lub `Masc` bez
`Animacy`). Dziś takich wierszy nie ma. Kluczy `PPM` i `annot_name`
z 00a nie zachowano.

### wiktionary_prefixes (`wiktionary_prefixes/records.tsv`, 317 wierszy)

Przedrostki wyciągnięte z angielskiego i polskiego Wikisłownika. Brak
wartości to pusta komórka (w pliku źródłowym `-`). Numery wersji stron
(`revid_en`, `revid_pl`) nie są zachowane, a stała kolumna `dataset`
(`wiktionary_prefixes`) jest zapisana tylko w `SUMMARY.yaml`.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `prefix` | tekst | Przedrostek, np. `a`, `aero`, `afro`. |
| `variants` | tekst | Warianty przedrostka (puste w ok. 91%). |
| `meaning_en` | tekst | Znaczenie z angielskiego Wikisłownika. |
| `meaning_pl` | tekst | Znaczenia z polskiego Wikisłownika, rozdzielone średnikiem i spacją (puste w ok. 60%). |
| `source_languages` | tekst | Kody języków pochodzenia według angielskiego Wikisłownika, np. `grc`, `la`, `zlw-opl`. |
| `etymology_pl` | tekst | Etymologia z polskiego Wikisłownika (puste w ok. 71%). |
| `examples` | tekst | Słowa z przykładów użycia, rozdzielone przecinkami. |
| `sources` | tekst | Skąd pochodzi wpis: `en`, `pl` lub `en,pl`. |

Szesnaście wartości zepsutych przez import z Wikisłownika lub błędnych
trafia do `deferred/wiktionary_prefixes/records_items.tsv` (z próbką
`sample_records_items.tsv`); nic nie jest poprawiane, a wiersz zostaje.
Kolumny: `record_row` (wiersz w `records.tsv`), `item` (pozycja elementu
od 1; pusta, gdy odłożono całą komórkę), `value`, `defer_reason`,
`defer_columns` (nazwa kolumny). Wstawienie elementów na ich pozycje
odtwarza tabelę sprzed odłożenia. Lista wartości jest jawna
(`source_modules/wiktionary_prefixes/broken_items.py`); gdy przedrostek
jest w danych, a wartości brakuje, eksport kończy się błędem.

| `defer_reason` | Liczba | Co odłożono |
| --- | --- | --- |
| `lost_exponent` | 4 | znaczenia ze zgubioną potęgą (`106` zamiast 10⁶) |
| `template_residue` | 4 | resztki szablonu Wikipedii (`wikipedia kilo`) |
| `merged_etymologies` | 5 | całe etymologie sklejone z kilku znaczeń |
| `example_without_affix` | 2 | `szokować` i `sypać` przy przedrostku `z` |
| `misspelled_example` | 1 | `heksamtr` przy przedrostku `heksa` |

### wiktionary_suffixes (`records.tsv` 445 i `suffix_forms.tsv` 3 016 wierszy)

Przyrostki z tych samych źródeł, z kolumnami jak w przedrostkach (też bez
`revid_en` i `revid_pl`), ale zamiast `prefix` jest:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `suffix` | tekst | Przyrostek, np. `a`, `ach`, `achna`. |
| `kind` | tekst | `suffix`, `suffix_form` (odmieniona forma przyrostka) lub `suffix,suffix_form`. Większość to `suffix_form` (ok. 87%). |

Pozostałe kolumny (`variants`, `meaning_en`, `meaning_pl`,
`source_languages`, `etymology_pl`, `examples`, `sources`, `dataset`)
mają typ tekst i znaczą to samo co w przedrostkach. Prawie wszystkie
pola z polskiego Wikisłownika są puste (`-`), bo tylko niewielka część
wpisów pochodzi z tego źródła.

28 komórek `meaning_en` i `etymology_pl`, z których import z wiki zgubił
treść szablonów, poprawia jawna tabela w
`source_modules/wiktionary_suffixes/corrections.py` (źródła: glosy Kaikki).
W przedrostkach i przyrostkach usuwane są wielokropki z początku
`meaning_pl` i każdego jego znaczenia; wielokropek po słowie zostaje.

## Korpusy

### nkjp1m (`nkjp1m/records.tsv`, 1 215 875 wierszy)

Jeden wiersz to jeden token (wszystkich zdań jest 85 662). Zdanie
składa się z wierszy o tym samym `sentence`; jego tokeny to kolejne
`token_index`. W 00a każda kolumna z wyjątkiem `dataset` jest listą o
jednym elemencie na token; tu element tokenu jest wartością JSON
komórki. Identyfikatory z oryginalnego korpusu (`nkjp_ids`,
`nkjp_par`, `nkjp_sent`, `nkjp_text`) i podział zbioru `split` (`train`,
`validation`, `test`; dodany przez 00a) nie są zachowane, więc zdania nie
da się już przypisać do tekstu ani podziału.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `sentence` | liczba całkowita | Numer zdania, czyli rekordu 00a (od 1). |
| `token_index` | liczba całkowita | Numer tokenu w zdaniu (od 1). |
| `cposes` | JSON, tekst | Gruba część mowy tokenu: `N`, `V`, `A`, `Adv`, `Conj`, `Prep`, `Punct` itd. |
| `lemmas` | JSON, tekst | Lemat tokenu. |
| `nps` | JSON, wartość logiczna | `true`, gdy przed tokenem nie ma spacji (aglutynanty `-em`, `-eś`, partykuła `by`); 209 979 tokenów. |
| `poses` | JSON, tekst | Klasa fleksyjna tokenu: `subst`, `praet`, `adj`, `interp` itd. |
| `tags` | JSON, tekst | Pełny tag morfosyntaktyczny tokenu, np. `subst:sg:nom:m1`, `praet:sg:f:imperf`. |
| `tokens` | JSON, tekst | Forma tokenu. |
| `dataset` | tekst | `nkjp1m`. |

### ccpl (`ccpl/records.tsv`, 791 977 wierszy)

Korpus Colloquial Polish (CCPL), w formacie CCL XML. `record` z 00a jest
rozbity na kolumny według tagów tuż pod zdaniem (`ns`),
zawartość każdego tokenu (`tok`) ma kolumny `orth` i `lex.*`, a każdy
token ma wiersz. Tabela nie ma kolumn `sentence`, `token_index` i `id`:
wiersze zdania stoją obok siebie w kolejności tokenów, a granicy zdań
nie widać. Kolumny `lex.*` to listy z jednym elementem na element
`lex` tokenu. Kolumny `member`, `layer`, `node_path` i `tag` z 00a nie są
zachowane. Nie są zachowane też adnotacje nazw własnych (`ann` w tokenie:
`chan`, `head` i tekst) ani `lex` stojący pod zdaniem, bo nie czyta ich
żaden etap. Zapis je przyjmuje (sprawdza ich układ), ale ich nie zapisuje.
Aktywna tabela ma 5 kolumn i 780 715 wierszy. Do
`deferred/ccpl/records.tsv` trafia 2 104 wierszy z wieloma analizami
oraz 9 158 wierszy z niepustymi kolumnami `segments.*` (11 262 razem).
Odłożone wiersze zachowują wszystkie oryginalne kolumny i wartości.

Tokeny jednej formy czasownika są scalone w jeden wiersz jeszcze przed
rozbiciem na wiersze (`split_record`): `kupiła` + `m` (`praet` +
`aglt`), `chciał` + `by` (`praet` + `qub`) i `chciał` + `by` + `m`.
Scalony token ma sklejoną formę (`kupiłam`, `chciałbym`), lemat
czasownika i tag w układzie SGJP: `praet:liczba:rodzaj:osoba:aspekt`
albo `cond:…` (liczba, rodzaj i aspekt z czasownika, osoba z
aglutynantu, a bez aglutynantu `ter`), a `ns` to `ns` ostatniego segmentu. Znaczniki `agl` i `nagl` tagu
`praet` nie wchodzą do nowego tagu. Grupa jest scalana tylko wtedy, gdy
każdy jej token oprócz ostatniego stoi bez spacji przed następnym,
każdy ma jedną analizę (analizy powtórzone bez zmian liczą się za jedną),
aglutynant to forma `być` (`m`, `em`, `ś`, `eś`, `śmy`, `ście`, także
wielkimi literami) z tagiem `aglt` zgodnym z formą, partykuła to `by`
z tagiem `qub`, a liczba czasownika i aglutynantu jest ta sama. Gdy
któryś warunek nie jest spełniony, tokeny zostają osobno; także `by` z
aglutynantem, który się nie zgadza, nie jest wtedy scalane. W zbiorze
scalono 9 154 grup: 8 380 `praet` + `aglt`, 458 `praet` + `qub` + `aglt`
i 316 `praet` + `qub` w zdaniach poprawnych, a 4 w dokumentach z błędem.

Zdań (rekordów 00a) jest 48 283: najpierw te z `CCPL_rev_2.zip` (23 990),
potem z `ccpl-3.05.zip` (24 293). Wierszy tokenów jest 791 977, a form
(przed scaleniem) 801 593, w tym 725 z dokumentów z błędem. Zdanie bez tokenów
i bez innych komórek nie ma wiersza (3 takie zdania i 2 zdania z
samym pustym `chunk`, którego zapis nie zachowuje; zapis odmawia
`chunk` z tokenami). Bez kolumny `member` nie widać, z którego dokumentu i archiwum
pochodzi zdanie. 5 987 dokumentów występuje w obu archiwach i każde
zdanie takiego dokumentu jest w tabeli dwa razy.

**Dokumenty z błędem parsowania** (10 dokumentów, 725 form) nie mają
osobnego wiersza z błędem ani surowego XML-a: ich tokeny są wierszami
jak wszystkie. Każdy element `tok` jest wycinany z tekstu i parsowany
osobno (`tok` bez `</tok>` kończy się tam, gdzie zaczyna się następny
`tok` albo koniec zdania, i dostaje brakujący `</tok>`). Wiersz ma
`orth`, `lex.base`, `lex.ctag` i `ns` (znacznik `<ns/>` między tokenami
tego samego zdania). Token, którego nie da się sparsować, ma tylko
`orth` (wyciągnięty wzorcem i odkodowany) i puste listy analiz. Formy
czasowników są scalane tylko w zdaniach zamkniętych własnym `</sentence>`.
Odzyskano 725 form w 721 wierszach: 718 form ma analizy (714 wierszy,
w tym 4 scalone), 7 tylko `orth` (`M`, `t`, `CO`, `co`, `Things`, `l`,
`chamy`; w nich uszkodzony jest `base`, `ctag` lub tag `lex`).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `orth` | JSON, tekst lub `null` | Forma tokenu (element `orth`), np. `"Polecam"`. `null` w 10 tokenach, w których `orth` nie ma tekstu. |
| `lex.base` | JSON, tekst lub `[]` | Lemat jedynej analizy tokenu (`base` z elementu `lex`); pusta lista w 15 tokenach bez analizy. W `deferred/` pozostaje lista wszystkich lematów. |
| `lex.ctag` | JSON, tekst lub `[]` | Tag NKJP jedynej analizy (`ctag`), np. `subst:sg:nom:n`, `fin:sg:pri:imperf`. W `deferred/` pozostaje lista tagów w kolejności `lex.base`. Wszystkie analizy mają w źródle `disamb="1"`. |
| `ns` | JSON, wartość logiczna | `true`, gdy po tokenie stoi znacznik `ns` („bez spacji”), czyli następny token nie jest oddzielony spacją (150 756 tokenów). W 00a to była lista numerów tokenów; zapis odmawia znacznika przed pierwszym tokenem i znacznika powtórzonego. |
| `dataset` | tekst | `ccpl`. |

Wyłącznie w tabeli `deferred/ccpl/records.tsv` występują dodatkowo:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `segments.orth` | JSON, lista tekstów | Formy tokenów składowych scalonego czasownika. |
| `segments.lex.base` | JSON, lista list tekstów | Listy lematów poszczególnych tokenów składowych w kolejności `segments.orth`. |
| `segments.lex.ctag` | JSON, lista list tekstów | Listy tagów NKJP poszczególnych tokenów składowych w kolejności `segments.orth`. |
| `segments.ns` | JSON, lista wartości logicznych | Znaczniki braku spacji `ns` dla poszczególnych tokenów składowych w kolejności `segments.orth`. |

Tekst i przerwy wokół elementów (`text`, `tail` zdania, tokenów i ich
elementów, w całym zbiorze tylko białe znaki), nazwa tokenu `tok` oraz
atrybuty zdania poza `id` nie są zachowane. Zapis odmawia, gdyby w nich
było coś innego niż białe znaki, gdyby pod zdaniem pojawił się tag bez
kolumny, a w tokenie element poza układem `orth`, `lex`*, `ann`* (inna
kolejność, inny tag, `disamb` różne od `1`, atrybut `ann` poza `chan` i
`head`).

## Słowniki i sieci semantyczne

### obserwatorium_uw (`obserwatorium_uw/records.tsv`, `html_fields.tsv`, `tags_labels.tsv`, 2 903 wiersze)

Słownik neologizmów polskich Obserwatorium Językowego UW. Aktywne dane
(1 741 wierszy, po usunięciu 13 dokładnych duplikatów z 00a przy
zachowaniu obu różniących się rekordów hasła `szkiełkowiczka`) są
zapisane w trzech powiązanych tabelach:

- `obserwatorium_uw/records.tsv` (12 kolumn, 1 741 wierszy, 2,05 MiB) —
  tabela główna z polami tekstowymi (w tym zachowanymi podziałami wierszy
  `\n`), hasłem i znormalizowanymi etykietami; wszystkie kolumny mają
  wypełnienie powyżej 10% (472 wiersze bez znaczeń i 1 269 z jednym
  znaczeniem),
- `obserwatorium_uw/html_fields.tsv` (12 kolumn, 1 740 wierszy,
  3,32 MiB) — tabela towarzysząca (`companion_tables`) ze wszystkimi 10
  aktywnymi kolumnami `.html` (6 górnopoziomowych `fields.*.html` oraz
  4 znaczeniowe `senses.fields.*.html`), powiązana jednoznacznie z
  `records.tsv` przez `record_row` (z kontekstową kolumną `headword`) i
  strumieniowo łączona z powrotem w etapie 00c,
- `obserwatorium_uw/tags_labels.tsv` (2 kolumny: `label_id`, `label`,
  44 unikalne etykiety aktywne, 1,45 KiB) — słownik etykiet dla kolumny
  `tags.label` (`dictionary_columns`, `element_wise: true`); w
  `records.tsv` kolumna `tags.label` przechowuje uporządkowane listy
  identyfikatorów JSON (np. `[1,2,3]`), odtwarzane bezstratnie w 00c.

Pozostałe 1 149 wierszy trafia do
`deferred/obserwatorium_uw/records.tsv` (950 z powodu niepustych kolumn
z `dropped_sparse_columns`, w tym kolumn `senses.fields.*` wypełnionych w
<10%: `Informacja gramatyczna`, `Wymowa`, `Kolokacje`; 191 z powodu
wieloznaczeniowych `senses.*`; 8 z powodu braku wartości w wymaganych
kolumnach `headword` lub `tags.label`). Stała kolumna `dataset`
(`obserwatorium_uw`) jest usunięta z aktywnego TSV i zapisana raz w
`SUMMARY.yaml` (`constant_columns`) z bezstratnym odtwarzaniem w 00c.
Numer hasła (`id`), adres hasła (`url`) i adres pomocniczy
(`lookup_url`) nie są zachowane.

Pola redakcyjne hasła (`fields`) oraz pola rozpakowanego pojedynczego
znaczenia (`senses.fields`, `unwrapped_labelled` w `SUMMARY.yaml`) są
rozbite po etykietach na kolumny `<prefiks>.<etykieta>.text` (w
`records.tsv`) i `<prefiks>.<etykieta>.html` (w `html_fields.tsv`). Nie
ma kolumn `.text` jedenastu etykiet górnopoziomowych (`Hasło
opublikowane`, `Opracowanie hasła`, `Zgłoszenie hasła`, `Hasło
zgłoszone`, `Hasło zaktualizowane`, `Aktualizacja hasła`, `Wymowa`,
`Informacja o wartościowaniu`, `Informacja o typie kontaktu`,
`Kolokacje`, `Przykłady użycia`), a pierwszych sześciu z nich (pola
redakcyjne) nie ma też `.html`. Nie ma też `headword_source`. Zapis te
wartości przyjmuje, ale ich nie zapisuje. Etykieta występuje w haśle i w
znaczeniu co najwyżej raz, a zapis odmawia etykiety spoza listy.
Kolejność pól w haśle nie jest zachowana (w 00a miała 391 układów), co
zmienia w 106 hasłach kolejność `links` w etapie 00c (te same
powiązania).

| Kolumna (`records.tsv`) | Typ | Zawartość |
| --- | --- | --- |
| `fields.Odsyłacze.text` | JSON, tekst | Odsyłacze do innych haseł jako zwykły tekst (52,0% aktywnych); HTML w `html_fields.tsv`. |
| `fields.Informacje dodatkowe.text` | JSON, tekst | Dodatkowe informacje o haśle jako zwykły tekst (23,7%); HTML w `html_fields.tsv`. |
| `fields.Informacja o pochodzeniu jednostki.text` | JSON, tekst | Pochodzenie jednostki jako zwykły tekst (17,9%); HTML w `html_fields.tsv`. |
| `fields.Informacje pozajęzykowe.text` | JSON, tekst | Informacje pozajęzykowe o jednostce jako zwykły tekst (12,5%); HTML w `html_fields.tsv`. |
| `fields.Informacja o rodzimości/obcości jednostki.text` | JSON, tekst | Ocena rodzimości lub obcości jednostki jako zwykły tekst (12,6%); HTML w `html_fields.tsv`. |
| `fields.Informacja słowotwórcza.text` | JSON, tekst | Informacja o budowie słowotwórczej jako zwykły tekst (10,7%); HTML w `html_fields.tsv`. |
| `headword` | JSON, tekst | Hasło, np. `"smartfonistka"`; wymagane w tabeli aktywnej. |
| `senses.fields.Definicja.text` | JSON, tekst | Definicja jedynego znaczenia jako zwykły tekst (72,9%; puste dla 472 haseł bez znaczeń); HTML w `html_fields.tsv`. |
| `senses.fields.Przykłady użycia.text` | JSON, tekst | Przykłady użycia dla jedynego znaczenia (72,8%); HTML w `html_fields.tsv`. |
| `senses.fields.Odsyłacze.text` | JSON, tekst | Odsyłacze przypisane do jedynego znaczenia (28,1%); HTML w `html_fields.tsv`. |
| `senses.fields.Warianty.text` | JSON, tekst | Warianty przypisane do jedynego znaczenia (11,6%); HTML w `html_fields.tsv`. |
| `tags.label` | JSON, lista liczb całkowitych | Uporządkowana lista identyfikatorów `label_id` ze słownika `tags_labels.tsv` (44 aktywne etykiety); wymagana w tabeli aktywnej. |

Wyłącznie w tabeli `deferred/obserwatorium_uw/records.tsv` występują
dodatkowo: `dataset` (w tabeli aktywnej stałe w `constant_columns`),
`senses.fields.{label,text,html}` (w tabeli aktywnej rozpakowane i
rozbite po etykietach), `fields.Wymowa.html`, `fields.Warianty.{text,html}`,
`fields.Informacja o przyczynie umieszczenia jednostki w słowniku.{text,html}`,
`fields.Informacja gramatyczna.{text,html}`,
`fields.Informacja o wartościowaniu.html`,
`fields.Informacja o typie kontaktu.html`,
`fields.Informacja frazeologiczna.{text,html}`,
`fields.Informacja o wartości ekspresywnej jednostki.{text,html}`,
`fields.Kolokacje.html`, `fields.Przykłady użycia.html`,
`senses.fields.Informacja gramatyczna.{text,html}`,
`senses.fields.Wymowa.{text,html}`, `senses.fields.Kolokacje.{text,html}`
oraz `senses.tags.label`.

### plwordnet, tabela lexical_entries (`plwordnet/lexical_entries.tsv`, 196 528 wierszy)

Słowosieć 5.0 w formacie WN-LMF. Jeden wiersz to jedno hasło leksykalne.
Tabela ma 18 kolumn: kolumna `record` z 00a jest rozbita na kolumny
`record.klucz` (zasady jak w Kaikki: komórka to lista JSON, po
jednym elemencie na dziecko hasła, `null`, gdy dziecko nie ma danego
klucza). Dzieci hasła to `Lemma` i jedno lub więcej `Sense`; dzieci
`Sense` (relacje `SenseRelation` i przykłady `Example`) mają listę w
liście, więc kolumny `record.children.children.*` zawierają listę list:
pierwszy poziom to dziecko hasła, drugi to jego dziecko (`null` przy
dziecku bez dzieci, np. `Lemma`). Pominięte (przyjmowane, ale nie
zapisywane): znacznik, atrybuty (`id` jest w `id`), tekst i ogon samego
hasła, białe znaki w `text` i `tail` dzieci oraz atrybuty `Lemma`
(`writtenForm`, `partOfSpeech` są w `written_form` i `part_of_speech`).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexicon` | tekst | Zawsze `plwn`. |
| `position` | liczba całkowita | Numer porządkowy elementu w pliku XML (liczba). |
| `id` | tekst | Identyfikator hasła, np. `plwn-ent-1`. |
| `written_form` | tekst | Zapis lematu, np. `dedlajn`, `zdolność aportowa`. |
| `part_of_speech` | tekst | `n` (ok. 70%), `a`, `v`, `r`. |
| `record.children.tag` | JSON, lista tekstów | Znaczniki dzieci hasła: `Lemma`, `Sense`. Przykład: `["Lemma","Sense"]`. |
| `record.children.attributes.id` | JSON, lista (tekst lub `null`) | Identyfikator znaczenia (jednostki leksykalnej), np. `plwn-unt-f2642d44-aac4-11ed-aae5-0242ac130002`; `null` przy `Lemma`. |
| `record.children.attributes.synset` | JSON, lista (tekst lub `null`) | Identyfikator synsetu znaczenia, np. `plwn-syn-01511d72-aac5-11ed-aae5-0242ac130002`. |
| `record.children.children.tag` | JSON, lista (lista tekstów lub `null`) | Znaczniki dzieci znaczenia: `SenseRelation`, `Example`. Przykład: `[null,["SenseRelation","Example"]]`. |
| `record.children.children.attributes.target` | JSON, lista (lista tekstów lub `null`) | Cel relacji między znaczeniami (identyfikator znaczenia); `null` przy przykładzie. |
| `record.children.children.attributes.relType` | JSON, lista (lista tekstów lub `null`) | Rodzaj relacji, np. `diminutive`, `augmentative`, `feminine`, `simple_aspect_pi`, `derivation`, `other`. |
| `record.children.children.attributes.note` | JSON, lista (lista tekstów lub `null`) | Uwaga przy relacji (rzadko). |
| `record.children.children.attributes.{https://globalwordnet.github.io/schemas/dc/}description` | JSON, lista (lista tekstów lub `null`) | Opis podtypu relacji, np. `fuzzynimia`. |
| `record.children.children.attributes.{https://globalwordnet.github.io/schemas/dc/}identifier` | JSON, lista (lista tekstów lub `null`) | Identyfikator wpisu relacji (rzadko). |
| `record.children.children.attributes.{https://globalwordnet.github.io/schemas/dc/}relation` | JSON, lista (lista tekstów lub `null`) | Relacja pokrewna wpisu (rzadko). |
| `record.children.children.attributes.{https://globalwordnet.github.io/schemas/dc/}type` | JSON, lista (lista tekstów lub `null`) | Typ relacji w słowniku Słowosieci, np. `plwn:19`. |
| `record.children.children.text` | JSON, lista (lista tekstów lub `null`) | Tekst przykładu użycia (`Example`); `null` przy relacji. |
| `dataset` | tekst | `plwordnet`. |

### plwordnet, tabela synsets (`plwordnet/synsets.tsv`, 231 449 wierszy)

Tabela ma 15 kolumn; `record` jest rozbity jak wyżej. Pominięte: znacznik,
tekst i ogon synsetu, atrybut `id` (jest w `id`) oraz białe znaki.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexicon` | tekst | Zawsze `plwn`. |
| `position` | liczba całkowita | Numer porządkowy elementu w pliku XML (liczba), liczony dalej po hasłach, np. 196529. |
| `id` | tekst | Identyfikator synsetu, np. `plwn-syn-f412a38f-aac4-11ed-aae5-0242ac130002`. |
| `record.attributes.ili` | JSON, tekst | Identyfikator międzyjęzykowy (ILI), np. `i40881`. Pusty tekst `""` w 81% wierszy. |
| `record.attributes.partOfSpeech` | JSON, tekst | Część mowy synsetu: `n`, `a`, `v`, `r`. |
| `record.children.tag` | JSON, lista tekstów | Znaczniki dzieci: `Definition`, `Example`, `SynsetRelation`. Pusta komórka (3 601 synsetów) przy braku dzieci. |
| `record.children.text` | JSON, lista (tekst lub `null`) | Tekst definicji lub przykładu; `null` przy relacji. |
| `record.children.attributes.target` | JSON, lista (tekst lub `null`) | Cel relacji między synsetami (identyfikator synsetu). |
| `record.children.attributes.relType` | JSON, lista (tekst lub `null`) | Rodzaj relacji: `hypernym`, `hyponym`, `attribute`, `also` i inne. |
| `record.children.attributes.note` | JSON, lista (tekst lub `null`) | Uwaga przy relacji (413 relacji). |
| `record.children.attributes.{https://globalwordnet.github.io/schemas/dc/}description` | JSON, lista (tekst lub `null`) | Opis podtypu relacji (15 564 relacji). |
| `record.children.attributes.{https://globalwordnet.github.io/schemas/dc/}identifier` | JSON, lista (tekst lub `null`) | Identyfikator wpisu relacji (2 487 relacji). |
| `record.children.attributes.{https://globalwordnet.github.io/schemas/dc/}relation` | JSON, lista (tekst lub `null`) | Relacja pokrewna wpisu (413 relacji). |
| `record.children.attributes.{https://globalwordnet.github.io/schemas/dc/}type` | JSON, lista (tekst lub `null`) | Typ relacji w słowniku Słowosieci (15 564 relacji). |
| `dataset` | tekst | `plwordnet`. |

Klucze `{https://globalwordnet.github.io/schemas/dc/}…` są w nazwach
kolumn w całości, razem z przestrzenią nazw i kropkami.

## Słowniki Wikisłownika (Kaikki)

Kaikki to wyciągi z Wikisłownika (Wiktextract). Jeden wiersz to jedno
hasło w jednej części mowy. Wszystkie kolumny z wyjątkiem
`dataset` to JSON. Klucz, którego rekord nie miał, daje pustą komórkę.
Odsetki pustych komórek są z próbki co n-tego wiersza.

### kaikki_plwiktionary (`kaikki_plwiktionary/records.tsv`, `forms_tags_schemas.tsv`, 126 815 wierszy)

Aktywna tabela główna `kaikki_plwiktionary/records.tsv` ma 17 kolumn i
88 989 jednoznaczeniowych wierszy (52,9 MiB), a towarzyszący jej słownik
`kaikki_plwiktionary/forms_tags_schemas.tsv` ma 2 kolumny (`schema_id`,
`forms.tags`) i 485 unikalnych schematów fleksyjnych (677 KiB).
Pozostałe 37 826 wierszy trafia do
`deferred/kaikki_plwiktionary/records.tsv` (28 817 z powodu list
wieloelementowych w `etymology_texts` lub wieloznaczeniowych `senses.*`,
7 621 z powodu niepustych kolumn z `dropped_sparse_columns`, 1 358 z
powodu wartości innej niż stała w `categories.*` oraz 30 z powodu braku
wartości w wymaganej kolumnie `pos_title`).

Redundantne kolumny usunięte z aktywnego TSV i odtwarzane bezstratnie w
etapie 00c na podstawie `SUMMARY.yaml`:

- `categories.name` (`["Polski (indeks)"]`), `categories.kind`
  (`["other"]`), `categories.source` (`["w"]`), `categories.orig`
  (`["polski (indeks)"]`) oraz `dataset` (`kaikki_plwiktionary`) —
  zapisane raz w `constant_columns`;
- `pos` — odtwarzane jednoznacznie z `pos_title` (40 par w
  `mapped_columns`);
- `senses.categories.kind` (`"other"`) i `senses.categories.source`
  (`"w"`) — odtwarzane ze struktury zagnieżdżonych list i wartości
  `null` kolumny `senses.categories.name` (`shape_constant_columns`).

Dodatkowe oczyszczanie aktywnej tabeli `kaikki_plwiktionary/records.tsv`:

- pierwszy poziom wszystkich aktywnych kolumn `senses.*`
  (`senses.glosses`, `senses.sense_index`, `senses.id`, `senses.topics`,
  `senses.tags`, `senses.categories.name`) jest rozpakowany (24 844
  wiersze wieloznaczeniowe trafiają do `deferred/` z pełną oryginalną
  strukturą), a `senses.glosses` jest rozpakowane dwupoziomowo do
  wartości skalarnej (`unwrapped_list_depths: {senses.glosses: 2}`);
- z aktywnej kolumny `senses.categories.name` usuwane są dwie techniczne
  kategorie Wikisłownika (`Cudzysłowy w parametrze „hasło”`, `Zerwane
  miękkie przekierowania`; wykaz w `filtered_values`), z zachowaniem
  pozostałych kategorii językowych i leksykalnych oraz oryginału w
  `deferred/`;
- dokładne duplikaty całych elementów list `forms.*` (24 115 elementów w
  2 409 aktywnych wierszach) i `related.*` (366 elementów w 265
  aktywnych wierszach) są usuwane z zachowaniem kolejności pierwszych
  wystąpień i pełnej synchronizacji kolumn (`deduplicated_lists`);
- jednolite niepuste listy `forms.sense_index` (62 864 z jedną wartością
  i 50 z samym `null`) są upraszczane do pojedynczej wartości
  (`collapsed_uniform_lists`), natomiast 2 przypadki mieszane zachowują
  pełną listę (etap 00c rozwija je bezstratnie z długości `forms.form`);
- powtarzalne listy `forms.tags` są zastępowane deterministycznymi
  identyfikatorami `schema_id` (`1`–`485`) ze słownika
  `kaikki_plwiktionary/forms_tags_schemas.tsv` (`dictionary_columns`),
  skąd etap 00c odtwarza oryginalne listy bezstratnie.

Kolumny `lang` (zawsze `język polski`), `lang_code` (zawsze `pl`),
`proverbs`, `translations`, `holonyms`, `meronyms`, `hyphenations`,
`sounds`, `antonyms`, `hypernyms`, `hyponyms` i `synonyms` nie są
zachowane. Dwie ostatnie grupy (cztery listy relacji) usunięto na wyraźną
prośbę, więc etap 00c nie dostaje już z nich słów ani powiązań. Z kluczy
pozostałych list zostają te, które czyta etap 00c: z `related` wszystkie
poza `translation` i `topics`, z `senses` wszystkie poza `examples`,
`notes` i `attestations` (od 2026-12-20 są też `id` i `topics`), a
`categories` w aktywnych wierszach ma stałe `name`, `kind`, `source` i
`orig` (zapisane w `constant_columns`; `parents` tylko w `deferred/`). Pominięte klucze zapis przyjmuje, ale ich nie zapisuje.
Każda z kolumn z listą obiektów (`categories`, `forms`, `related`,
`senses`) jest rozbita na kolumny `kolumna.klucz`, a komórka to lista JSON
wartości danego klucza, po jednej na obiekt, w tej samej kolejności
(`null`, gdy obiekt nie ma klucza; pusta komórka, gdy hasło nie miało
kolumny; `[]` przy pustej liście). Zasady są takie same jak w
`kaikki_enwiktionary`.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `etymology_links` | JSON, lista list tekstów | Odnośniki z etymologii: para tekst i cel, np. `["czytać","czytać#czytać (język polski)"]`. |
| `etymology_texts` | JSON, tekst | Rozpakowany pojedynczy fragment etymologii, np. `"prasł. *čitati < prasł. *čisti"` (wieloelementowe trafiają do `deferred/`). |
| `forms.form` | JSON, lista tekstów | Zdeduplikowana forma odmieniona hasła (zapis wyrazu), np. `"czytam"`; dla czasowników także złożone `"będę trącić"`. |
| `forms.tags` | liczba całkowita (`schema_id`) | Identyfikator schematu tagów fleksyjnych ze słownika `forms_tags_schemas.tsv` (`1`–`485`) albo puste pole przy braku form. |
| `forms.sense_index` | JSON, tekst / `null` / lista | Uproszczony numer znaczenia dla jednolitych form (np. `"1.1"` lub `null`) albo pełna lista JSON w przypadkach mieszanych. |
| `pos_title` | JSON, tekst | Część mowy po polsku jak na stronie (np. `"rzeczownik"`, `"przymiotnik"`, `"czasownik"`); wymagana w tabeli aktywnej, wyznacza jednoznacznie `pos` (`mapped_columns`). |
| `related.word` | JSON, lista tekstów | Zdeduplikowane hasło wyrazu pokrewnego, po jednym na element listy. |
| `related.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia hasła, którego dotyczy wyraz pokrewny, np. `"1.1"`. |
| `related.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu pokrewnego: część mowy, rodzaj lub cecha stylistyczna, np. `["noun", "neuter"]`. |
| `senses.glosses` | JSON, tekst | Rozpakowana dwupoziomowo pojedyncza definicja znaczenia, np. `"wypowiadać na głos zapisane słowa"`. |
| `senses.sense_index` | JSON, tekst | Rozpakowany numer znaczenia, np. `"1.1"`. |
| `senses.id`, `senses.topics` | JSON, tekst / lista lub `null` | Rozpakowane identyfikatory i tematy jedynego znaczenia. |
| `senses.tags` | JSON, lista tekstów lub `null` | Rozpakowane cechy znaczenia po angielsku, np. `["offensive", "slang"]`. |
| `senses.categories.name` | JSON, lista tekstów lub `null` | Rozpakowane nazwy kategorii znaczenia po odfiltrowaniu kategorii technicznych (`kind` i `source` odtwarzane z `shape_constant_columns`). |
| `tags` | JSON, lista tekstów | Cechy hasła po angielsku: rodzaj, aspekt, przechodniość itp. |
| `word` | JSON, tekst | Hasło. |

Wyłącznie w tabeli `deferred/kaikki_plwiktionary/records.tsv` występują
dodatkowo: `categories.name`, `categories.kind`, `categories.source`,
`categories.orig`, `dataset` (w tabeli aktywnej stałe w
`constant_columns`), `pos` (odtwarzane w `mapped_columns`),
`senses.categories.kind` i `senses.categories.source` (odtwarzane w
`shape_constant_columns`), `categories.parents`, `forms.raw_tags`,
`raw_tags`, `related.raw_tags`, `senses.raw_tags`, `senses.form_of.word`,
`senses.categories.parents` i `senses.categories.orig`.

### kaikki_enwiktionary (200 176 wierszy źródłowych)

Polskie hasła angielskiego Wikisłownika. Aktywne rekordy są podzielone
na trzy tabele główne:

- `records.tsv` (9 kolumn, 1 808 wierszy): lematy i wpisy z etymologią,
  listami form lub szablonem odmiany. Kolumny: `forms.form`,
  `forms.tags`, `head_templates.name`, `head_templates.args.1`, `pos`,
  `senses.tags`, `senses.id.hash`, `senses.form_of.word`, `word`.
- `inflected_forms.tsv` (5 kolumn, 47 537 wierszy): wpisy z niepustym
  `senses.form_of.word` i bez pól lematowych, także te, których jedyne
  formy to warianty (tag `alternative`, bez `forms.source`).
- `declinable_forms.tsv` (4 kolumny, 1 647 wierszy): formy
  przymiotników, które same się odmieniają. `forms.form`, `forms.tags`
  i `pos` wynikają z `word` i `senses.tags`.

Wiersze tabel pomocniczych są związane z tabelą główną numerem wiersza
(`record_row` lub `inflected_row`). Tabele w `kaikki_enwiktionary/`:

- `forms_tags_schemas.tsv`, `records_tags_schemas.tsv`,
  `inflected_forms_tags_schemas.tsv`, `declinable_forms_tags_schemas.tsv`
  to słowniki schematów list tagów.
- `records_categories.tsv`, `inflected_forms_categories.tsv`,
  `declinable_forms_categories.tsv` przechowują zachowane kategorie.
- `inflected_forms_alternatives.tsv` (261 wierszy) i
  `declinable_forms_alternatives.tsv` (40 wierszy) to warianty form
  (`form`, `tags`), których nie wyznacza żadna reguła.
- `records_head_args2_exceptions.tsv` (3 wiersze),
  `inflected_forms_head_args2_exceptions.tsv` (255) i
  `declinable_forms_head_args2_exceptions.tsv` (8) to wyjątki od reguł
  `head_templates.args.2`.
- `records_inflection_template_exceptions.tsv` (7 wierszy) to wyjątki od
  reguły `inflection_templates.name`.
- `etymology_templates.tsv` (332 wiersze): `record_row`,
  `template_index`, `name`, `args.1`–`args.3` szablonów, których nie
  wyznacza tabela węzłów. Komórka pusta oznacza brak kolumny `args.*`
  w rekordzie, a `null` brak argumentu w tym szablonie.
- `etymology_nodes.tsv` (501 węzłów): `record_row`, `template_name`,
  `node_id`, `parent_node_id`, `relation`, `lang`, `term`. Stałe
  `template_index`, `arg_index` i `uncertain` są w `SUMMARY.yaml`.
- `etymology_links.tsv` (2 507 wierszy): `record_row`, `link_index`,
  `display`, `target_page`, `lang`, `sense`.
- `form_table_headers.tsv` zapisuje nagłówki niestandardowe i ich
  pozycje; standardowa para nagłówków jest odtwarzana z metadanych
  i nazwy szablonu odmiany.

Reguły odtwarzania (parametry w `SUMMARY.yaml`):

- `senses.tags` w `records.tsv` nie zawiera tagów wynikających z
  `head_templates.args.1` (`f`, `n`, `m-in`, `m-pr`, `m-anml`, `impf`,
  `pf`, `-`; klucz `head_arg_tags`).
- `head_templates.args.2` jest puste, gdy nazwa szablonu to nie `head`;
  dla form wynika z `pos` i `senses.tags`, a dla lematów z `pos`
  (klucz `derived_head_templates`).
- `inflection_templates.name` to `pl-decl-noun-<args.1>`, gdy któraś
  forma bez tagu `alternative` ma tag `nominative`
  (klucz `derived_inflection_template`).
- Szablon `ety`/`etymon` o indeksie 0 i `args.1` = `pl` odtwarzany jest
  z `etymology_nodes.tsv` (klucz `etymology_templates_file`).
- `lang` i `sense` linku to części kotwicy rozdzielone pierwszym `:_`,
  ze spacjami zamiast `_`. Bez kotwicy `lang` pochodzi ze strony
  `Reconstruction:<język>/…`; taka strona z pustym `sense` nie miała
  kotwicy. Puste `target_page` to `display`, a dla `display` z `*`
  strona `Reconstruction:<lang>/<display bez *>`.

Pozostałe metadane (`derived_head_templates`, `constant_columns`,
słowniki) pozwalają etapowi 00c odtworzyć pełne aktywne rekordy.

Z aktywnej etymologii usuwane są identyczne szablony oraz pary
tekst–cel w `etymology_links`, z zachowaniem pierwszego wystąpienia.
Filtrowane są pomocnicze szablony `m-g`, `lit`, `yesno`, `ref`,
`mdash` i `etydate`. Argumenty są oczyszczane z HTML i przypisów,
a język, termin, identyfikatory i relacje zagnieżdżone zachowywane
w tabeli węzłów. Różne drzewa etymologiczne pozostają odrębnymi
szablonami. Przypadki nieinterpretowalne trafiają do `deferred/`.

Kategorie administracyjne są usuwane według nazw i wzorców
`filtered_values` oraz `filtered_value_patterns`, w tym
`Pages with N entries`, `Pages with etymology trees` i
`Pages using catfix`. Kategorie językowe pozostają aktywne.

Pozostałe 149 184 rekordy trafiają do
`deferred/kaikki_enwiktionary/records.tsv`:

| `defer_reason` | Wiersze |
| --- | --- |
| `sparse_column` | 111 029 |
| `multi_element_list` | 36 394 |
| `missing_required_column` | 1 626 |
| `etymology_node_modifier` | 32 |
| `self_referential_form_of` | 26 |
| `form_without_lemma` | 21 |
| `incomplete_etymology` | 21 |
| `malformed_conjugation` | 20 |
| `deferred_split_column` | 6 |
| `malformed_head_arg` | 4 |
| `deferred_split_value` | 2 |
| `inconsistent_degree` | 2 |
| `inconsistent_head_tags` | 1 |

Powód `paradigm_mismatch` (formy `declinable_forms` niezgodne
z paradygmatem) nie dotyczy dziś żadnego wiersza. Ponadto
`deferred/kaikki_enwiktionary/etymology_links.tsv` zawiera 15 linków
bez języka (`link_without_language`; wiersz rekordu zostaje aktywny),
a `declinable_forms_forms.tsv` 16 470 błędnie zinterpretowanych form.

Pomiar z 2026-12-24 (przed i po oczyszczeniu tabel):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 2 131 → 1 808 | 16 → 9 | 335 071 → 229 994 |
| `inflected_forms.tsv` | 47 281 → 47 537 | 5 → 5 | 2 134 211 → 2 145 215 |
| `declinable_forms.tsv` | 1 649 → 1 647 | 7 → 4 | 622 956 → 63 581 |
| `etymology_nodes.tsv` | 540 → 501 | 9 → 7 | 24 594 → 18 961 |
| `etymology_links.tsv` | 2 608 → 2 507 | 5 → 6 | 118 840 → 90 683 |
| Łącznie aktywne (z pomocniczymi) | 57 358 → 57 610 | | 3 368 791 → 2 664 546 |

Wiersze w `deferred/kaikki_enwiktionary/records.tsv` zachowują
oryginalne kolumny przed rozpakowaniem list i obiektów oraz oryginalne
nazwy kategorii (w tym `categories.name`, `derived.*`, `related.*`,
`head_templates.args`, `inflection_templates.args`, wszystkie klucze
`etymology_templates.args.*` i odkładane kolumny `senses.*`). W aktywnej tabeli zostają m.in. `etymology_templates.args` (`1`–`3`),
`head_templates.args.1` i `head_templates.args.2` (dla
`inflection_templates.args` aktywna lista kluczy jest pusta, a wiersze z
pustym `{}` odtwarzają obiekt bezstratnie), zaś pozostałe odkładane
kolumny występują wyłącznie w `deferred/`. Aktywna tabela nie zawiera
żadnej kolumny z obiektami JSON.

Nie są zachowane: `lang` (zawsze `Polish`), `lang_code` (zawsze `pl`),
`wikipedia`, `meronyms`, `coordinate_terms`, `descendants`,
`hyphenation`, `hyphenations`, `info_templates`, `sounds`,
`etymology_number`, `etymology_text`, `etymology_templates.args.{text,tree}`,
`senses.glosses`, `original_title` i `source`, a
także listy relacji `antonyms`, `hypernyms`, `hyponyms` i `synonyms` i
ich odpowiedniki w znaczeniach (`senses.synonyms`, `senses.antonyms`,
`senses.hypernyms`, `senses.hyponyms`). Te osiem kolumn usunięto na
wyraźną prośbę, choć czytał je etap 00c, który nie dostaje już z nich
relacji znaczeniowych ani słów. Od 2026-12-20 wracają klucze, które czyta etap 00c: `etymology_links`,
`derived.sense`, `related.sense` oraz `senses.id`, `senses.senseid`,
`senses.qualifier` i `senses.topics`. Z `derived` i `related` zostają
`word`, `tags` i `sense`, z `categories` samo `name`, a z `forms` pola `form`, `source`,
`tags` i `raw_tags`. Nie ma też `expansion` w `etymology_templates` i
`head_templates` oraz większości kluczy `senses`. Zapis te klucze
przyjmuje, ale ich nie zapisuje.

Poniższe kolumny opisują rekord odtworzony przez odczyt; nie wszystkie
są zapisane w `records.tsv` (zob. reguły wyżej).

**Kolumny `kolumna.klucz`.** Komórka to lista JSON wartości jednego
klucza, po jednej na każdy obiekt listy z 00a, w tej samej kolejności
(`null`, gdy obiekt nie ma tego klucza). Na przykład z

```text
"forms": [{"form": "kota", "tags": ["genitive"], "source": "declension"},
          {"form": "kot"}]
```

powstaje `forms.form` = `["kota","kot"]`, `forms.source` =
`["declension",null]` i `forms.tags` = `[["genitive"],null]`. Komórka
jest pusta, gdy hasło nie miało całej kolumny, a `[]`, gdy miało pustą
listę. Wartości zagnieżdżone (listy, obiekty) zostają JSON-em w liście.
Kolejność kluczy wewnątrz obiektu nie jest zachowana, a zapis odmawia,
gdyby obiekt miał klucz bez kolumny lub jawną wartość `null`.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `etymology_links` | JSON, lista list tekstów | Odnośniki z etymologii (pary tekst i cel). |
| `etymology_templates.name` | JSON, lista tekstów | Nazwa szablonu etymologii, np. `ety`, `yesno`, `m-g`. Ma je każdy z 202 890 obiektów. Komórka pusta (brak listy) w ok. 55% wierszy. Przykład elementu: `"ety"`. |
| `etymology_templates.args.*` | JSON, lista (tekst lub `null`) | 3 aktywne klucze argumentów szablonów etymologii (`1`–`3`); pozostałe 112 kluczy tylko w `deferred/`. |
| `forms.form` | JSON, lista tekstów | Forma hasła; wiersze techniczne mają w tym miejscu `no-table-tags` lub nazwę szablonu odmiany (np. `pl-decl-noun-f`). Ma je każdy z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `"no-table-tags"`. |
| `forms.source` | JSON, lista (tekst lub `null`) | Skąd pochodzi forma: `declension` (odmiana rzeczownika), `conjugation` (koniugacja) lub `inflection`. Ma je 2 618 374 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `"declension"`. |
| `forms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy gramatyczne formy po angielsku, np. `genitive`, `singular`; techniczne wiersze mają `table-tags` lub `inflection-template`. Ma je 2 684 323 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `["table-tags"]`. |
| `head_templates.name` | JSON, tekst | Rozpakowana nazwa pojedynczego szablonu nagłówka hasła, np. `"pl-noun"` (wiersze z wieloma szablonami trafiają do `deferred/`). |
| `head_templates.args.1`, `head_templates.args.2` | JSON, tekst | Dwa aktywne klucze argumentów pojedynczego szablonu nagłówka; pozostałe 53 klucze odkładają wiersz do `deferred/`. |
| `inflection_templates.name` | JSON, tekst | Rozpakowana nazwa pojedynczego szablonu odmiany, np. `"pl-decl-noun-m-in"` (pusta komórka przy braku szablonu; wielokrotne szablony i szablony z niepustym `args` trafiają do `deferred/`). |
| `pos` | JSON, tekst | Część mowy: `noun`, `verb`, `name`, `adj` i inne (ok. 20 wartości). |
| `senses.tags` | JSON, lista tekstów | Rozpakowana lista cech jedynego znaczenia po angielsku, np. `["inanimate", "masculine"]`. |
| `senses.id` | JSON, tekst lub `null` | Identyfikator jedynego znaczenia; w tabelach zapisany jest tylko `senses.id.hash`, resztę wyznaczają `word` i `pos`. |
| `senses.categories.name` | JSON, lista tekstów lub `null` | Rozpakowane nazwy merytorycznych kategorii jedynego znaczenia po usunięciu trzech technicznych kategorii administracyjnych Wikisłownika (`kind`, `source`, `_dis` są pomijane, a `parents`, `orig` i `langcode` tylko w `deferred/`). |
| `senses.form_of.word` | JSON, lista tekstów lub `null` | Rozpakowane hasła bazowe w odesłaniach jedynego znaczenia (`senses.form_of.extra` tylko w `deferred/`). |
| `word` | JSON, tekst | Hasło. |
| `dataset` | tekst | `kaikki_enwiktionary`. |

Wyłącznie w tabeli `deferred/kaikki_enwiktionary/records.tsv` występują
dodatkowo: `categories.name`, `derived.*`, `related.*`, 112 kluczy
`etymology_templates.args.*` (poza `1`–`3`, `text`, `tree`),
`forms.raw_tags`, oryginalne `head_templates.args` (w tym 53 odkładane
klucze poza `1` i `2`), oryginalne `inflection_templates.args`
(wszystkie 70 kluczy) oraz `senses.derived.*`,
`senses.categories.parents`, `senses.categories.orig`,
`senses.categories.langcode`, `senses.topics`, `senses.qualifier`,
`senses.related.*`, `senses.form_of.extra`, `senses.alt_of.*`,
`senses.raw_tags` i `senses.senseid`.
