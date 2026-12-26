# Etap 00b: co zawiera każda kolumna

Opis tabel w `data/stages/00b_source_words/` według stanu z 2026-12-26 (13
źródeł). Etap 00b przepisuje tabele z 00a i usuwa z nich to, co odczyt
potrafi odtworzyć. Etap 00c, który z tych tabel buduje `entries.parquet`,
jest na gałęzi `stage/00c_normalized_sources`. Rekordy i elementy zepsute
albo niepasujące do układu tabeli aktywnej trafiają bez zmian do
`deferred/`, z podanym powodem.

- Tylko `morphynet` ma te same kolumny i wiersze co w 00a. W pozostałych
  tabelach część kolumn pominięto, rozbito na osobne kolumny albo
  przeniesiono do tabel pomocniczych.
- Parametry odtwarzania (stałe, słowniki, reguły) są w `SUMMARY.yaml` przy
  tabeli i tylko stamtąd bierze je odczyt.
- Kolumny pominięte bez śladu są wymienione w opisach źródeł. Ich wartości
  zostają w 00a.

Wartości kolumn pochodzą z oryginalnych źródeł, a liczby i odsetki z pomiaru
na danych (dla dużych tabel z próbki co n-tego wiersza, oznaczone „ok.”).

## Wspólne zasady

- **Numer rekordu.** Tabele nie mają kolumny z numerem rekordu 00a. Wiersze
  zachowują kolejność z 00a, ale numer wiersza jest numerem rekordu tylko
  tam, gdzie żaden rekord nie został odłożony, usunięty ani przeniesiony do
  innej tabeli (`morphynet`, `polish_wfn`).
- **Odwołania do wierszy.** Kolumny `record_row`, `inflected_row` i inne
  `*_row` w tabelach pomocniczych to numery wierszy tabeli głównej, liczone
  od 1 bez nagłówka. W publicznych próbkach taki numer wskazuje wiersz
  pełnej tabeli, a nie próbki.
- **Wiersze tokenów (`ccpl`, `nkjp1m`).** Wiersz to token, a nie rekord 00a.
  Tokeny stoją w kolejności źródła. Żadna z dwóch tabel aktywnych nie ma
  granic zdań ani numerów zdań: odczyt podaje wiersze wprost, bez składania
  ich w zdanie (`SUMMARY.yaml` ma klucz `token_rows` z `numbered: false`),
  a numerem rekordu jest numer wiersza.
- **Jedna tabela z kilku plików.** Źródło, którego pliki mają te same
  kolumny (CCPL: dwa archiwa), ma jedną tabelę z wierszami plik po pliku.
- **`dataset`** (identyfikator źródła) jest kolumną tylko w `ccpl`,
  `morphynet` i `polish_wfn`. W pozostałych źródłach tę stałą podaje
  `constant_columns` w `SUMMARY.yaml`.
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
- **Pusta komórka** w kolumnie JSON oznacza, że rekord w 00a nie miał tego
  klucza, a `null` to zapisana wartość `null`. W kolumnach tekstowych to
  pusty tekst albo brak wartości. Gdzie pusta komórka znaczy co innego (np.
  wartość domyślną), mówi o tym opis kolumny.
- **Typ liczb.** TSV nie ma typów: liczba z 00a (np. `position` w
  plWordNet, `node_id` w polish_wfn) jest w komórce cyframi. Typ *liczba
  całkowita* w tabelach znaczy, że wszystkie niepuste komórki kolumny są
  takimi liczbami (sprawdzone na danych).
- **Próbki** `sample_<tabela>.tsv` mają dodatkową ostatnią kolumnę
  `sources` z identyfikatorem źródła. Dla źródeł bez publicznej licencji
  pliki próbek są puste.
- **Układ plików.** Źródło z jednym plikiem ma `<źródło>/<tabela>.tsv`
  (np. `sgjp/records.tsv`). `plwordnet` ma osiem tabel i tabelę wyjątków,
  a `ccpl` jedną wspólną dla obu archiwów.
- **Listy jednoelementowe.** Kolumny, w których listy wieloelementowe są
  bardzo rzadkie, a w Kaikki także kolumny znaczeń, mają w tabeli aktywnej
  usuniętą zewnętrzną listę (`unwrapped_lists`, dla dwóch poziomów
  `unwrapped_list_depths`), a pojedyncze obiekty JSON są rozbite na kolumny
  kluczy (`unwrapped_objects`). Odczyt odtwarza listy i obiekty.
- **`deferred/<źródło>/<tabela>.tsv`** zawiera odłożone rekordy
  z oryginalnymi kolumnami (sprzed rozpakowania) oraz `defer_reason`
  i `defer_columns`. Powody wspólne dla wielu źródeł:
  `multi_element_list` (lista wieloelementowa w kolumnie z
  `unwrapped_lists`), `sparse_column` (wartość w kolumnie pustej w ponad 99%
  wierszy, usuniętej z tabeli aktywnej, `dropped_sparse_columns`),
  `missing_required_column` (brak wartości w `required_columns`)
  i `non_constant_column` (wartość inna niż stała z `constant_columns`).
  Gdy zepsuty jest tylko element (forma, link, relacja), do osobnej tabeli
  w `deferred/` trafia sam element, a rekord zostaje aktywny.
- **Listy warunków użytkownika** (`listed_deferral.py`, `LISTED_CONDITIONS`
  w modułach źródeł `plwordnet`, `sgjp`, `polimorf`,
  `unisegments_metamorphosis` i obu `wiktionary_*`). Cały rekord spełniający
  choć jeden warunek trafia do `deferred/`, także gdy jego dane są poprawne.
  Warunki dotyczą wartości, które zapisałaby tabela aktywna. Powtórzenie
  liczy się w jednej kolumnie jednej tabeli, puste komórki go nie tworzą,
  a odkładane są wszystkie wystąpienia. Powodem jest dotychczasowy powód,
  a gdy go nie ma, pierwszy spełniony warunek. Kolumny, w których po
  odłożeniu zostaje jedna wartość, są pominięte (`dropped_columns`
  w `SUMMARY.yaml`); inna wartość przerywa zapis.
- Odczyt tabel nie sięga do `deferred/`.

Źródła wyłączone z linii głównej są na gałęziach `source/<id>` i nie mają tu
tabel.

## Słowniki fleksyjne

### sgjp (`sgjp/records.tsv`, 3 901 929 wierszy, i 3 tabele pomocnicze)

Słownik gramatyczny języka polskiego: jedna forma wyrazu na wiersz. Tabela
nie ma wierszy, które wynikają z innych (niżej). Odczyt odtwarza
z niej 5 228 113 z 7 458 563 wierszy 00a, a pozostałe 2 230 450 są
w `deferred/sgjp/records.tsv`.

Leksem odchodzi ze wszystkimi formami, także tymi, których tabela nie
zapisuje (`:neg`, formy osobowe):

| `defer_reason` | Warunek w `lexemes.tsv` | Leksemów | Wierszy 00a |
| --- | --- | ---: | ---: |
| `lemma_with_homonym` | niepusty `homonym` | 78 313 | 675 514 |
| `lexeme_with_name_category` | niepusta `name_category` | 129 424 | 560 497 |
| `lexeme_with_qualifier` | niepusty `qualifier` | 52 037 | 994 439 |

Leksem może spełniać kilka warunków; wiersze liczy pierwszy z nich.
`name_category` jest oceniana tak, jak stałaby w tabeli: pusta przy
`subst` i `depr` to `nazwa_pospolita` i leksem zostaje, a `-` go odkłada.
Lista użytkownika odkłada też wiersze z pustym `tag`; w danych ich nie ma,
więc nie ma takiej reguły.

`records.tsv`:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Forma wyrazu, np. `Anatolkom`, `Jaworach`. |
| `lexeme_row` | liczba całkowita | Numer wiersza w `lexemes.tsv`. |
| `tag` | liczba całkowita | `tag_id` z `tags_schemas.tsv`. |

`lexemes.tsv` (229 318 wierszy; klucz `shared_cells` w `SUMMARY.yaml`):

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lemma` | tekst | Lemat, np. `Saudyjczyk`. |

Kolumny `homonym`, `name_category` i `qualifier` są pominięte, bo po
odłożeniu zawsze byłyby puste. Kluczem jest cała czwórka. Tabela nie ma
kolumny z numerem: leksem to numer jej wiersza, liczony od 1 bez nagłówka.

`tags_schemas.tsv` (437 tagów): `tag_id` i `tag`, zwykły tekst, np.
`subst:pl:dat:m1`. Nie ma w niej tagów, które mają tylko wiersze pominięte.

`derived_rows_exceptions.tsv` (68 wierszy): `record_row` (numer wiersza
podstawowego w `records.tsv`) i `tag` formy, której źródło nie ma, choć
tworzy ją reguła.

Co odtwarza odczyt, według reguł z `SUMMARY.yaml`:

- `dataset` (`constant_columns`) ma zawsze wartość `sgjp`.
- `name_category` (`conditional_defaults`): przy tagach `subst` i `depr`
  to `nazwa_pospolita`, a przy innych brak kategorii. `homonym`
  i `qualifier` są puste.
- Wiersze `:neg` (`derived_row_families`, `negation`, 651 164 wiersze):
  każdy wiersz z tagiem `…:aff` ma też wiersz z `nie` przed formą i tagiem
  `…:neg`. Wiersz bez pary przerywa eksport.
- Osobowe formy `praet` i `cond` (`personal_past`, 675 020 wierszy): forma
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
liczby są w `SUMMARY.yaml`: 68 form, których źródło nie ma
(`exceptions`, np. `dnieć` w 1. i 2. osobie), i wiersze źródła z innym
kwalifikatorem niż wiersz podstawowy (`rows_without_base`, dziś 0),
które byłyby zwykłymi wierszami `records.tsv`.

### polimorf (`polimorf/records.tsv`, 4 543 095 wierszy, i 3 tabele pomocnicze)

PoliMorf (SGJP z Morfologikiem). Tabele są skrócone, a odczyt etapu 00b
(`RawSource`, `read_raw_records`) oddaje kolumny z 00a: `form`, `lemma`,
`tag`, `name_category`, `qualifier` i `dataset`, w 5 921 555 wierszach.
Pozostałe 2 352 046 wierszy (bez duplikatów) jest
w `deferred/polimorf/records.tsv`: leksemy z niepustą `name_category`
(`lexeme_with_name_category`, 113 790 leksemów i 1 265 148 wierszy) lub
niepustym `qualifier` (`lexeme_with_qualifier`, 68 520 leksemów,
1 086 898 wierszy), według tych samych zasad co w `sgjp`.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Forma wyrazu. |
| `lexeme_row` | liczba całkowita | Numer wiersza w `lexemes.tsv`. |
| `tag` | liczba całkowita | `tag_id` z `tags_schemas.tsv`. |

`lexemes.tsv` (266 161 wierszy; klucz `shared_cells`) ma każdy `lemma`
raz. Leksem to numer wiersza tej tabeli, liczony od 1 bez nagłówka.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lemma` | tekst | Lemat, bez dodatków po dwukropku (inaczej niż w `sgjp`). |

