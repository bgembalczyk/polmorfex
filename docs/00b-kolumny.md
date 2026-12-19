# Etap 00b: co zawiera każda kolumna

Opis tabel w `data/stages/00b_source_words/` według stanu z 2026-12-19
(15 źródeł, 16 tabel). Etap 00b nie interpretuje danych: każda tabela jest
kopią tabeli z etapu 00a (poza CCPL, zob. niżej), jeden wiersz na rekord, w tej samej
kolejności. Wartości kolumn pochodzą z oryginalnych źródeł, a liczby i
odsetki z pomiaru na danych (dla dużych tabel z próbki co n-tego wiersza,
oznaczone „ok.”).

## Wspólne zasady

- **Numer rekordu.** Tabela nie ma kolumny z numerem rekordu: wiersz
  *n* tabeli (bez nagłówka) to rekord *n* tabeli 00a, w tej samej
  kolejności. Tabela CCPL ma tę samą liczbę wierszy w tej samej kolejności,
  ale inne kolumny (zob. niżej).
- **Jedna tabela z kilku plików.** Źródło, którego pliki mają te same
  kolumny (CCPL: dwa archiwa), ma jedną tabelę z wierszami plik po pliku.
- **`dataset`** jest ostatnią kolumną każdej tabeli i zawsze zawiera
  identyfikator źródła (np. `sgjp`).
- **Typ komórki.** W kolumnach oznaczonych w tabelach jako *tekst* komórka
  zawiera zwykły tekst, a znaki sterujące, cudzysłów i ukośnik są zapisane
  jak w JSON-ie (`\t`, `\n`, `\"`, `\\`). W kolumnach *JSON* komórka
  zawiera zwarty tekst JSON (tekst w cudzysłowie, liczba, lista lub
  obiekt).
- **Pusta komórka** w kolumnie JSON oznacza, że rekord w 00a nie miał
  tego klucza. Wartość `null` jest zapisana jako `null`. W kolumnach
  tekstowych pusta komórka to pusty tekst. Brak klucza w kolumnie
  tekstowej nie wystąpił w żadnej tabeli.
- **Typ liczb w kolumnach tekstowych** nie jest zachowany. Liczba z 00a
  (np. numer `position` w plWordNet) trafia do komórki jako tekst, a typ
  wynika z opisu kolumny.
- **Próbki** `sample_<tabela>.tsv` mają dodatkową ostatnią kolumnę
  `sources` z identyfikatorem źródła. Dla źródeł bez publicznej licencji
  pliki próbek są puste.
- **Układ plików.** Źródło z jednym plikiem ma `<źródło>/<tabela>.tsv`
  (np. `sgjp/records.tsv`). `plwordnet` ma dwie tabele, a `ccpl` jedną
  wspólną dla obu archiwów.

Źródła wyłączone domyślnie (`DISABLED_BY_DEFAULT`) nie mają tabel w 00b,
dopóki nie wskaże się ich w `--config`.

## Słowniki fleksyjne

### sgjp (`sgjp/records.tsv`, 7 458 563 wierszy)

Słownik gramatyczny języka polskiego: jedna forma wyrazu na wiersz.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Forma wyrazu, np. `Anatolkom`, `Jaworach`. |
| `lemma` | tekst | Lemat, w razie potrzeby z dodatkiem po dwukropku (kod homonimu i klasy fleksyjnej SGJP), np. `Bedra:Sm1`, `AA:Sm1_pt`. Dodatek ma ok. 19% lematów w pierwszych 3 mln wierszy. |
| `tag` | tekst | Tag morfosyntaktyczny SGJP/NKJP, np. `subst:pl:dat:m1`, `subst:sg:inst:m1`. W próbce ponad 480 różnych tagów. |
| `name_category` | tekst | Kategoria nazwy: `nazwa_pospolita`, `nazwisko`, `nazwa_geograficzna`, `imię` i inne (ok. 30 wartości). Puste w ok. 64% wierszy. |
| `qualifier` | tekst | Kwalifikator użycia, np. `daw.`, `przest.`, `rzad.`, `pot.` (ponad 200 różnych wartości w próbce). Puste w ok. 86% wierszy. |
| `dataset` | tekst | `sgjp`. |

### polimorf (`polimorf/records.tsv`, 8 505 685 wierszy)

