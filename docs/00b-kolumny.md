# Etap 00b: co zawiera każda kolumna

Opis tabel w `data/stages/00b_source_words/` według stanu z 2026-12-19
(15 źródeł, 16 tabel). Etap 00b nie interpretuje danych: każda tabela jest
kopią tabeli z etapu 00a, jeden wiersz na rekord, w tej samej kolejności.
Tabele 12 źródeł mają jednak inne kolumny niż w 00a: bez części kolumn
(`kaikki_enwiktionary`, `kaikki_plwiktionary`, `korba`, `nkjp1m`,
`obserwatorium_uw`, `polish_wfn`, `wiktionary_prefixes`,
`wiktionary_suffixes`), z kluczami JSON jako kolumnami (`kaikki_*`,
`korba`, `obserwatorium_uw`, `unisegments_metamorphosis`) albo z rozbitym
rekordem (`ccpl`). Zob. opisy źródeł niżej. Wartości kolumn pochodzą z oryginalnych źródeł, a liczby i
odsetki z pomiaru na danych (dla dużych tabel z próbki co n-tego wiersza,
oznaczone „ok.”).

## Wspólne zasady

- **Numer rekordu.** Tabela nie ma kolumny z numerem rekordu: wiersz
  *n* tabeli (bez nagłówka) to rekord *n* tabeli 00a, w tej samej
  kolejności. Tabele ze zmienionymi kolumnami mają tę samą liczbę wierszy w tej
  samej kolejności.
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

Polska sieć słowotwórcza 0.5: drzewo „słowo pochodzi od słowa”. Z pliku
źródłowego nie zachowano dwóch kolumn bez nazwy, `field_3` (kopii
`word`) i `field_4` (zawsze pustej).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `node_id` | tekst | Numer węzła (liczba), unikalny w pliku. |
| `word` | tekst | Słowo tego węzła. Cztery słowa zaczynają się od `+` (elementy złożeń). |
| `parent_id` | tekst | `node_id` słowa, od którego pochodzi to słowo. Puste (ok. 28%), gdy słowo jest korzeniem. |
| `dataset` | tekst | `polish_wfn`. |

### unisegments_metamorphosis (`unisegments_metamorphosis/records.tsv`, 200 wierszy)

Ręczna segmentacja morfologiczna 200 form (UniSegments 1.5). Obiekt
`annotation_json` z 00a jest rozbity na kolumny `annotation_json.klucz`;
każda komórka to wartość JSON danego klucza. Tabela odmawia obiektu z
innym kluczem lub bez obiektu.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Segmentowana forma, np. `angela`, `nim`. |
| `lemma` | tekst | Lemat; kilka lematów jednej formy rozdziela `\|`. |
| `upos` | tekst | Część mowy w Universal Dependencies (`NOUN`, `VERB`, `ADJ`, `DET` itd.); przy kilku lematach po jednej na lemat, rozdzielone `\|`. |
| `segmentation` | tekst | Segmentacja zapisana tekstem, np. `angel + a`. |
| `annotation_json.PPM` | JSON, tekst | Liczba zapisana tekstem, np. `"7.1"`. |
| `annotation_json.UD_feats` | JSON, tekst | Cechy Universal Dependencies, np. `"Case=Nom\|Gender=Fem\|Number=Sing"`. |
| `annotation_json.annot_name` | JSON, tekst | Nazwa anotacji, np. `"Metamorphosis-lang:pol-batch:pilot1-item:0177-by:???"`. |
| `annotation_json.segmentation` | JSON, lista obiektów | Morfy formy: obiekt z kluczem `span`, czyli listą indeksów znaków. |
| `dataset` | tekst | `unisegments_metamorphosis`. |

### wiktionary_prefixes (`wiktionary_prefixes/records.tsv`, 317 wierszy)

Przedrostki wyciągnięte z angielskiego i polskiego Wikisłownika. Znak `-`
oznacza pustą wartość. Numery wersji stron (`revid_en`, `revid_pl`) nie
są zachowane.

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
| `dataset` | tekst | `wiktionary_prefixes`. |

### wiktionary_suffixes (`wiktionary_suffixes/records.tsv`, 3 461 wierszy)

Przyrostki z tych samych źródeł, z kolumnami jak w przedrostkach (też bez
`revid_en` i `revid_pl`), ale zamiast `prefix` jest:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `suffix` | tekst | Przyrostek, np. `a`, `ach`, `achna`. |
| `kind` | tekst | `suffix`, `suffix_form` (odmieniona forma przyrostka) lub `suffix,suffix_form`. Większość to `suffix_form` (ok. 87%). |