Kolumny `name_category` i `qualifier` są pominięte, bo po odłożeniu zawsze
byłyby puste.

`tags_schemas.tsv` (505 wierszy) ma kolumny `tag_id` i `tag`; tag jest
zwykłym tekstem, nie JSON-em.

`derived_rows_exceptions.tsv` (68 wierszy): `record_row` i `tag` formy
osobowej, której źródło nie ma, choć tworzy ją reguła (np. `brakłom`).

Wiersz *n* tabeli nie jest rekordem *n* z 00a. Reguły są w `SUMMARY.yaml`
tej tabeli i stamtąd bierze je odczyt. Są te same co w `sgjp`:

- `constant_columns`: `dataset` ma zawsze wartość `polimorf`.
- `deduplicated_rows`: 232 084 pełne duplikaty pominięte przed składaniem
  wierszy; zostaje pierwsze wystąpienie. Wiersze różniące się
  kwalifikatorem lub kategorią nie są duplikatami.
- `conditional_defaults`: przy tagach `subst` i `depr` `name_category`
  to `nazwa_pospolita`, a przy innych brak kategorii.
- `derived_row_families`: nie jest zapisanych 676 386 wierszy `:neg`
  i 702 074 osobowych form `praet` i `cond`.

Przymiotniki i przysłówki na `nie-` z własnym lematem są zwykłymi
wierszami.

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

### unisegments_metamorphosis (`unisegments_metamorphosis/records.tsv`, 125 wierszy)

Ręczna segmentacja morfologiczna form (UniSegments 1.5). Z 200 rekordów
00a 75 jest w `deferred/unisegments_metamorphosis/records.tsv`
z kolumnami `annotation_json.*` i oryginalnymi wartościami. Pozostałe
wiersze mają kolejność z 00a. Komórki to zwykły tekst, pusta komórka
oznacza brak cechy.

| `defer_reason` | Rekordów | Warunek |
| --- | ---: | --- |
| `multi_element_list` | 2 | forma z kilku tokenów (`chciałabym`, `miałam`) |
| `wrong_annotation` | 4 | błędna adnotacja z listy (niżej) |
| `repeated_form` | 5 | powtórzone `form` |
| `repeated_lemma` | 42 | powtórzone `lemma` |
| `form_with_person` | 10 | niepuste `person` |
| `form_with_pron_type` | 7 | niepuste `pron_type` |
| `form_with_other_feats` | 5 | niepuste `other_feats` |

Warunki `repeated_segmentation` (powtórzone `segmentation`) i `missing_upos`
(puste `upos`) nie dały własnych rekordów: wszystkie spełniające je
rekordy mają wcześniejszy powód.

| Kolumna | Zawartość |
| --- | --- |
| `form` | Segmentowana forma, np. `angela`. |
| `lemma` | Lemat. |
| `upos` | Część mowy w Universal Dependencies (`NOUN`, `VERB`, `ADJ`, `DET` itd.). |
| `segmentation` | Morfy rozdzielone ` + `, np. `angel + a`. |
| `gender` | UD `Gender` z `Animacy`: `Masc.Hum`, `Masc.Inan`, `Fem`, `Neut`. |
| `aspect`, `case`, `degree`, `number` | Cechy UD `Aspect`, `Case`, `Degree`, `Number`. |

Kolumny `person`, `pron_type` i `other_feats` są pominięte, bo po odłożeniu
zawsze byłyby puste.