PoliMorf (SGJP z Morfologikiem) ma te same kolumny o tym samym znaczeniu co
`sgjp`: `form`, `lemma`, `tag`, `name_category`
(puste w ok. 62%), `qualifier` (puste w ok. 86%) i `dataset` (`polimorf`).
Lematy PoliMorf są zapisane bez dodatków po dwukropku (w pierwszych 3 mln wierszy żaden nie ma dwukropka), w przeciwieństwie do SGJP.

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

Polska sieć słowotwórcza 0.5: drzewo „słowo pochodzi od słowa”.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `node_id` | tekst | Numer węzła (liczba), unikalny w pliku. |
| `word` | tekst | Słowo tego węzła. Cztery słowa zaczynają się od `+` (elementy złożeń). |
| `field_3` | tekst | Kopia kolumny `word`: w całym pliku identyczna. Źródło nie podaje nazwy tej kolumny. |
| `field_4` | tekst | Zawsze pusta. |
| `parent_id` | tekst | `node_id` słowa, od którego pochodzi to słowo. Puste (ok. 28%), gdy słowo jest korzeniem. |
| `dataset` | tekst | `polish_wfn`. |

### unisegments_metamorphosis (`unisegments_metamorphosis/records.tsv`, 200 wierszy)

Ręczna segmentacja morfologiczna 200 form (UniSegments 1.5).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Segmentowana forma, np. `angela`, `nim`. |
| `lemma` | tekst | Lemat; kilka lematów jednej formy rozdziela `\|`. |
| `upos` | tekst | Część mowy w Universal Dependencies (`NOUN`, `VERB`, `ADJ`, `DET` itd.); przy kilku lematach po jednej na lemat, rozdzielone `\|`. |
| `segmentation` | tekst | Segmentacja zapisana tekstem, np. `angel + a`. |
| `annotation_json` | JSON zapisany jako tekst z ucieczką | Obiekt z m.in. kluczami `PPM`, `UD_feats`, `annot_name` i `segmentation` (lista obiektów z `span`, czyli indeksami znaków formy). Komórka to tekst z ucieczką cudzysłowów (`\"`), więc czytnik najpierw cofa ucieczkę, a potem parsuje JSON. |
| `dataset` | tekst | `unisegments_metamorphosis`. |

### wiktionary_prefixes (`wiktionary_prefixes/records.tsv`, 317 wierszy)

Przedrostki wyciągnięte z angielskiego i polskiego Wikisłownika. Znak `-`
oznacza pustą wartość.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `prefix` | tekst | Przedrostek, np. `a`, `aero`, `afro`. |
| `variants` | tekst | Warianty przedrostka (`-` w ok. 91%). |
| `meaning_en` | tekst | Znaczenie z angielskiego Wikisłownika. |
| `meaning_pl` | tekst | Znaczenie z polskiego Wikisłownika (`-` w ok. 59%). |
| `source_languages` | tekst | Kody języków pochodzenia według angielskiego Wikisłownika, np. `grc`, `la`, `zlw-opl`. |
| `etymology_pl` | tekst | Etymologia z polskiego Wikisłownika (`-` w ok. 70%). |
| `examples` | tekst | Słowa z przykładów użycia, rozdzielone przecinkami. |
| `sources` | tekst | Skąd pochodzi wpis: `en`, `pl` lub `en,pl`. |
| `revid_en` | tekst | Numer wersji strony w angielskim Wikisłowniku. |
| `revid_pl` | tekst | Numer wersji strony w polskim Wikisłowniku. |
| `dataset` | tekst | `wiktionary_prefixes`. |

### wiktionary_suffixes (`wiktionary_suffixes/records.tsv`, 3 461 wierszy)

Przyrostki z tych samych źródeł, z kolumnami jak w przedrostkach, ale
zamiast `prefix` jest:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `suffix` | tekst | Przyrostek, np. `a`, `ach`, `achna`. |
| `kind` | tekst | `suffix`, `suffix_form` (odmieniona forma przyrostka) lub `suffix,suffix_form`. Większość to `suffix_form` (ok. 87%). |