Pozostałe kolumny (`variants`, `meaning_en`, `meaning_pl`,
`source_languages`, `etymology_pl`, `examples`, `sources`, `dataset`)
znaczą to samo co w przedrostkach. Prawie wszystkie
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
*i*-ty token zdania. Identyfikatory z oryginalnego korpusu (`nkjp_ids`,
`nkjp_par`, `nkjp_sent`, `nkjp_text`) nie są zachowane.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `cposes` | JSON, lista tekstów | Gruba część mowy tokenu: `N`, `V`, `A`, `Adv`, `Conj`, `Prep`, `Punct` itd. |
| `lemmas` | JSON, lista tekstów | Lemat każdego tokenu. |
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
wiersz to jeden element z jednej z trzech warstw dokumentu. Kolumna
`member` (plik w archiwum) nie jest zachowana. Dokumenty (2 091) idą
jeden po drugim, a każdy ma warstwy w kolejności `ann_morphosyntax.xml`,
`ann_segmentation.xml`, `text.xml`; nowy dokument zaczyna się od wiersza
warstwy morfosyntaktycznej po innej warstwie. Zapis sprawdza to względem
`member` i odmawia, gdyby dokumentów z warstwą segmentacji nie dało się
tak rozdzielić. Obiekt `record` jest rozbity na kolumny `record.klucz`
(pusta komórka, gdy element nie ma klucza).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `layer` | tekst | Warstwa: `ann_morphosyntax.xml` (924 420), `ann_segmentation.xml` (924 523) lub `text.xml` (10 468). |
| `node_path` | tekst | Położenie elementu w drzewie dokumentu. |
| `tag` | tekst | `seg` (warstwy anotacji) lub `ab` (blok tekstu). |
| `id` | tekst | `xml:id` elementu, np. `morph_8.269-seg`, `segm_5.98-seg`. |
| `record.tag` | JSON, tekst | Nazwa elementu TEI z przestrzenią nazw, np. `{http://www.tei-c.org/ns/1.0}seg`. |
| `record.attributes` | JSON, obiekt | Atrybuty elementu, np. `xml:id` i `corresp`. W warstwie segmentacji `corresp` wskazuje zakres znaków w bloku tekstu, a w morfosyntaktycznej segment segmentacji. |
| `record.text` | JSON, tekst | Tekst elementu (głównie białe znaki, w bloku `ab` treść). Brak klucza daje pustą komórkę. |
| `record.tail` | JSON, tekst | Tekst po elemencie. |
| `record.children` | JSON, lista obiektów | Elementy zagnieżdżone. W warstwie morfosyntaktycznej `fs` z `orth`, `translit`, interpretacjami (`base`, `ctag`, `msd`) i wyborem (`disamb`, `choice`); w warstwie segmentacji element `w` z tekstem tokenu. |
| `dataset` | tekst | `korba`. |

## Słowniki i sieci semantyczne

### obserwatorium_uw (`obserwatorium_uw/records.tsv`, 2 903 wiersze)

Słownik neologizmów polskich Obserwatorium Językowego UW. Jedno hasło na
wiersz. Numer hasła (`id`), adres hasła (`url`) i adres pomocniczy
(`lookup_url`) nie są zachowane. Listy obiektów `fields`, `senses` i
`tags` mają kolumny `kolumna.klucz`, w których komórka to lista JSON
wartości danego klucza, po jednej na element (`null`, gdy element nie
ma klucza).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `fields.label` | JSON, lista tekstów | Nazwy pól redakcyjnych hasła, m.in. `Hasło zgłoszone`, `Hasło opublikowane`, `Zgłoszenie hasła`, `Opracowanie hasła`, `Odsyłacze`, `Informacje dodatkowe`, `Wymowa`, `Warianty`. |
| `fields.text` | JSON, lista tekstów | Treść pól jako zwykły tekst. |
| `fields.html` | JSON, lista tekstów | Treść pól jako HTML. |
| `headword` | JSON, tekst | Hasło, np. `smartfonistka`. 14 haseł występuje dwukrotnie. |
| `headword_source` | JSON, tekst | `definition`, gdy puste hasło odzyskano z wyróżnionego słowa w definicji (3 wiersze). W pozostałych puste. |
| `senses.tags` | JSON, lista list | Etykiety każdego znaczenia (lista obiektów `{"label": …}`). Wiersz bez znaczeń (552 hasła) ma `[]`. |
| `senses.fields` | JSON, lista list | Pola każdego znaczenia (lista obiektów z `label`, `text`, `html`): `Definicja`, `Przykłady użycia`, `Odsyłacze`, `Warianty`, `Informacja gramatyczna`, `Wymowa`. |
| `tags.label` | JSON, lista tekstów | Etykiety hasła, np. `Jednostka ciągła`, `Derywat prosty`, `Pochodzenie angielskie`, `Zarejestrowane w 2021` (45 różnych). |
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