Czego tabela nie zawiera (kod:
[`compaction.py`](../src/polmorfex/source_modules/unisegments_metamorphosis/cleanup/compaction.py);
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

Cztery błędne adnotacje z jawnej listy
(`source_modules/unisegments_metamorphosis/broken_items.py`) odkładają cały
rekord (`wrong_annotation`): `person` przy `wami` i `wasze` (`1` zamiast
`2`), `upos` przy `byle` (`AUX`) i `jesteśmy` (`VERB`, choć `jesteś` ma
`AUX`).

### wiktionary_prefixes (`wiktionary_prefixes/records.tsv`, 139 wierszy)

Przedrostki wyciągnięte z angielskiego i polskiego Wikisłownika. Brak
wartości to pusta komórka (w pliku źródłowym `-`). Numery wersji stron
(`revid_en`, `revid_pl`) nie są zachowane, a stała kolumna `dataset`
(`wiktionary_prefixes`) jest zapisana tylko w `SUMMARY.yaml`.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `prefix` | tekst | Przedrostek, np. `aktyno`, `akusto`. |
| `meaning_en` | tekst | Znaczenie z angielskiego Wikisłownika. |
| `source_languages` | tekst | Kody języków pochodzenia według angielskiego Wikisłownika, np. `grc`, `la`, `zlw-opl`. |
| `examples` | tekst | Słowa z przykładów użycia, rozdzielone przecinkami. |

Kolumny `variants`, `meaning_pl` i `etymology_pl` są pominięte jako zawsze
puste, a `sources` jako stale równa `en`.

178 z 317 rekordów jest w `deferred/wiktionary_prefixes/records.tsv`,
z kolumnami i wartościami 00a. 21 wartości zepsutych przez import
z Wikisłownika lub błędnych (lista
w `source_modules/wiktionary_prefixes/broken_items.py`; gdy przedrostek jest
w danych, a wartości brakuje, eksport kończy się błędem) odkłada 17
rekordów w całości. Powodem jest pierwsza wartość rekordu z listy,
a `defer_columns` wymienia wszystkie zepsute kolumny.

| `defer_reason` | Rekordów | Warunek |
| --- | ---: | --- |
| `lost_exponent` | 3 | zgubiona potęga (`106` zamiast 10⁶) |
| `template_residue` | 3 | resztki szablonu Wikipedii i etymologia `owo` |
| `merged_etymologies` | 5 | etymologia sklejona z kilku znaczeń |
| `example_without_affix` | 1 | `szokować` i `sypać` przy przedrostku `z` |
| `misspelled_example` | 1 | `heksamtr` przy przedrostku `heksa` |
| `language_name_only` | 1 | etymologia będąca samą nazwą języka (`de`) |
| `truncated_etymology` | 1 | urwana etymologia `geronto` |
| `cross_reference` | 2 | `zob wielo-` (`multi`), `zob. przykłady` (`na`) |
| `affix_with_variants` | 27 | niepuste `variants` |
| `missing_meaning_en` | 31 | puste `meaning_en` |
| `affix_with_meaning_pl` | 78 | niepuste `meaning_pl` |
| `missing_source_languages` | 25 | puste `source_languages` |

Warunek `affix_with_etymology_pl` (niepuste `etymology_pl`) nie dał własnych
rekordów: każdy taki ma wcześniejszy powód.

### wiktionary_suffixes (`records.tsv` 213 i `suffix_forms.tsv` 3 016 wierszy)

Przyrostki z tych samych źródeł. `records.tsv` ma kolumny jak w przedrostkach
(też bez `revid_en`, `revid_pl` i kolumn pominiętych przez warunki), ale
zamiast `prefix`:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `suffix` | tekst | Przyrostek, np. `aczka`, `ada`. |
| `kind` | tekst | `suffix` (160 wierszy) lub `suffix,suffix_form` (53, zapis jest też odmienioną formą innego przyrostka). |

Wiersze, które są tylko odmienionymi formami przyrostków, są
w `suffix_forms.tsv` z kolumnami `suffix` i `meaning_en`; ich `kind`
(`suffix_form`), `sources` (`en`) i `dataset` są w `constant_columns`.
Warunki użytkownika nie dotyczą tej tabeli i nie liczą jej powtórzeń.

232 z 445 rekordów `records.tsv` jest
w `deferred/wiktionary_suffixes/records.tsv`, z oryginalnymi wartościami.
16 wartości z listy
(`source_modules/wiktionary_suffixes/broken_items.py`) odkłada 15 rekordów
w całości.

| `defer_reason` | Rekordów | Warunek |
| --- | ---: | --- |
| `template_residue` | 2 | etymologie `arium` i `alny` |
| `language_name_only` | 4 | etymologie `ant`, `cki`, `gnozja`, `izm` |
| `truncated_etymology` | 1 | etymologia `owicz` |
| `cross_reference` | 6 | etymologie i znaczenia będące tylko odsyłaczem `zob` |
| `wrong_example` | 2 | `pomoże` przy `ż` i `że` |
| `affix_with_variants` | 39 | niepuste `variants` |
| `repeated_meaning_en` | 41 | powtórzone `meaning_en` |
| `missing_meaning_en` | 39 | puste `meaning_en` |
| `affix_with_meaning_pl` | 98 | niepuste `meaning_pl` |

Warunek `affix_with_etymology_pl` nie dał własnych rekordów.

28 komórek `meaning_en` i `etymology_pl`, z których import z wiki zgubił
treść szablonów, poprawia jawna tabela w
`source_modules/wiktionary_suffixes/corrections.py` (źródła: glosy Kaikki).

## Korpusy

### nkjp1m (`nkjp1m/records.tsv`, 418 427 wierszy, i `tags_schemas.tsv`)

Jeden wiersz to jeden token. Z 1 215 875 tokenów (85 662 zdania) 418 427
jest w tabeli aktywnej, a 797 448 w `deferred/nkjp1m/records.tsv`.
Identyfikatory z oryginalnego korpusu (`nkjp_ids`, `nkjp_par`,
`nkjp_sent`, `nkjp_text`) i podział zbioru `split` (`train`,
`validation`, `test`; dodany przez 00a) nie są zachowane.

**Tabela aktywna nie ma granic zdań**: każdy pierwszy token zdania jest
odłożony. Nie należy ich zgadywać.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `tags` | liczba całkowita | `tag_id` z `tags_schemas.tsv`. |
| `tokens` | tekst | Forma tokenu, bez miękkiego łącznika (był w jednym: `prószył`). |

Kolumny o jednej wartości po odłożeniu tokenów nie są zapisywane
(`dropped_columns`): `sentence_start`, `lemmas` i `nps`, wszystkie puste.
Odczyt wstawia je z powrotem, a pusty lemat oznacza lemat równy tokenowi.

`tags_schemas.tsv` (233 wiersze) ma `tag_id` i `tags`: pełny tag
morfosyntaktyczny, np. `subst:sg:nom:m1`, jako zwykły tekst.

Odczyt odtwarza dwie kolumny 00a: `poses` (klasa fleksyjna, np. `subst`) to
część tagu przed pierwszym `:` (`derived_prefix_columns`), a `cposes`
(gruba część mowy: `N`, `V`, `A`, `Adv` itd.) wynika z `poses` według mapy
40 klas (`mapped_columns`). Lemat równy tokenowi przywraca klucz
`restated_lemmas`.

Odłożone tokeny (`deferred/nkjp1m/records.tsv`) mają oryginalne komórki
tokenu (JSON), także `sentence_start` (`1` w pierwszym tokenie zdania),
i `token_row`: numer tokenu w całym źródle, od 1. Wiersze aktywne wypełniają
kolejno luki w `token_row`, więc z obu tabel składa się całe źródło
z kolejnością i zdaniami.

| `defer_reason` | Liczba | Warunek |
| --- | ---: | --- |
| `lemma_other_than_token` | 516 309 | lemat inny niż token |
| `no_space_before` | 195 455 | przed tokenem nie ma spacji (`nps`) |
| `sentence_start_token` | 85 662 | pierwszy token zdania |
| `affix_notation_lemma` | 18 | lemat w zapisie `+ż` |
| `wrong_agglutinate_lemma` | 4 | tag `aglt`, lemat inny niż `być` |

Token ma jeden powód: najpierw dwa zepsute lematy, potem kolejno
`sentence_start_token`, `lemma_other_than_token`, `no_space_before`. Trzy
ostatnie warunki to decyzja użytkownika z 2026-12-26: odkładają także
poprawne dane.

Pomiar z 2026-12-26:

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 1 215 875 → 418 427 | 5 → 2 | 19 010 980 → 3 266 438 |
| `tags_schemas.tsv` | 1 019 → 233 | 2 | 26 221 → 4 842 |

### ccpl (`ccpl/records.tsv`, 542 336 wierszy)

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
Z 791 977 wierszy tokenów 542 336 jest w tabeli aktywnej (5 kolumn),
a 249 641 w `deferred/ccpl/records.tsv`, z oryginalnymi kolumnami
i wartościami oraz jednym powodem na wiersz.

Powody odłożenia (reguły:
[`ccpl_cleanup.py`](../src/polmorfex/pipeline/ccpl_cleanup.py)):

| `defer_reason` | Wiersze | Co odłożono |
| --- | --- | --- |
| `ccpl_interp` | 141 573 | interpunkcja |
| `ccpl_anonymization_placeholder` | 21 008 | znaczniki anonimizacji |
| `ccpl_non_alphabetic` | 19 092 | tokeny lub lematy bez liter |
| `ccpl_proper_name_base` | 14 052 | lemat wielką literą |
| `sparse_column` | 9 158 | scalone formy czasownika (`segments.*`) |
| `ccpl_blank` | 8 402 | tokeny z tagiem `blank` |
| `ccpl_abbreviation` | 7 428 | skróty |
| `ccpl_allcaps_base` | 6 227 | lemat samymi wielkimi literami |
| `ccpl_truncated_blank_head` | 4 738 | token tuż przed `blank` |
| `ccpl_hashtag_token` | 3 506 | hashtagi |
| `ccpl_camelcase` | 2 505 | wielka litera po małej |
| `multi_element_list` | 2 104 | wiele analiz |
| `ccpl_code_or_id` | 1 785 | kody i identyfikatory |
| `ccpl_foreign_xxx` | 1 582 | tag `xxx` |
| `ccpl_multiword_or_punct_base` | 1 551 | lemat z odstępem lub znakiem innym niż litera |
| `ccpl_single_letter_non_functional` | 1 300 | pojedyncze litery poza przyimkami, spójnikami itp. |
| `ccpl_unknown_ign` | 740 | tag `ign` |
| `ccpl_orth_punctuation_or_symbol` | 441 | znak inny niż litera w formie |
| `ccpl_url_or_email` | 424 | adresy |
| `ccpl_missing_diacritics` | 364 | forma bez polskich znaków lematu |
| `ccpl_contains_digit` | 325 | cyfry w formie lub lemacie |
| `ccpl_roman_numeral` | 320 | liczby rzymskie |
| `ccpl_repeated_letters` | 284 | litera powtórzona co najmniej trzy razy |
| `ccpl_number_with_unit` | 226 | liczby z jednostką |
| `ccpl_emoticon` | 152 | emotikony literowe (`xd`) |
| `ccpl_non_latin_script` | 114 | pismo inne niż łacińskie |
| `ccpl_unlemmatized_past` | 110 | czas przeszły równy lematowi |
| `ccpl_malformed_ctag` | 93 | zepsuty tag |
| `ccpl_broken_token` | 25 | brak formy, lematu lub tagu |
| `ccpl_control_or_combining_char` | 12 | znaki sterujące i łączące |

Liczby w dalszej części opisu dotyczą wszystkich 791 977 wierszy, chyba że
napisano inaczej.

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
| `orth` | JSON, tekst | Forma tokenu (element `orth`), np. `"polecam"`. |
| `lex.base` | JSON, tekst | Lemat jedynej analizy tokenu (`base` z elementu `lex`). W `deferred/` pozostaje lista wszystkich lematów. |
| `lex.ctag` | JSON, tekst | Tag NKJP jedynej analizy (`ctag`), np. `subst:sg:nom:n`, `fin:sg:pri:imperf`. W `deferred/` pozostaje lista tagów w kolejności `lex.base`. Wszystkie analizy mają w źródle `disamb="1"`. |
| `ns` | JSON, wartość logiczna | `true`, gdy po tokenie stoi znacznik `ns` („bez spacji”), czyli następny token nie jest oddzielony spacją (69 024 aktywne tokeny). W 00a to była lista numerów tokenów; zapis odmawia znacznika przed pierwszym tokenem i znacznika powtórzonego. |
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

### obserwatorium_uw (`records.tsv` 535, `redirects.tsv` 519 i 5 tabel pomocniczych)

Słownik neologizmów polskich Obserwatorium Językowego UW. Z 2 903 rekordów
00a w tabelach aktywnych jest 1 054, 1 836 jest
w `deferred/obserwatorium_uw/records.tsv`, a 13 to usunięte dokładne
duplikaty (`deduplicated_rows`). Tabele aktywne nie zawierają HTML: pełny
HTML pól zostaje w 00a. Reguły są
w [`obserwatorium_uw_cleanup.py`](../src/polmorfex/pipeline/obserwatorium_uw_cleanup.py).

`records.tsv` (hasła opracowane):

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `headword` | JSON, tekst | Hasło, np. `"smartfonistka"`; każde raz. |
| `senses.fields.Definicja.text` | JSON, tekst | Definicja jedynego znaczenia. |
| `tags.label` | JSON, lista liczb całkowitych | Identyfikatory `label_id` z `tags_labels.tsv`, np. `[1,2,3]`. |
| `registered_year`, `developed_year` | liczba całkowita | Rok z etykiet „Zarejestrowane w …” i „Opracowane w …”. |

`redirects.tsv` (hasła, które tylko odsyłają do innego hasła) ma `headword`,
`tags.label` jak wyżej i `target` (JSON, tekst): hasło docelowe, np.
`"preppers"`.

Numer znaczenia celu, pole `Informacje dodatkowe` i lata przekierowań
(6 wartości) są w `deferred/` z powodem `sparse_value`.

Tabele pomocnicze, związane z `records.tsv` przez `record_row`:

| Tabela | Wiersze | Kolumny |
| --- | --- | --- |
| `references.tsv` | 2 288 | `level` (`entry`: odsyłacz hasła, `sense`: znaczenia), `target` jak w `redirects.tsv` |
| `examples.tsv` | 2 253 | `example_index` (od 1, z lukami po odłożonych), `text`, `source_url` |
| `variants.tsv` | 56 | `variant` |
| `attested_forms.tsv` | 2 508 | `example_index` (numer przykładu), `form`: forma wyróżniona pogrubieniem w przykładzie |

136 form ma `example_index` przykładu, który jest odłożony: `attested_forms`
nie ma warunku i te formy zostają.

Kolumny, które po odłożeniu mają jedną wartość (pustą), nie są zapisywane
(`dropped_columns`), a odczyt je wstawia:

| Tabela | Kolumny |
| --- | --- |
| `records.tsv` | `homonym` i pięć pól `.text`: `Informacje dodatkowe`, `Informacja o pochodzeniu jednostki`, `Informacje pozajęzykowe`, `Informacja o rodzimości/obcości jednostki`, `Informacja słowotwórcza` |
| `redirects.tsv` | `homonym`, `target_homonym` |
| `references.tsv` | `target_homonym`, `target_sense` |

`tags_labels.tsv` (24 wiersze: `label_id`, `label`) to słownik etykiet obu
tabel głównych.

Zasady:

- Cel odsyłacza to znane hasło z tekstu odnośnika, w drugiej kolejności
  hasło z jego adresu, a na końcu sam tekst. Odsyłacze poza znane hasła są
  w `deferred/`. Cel bez numeru jest znany także wtedy, gdy istnieją tylko
  hasła o tej nazwie z numerem (5 odsyłaczy do `alfa`).
- Ten sam cel, homonim i znaczenie zapisywane są w rekordzie raz, także
  między `entry` i `sense` (usunięte 11 powtórzeń).
- Przykład kończy się na źródle: linku, nocie albo nawiasie z końca wiersza,
  który wymienia `facebook`, adres, `dostęp`, `zasł.`, `rozmowa` lub
  `post prywatny`. Adres dostaje tylko przykład z linkiem.
- W tekście przykładu ciągi spacji i twardych spacji to jedna spacja,
  a znaki są w postaci NFC.
- Forma zachowuje końcowy cudzysłów lub nawias, który zamyka otwarty w niej.
- Odczyt oddaje pola `Odsyłacze` i `Warianty` odtworzone w jednym układzie
  (`por. a, b w zn. 2`), a nie z oryginalną interpunkcją. Nazwy to hasła
  docelowe, a nie tekst odnośników (np. `cyberchondryk`, nie literówka
  `cyberhondryk`).
- Hasła `patourbanistyka` i `spornoseksualizm` mają w źródle przykłady pod
  etykietą `Warianty`; są w `examples.tsv`.

Powody odłożenia całych rekordów (także przekierowań):

| `defer_reason` | Liczba | Kiedy |
| --- | ---: | --- |
| `sparse_column` | 803 | rzadkie pole |
| `optional_field` | 801 | niepuste któreś z pięciu pól `.text` z tabeli wyżej |
| `multi_element_list` | 191 | wiele znaczeń |
| `repeated_headword` | 18 | `headword` powtórzony w tej samej tabeli (8 haseł, 10 przekierowań) |
| `headword_with_homonym` | 10 | niepusty `homonym` (1 i 9) |
| `missing_required_column` | 9 | 8 bez `headword` lub `tags.label`, 1 hasło opracowane bez definicji |
| `missing_year` | 2 | brak `registered_year` lub `developed_year` |
| `duplicate_record` | 1 | hasło różniące się od innego tylko wielkością liter, z tymi samymi przykładami |
| `unknown_target` | 1 | przekierowanie do hasła, którego nie ma |

Od `optional_field`, `repeated_headword`, `headword_with_homonym`
i `missing_year` (także `target_with_homonym` przekierowań i powodów
elementów niżej) to decyzja użytkownika z 2026-12-26: odkładają także
poprawne dane. Warunki dotyczą komórek po czyszczeniu i dotychczasowych
odłożeniach; wiersz ma pierwszy pasujący powód. Zbiór znanych haseł liczony
jest z całego 00a, więc odsyłacz do odłożonego hasła zostaje.

Pojedyncze wartości rekordów z tabel aktywnych są
w `deferred/obserwatorium_uw/records_items.tsv` (950)
i `redirects_records_items.tsv` (6): `record_row`, `item` (`example_index`
dla przykładu i formy z przykładu, pusty dla formy z definicji, `level` dla
odsyłacza), `value`, `defer_reason`,
`defer_columns` (`tabela.kolumna`).

| `defer_reason` | Wartości | Kiedy |
| --- | ---: | --- |
| `form_from_definition` | 580 | forma pogrubiona w definicji, a nie w przykładzie (decyzja użytkownika z 2026-12-26; sprawdzane po powodach form niżej; każde z 535 haseł zachowuje formę z przykładu) |
| `repeated_source_url` | 202 | `source_url` powtórzony w `examples.tsv` (101 przykładów) |
| `form_fragment` | 47 | hasło ma kilka słów, a forma mniej i jest krótsza niż 75% hasła |
| `target_with_homonym` | 37 | odsyłacz z niepustym `target_homonym` |
| `missing_source_url` | 24 | przykład bez adresu |
| `repeated_text` | 14 | `text` powtórzony w `examples.tsv` (7 przykładów) |
| `target_with_sense` | 12 | odsyłacz z niepustym `target_sense` (6 odsyłaczy) |
| `unknown_target` | 12 | odsyłacz do hasła, którego nie ma |
| `unrelated_form` | 11 | hasło to jedno słowo, a forma ma inny początek i żadnej jego trójki liter |
| `self_reference` | 3 | odsyłacz hasła do siebie |
| `malformed_form` | 2 | niesparowany cudzysłów lub nawias albo `,,` |
| `malformed_url` | 2 | `source_url` nie jest adresem `http(s)` bez spacji |
| `phrase_not_form` | 2 | forma ma co najmniej 5 słów więcej niż hasło |
| `repeated_variant` | 2 | `variant` powtórzony w `variants.tsv` |
| `sparse_value` | 6 | rzadkie pola przekierowań (`redirects_records_items.tsv`) |

Przykład ma po wierszu na `examples.text` i `examples.source_url`, a
odsyłacz na `references.target` i `references.target_sense`. Elementy
rekordu odłożonego w całości zostają tylko w jego oryginalnych komórkach.

Pomiar z 2026-12-26:

| Tabela | Wiersze | Bajty |
| --- | --- | --- |
| `records.tsv` | 1 347 → 535 | 671 609 → 136 675 |
| `redirects.tsv` | 538 → 519 | 19 737 → 17 706 |
| `references.tsv` | 5 275 → 2 288 | 138 071 → 54 409 |
| `examples.tsv` | 6 180 → 2 253 | 1 985 858 → 718 169 |
| `variants.tsv` | 318 → 56 | 6 444 → 1 110 |
| `attested_forms.tsv` | 7 964 → 3 088 | 168 720 → 63 461 |
| Łącznie aktywne (ze słownikiem) | | 2 991 624 → 992 487 |

Pomiar z 2026-12-26 (piąta porcja, formy z definicji):

| Tabela | Wiersze | Bajty |
| --- | --- | --- |
| `attested_forms.tsv` | 3 088 → 2 508 | 63 461 → 52 024 |
| Łącznie aktywne (ze słownikiem) | | 992 487 → 981 050 |

Odłożone rekordy zachowują kolumny `.text` i `.html` wszystkich zapisywanych
etykiet, w tym rzadkich, których tabele aktywne nie mają:
`fields.{Warianty,Informacja gramatyczna,Informacja frazeologiczna}`,
`fields.Informacja o przyczynie umieszczenia jednostki w słowniku`,
`fields.Informacja o wartości ekspresywnej jednostki`,
`senses.fields.{Informacja gramatyczna,Wymowa,Kolokacje}`, sam `.html`
etykiet `fields.{Wymowa,Informacja o wartościowaniu,Informacja o typie
kontaktu,Kolokacje,Przykłady użycia}` oraz `senses.tags.label`.

Nie są zachowane nigdzie w 00b: tekst odnośnika różny od hasła docelowego
(dawna kolumna `label`, 27 wartości), `id`, `url`, `lookup_url`,
`headword_source`, pola redakcyjne (`Hasło opublikowane`, `Opracowanie
hasła`, `Zgłoszenie hasła`, `Hasło zgłoszone`, `Hasło zaktualizowane`,
`Aktualizacja hasła`), kolumny `.text` pięciu etykiet zapisywanych tylko jako
`.html` i kolejność pól w haśle. Zapis odmawia etykiety spoza listy.

### plwordnet (`plwordnet/`)

Słowosieć 5.0 w formacie WN-LMF. Drzewo XML każdego hasła i synsetu jest
rozbite na tabele z jednym elementem na wiersz. Kolumny `*_row` to numery
wierszy innej tabeli liczone od 1 bez nagłówka. Odczyt (`read_raw_records`)
odtwarza z nich kolumny `position`, `id` i `record` tabel 00a (bez białych
znaków między elementami i na brzegach tekstów). Stałe i przedrostki są w
`SUMMARY.yaml` przy tabeli głównej, w `plwordnet_entries` i
`plwordnet_synsets`.

W `written_form`, definicjach i przykładach zapis usuwa U+200B, U+FEFF
i U+00AD, ciągi spacji i U+00A0 zamienia na jedną spację, obcina spacje na
brzegach i normalizuje do NFC. Nowe wiersze, tabulatory, wąskie spacje
i znaki kierunku tekstu zostają.

Lista warunków użytkownika odkłada całe hasła i synsety, więc numer wiersza
nie jest numerem hasła ani synsetu w pliku XML. Odczyt nie podaje
`position` ani `id` hasła. Identyfikatory synsetów i znaczeń zostają.

`lexical_entries.tsv` (194 771 wierszy), jeden wiersz na hasło:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `written_form` | tekst | Zapis lematu, np. `dedlajn`, `zdolność aportowa`. |
| `part_of_speech` | tekst | `n` (ok. 70%), `a`, `v`, `r`. |

`senses.tsv` (293 907 wierszy), jeden wiersz na znaczenie (jednostkę
leksykalną), w kolejności haseł:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `entry_row` | liczba całkowita | Wiersz hasła w `lexical_entries.tsv`. |
| `sense_id` | tekst | Skrócony identyfikator znaczenia (zob. niżej). |
| `synset_row` | liczba całkowita | Wiersz synsetu w `synsets.tsv`; pusty w 148 874 znaczeniach, których synset odłożono. Odczyt nie daje im atrybutu `synset`. |

`synsets.tsv` (121 330 wierszy), jeden wiersz na synset:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `id` | tekst | Skrócony identyfikator synsetu (zob. niżej). |
| `definition` | tekst | Definicja, zawsze niepusta i niepowtarzalna. |

Kolumna `ili` jest pominięta, bo po odłożeniu zawsze byłaby pusta. Część
mowy synsetu to część mowy haseł jego znaczeń. Dla 2 113 synsetów, które
nie mają już żadnego znaczenia w tabelach, podaje ją
`synset_pos_exceptions.tsv` (`synset_row`, `part_of_speech`;
`pos_exceptions_file` w `SUMMARY.yaml`).

`sense_relations.tsv` (113 136 wierszy) i `synset_relations.tsv` (93 787
wierszy), jeden wiersz na relację:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `sense_row` albo `synset_row` | liczba całkowita | Wiersz źródła relacji w `senses.tsv` albo `synsets.tsv`. |
| `relation_row` | liczba całkowita | Wiersz rodzaju relacji w `relation_types.tsv`. |
| `target_row` | liczba całkowita | Wiersz celu w tej samej tabeli co źródło. |

Z pary relacji odwrotnych (np. `hyponym` i `hypernym`) zapisany jest tylko
kierunek wymieniony w `PLWN_INVERSES` jako zachowany, a z relacji
symetrycznej wiersz, w którym numer źródła jest mniejszy od numeru celu.
Drugą stronę dodaje odczyt. `also` jest symetryczne tylko wtedy, gdy źródło
ma relację odwrotną; bez niej wiersz wskazuje rodzaj `also:one_way`, który
odczyt zwraca jako zwykłe `also`.

`relation_types.tsv` (101 wierszy), jeden wiersz na rodzaj relacji używany
w tabelach, także na te, które odtwarza dopiero odczyt:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `relation` | tekst | `rel_type` i, jeśli relacja ma numer, dwukropek i numer. |
| `rel_type` | tekst | Atrybut `relType`, np. `hypernym`, `causes`, `other`. |
| `dc_type` | tekst | Atrybut `dc:type`: numer typu w Słowosieci (`plwn:19`) albo `derivation`. |
| `dc_description` | tekst | Nazwa typu w Słowosieci, np. `mieszkaniec`. |
| `inverse` | tekst | Klucz relacji odwrotnej; ten sam klucz przy relacji symetrycznej, pusty przy jednokierunkowej (np. `also:one_way`). |

Kolumna `dc_identifier` jest pominięta, bo relacje z numerem odłożono.

`sense_examples.tsv` (221 613 wierszy) i `synset_examples.tsv` (13
wierszy) mają numer wiersza znaczenia albo synsetu (`sense_row`,
`synset_row`) i przykład użycia (`text`). Powtórzenie przykładu w tym samym
znaczeniu zapis usuwa (612, `removed_duplicate_examples`
w `SUMMARY.yaml`).

**Skrócone identyfikatory.** Pełny identyfikator to przedrostek
(`plwn-unt-` albo `plwn-syn-`) i UUID. Dla dwóch typowych końcówek UUID
(`id_suffixes` w `SUMMARY.yaml`) komórka zawiera tylko 8 pierwszych
znaków: samych przy `-aac4-…`, a z `+` na końcu przy `-aac5-…`. Pozostałe
1800 znaczeń i 1703 synsety mają cały UUID.

**`deferred/plwordnet/`** — całe rekordy (kolumny sprzed rozpakowania,
`defer_reason`, `defer_columns`):

| Tabela | `defer_reason` | Rekordów |
| --- | --- | ---: |
| `synsets.tsv` | `synset_with_ili` (niepuste `ili`) | 42 715 |
| `synsets.tsv` | `missing_definition` (puste `definition`) | 64 812 |
| `synsets.tsv` | `repeated_definition` (powtórzone `definition`) | 2 505 |
| `synsets.tsv` | `malformed_definition` (definicja ucięta, z resztką znacznika lub zbędnym znakiem na początku) | 7 |
| `synsets.tsv` | `synonym_as_definition` (definicja jest jednym z haseł synsetu) | 80 |
| `lexical_entries.tsv` | `repeated_written_form` (powtórzone `written_form`, całe hasło ze znaczeniami) | 1 757 |

Synsety z dwoma ostatnimi powodami definicji odchodzą w całości, bo po
odjęciu definicji spełniałyby warunek `missing_definition`.

Elementy rekordów, które zostają, z pełnymi identyfikatorami:

- `senses.tsv` (148 874): `sense_id`, `synset_id` — znaczenia, które
  zostały bez synsetu (`deferred_synset`);
- `sense_relations.tsv` (4 614) i `synset_relations.tsv` (157 136).
  Kolumny: `source_id`, `target_id`, `rel_type`, `note`, `dc_description`,
  `dc_identifier`, `dc_relation`, `dc_type`. Powody:

  | Powód | Relacje | Reguła |
  | --- | ---: | --- |
  | `export_compatibility` | 308 i 19 | nota „Export compatibility: …” |
  | `reversed_relation` | 11 | męskość (`other:plwn:3587`) od nazwy na `-a` do nazwy bez `-a` |
  | `antonym_in_synset` | 14 | `anto_*` między znaczeniami jednego synsetu |
  | `antonym_across_parts_of_speech` | 17 | `anto_*` między różnymi częściami mowy |
  | `relation_with_identifier` | 0 i 1 161 | relacja z niepustym `dc_identifier` |
  | `deferred_endpoint` | 4 264 i 155 956 | cel relacji jest w odłożonym rekordzie |

  Zapisany jest kierunek od węzła, który zostaje; relacje z odłożonego
  węzła są w jego rekordzie.
- `sense_examples.tsv` (2 629): `sense_id`, `text`. Przykłady bez dwóch
  kolejnych liter albo z 1–4 małych liter (`placeholder_example`, 82)
  i teksty powtórzone między znaczeniami (`repeated_text`, 2 547).

## Słowniki Wikisłownika (Kaikki)

Kaikki to wyciągi z Wikisłownika (Wiktextract). Jeden wiersz to jedno
hasło w jednej części mowy. Kolumny `kolumna.klucz` to wartości jednego
klucza z listy obiektów (zasady przy `kaikki_enwiktionary`), a powtarzalne
listy zastępują numery wierszy w słownikach `*_schemas.tsv`.

### kaikki_plwiktionary (`records.tsv` 13 774 wiersze i 11 tabel pomocniczych)

Polskie hasła polskiego Wikisłownika. Ze 126 815 rekordów 00a 13 774 jest
w tabelach aktywnych, a 113 041 w
`deferred/kaikki_plwiktionary/records.tsv`. Aktywne zostają hasła
o pierwszym znaczeniu (`1.1`) bez tematów i cech znaczenia, bez etykiety
w definicji i bez form złożonych, które mają definicję, formy, cechy hasła
i listę końcówek niepowtórzoną w innym wzorcu.

`records.tsv`:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `forms.form` | liczba całkowita | `pattern_id` z `forms_endings.tsv`: formy odmiany bez powtórzeń, jako końcówki hasła. |
| `forms.tags` | liczba całkowita | `schema_id` z `forms_tags_schemas.tsv`: lista tagów wszystkich form. |
| `pos_title` | liczba całkowita | `pos_title_id` z `pos_titles.tsv`: część mowy po polsku, np. `"rzeczownik"`; wyznacza `pos` (`mapped_columns`). |
| `senses.glosses` | JSON, tekst | Definicja. |
| `senses.id.hash` | JSON, tekst | Hash z identyfikatora znaczenia; resztę wyznaczają `word` i `pos` (`split_id_columns`). |
| `tags` | liczba całkowita | `schema_id` z `tags_schemas.tsv`: rodzaj, aspekt, przechodniość itp. |
| `word` | JSON, tekst | Hasło. |

Słowniki (numer i wartość):

| Tabela | Wiersze | Wartość |
| --- | --- | --- |
| `forms_endings.tsv` | 1 558 | wzorzec końcówek form |
| `pos_titles.tsv` | 13 | część mowy po polsku |
| `forms_tags_schemas.tsv` | 173 | lista list tagów form |
| `tags_schemas.tsv` | 34 | lista cech hasła |
| `related_tags_schemas.tsv` | 88 | lista cech wyrazu pokrewnego |

`forms_endings.tsv` ma kolumny `pattern_id`, `cut` (liczba całkowita)
i `endings` (JSON, lista tekstów): każda forma to hasło bez ostatnich `cut`
znaków z kolejną końcówką, np. `cut` 0 i `endings` `["a","u"]` przy haśle
`płot` dają `płota` i `płotu`. Wspólny początek liczony jest dla hasła
i wszystkich form zapisanych w `forms.form`. Czytnik składa z obu kolumn
wzorzec `[cut, [końcówki]]` i odtwarza z niego formy, a potem formy
z przepisu.

Tabele związane z rekordem przez `record_row`:

| Tabela | Wiersze | Kolumny |
| --- | --- | --- |
| `records_categories.tsv` | 751 | `category`: kategoria znaczenia, bez czterech technicznych (`filtered_values`) |
| `etymology.tsv` | 2 448 | `text`: jedyny fragment etymologii, gdy nie wynika z linków; pustych wierszy nie ma |
| `etymology_links.tsv` | 6 998 | `display` |
| `related.tsv` | 42 105 | `word`, `tags_id` |
| `related_phrases.tsv` | 6 312 | wyrażenia bez cech: `word` |
| `forms_sense_index_exceptions.tsv` | 1 | rekordy, których formy nie mają numeru znaczenia |

Kolumny, w których po odłożeniu wierszy została jedna wartość, nie są
zapisywane (`dropped_columns` w `SUMMARY.yaml` podaje dla każdej komórkę,
którą wstawia odczyt). Zapis przerywa `ValueError`, gdy trafi na inną
wartość.

| Tabela | Kolumna | Wartość |
| --- | --- | --- |
| `records.tsv` | `senses.sense_index` | pusta, czyli `1.1` |
| | `senses.topics`, `senses.tags`, `forms.recipe`, `gloss_label` | pusta |
| `related.tsv` | `relation`, `sense_index` | pusta |
| `related_phrases.tsv` | `sense_index` | pusta, czyli numer znaczenia rekordu |
| `etymology_links.tsv` | `page` | pusta, czyli `display` |
| | `lang` | pusta, czyli `język polski` |
| `forms_sense_index_exceptions.tsv` | `forms.sense_index` | pusta |

Pozostałe reguły (kod:
[`pl_cleanup.py`](../src/polmorfex/pipeline/pl_cleanup.py),
[`pl_compaction.py`](../src/polmorfex/pipeline/pl_compaction.py),
[`related_cleanup.py`](../src/polmorfex/pipeline/related_cleanup.py)):

- `forms.sense_index` to `senses.sense_index` rekordu, poza wyjątkami
  z tabeli. W części wierszy (219 przed piątą porcją) zastąpiło to zakres obejmujący to znaczenie
  i zakres nie jest zachowany.
- Formy rozdzielone znakiem nowej linii i jednoznaczne warianty ` / ` są
  osobnymi formami, a skróty `przest.`, `rzad.` i `daw.` stają się tagami
  (`cleaned_forms`).
- Powtórzone formy, linki i wyrazy pokrewne są usuwane
  (`deduplicated_lists`), podobnie 146 wyrazów pokrewnych, których cechy
  zawiera inny wpis tego samego słowa.
- `categories.{name,kind,source,orig}` i `dataset` są stałe
  (`constant_columns`), a `senses.categories.{kind,source}` wynikają
  z układu kategorii (`shape_constant_columns`).
- Znaki zerowej szerokości, głównie miękki łącznik U+00AD, są usuwane
  z form (285 form, `zero_width_stripped`).
- Linki z kotwicą będącą kodem języka (`#la`, `#pl`, `#en`…) albo nazwą
  języka w nawiasie dostają w `lang` tę nazwę. Pierwotna kotwica nie jest
  zachowana, więc czytnik oddaje cel w standardowej postaci `strona#strona
  (język)`. Przed piątą porcją w czterech rekordach powstał przez to
  zdublowany link.
- Tekst etymologii złożony z `pol.`, spacji i `display` linków
  połączonych ` + ` (np. `pol. a- + kot`), gdy
  wszystkie linki rekordu są polskie, nie jest zapisany (3 082 rekordy,
  klucz `derived_text`). Rekord z linkami i bez wiersza w `etymology.tsv`
  dostaje taki tekst, chyba że numer jego wiersza jest w
  `derived_text.no_text_rows` (6 rekordów: tekstu nie ma albo jest
  w `deferred/`); te rekordy nie mają tekstu, a linki zachowują.
- Kolokacje (wpisy z `•` w `related.word`, 638 w aktywnych rekordach) usunięto na prośbę
  użytkownika, jak listy relacji znaczeniowych. Zostają w 00a, a
  `SUMMARY.yaml` podaje ich liczbę (`dropped_collocations`).

Odłożone rekordy: `multi_element_list` 28 817 (wiele znaczeń lub fragmentów
etymologii), `sense_with_topics` 26 041, `sense_with_tags` 12 067,
`gloss_with_label` 11 681, `missing_forms` 9 742, `sparse_column` 7 621,
`later_sense` 5 377 (inny numer znaczenia niż `1.1`), `missing_tags` 4 219,
`forms_with_recipe` 3 323, `repeated_form_endings` 2 742,
`non_constant_column` 1 358 (inne `categories.*`),
`missing_required_column` 30 (brak `pos_title`), `malformed_gloss` 23.
Mają oryginalne kolumny,
także `categories.parents`, `forms.raw_tags`, `raw_tags`,
`related.raw_tags`, `senses.raw_tags`, `senses.form_of.word`,
`senses.categories.parents` i `senses.categories.orig`.

Cztery ostatnie warunki rekordów to decyzja użytkownika z 2026-12-26
(odkładają także poprawne dane). Sprawdzane są po wszystkich dotychczasowych,
na komórkach w postaci, w jakiej byłyby zapisane, w tej kolejności:

| `defer_reason` | `defer_columns` | Warunek |
| --- | --- | --- |
| `malformed_gloss`, `missing_gloss` | `senses.glosses` | pusta definicja: odłożona jako zepsuta albo brak jej w źródle (dziś żadna) |
| `missing_forms` | `forms.form`, `forms.tags` | brak form lub ich tagów |
| `missing_tags` | `tags` | brak cech hasła |
| `repeated_form_endings` | `forms.form` | lista końcówek wzorca występuje w innym wzorcu (z innym `cut`) |

Powtórzenia końcówek liczone są między różnymi wzorcami, a nie między
rekordami, w rekordach aktywnych przed tymi czterema warunkami. Wzorzec jest
słownikiem, więc odkładany jest cały rekord, a nie wiersz wzorca: rekord bez
wzorca nie miałby form. Dotychczasowe powtórzenia (`repeated_text`,
`repeated_phrase`) liczone są na tym samym zbiorze co przed tymi warunkami,
więc element powtórzony zostaje w `deferred/`, także gdy druga kopia odeszła
z rekordem.

Odłożone elementy (`deferred/kaikki_plwiktionary/`), których rekord zostaje
aktywny:

| Tabela | `defer_reason` i liczba |
| --- | --- |
| `forms.tsv` | `form_of_other_sense` 95, `malformed_form` 29 |
| `related.tsv` | `phrase_without_headword` 3 858, `word_without_tags` 3 816, `word_with_relation` 3 295, `repeated_phrase` 212, `grammar_note` 206, `ellipsis` 71, `cross_reference` 60, `word_with_sense_index` 43, `relation_tag_conflict` 29, `joined_words` 19, `truncated` 16, `embedded_label` 3, `explanation` 2, `phrase_of_other_sense` 2, `slash_list` 1, `sentence` 1 |
| `etymology_links.tsv` | `link_with_other_language` 2 621, `link_without_language` 2 506, `link_with_target_page` 138 |
| `etymology.tsv` | `repeated_text` 81, `abbreviation_only` 75, `malformed_etymology` 4 |

Warunki `word_with_relation`, `word_with_sense_index`, `repeated_phrase`
(fraza występuje w tabeli więcej niż raz), `phrase_of_other_sense`,
`link_with_target_page`, `link_with_other_language`, `multiple_categories`
i powody rekordów `later_sense`, `sense_with_topics`, `sense_with_tags`,
`gloss_with_label`, `forms_with_recipe` to decyzja użytkownika
z 2026-12-25: odkładają także poprawne dane. Z 2026-12-26 pochodzi
`repeated_text` (też decyzja użytkownika): tekst z `etymology.tsv`
powtórzony w tabeli, liczony tylko w rekordach, które zostają aktywne, bez
tekstów wynikających z linków. Gdy rekord ma linki, numer jego wiersza
trafia do `derived_text.no_text_rows`, bo inaczej odczyt wyliczyłby tekst
z linków. `word_without_tags` (wyraz pokrewny bez `tags_id`; decyzja
użytkownika z 2026-12-26) sprawdzany jest po `word_with_relation`
i `word_with_sense_index`; frazy w `related_phrases.tsv` nie mają cech
i tego warunku nie mają.

Reguły (odkładany jest sam element, rekord zostaje):

- **Frazy** (wpisy bez tagów ze znaczeniem): `phrase_without_headword`, gdy
  fraza nie zawiera hasła ani formy dłuższej niż 2 znaki, żadne jej słowo
  nie jest hasłem ani formą, nie zawiera rdzenia słowa hasła (pierwsze
  `max(3, długość - 3)` znaków) i nie dzieli słowa dłuższego niż 2 znaki
  z innymi wyrazami pokrewnymi rekordu. Reguła odkłada też część dobrych
  fraz krótkich haseł (np. `dostać hysia` przy `hyś`). Dalej: co najmniej
  dwa ` / ` (`slash_list`), początek `forma żeńska`, `forma męska`, `gw.`,
  `reg.` (`embedded_label`), `=` (`explanation`), zdanie dłuższe niż 45
  znaków (`sentence`).
- **Pozostałe wyrazy**: końcówka `lm nmos`, `lm mos`, `mos`
  (`grammar_note`), kropka ze spacją między słowami (`joined_words`),
  etykieta na początku (`embedded_label`), `=`, znaczniki (`markup`),
  `forma męska` z tagiem `feminine` bez `masculine` lub odwrotnie
  (`relation_tag_conflict`).
- **Formy**: poza dotychczasowymi regułami początek `tylko po`, słowo `lub`
  lub `albo`, `!`, `<`, `>`, chyba że ma je także hasło.
- **Glosy**: po odcięciu etykiety zaczynają się od `()`, przecinka,
  myślnika ze spacją lub `lp ,`.
- **Linki**: kotwica bez jednego języka (`#gr`, `#hbs`), polski link
  zapisany greką, polski link do samego hasła.
- **Teksty etymologii**: sam skrót, odesłanie `zobacz też: Indeks:`, tekst
  zepsuty (bez liter, początek `<`, `,`, `:`, końcowe `<`, `()`, `[[`,
  `|` między literami).

Nie są zachowane: `lang` (zawsze `język polski`), `lang_code` (zawsze `pl`),
`proverbs`, `translations`, `holonyms`, `meronyms`, `hyphenations`,
`sounds`, `antonyms`, `hypernyms`, `hyponyms` i `synonyms`, w `related`
klucze `translation` i `topics`, a w `senses` klucze `examples`, `notes` i
`attestations`. Cztery listy relacji znaczeniowych usunięto na wyraźną
prośbę, więc odczyt 00b nie oddaje z nich słów ani powiązań.

Pomiar z 2026-12-25, przed i po odłożeniu wierszy z list użytkownika
(tabele aktywne bez próbek):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 88 989 → 30 500 | 12 → 7 | 7 857 380 → 2 501 568 |
| `forms_endings.tsv` | 11 092 → 1 708 | 2 | 5 281 655 → 467 302 |
| `related.tsv` | 222 153 → 83 313 | 5 → 3 | 5 145 107 → 1 725 801 |
| `related_phrases.tsv` | 30 485 → 13 582 | 3 → 2 | 895 727 → 376 037 |
| `etymology_links.tsv` | 55 403 → 12 923 | 4 → 2 | 1 283 353 → 196 387 |
| `etymology.tsv` | 14 561 → 3 724 | 2 | 768 085 → 191 305 |
| Łącznie aktywne (ze słownikami) | 444 946 → 147 134 | | 22 961 376 → 5 575 126 |

Znikły `forms_recipes.tsv`, `gloss_labels.tsv`, `senses_tags_schemas.tsv`,
`senses_topics_schemas.tsv` i `related_repeats.tsv`. Wiersze słów 00c (etap
na gałęzi): 1 357 247 → 536 793 wierszy.

Pomiar z 2026-12-26 (powtórzone teksty etymologii i podział `pattern`):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `etymology.tsv` | 3 724 → 3 603 | 2 | 191 305 → 185 330 |
| `forms_endings.tsv` | 1 708 | 2 → 3 | 467 302 → 463 890 |
| Łącznie aktywne (ze słownikami) | 147 134 → 147 013 | | 5 575 126 → 5 565 739 |

Pomiar z 2026-12-26 (piąta porcja warunków użytkownika):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 30 500 → 13 774 | 7 | 2 501 568 → 1 164 896 |
| `forms_endings.tsv` | 1 708 → 1 558 | 3 | 463 890 → 295 453 |
| `related.tsv` | 83 313 → 42 105 | 3 | 1 725 801 → 859 127 |
| `related_phrases.tsv` | 13 582 → 6 312 | 2 | 376 037 → 175 262 |
| `etymology_links.tsv` | 12 923 → 6 998 | 2 | 196 387 → 105 218 |
| `etymology.tsv` | 3 603 → 2 448 | 2 | 185 330 → 125 308 |
| Łącznie aktywne (ze słownikami) | 147 013 → 74 255 | | 5 565 739 → 2 828 909 |

### kaikki_enwiktionary (200 176 wierszy źródłowych)

Polskie hasła angielskiego Wikisłownika. Aktywne rekordy są podzielone
na trzy tabele główne:

- `records.tsv` (5 kolumn, 536 wierszy): lematy i wpisy z etymologią.
  Kolumny: `head_templates.args.1`, `pos`, `senses.tags`, `senses.id.hash`,
  `word`. Lematy z listą form, odesłaniem `form_of`, hasła powtórzone
  i rekordy z powtórzonym `senses.id.hash` są odłożone.
- `inflected_forms.tsv` (5 kolumn, 46 412 wierszy): wpisy z niepustym
  `senses.form_of.word` i bez pól lematowych, także te, których jedyne
  formy to warianty (tag `alternative`, bez `forms.source`). Przy haśle
  z `head` szablony pomocnicze (niżej) nie są polem lematowym; `za
  niedługo` (`pl-adv`) zostaje przez to w `records.tsv`, bo odczyt
  odtwarza tu zawsze `head` i `pl`.
- `declinable_forms.tsv` (4 kolumny, 1 625 wierszy): formy
  przymiotników, które same się odmieniają. `forms.form`, `forms.tags`
  i `pos` wynikają z `word` i `senses.tags`.

Wiersze tabel pomocniczych są związane z tabelą główną numerem wiersza
(`record_row` lub `inflected_row`). Tabele w `kaikki_enwiktionary/`:

- `records_tags_schemas.tsv`,
  `inflected_forms_tags_schemas.tsv`, `declinable_forms_tags_schemas.tsv`
  to słowniki schematów list tagów.
- `records_categories.tsv`, `inflected_forms_categories.tsv`,
  `declinable_forms_categories.tsv` przechowują zachowane kategorie.
- `inflected_forms_alternatives.tsv` (157 wierszy; `inflected_row`, `form`)
  i `declinable_forms_alternatives.tsv` (18 wierszy; `record_row`, `form`)
  to warianty form, których nie wyznacza żadna reguła.
- `inflected_forms_head_args2_exceptions.tsv` (251) i
  `declinable_forms_head_args2_exceptions.tsv` (4) to wyjątki od reguł
  `head_templates.args.2`.
- `records_head_name_exceptions.tsv` (14 wierszy): `record_row`,
  `head_templates.name` spoza reguły.
- `etymology_templates.tsv` (16 wierszy): `record_row` i `name` szablonów,
  których nie wyznacza tabela węzłów.
- `etymology_nodes.tsv` (101 węzłów): `record_row`, `relation`, `lang`,
  `term`. Stałe `template_index`, `arg_index` i `uncertain` są
  w `SUMMARY.yaml`.
- `etymology_links.tsv` (174 wiersze): `record_row`, `link_index`,
  `display`, `lang`. Linki odłożone zostawiają luki w `link_index`.

Jak w `kaikki_plwiktionary`, kolumny o jednej wartości po odłożeniu wierszy
nie są zapisywane (`dropped_columns`):

| Tabela | Kolumna | Wartość |
| --- | --- | --- |
| `records.tsv` | `forms.form`, `forms.tags`, `senses.form_of.word` | pusta |
| `inflected_forms_alternatives.tsv` | `tags` | `["alternative"]` |
| `declinable_forms_alternatives.tsv` | `tags` | `["alternative"]` |
| `etymology_templates.tsv` | `template_index` | `0` |
| | `args.1` | `"pl"` |
| | `args.2` | `null` |
| | `args.3` | `null` |
| `etymology_nodes.tsv` | `template_name` | `"ety"` |
| | `node_id` | `1` |
| | `parent_node_id` | pusta |
| `etymology_links.tsv` | `target_page` | pusta, czyli z `display` |
| | `sense` | pusta |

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
- `head_templates.name` w `records.tsv` to `head` przy `args.1` = `pl`,
  a inaczej wynika z `pos`: `name` → `pl-proper noun`, `noun` →
  `pl-noun`, `adv` → `pl-adv`, `verb` → `pl-verb` (klucz
  `derived_head_name`).
- Szablon `ety`/`etymon` o indeksie 0 i `args.1` = `pl` odtwarzany jest
  z `etymology_nodes.tsv` (klucz `etymology_templates_file`). Rekord,
  którego węzeł jest w `deferred/`, nie dostaje tego szablonu (55 rekordów
  z `node_without_language`).
- `lang` i `sense` linku to części kotwicy rozdzielone pierwszym `:_`,
  ze spacjami zamiast `_`. Bez kotwicy `lang` pochodzi ze strony
  `Reconstruction:<język>/…`; taka strona z pustym `sense` nie miała
  kotwicy. Puste `target_page` to `display`, a dla `display` z `*`
  strona `Reconstruction:<lang>/<display bez *>`.

Pozostałe metadane (`derived_head_templates`, `constant_columns`,
słowniki) pozwalają odczytowi odtworzyć pełne aktywne rekordy.

Z aktywnej etymologii usuwane są identyczne szablony oraz pary
tekst–cel w `etymology_links`, z zachowaniem pierwszego wystąpienia.
Filtrowane są pomocnicze szablony `m-g`, `lit`, `yesno`, `ref`,
`mdash`, `etydate`, `glossary`, `lg` i `nonlemma`. Argumenty są oczyszczane z HTML i przypisów,
a język, termin, identyfikatory i relacje zagnieżdżone zachowywane
w tabeli węzłów. Różne drzewa etymologiczne pozostają odrębnymi
szablonami. Przypadki nieinterpretowalne trafiają do `deferred/`.

Kategorie administracyjne są usuwane według nazw i wzorców
`filtered_values` oraz `filtered_value_patterns`, w tym
`Pages with N entries`, `Pages with etymology trees` i
`Pages using catfix`. Kategorie językowe pozostają aktywne.

Pozostałe 151 603 rekordy trafiają do
`deferred/kaikki_enwiktionary/records.tsv`:

| `defer_reason` | Wiersze |
| --- | --- |
| `sparse_column` | 111 029 |
| `multi_element_list` | 36 394 |
| `missing_required_column` | 1 626 |
| `lemma_with_forms` (`forms.form` lub `forms.tags`) | 951 |
| `repeated_word` (hasło powtórzone w tabeli) | 662 |
| `repeated_sense_hash` (`senses.id.hash` powtórzony) | 740 |
| `lemma_with_form_of` | 51 |
| `etymology_node_modifier` | 32 |
| `self_referential_form_of` | 26 |
| `censored_spelling` (`*` w haśle) | 11 |
| `form_without_lemma` | 21 |
| `incomplete_etymology` | 21 |
| `malformed_conjugation` | 20 |
| `deferred_split_column` | 6 |
| `malformed_head_arg` | 4 |
| `contradictory_gender` (`animate` i `inanimate`) | 3 |
| `deferred_split_value` | 2 |
| `inconsistent_degree` | 2 |
| `empty_gloss` (tag `no-gloss`, `tatar`) | 1 |
| `inconsistent_head_tags` | 1 |

Powód `paradigm_mismatch` (formy `declinable_forms` niezgodne
z paradygmatem) nie dotyczy dziś żadnego wiersza.

Odłożone elementy, których rekord zostaje aktywny:

| Tabela | `defer_reason` | Liczba | Warunek |
| --- | --- | ---: | --- |
| `etymology_links.tsv` | `etymology_tree_link` | 272 | link występuje tylko w drzewie etymologicznym |
| | `comparison_link` | 40 | link występuje tylko w porównaniu |
| | `link_with_target_page` | 27 | strona celu nie wynika z `display` |
| | `link_with_sense` | 2 | link z kotwicą znaczenia |
| | `link_without_language` | 1 | link bez kotwicy i poza `Reconstruction:` |
| | `glossary_link` | 1 | termin z listy |
| | `multiple_links` | 96 | więcej niż jeden pozostały link rekordu |
| | `repeated_display` | 5 | `display` powtórzony w tabeli |
| `etymology_templates.tsv` | `template_of_other_language` | 34 | `args.1` inne niż `"pl"` |
| | `template_with_third_arg` | 36 | niepuste `args.3` |
| | `multiple_templates` | 16 | więcej niż jeden pozostały szablon rekordu |
| | `template_with_second_arg` | 13 | `args.2` inne niż `null` |
| `etymology_nodes.tsv` | `multiple_nodes` | 4 | więcej niż jeden węzeł rekordu |
| | `template_not_ety` | 4 | `template_name` inne niż `"ety"` |
| | `node_without_language` | 55 | puste `lang` |
| `inflected_forms_categories.tsv` | `multiple_categories` | 21 | powtórzone `inflected_row` (8 form) |
| `inflected_forms_alternatives.tsv` | `multiple_alternatives` | 8 | więcej niż jeden wariant formy |
| | `alternative_with_other_tags` | 4 | `tags` inne niż `["alternative"]` |
| `declinable_forms_alternatives.tsv` | `multiple_alternatives` | 10 | więcej niż jeden wariant formy |
| | `alternative_with_other_tags` | 9 | `tags` inne niż `["alternative"]` |
| `declinable_forms_forms.tsv` | `error_unrecognized_form`, `orphaned_table_header` | 16 250 | błędnie zinterpretowane formy |

Reguły `repeated_term` i `nested_node` węzłów nie mają dziś wierszy.
Nowe warunki (od `lemma_with_forms`, `link_with_target_page` i elementów
niżej) to decyzja użytkownika z 2026-12-25: odkładają także poprawne dane.
Z 2026-12-26 pochodzą: powtórzony `senses.id.hash` w `records.tsv`,
`multiple_templates`, `multiple_links`, `repeated_display` i warianty
w `declinable_forms_alternatives.tsv`, a także (piąta porcja)
`template_with_second_arg`, `node_without_language` i `multiple_categories`,
sprawdzane po pozostałych powodach. Powtórzenia są liczone po wszystkich
wcześniejszych odłożeniach, a przed tymi warunkami. Elementy rekordu
odłożonego w całości zostają tylko w `records.tsv`.

Powody linków są sprawdzane w kolejności z tabeli i każdy link ma jeden.
Reguły porównują `display` z `etymology_text`, który jest w wierszu tylko
na czas przetwarzania i nie trafia do żadnej tabeli. Drzewo to
`Etymology tree`, wiersze drzewa, `Polish <hasło>` i jeden wiersz opisu;
inny układ albo link spoza tekstu przerywa eksport. Porównanie zaczyna
się od `Compare`, `Cf.`, `See also`, `Cognate(s)` lub `Doublet of`,
a kończy na kropce, średniku, `ultimately`, `By surface analysis`,
`borrowed`, `derived`, `inherited` albo `, from`; nawias go nie kończy.

Pomiar z 2026-12-24 (przed i po oczyszczeniu tabel):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 2 131 → 1 808 | 16 → 9 | 335 071 → 229 994 |
| `inflected_forms.tsv` | 47 281 → 47 537 | 5 → 5 | 2 134 211 → 2 145 215 |
| `declinable_forms.tsv` | 1 649 → 1 647 | 7 → 4 | 622 956 → 63 581 |
| `etymology_nodes.tsv` | 540 → 501 | 9 → 7 | 24 594 → 18 961 |
| `etymology_links.tsv` | 2 608 → 2 507 | 5 → 6 | 118 840 → 90 683 |
| Łącznie aktywne (z pomocniczymi) | 57 358 → 57 610 | | 3 368 791 → 2 664 546 |

Pomiar z 2026-12-25 (odłożenie zepsutych danych i wartości wyliczalnych):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 1 808 → 1 787 | 9 → 8 | 229 994 → 173 979 |
| `etymology_links.tsv` | 2 507 → 1 169 | 6 | 90 683 → 35 722 |
| `inflected_forms.tsv` | 47 537 → 47 543 | 5 | 2 145 215 → 2 145 456 |
| Łącznie aktywne (z pomocniczymi) | 57 610 → 56 320 | | 2 664 546 → 2 554 673 |

Pomiar z 2026-12-25 (odłożenie wierszy z list użytkownika):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 1 787 → 657 | 8 → 5 | 173 979 → 25 295 |
| `inflected_forms.tsv` | 47 543 → 46 412 | 5 | 2 145 456 → 2 098 226 |
| `declinable_forms.tsv` | 1 647 → 1 625 | 4 | 63 581 → 62 791 |
| `inflected_forms_alternatives.tsv` | 261 → 157 | 3 → 2 | 8 660 → 2 723 |
| `etymology_templates.tsv` | 332 → 51 | 6 → 4 | 11 501 → 1 084 |
| `etymology_nodes.tsv` | 500 → 163 | 7 → 4 | 18 929 → 4 547 |
| `etymology_links.tsv` | 1 169 → 308 | 6 → 4 | 35 722 → 8 240 |
| Łącznie aktywne (z pomocniczymi) | 56 320 → 50 638 | | 2 554 673 → 2 242 392 |

Znikły `forms_tags_schemas.tsv`, `form_table_headers.tsv` i wyjątki
`records_form_exceptions.tsv`, `records_head_args2_exceptions.tsv`,
`records_inflection_template_exceptions.tsv`. Wiersze słów 00c (etap na
gałęzi): 97 627 → 83 011 wierszy.

Pomiar z 2026-12-26 (druga porcja warunków użytkownika):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `records.tsv` | 657 → 536 | 5 | 25 295 → 20 628 |
| `records_categories.tsv` | 509 → 414 | 2 | 12 949 → 10 590 |
| `declinable_forms_alternatives.tsv` | 37 → 18 | 3 → 2 | 1 380 → 334 |
| `etymology_templates.tsv` | 51 → 29 | 4 | 1 084 → 606 |
| `etymology_nodes.tsv` | 163 → 156 | 4 | 4 547 → 4 355 |
| `etymology_links.tsv` | 308 → 174 | 4 | 8 240 → 4 894 |
| Łącznie aktywne (z pomocniczymi) | 50 638 → 50 233 | | 2 242 392 → 2 230 156 |

Pomiar z 2026-12-26 (piąta porcja warunków użytkownika):

| Tabela | Wiersze | Kolumny | Bajty |
| --- | --- | --- | --- |
| `inflected_forms_categories.tsv` | 82 → 61 | 2 | 2 169 → 1 567 |
| `etymology_templates.tsv` | 29 → 16 | 4 → 2 | 606 → 207 |
| `etymology_nodes.tsv` | 156 → 101 | 4 | 4 355 → 2 860 |
| Łącznie aktywne (z pomocniczymi) | 50 233 → 50 144 | | 2 230 156 → 2 227 660 |

Wiersze w `deferred/kaikki_enwiktionary/records.tsv` zachowują
oryginalne kolumny przed rozpakowaniem list i obiektów oraz oryginalne
nazwy kategorii (w tym `categories.name`, `derived.*`, `related.*`,
`head_templates.args`, `inflection_templates.args`, wszystkie klucze
`etymology_templates.args.*` i odkładane kolumny `senses.*`). Z argumentów szablonów aktywne są tylko `etymology_templates.args.1`–`3`
(w aktywnych tabelach jako węzły i `dropped_columns`)
i `head_templates.args.1`; `head_templates.args.2` wynika
z reguł wyżej, a pozostałe klucze występują wyłącznie w `deferred/`. Tabele
aktywne nie zawierają kolumn z obiektami JSON.

Nie są zachowane: `lang` (zawsze `Polish`), `lang_code` (zawsze `pl`),
`wikipedia`, `meronyms`, `coordinate_terms`, `descendants`, `hyphenation`,
`hyphenations`, `info_templates`, `sounds`, `etymology_number`,
`etymology_text`, `etymology_templates.args.{text,tree}`, `senses.glosses`,
`original_title` i `source`, a także listy relacji `antonyms`, `hypernyms`,
`hyponyms` i `synonyms` i ich odpowiedniki w znaczeniach (`senses.synonyms`,
`senses.antonyms`, `senses.hypernyms`, `senses.hyponyms`). Te osiem kolumn
usunięto na wyraźną prośbę, choć czytał je etap 00c (dziś na gałęzi
`stage/00c_normalized_sources`), który nie dostaje już z nich relacji
znaczeniowych ani słów. Od 2026-12-20 wracają klucze, które czyta etap 00c:
`etymology_links`, `derived.sense`, `related.sense` oraz `senses.id`,
`senses.senseid`, `senses.qualifier` i `senses.topics`. Z `derived` i
`related` zostają `word`, `tags` i `sense`, z `categories` samo `name`, a z
`forms` pola `form`, `source`, `tags` i `raw_tags`. Nie ma też `expansion` w
`etymology_templates` i `head_templates` oraz większości kluczy `senses`.
Zapis te klucze przyjmuje, ale ich nie zapisuje.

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
| `senses.categories.name` | JSON, lista tekstów lub `null` | Rozpakowane nazwy merytorycznych kategorii jedynego znaczenia po usunięciu kategorii administracyjnych Wikisłownika (`filtered_values`, `filtered_value_patterns`) (`kind`, `source`, `_dis` są pomijane, a `parents`, `orig` i `langcode` tylko w `deferred/`). |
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