Pozostałe kolumny (`variants`, `meaning_en`, `meaning_pl`,
`source_languages`, `etymology_pl`, `examples`, `sources`, `revid_en`,
`revid_pl`, `dataset`) znaczą to samo co w przedrostkach. Prawie wszystkie
pola z polskiego Wikisłownika są puste (`-`), bo tylko niewielka część
wpisów pochodzi z tego źródła.

### klauze_dog_names (`klauze_dog_names/records.tsv`, 110 wierszy)

Nieoficjalne nazwy ras psów z artykułu o socjolekcie miłośników psów.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `derivative` | tekst | Nazwa slangowa, np. `anatolek`, `bigielek`. |
| `gloss` | tekst | Nazwa rasy, którą oznacza (często kilka słów), np. `owczarek anatolijski`. |
| `type` | tekst | Sposób tworzenia: `sufiksacja` (61), `sufiksacja (suki)` (15), `neosemantyzm` (11), `skrótowiec` (9), `elipsa` (5), `derywacja paradygmatyczna` (5), `dezintegracja` (4). |
| `affix` | tekst | Użyty formant, np. `-ek`, `-ka`, `-ik`. Puste (ok. 29%), gdy artykuł go nie podaje. |
| `dataset` | tekst | `klauze_dog_names`. |

## Korpusy

### nkjp1m (`nkjp1m/records.tsv`, 85 662 wiersze)

Jeden wiersz to jedno zdanie. Wszystkie kolumny z wyjątkiem `dataset` to
JSON. Kolumny z listami są równoległe: element o numerze *i* opisuje
*i*-ty token zdania.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `cposes` | JSON, lista tekstów | Gruba część mowy tokenu: `N`, `V`, `A`, `Adv`, `Conj`, `Prep`, `Punct` itd. |
| `lemmas` | JSON, lista tekstów | Lemat każdego tokenu. |
| `nkjp_ids` | JSON, lista tekstów | Identyfikatory tokenów w oryginalnym korpusie, np. `morph_1.1-seg`. |
| `nkjp_par` | JSON, tekst | Identyfikator akapitu, np. `morph_1-p`. |
| `nkjp_sent` | JSON, tekst | Identyfikator zdania, np. `morph_1.49-s`. |
| `nkjp_text` | JSON, tekst | Identyfikator tekstu źródłowego, np. `NKJP_1M_1303900001`. |
| `nps` | JSON, lista wartości logicznych | `true`, gdy przed tokenem nie ma spacji (aglutynanty `-em`, `-eś`, partykuła `by`). |
| `poses` | JSON, lista tekstów | Klasa fleksyjna tokenu: `subst`, `praet`, `adj`, `interp` itd. |
| `split` | JSON, tekst | Podział zbioru: `train` (68 943), `validation` (7 755), `test` (8 964). Kolumnę dodał etap 00a. |
| `tags` | JSON, lista tekstów | Pełny tag morfosyntaktyczny tokenu, np. `subst:sg:nom:m1`, `praet:sg:f:imperf`. |
| `tokens` | JSON, lista tekstów | Formy tokenów zdania, w kolejności. |
| `dataset` | tekst | `nkjp1m`. |

### ccpl (`ccpl/records.tsv`, 48 283 wiersze)

Korpus Colloquial Polish (CCPL), w formacie CCL XML. Jedyna tabela, którą
00b przekształca: `record` z 00a jest rozbity na kolumny według tagów
tuż pod zdaniem, a kolumny `member`, `layer`, `node_path` i `tag` z 00a
nie są zachowane. Jeden wiersz to jedno zdanie (lub dokument bez zdań),
najpierw wiersze z `CCPL_rev_2.zip` (23 990), potem z `ccpl-3.05.zip`
(24 293). Bez kolumny `member` nie widać, z którego dokumentu i archiwum
pochodzi wiersz. 5 987 dokumentów występuje w obu archiwach i każdy
wiersz takiego dokumentu jest w tabeli dwa razy.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `id` | tekst | Identyfikator zdania, np. `sent1`; puste dla wierszy bez zdania. |
| `tok` | JSON, lista obiektów | Tokeny zdania w kolejności. Każdy to element `tok` z kluczami `tag`, `text`, `tail`, `children`: `orth` (forma), `lex` (lemat w `base`, tag NKJP w `ctag`, `disamb="1"` przy wybranej interpretacji) i, w części tokenów, `ann` (kanały nazw własnych `nam_*`, w `CCPL_rev_2` też `user`, `osoba`, `inne`, `www`, `miejsce`). Puste, gdy zdanie nie ma tokenów bezpośrednio pod sobą. |
| `ns` | JSON, lista liczb | Dla każdego znacznika `ns` („bez spacji”) numer tokenu (od 0), po którym stoi. Znacznik pomiędzy tokenami 4 i 5 daje liczbę 4, a przed pierwszym tokenem -1. Puste, gdy `ns` nie ma (ok. 5% wierszy). |
| `lex` | JSON, lista obiektów | Element `lex` stojący bezpośrednio pod zdaniem, a nie pod tokenem (2 wiersze). |
| `chunk` | JSON, lista obiektów | Elementy `chunk` stojące bezpośrednio pod zdaniem; tokeny są wewnątrz nich (2 wiersze). |
| `parse_error` | JSON, tekst | Komunikat błędu, gdy dokumentu nie dało się sparsować (10 wierszy). W pozostałych puste. |
| `raw_xml` | JSON, tekst | Surowy tekst XML takiego dokumentu. W pozostałych puste. |
| `dataset` | tekst | `ccpl`. |