Tabela ma 74 kolumny. Kolumny `lang` (zawsze `język polski`),
`lang_code` (zawsze `pl`), `proverbs` i `translations` nie są
zachowane. Każda z 12 kolumn z listą obiektów jest rozbita na kolumny
`kolumna.klucz`, a komórka to lista JSON wartości danego klucza, po
jednej na obiekt, w tej samej kolejności (`null`, gdy obiekt nie ma
klucza; pusta komórka, gdy hasło nie miało kolumny; `[]` przy pustej
liście). Zasady są takie same jak w `kaikki_enwiktionary`.

| Kolumny | Zawartość |
| --- | --- |
| `senses.glosses`, `senses.sense_index`, `senses.examples`, `senses.id`, `senses.topics`, `senses.notes`, `senses.raw_tags`, `senses.tags`, `senses.form_of`, `senses.categories`, `senses.attestations` | Znaczenia hasła (174 192 obiekty): definicje, numer znaczenia w polskim Wikisłowniku (np. `1.1`), przykłady, dziedziny, uwagi, cechy, odesłania do podstawy i kategorie. |
| `forms.form`, `forms.tags`, `forms.sense_index`, `forms.raw_tags` | Formy odmienione hasła (2 233 092 obiekty) z cechami. Puste w ok. 30%. |
| `sounds.ipa`, `sounds.tags`, `sounds.audio`, `sounds.ogg_url`, `sounds.mp3_url`, `sounds.wav_url`, `sounds.oga_url`, `sounds.homophone`, `sounds.sense_index` | Wymowa: zapis IPA i pliki dźwiękowe. Puste w ok. 20%. |
| `categories.name`, `categories.kind`, `categories.parents`, `categories.source`, `categories.orig` | Kategorie strony. |
| `synonyms.*`, `antonyms.*`, `hypernyms.*`, `hyponyms.*`, `holonyms.*`, `meronyms.*`, `related.*` | Relacje semantyczne i wyrazy pokrewne: `word`, `sense_index`, `tags`, `raw_tags`, `topics`, a w `synonyms` i `related` także `translation`. Puste od ok. 27% (`related`) do 99% (`meronyms`). |
| `hyphenations.parts` | Podział na sylaby (lista list części). Puste w ok. 98%. |

Kolumny, które nie były listami obiektów, zostały jak były:

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `word` | JSON, tekst | Hasło. |
| `pos` | JSON, tekst | Część mowy po angielsku: `noun`, `adj`, `verb`, `name` i inne (ok. 25 wartości). |
| `pos_title` | JSON, tekst | Część mowy po polsku jak na stronie: `rzeczownik`, `przymiotnik`, `czasownik`, `nazwa własna` itd. (ok. 43 wartości; puste w 42 hasłach). |
| `tags` | JSON, lista tekstów | Cechy hasła, np. `feminine`, `neuter`, `masculine`. Puste w ok. 16%. |
| `raw_tags` | JSON, lista tekstów | Cechy w brzmieniu ze strony, np. `sposobu`, `dokonana`. Puste w ok. 98%. |
| `etymology_texts` | JSON, lista tekstów | Fragmenty etymologii. Puste w ok. 62%. |
| `etymology_links` | JSON, lista par tekstów | Odnośniki z etymologii (tekst i cel). Puste w ok. 64%. |
| `dataset` | tekst | `kaikki_plwiktionary`. |

### kaikki_enwiktionary (`kaikki_enwiktionary/records.tsv`, 200 176 wierszy)

Polskie hasła angielskiego Wikisłownika. Tabela jest drugą, którą 00b
przekształca: 18 kolumn z 00a, których wartością jest lista obiektów,
zostało rozbitych na kolumny `kolumna.klucz`, a kolumny `lang`
(zawsze `Polish`), `lang_code` (zawsze `pl`) i `wikipedia` (tytuły
artykułów Wikipedii, 283 hasła) nie są zachowane. Tabela ma 123 kolumny
(w 00a było 30).

**Kolumny `kolumna.klucz`.** Komórka to lista JSON wartości jednego
klucza, po jednej na każdy obiekt listy z 00a, w tej samej kolejności
(`null`, gdy obiekt nie ma tego klucza). Na przykład z

```json
"forms": [{"form": "kota", "tags": ["genitive"], "source": "declension"},
          {"form": "kot"}]
```