Tekst i przerwy wokół elementów zdania (`text`, `tail`, w całym zbiorze
tylko białe znaki) oraz atrybuty zdania poza `id` nie są zachowane;
zapis odmawia, gdyby w nich było coś innego niż białe znaki, i gdyby
pod zdaniem pojawił się tag bez kolumny.

### korba (`korba/records.tsv`, 1 859 411 wierszy)

Ręcznie anotowany podkorpus KORBA (teksty z XVII i XVIII wieku, TEI). Jeden
wiersz to jeden element z jednej z trzech warstw dokumentu.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `member` | tekst | Plik w archiwum, np. `TEI/TEI_korba1/AktaPozn_I_1/ann_morphosyntax.xml`. |
| `layer` | tekst | Warstwa: `ann_morphosyntax.xml` (924 420), `ann_segmentation.xml` (924 523) lub `text.xml` (10 468). |
| `node_path` | tekst | Położenie elementu w drzewie dokumentu. |
| `tag` | tekst | `seg` (warstwy anotacji) lub `ab` (blok tekstu). |
| `id` | tekst | `xml:id` elementu, np. `morph_8.269-seg`, `segm_5.98-seg`. |
| `record` | JSON, obiekt | Element TEI (nazwy z przestrzenią nazw `{http://www.tei-c.org/ns/1.0}`) z kluczami `tag`, `attributes`, `text`, `tail`, `children`. W warstwie morfosyntaktycznej segment ma `orth`, `translit`, listę interpretacji z `base`, `ctag`, `msd` oraz wybór (`disamb`, `choice`). W warstwie segmentacji segment ma `corresp` ze wskazaniem zakresu znaków w bloku tekstu i element `w` z tekstem tokenu. |
| `dataset` | tekst | `korba`. |

## Słowniki i sieci semantyczne

### obserwatorium_uw (`obserwatorium_uw/records.tsv`, 2 903 wiersze)

Słownik neologizmów polskich Obserwatorium Językowego UW. Jedno hasło na
wiersz; wszystkie kolumny z wyjątkiem `dataset` to JSON.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `fields` | JSON, lista obiektów | Pola redakcyjne hasła: `label`, `text` i `html`. Występują m.in. `Hasło zgłoszone`, `Hasło opublikowane`, `Zgłoszenie hasła`, `Opracowanie hasła` (z autorami haseł), `Odsyłacze`, `Informacje dodatkowe`, `Wymowa`, `Warianty`. |
| `headword` | JSON, tekst | Hasło, np. `smartfonistka`. 14 haseł występuje dwukrotnie. |
| `headword_source` | JSON, tekst | `definition`, gdy puste hasło odzyskano z wyróżnionego słowa w definicji (3 wiersze). W pozostałych puste. |
| `id` | JSON, liczba | Numer hasła w serwisie. |
| `lookup_url` | JSON, tekst | Adres użyty do pobrania hasła o wspólnym lub uszkodzonym adresie stałym (1 wiersz). W pozostałych puste. |
| `senses` | JSON, lista obiektów | Znaczenia hasła (0–5, 552 hasła nie mają żadnego). Każde ma `tags` i `fields` z etykietami `Definicja`, `Przykłady użycia`, `Odsyłacze`, `Warianty`, `Informacja gramatyczna`, `Wymowa`. |
| `tags` | JSON, lista obiektów | Etykiety hasła `{"label": …}`, np. `Jednostka ciągła`, `Derywat prosty`, `Pochodzenie angielskie`, `Zarejestrowane w 2021` (45 różnych). |
| `url` | JSON, tekst | Adres strony hasła. |
| `dataset` | tekst | `obserwatorium_uw`. |

### plwordnet, tabela lexical_entries (`plwordnet/lexical_entries.tsv`, 196 528 wierszy)

Słowosieć 5.0 w formacie WN-LMF. Jeden wiersz to jedno hasło leksykalne.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexicon` | tekst | Zawsze `plwn`. |
| `position` | tekst | Numer porządkowy elementu w pliku XML (liczba). |
| `id` | tekst | Identyfikator hasła, np. `plwn-ent-1`. |
| `written_form` | tekst | Zapis lematu, np. `dedlajn`, `zdolność aportowa`. |
| `part_of_speech` | tekst | `n` (ok. 70%), `a`, `v`, `r`. |
| `record` | JSON, obiekt | Element `LexicalEntry` z kluczami `tag`, `attributes`, `text`, `tail`, `children`. Dzieci to `Lemma`, jedno lub więcej `Sense` (z odnośnikiem `synset` do synsetu, relacjami `SenseRelation` i przykładami `Example`). |
| `dataset` | tekst | `plwordnet`. |

### plwordnet, tabela synsets (`plwordnet/synsets.tsv`, 231 449 wierszy)

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexicon` | tekst | Zawsze `plwn`. |
| `position` | tekst | Numer porządkowy elementu w pliku XML (liczba), liczony dalej po hasłach, np. 196529. |
| `id` | tekst | Identyfikator synsetu, np. `plwn-syn-f412a38f-aac4-11ed-aae5-0242ac130002`. |
| `record` | JSON, obiekt | Element `Synset` z atrybutami (`id`, `ili`, `partOfSpeech`) i dziećmi: `Definition` oraz relacje `SynsetRelation` (`hypernym`, `hyponym`, `attribute`, `also` i inne) z celem w atrybucie `target`. |
| `dataset` | tekst | `plwordnet`. |

## Słowniki Wikisłownika (Kaikki)

Kaikki to wyciągi z Wikisłownika (Wiktextract). Jeden wiersz to jedno
hasło w jednej części mowy. Wszystkie kolumny z wyjątkiem
`dataset` to JSON. Klucz, którego rekord nie miał, daje pustą komórkę.
Odsetki pustych komórek są z próbki co n-tego wiersza.

### kaikki_plwiktionary (`kaikki_plwiktionary/records.tsv`, 126 815 wierszy)

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `word` | JSON, tekst | Hasło. |
| `lang` | JSON, tekst | Zawsze `język polski`. |
| `lang_code` | JSON, tekst | Zawsze `pl`. |
| `pos` | JSON, tekst | Część mowy po angielsku: `noun`, `adj`, `verb`, `name` i inne (ok. 25 wartości). |
| `pos_title` | JSON, tekst | Część mowy po polsku jak na stronie: `rzeczownik`, `przymiotnik`, `czasownik`, `nazwa własna` itd. (ok. 43 wartości). |
| `senses` | JSON, lista obiektów | Znaczenia: `glosses` (definicje), `sense_index` (numer w polskim Wikisłowniku, np. `1.1`), `id`, a przy części także `examples`, `topics`, `tags`. |
| `forms` | JSON, lista obiektów | Formy odmienione: `form`, `tags` lub `raw_tags`, czasem `sense_index`. Puste w ok. 30%. |
| `tags` | JSON, lista tekstów | Cechy hasła, np. `feminine`, `neuter`, `masculine`. Puste w ok. 16%. |
| `raw_tags` | JSON, lista tekstów | Cechy w brzmieniu ze strony, np. `sposobu`, `dokonana`. Puste w ok. 98%. |
| `sounds` | JSON, lista obiektów | Wymowa: `ipa` i pliki dźwiękowe (`audio`, `ogg_url`, `mp3_url`, `wav_url`). Puste w ok. 20%. |
| `hyphenations` | JSON, lista obiektów | Podział na sylaby w `parts`. Puste w ok. 98%. |
| `etymology_texts` | JSON, lista tekstów | Fragmenty etymologii. Puste w ok. 62%. |
| `etymology_links` | JSON, lista par tekstów | Odnośniki z etymologii (tekst i cel). Puste w ok. 64%. |
| `categories` | JSON, lista obiektów | Kategorie strony: `name`, `kind`, `parents`, `source`. |
| `synonyms`, `antonyms`, `hypernyms`, `hyponyms`, `holonyms`, `meronyms` | JSON, lista obiektów | Relacje semantyczne: `word`, najczęściej `sense_index`, czasem `tags`. Puste od ok. 69% (synonimy) do 99% (meronimy). |
| `related` | JSON, lista obiektów | Wyrazy pokrewne: `word` i `tags` lub `sense_index`. Puste w ok. 27%. |
| `proverbs` | JSON, lista obiektów | Przysłowia i frazeologizmy: `word`. Puste w ok. 94%. |
| `translations` | JSON, lista obiektów | Tłumaczenia: `lang_code`, `lang`, `word`, `sense_index`, czasem `tags`. Puste w ok. 44%. |
| `dataset` | tekst | `kaikki_plwiktionary`. |