powstaje `forms.form` = `["kota","kot"]`, `forms.source` =
`["declension",null]` i `forms.tags` = `[["genitive"],null]`. Komórka
jest pusta, gdy hasło nie miało całej kolumny, a `[]`, gdy miało pustą
listę. Wartości zagnieżdżone (listy, obiekty) zostają JSON-em w liście.
Kolejność kluczy wewnątrz obiektu nie jest zachowana, a zapis odmawia,
gdyby obiekt miał klucz bez kolumny lub jawną wartość `null`.

| Kolumny | Zawartość |
| --- | --- |
| `senses.links`, `senses.glosses`, `senses.tags`, `senses.id` i 24 dalsze | Znaczenia hasła (łącznie 267 966 obiektów). `glosses` to definicje, `raw_glosses` definicje z kwalifikatorami, `tags`/`raw_tags` cechy znaczenia, `topics` dziedziny, `categories` kategorie, `examples` przykłady, `form_of`/`alt_of` odesłania do podstawy lub wariantu, `links` pary tekst–cel odnośnika, `id`/`senseid`/`wikidata` identyfikatory, a `synonyms`, `antonyms`, `derived`, `related`, `coordinate_terms`, `hypernyms`, `hyponyms`, `holonyms`, `meronyms` relacje znaczenia. Pozostałe: `qualifier`, `wikipedia` (artykuł znaczenia), `info_templates`, `attestations`, `head_nr`, `taxonomic`. |
| `forms.form`, `forms.source`, `forms.tags`, `forms.links`, `forms.head_nr`, `forms.roman`, `forms.raw_tags` | Formy hasła (2 684 405 obiektów): zapis formy, skąd pochodzi (`declension`, `conjugation` itd.), cechy gramatyczne. Formy `no-table-tags` to znaczniki szablonu odmiany. |
| `sounds.ipa`, `sounds.rhymes`, `sounds.tags`, `sounds.note`, `sounds.homophone`, `sounds.other`, `sounds.audio`, `sounds.ogg_url`, `sounds.mp3_url` | Wymowa: zapis IPA, rym, uwaga, homofon i (rzadko) plik dźwiękowy. |
| `categories.name`, `categories.kind`, `categories.parents`, `categories.source`, `categories.orig`, `categories.langcode`, `categories._dis` | Kategorie na poziomie hasła (większość jest w `senses.categories`); puste w ok. 99%. |
| `head_templates.name`, `head_templates.args`, `head_templates.expansion` | Szablony nagłówka hasła z rozwinięciem. |
| `inflection_templates.name`, `inflection_templates.args` | Szablony odmiany, np. `pl-decl-noun-f`. |
| `etymology_templates.name`, `etymology_templates.args`, `etymology_templates.expansion` | Szablony etymologii. |
| `info_templates.args`, `.name`, `.extra_data`, `.expansion` | Rzadkie szablony informacyjne (65 haseł). |
| `hyphenations.parts` | Podział na sylaby (lista list części). |
| `derived.*`, `related.*`, `descendants.*`, `coordinate_terms.*` | Wyrazy pochodne (`tags`, `word`, `sense`, `roman` i inne), pokrewne, potomkowie w innych językach (`lang`, `lang_code`, `word`, `raw_tags`, `roman`, `descendants`) i terminy współrzędne. Puste w 95–99%. |
| `synonyms.*`, `antonyms.*`, `hypernyms.*`, `hyponyms.*`, `meronyms.*` | Relacje semantyczne z tezaurusa (`word`, `source` z `Thesaurus:…`, `tags`, `sense`). Puste w ok. 99%. |

Kolumny, które nie były listami obiektów, zostały jak były (JSON):

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `word` | JSON, tekst | Hasło. |
| `pos` | JSON, tekst | Część mowy: `noun`, `verb`, `name`, `adj` i inne (ok. 20 wartości). |
| `etymology_text` | JSON, tekst | Etymologia. Puste w ok. 52%. |
| `etymology_number` | JSON, tekst | Numer etymologii hasła o kilku etymologiach (puste w ok. 96%). |
| `etymology_links` | JSON, lista par tekstów | Odnośniki z etymologii. Puste w ok. 59%. |
| `hyphenation` | JSON, lista tekstów | Podział na sylaby jako teksty (puste w ok. 7%). |
| `source`, `original_title` | JSON, tekst | Pojawiają się w pojedynczych rekordach (5 i 6 z 200 176), np. `thesaurus` i `a/languages M to Z`. |
| `dataset` | tekst | `kaikki_enwiktionary`. |