### kaikki_enwiktionary (`kaikki_enwiktionary/records.tsv`, 200 176 wierszy)

Polskie hasła angielskiego Wikisłownika, z innym zestawem pól.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `word` | JSON, tekst | Hasło. |
| `lang`, `lang_code` | JSON, tekst | Zawsze `Polish` i `pl`. |
| `pos` | JSON, tekst | Część mowy: `noun`, `verb`, `name`, `adj` i inne (ok. 20 wartości). |
| `senses` | JSON, lista obiektów | Znaczenia: `glosses`, a także `tags`, `topics`, `links`, `form_of`, `categories`, `id`. |
| `forms` | JSON, lista obiektów | Formy: `form`, `tags`, `source`. Puste w ok. 51%; wartości `no-table-tags` i podobne są znacznikami szablonu odmiany. |
| `sounds` | JSON, lista obiektów | Wymowa: `ipa`, `rhymes`, `note`, `homophone`. |
| `hyphenation`, `hyphenations` | JSON | Podział na sylaby: lista tekstów (`hyphenation`) i lista obiektów z `parts` (`hyphenations`). Puste w ok. 7%. |
| `etymology_text` | JSON, tekst | Etymologia. Puste w ok. 52%. |
| `etymology_number` | JSON, tekst | Numer etymologii hasła o kilku etymologiach (puste w ok. 96%). |
| `etymology_templates` | JSON, lista obiektów | Szablony etymologii: `name`, `args`, `expansion`. Puste w ok. 55%. |
| `etymology_links` | JSON, lista par tekstów | Odnośniki z etymologii. Puste w ok. 59%. |
| `head_templates` | JSON, lista obiektów | Szablony nagłówka hasła z rozwinięciem. |
| `inflection_templates` | JSON, lista obiektów | Szablony odmiany, np. `pl-decl-noun-f`. Puste w ok. 62%. |
| `info_templates` | JSON, lista obiektów | Rzadkie szablony informacyjne (ok. 1%). |
| `categories` | JSON, lista obiektów | Kategorie na poziomie hasła (większość kategorii jest w `senses`). Puste w ok. 98%. |
| `derived`, `related`, `descendants`, `coordinate_terms` | JSON, lista obiektów | Wyrazy pochodne, pokrewne, potomkowie w innych językach i terminy współrzędne. Puste w 95–99%. |
| `synonyms`, `antonyms`, `hypernyms`, `hyponyms`, `meronyms` | JSON, lista obiektów | Relacje, głównie z tezaurusa (`source` z `Thesaurus:…`). Prawie zawsze puste (99%). |
| `wikipedia` | JSON, lista tekstów | Tytuły powiązanych haseł Wikipedii. Puste w ok. 99%. |
| `source`, `original_title` | JSON, tekst | Pojawiają się w pojedynczych rekordach (2 w próbce 66 726 wierszy), np. `thesaurus` i `a/languages M to Z`. |
| `dataset` | tekst | `kaikki_enwiktionary`. |
