# Etap 00b: co zawiera każda kolumna

Opis tabel w `data/stages/00b_source_words/` według stanu z 2026-12-20
(15 źródeł, 18 tabel). Etap 00b nie interpretuje danych: każda tabela jest
kopią tabeli z etapu 00a, jeden wiersz na rekord, w tej samej kolejności
(wyjątki: `ccpl` i `nkjp1m` mają wiersz na token, a `korba` tabelę dla
każdej warstwy).
Tabele 12 źródeł mają jednak inne kolumny niż w 00a: bez części kolumn
(`kaikki_enwiktionary`, `kaikki_plwiktionary`, `korba`, `nkjp1m`,
`obserwatorium_uw`, `polish_wfn`, `wiktionary_prefixes`,
`wiktionary_suffixes`), z kluczami JSON jako kolumnami (`kaikki_*`,
`korba`, `obserwatorium_uw`, `unisegments_metamorphosis`) albo z rozbitym
rekordem i wierszem na token (`ccpl`, `nkjp1m`). Zob. opisy źródeł niżej. Wartości kolumn pochodzą z
oryginalnych źródeł, a liczby i odsetki z pomiaru na danych (dla dużych
tabel z próbki co n-tego wiersza, oznaczone „ok.”).

## Wspólne zasady

- **Numer rekordu.** Tabela nie ma kolumny z numerem rekordu: wiersz
  *n* tabeli (bez nagłówka) to rekord *n* tabeli 00a, w tej samej
  kolejności. Tabele ze zmienionymi kolumnami mają tę samą liczbę wierszy w tej
  samej kolejności. Wyjątkiem są `ccpl` i `nkjp1m`: mają wiersz na
  token, więc ta reguła dla nich nie obowiązuje (zob. następny punkt),
  oraz `korba`, której rekordy są podzielone na trzy tabele według
  warstwy (wiersz *n* tabeli warstwy to *n*-ty rekord tej warstwy).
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
  identyfikator źródła (np. `sgjp`).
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
Wszystkie mają typ tekst.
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
| `node_id` | liczba całkowita | Numer węzła (liczba), unikalny w pliku. |
| `word` | tekst | Słowo tego węzła. Cztery słowa zaczynają się od `+` (elementy złożeń). |
| `parent_id` | liczba całkowita | `node_id` słowa, od którego pochodzi to słowo. Puste (ok. 28%), gdy słowo jest korzeniem. |
| `dataset` | tekst | `polish_wfn`. |

### unisegments_metamorphosis (`unisegments_metamorphosis/records.tsv`, 200 wierszy)

Ręczna segmentacja morfologiczna 200 form (UniSegments 1.5). Obiekt
`annotation_json` z 00a jest rozbity na kolumny `annotation_json.klucz`
(tabela odmawia obiektu z innym kluczem lub bez obiektu). Kluczy `PPM`
i `annot_name` nie zachowano, więc wynik etapu 04 nie ma już nazwy
anotacji (jego kolumna `annotator` jest pusta).

Cechy `UD_feats` (zapis `Case=Nom|Number=Sing`) mają kolumnę dla każdej
z 22 cech. Komórka to lista JSON wartości, po jednej na grupę cech;
grupy kolejnych tokenów formy rozdziela w źródle `||` (203 grupy w 200
formach), a `null` znaczy, że grupa nie ma tej cechy. Forma bez cech
(13 form, np. spójniki) ma w każdej kolumnie `[null]`. Cechy wracają do
tekstu w kolejności kolumn (alfabetycznie bez względu na wielkość liter),
a zapis odmawia cechy spoza listy, powtórzonej lub w innej kolejności.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `form` | tekst | Segmentowana forma, np. `angela`, `nim`. |
| `lemma` | tekst | Lemat; przy formie z kilku tokenów po jednym na token, rozdzielone `\|`. |
| `upos` | tekst | Część mowy w Universal Dependencies (`NOUN`, `VERB`, `ADJ`, `DET` itd.); przy formie z kilku tokenów po jednej na token, rozdzielone `\|`. |
| `segmentation` | tekst | Segmentacja zapisana tekstem, np. `angel + a`. |
| `annotation_json.UD_feats.AdpType` | JSON, lista (tekst lub `null`) | Cecha UD `AdpType`: typ przyimka. Wartości w danych: `Prep` (2); w UD także `Prep` (przyimek). Ma ją 2 z 203 grup cech. |
| `annotation_json.UD_feats.Animacy` | JSON, lista (tekst lub `null`) | Cecha UD `Animacy`: żywotność. Wartości w danych: `Hum` (32), `Inan` (32); w UD także `Hum` (osobowy), `Inan` (nieżywotny). Ma ją 64 z 203 grup cech. |
| `annotation_json.UD_feats.Aspect` | JSON, lista (tekst lub `null`) | Cecha UD `Aspect`: aspekt. Wartości w danych: `Imp` (28), `Perf` (16); w UD także `Imp` (niedokonany), `Perf` (dokonany). Ma ją 44 z 203 grup cech. |
| `annotation_json.UD_feats.Case` | JSON, lista (tekst lub `null`) | Cecha UD `Case`: przypadek. Wartości w danych: `Nom` (35), `Gen` (29), `Acc` (28), `Loc` (20), `Ins` (13), `Dat` (2); w UD także `Nom`, `Gen`, `Dat`, `Acc`, `Ins`, `Loc`. Ma ją 127 z 203 grup cech. |
| `annotation_json.UD_feats.Clitic` | JSON, lista (tekst lub `null`) | Cecha UD `Clitic`: klityka. Wartości w danych: `Yes` (2); w UD także `Yes`. Ma ją 2 z 203 grup cech. |
| `annotation_json.UD_feats.ConjType` | JSON, lista (tekst lub `null`) | Cecha UD `ConjType`: typ spójnika. Wartości w danych: `Pred` (1); w UD także `Pred` (orzecznikowy). Ma ją 1 z 203 grup cech. |
| `annotation_json.UD_feats.Degree` | JSON, lista (tekst lub `null`) | Cecha UD `Degree`: stopień przymiotnika lub przysłówka. Wartości w danych: `Pos` (32), `Cmp` (5); w UD także `Pos` (równy), `Cmp` (wyższy). Ma ją 37 z 203 grup cech. |
| `annotation_json.UD_feats.Gender` | JSON, lista (tekst lub `null`) | Cecha UD `Gender`: rodzaj. Wartości w danych: `Masc` (64), `Fem` (59), `Neut` (24); w UD także `Masc`, `Fem`, `Neut`. Ma ją 147 z 203 grup cech. |
| `annotation_json.UD_feats.Mood` | JSON, lista (tekst lub `null`) | Cecha UD `Mood`: tryb. Wartości w danych: `Ind` (34); w UD także `Ind` (oznajmujący). Ma ją 34 z 203 grup cech. |
| `annotation_json.UD_feats.Number` | JSON, lista (tekst lub `null`) | Cecha UD `Number`: liczba. Wartości w danych: `Sing` (128), `Plur` (34); w UD także `Sing`, `Plur`. Ma ją 162 z 203 grup cech. |
| `annotation_json.UD_feats.Number[psor]` | JSON, lista (tekst lub `null`) | Cecha UD `Number[psor]`: liczba posiadacza. Wartości w danych: `Plur` (1); w UD także `Plur`. Ma ją 1 z 203 grup cech. |
| `annotation_json.UD_feats.NumForm` | JSON, lista (tekst lub `null`) | Cecha UD `NumForm`: zapis liczebnika. Wartości w danych: `Word` (3); w UD także `Word` (słowny). Ma ją 3 z 203 grup cech. |
| `annotation_json.UD_feats.NumType` | JSON, lista (tekst lub `null`) | Cecha UD `NumType`: typ liczebnika. Wartości w danych: `Card` (3); w UD także `Card` (główny). Ma ją 3 z 203 grup cech. |
| `annotation_json.UD_feats.Person` | JSON, lista (tekst lub `null`) | Cecha UD `Person`: osoba. Wartości w danych: `3` (13), `1` (11), `2` (2); w UD także `1`, `2`, `3`. Ma ją 26 z 203 grup cech. |
| `annotation_json.UD_feats.Poss` | JSON, lista (tekst lub `null`) | Cecha UD `Poss`: dzierżawczość. Wartości w danych: `Yes` (1); w UD także `Yes`. Ma ją 1 z 203 grup cech. |
| `annotation_json.UD_feats.PrepCase` | JSON, lista (tekst lub `null`) | Cecha UD `PrepCase`: przypadek po przyimku. Wartości w danych: `Pre` (5), `Npr` (1); w UD także `Npr` (bez przyimka), `Pre` (po przyimku). Ma ją 6 z 203 grup cech. |
| `annotation_json.UD_feats.PronType` | JSON, lista (tekst lub `null`) | Cecha UD `PronType`: typ zaimka. Wartości w danych: `Prs` (11), `Dem` (7), `Ind` (5), `Rel` (4), `Tot` (4), `Int` (1), `Neg` (1); w UD także `Prs` (osobowy), `Dem` (wskazujący), `Ind` (nieokreślony), `Rel` (względny), `Tot` (ogólny), `Int` (pytający), `Neg` (przeczący). Ma ją 33 z 203 grup cech. |
| `annotation_json.UD_feats.Tense` | JSON, lista (tekst lub `null`) | Cecha UD `Tense`: czas. Wartości w danych: `Past` (20), `Pres` (14), `Fut` (1); w UD także `Pres` (teraźniejszy), `Past` (przeszły), `Fut` (przyszły). Ma ją 35 z 203 grup cech. |
| `annotation_json.UD_feats.Variant` | JSON, lista (tekst lub `null`) | Cecha UD `Variant`: wariant formy. Wartości w danych: `Long` (7), `Short` (2); w UD także `Short` (krótki), `Long` (długi). Ma ją 9 z 203 grup cech. |
| `annotation_json.UD_feats.VerbForm` | JSON, lista (tekst lub `null`) | Cecha UD `VerbForm`: forma czasownika. Wartości w danych: `Fin` (34), `Inf` (8), `Conv` (1); w UD także `Fin` (osobowa), `Inf` (bezokolicznik), `Conv` (imiesłów przysłówkowy). Ma ją 43 z 203 grup cech. |
| `annotation_json.UD_feats.VerbType` | JSON, lista (tekst lub `null`) | Cecha UD `VerbType`: typ czasownika. Wartości w danych: `Quasi` (1); w UD także `Quasi`. Ma ją 1 z 203 grup cech. |
| `annotation_json.UD_feats.Voice` | JSON, lista (tekst lub `null`) | Cecha UD `Voice`: strona. Wartości w danych: `Act` (42); w UD także `Act` (czynna). Ma ją 42 z 203 grup cech. |
| `annotation_json.segmentation.span` | JSON, lista list liczb całkowitych | Spany (listy indeksów znaków od 0) kolejnych morfów formy; zastępuje listę obiektów `{"span": ...}` i daje ten sam podział co `segmentation`. |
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
mają typ tekst i znaczą to samo co w przedrostkach. Prawie wszystkie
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

### korba (`korba/ann_morphosyntax.tsv`, `ann_segmentation.tsv`, `text.tsv`)

Ręcznie anotowany podkorpus KORBA (teksty z XVII i XVIII wieku, TEI). Jeden
wiersz to jeden element z jednej z trzech warstw dokumentu, a każda
warstwa ma osobną tabelę z tymi samymi 16 kolumnami:
`ann_morphosyntax.tsv` (924 420 wierszy), `ann_segmentation.tsv`
(924 523) i `text.tsv` (10 468); razem 1 859 411 wierszy, tyle co
rekordów 00a. W obrębie tabeli wiersze idą w kolejności z 00a, a
dokumenty (2 091) w tej samej kolejności we wszystkich trzech.

Z 00a nie zachowano kolumn `node_path` i `tag` oraz kluczy `tag`, `text`
i `tail` samego `record`, których etap 00c nie czyta. `member` (ścieżka
pliku w archiwum) jest zachowany i rozróżnia dokumenty: dokumentem jest
katalog z `member`, np. `TEI/TEI_korba1/AkDziec`, a nazwa pliku
powtarza warstwę. Etap 00c łączy wiersze morfosyntaktyczne i
segmentacji tego samego dokumentu; segmentacja bez dokumentu
morfosyntaktycznego jest odrzucana. Utrata `record.text` dotyczy 6 233
bloków warstwy `text.xml`, w których tekst ciągły zaczyna się przed
pierwszym znacznikiem strony; reszta tekstu jest w
`record.children.tail`.

Obiekt `record` jest rozbity na `record.attributes` i `record.children`, a
te na kolumny z kluczami. Pusta komórka znaczy, że element nie ma klucza.
Kolumna `layer` jest w każdej tabeli stała (nazwa tabeli to warstwa bez
`.xml`).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `member` | tekst | Plik warstwy w archiwum, np. `TEI/TEI_korba1/AkDziec/ann_morphosyntax.xml`; 2 091 dokumentów po 3 pliki. |
| `layer` | tekst | Warstwa: `ann_morphosyntax.xml`, `ann_segmentation.xml` lub `text.xml`; w tabeli zawsze ta sama. |
| `id` | tekst | `xml:id` elementu, np. `morph_8.269-seg`, `segm_5.98-seg`, `txt_1.1-ab`. Powtarza się między dokumentami; powtarza `record.attributes.{…}id`. |
| `record.attributes.{http://www.w3.org/XML/1998/namespace}id` | JSON, tekst | To samo co `id`. |
| `record.attributes.corresp` | JSON, tekst | Odsyłacz. W warstwie morfosyntaktycznej wskazuje segment segmentacji (`ann_segmentation.xml#segm_1.46-seg`), w segmentacji zakres znaków bloku tekstu (`text.xml#string-range(txt_1.1-ab,3,6)`). Nie mają go 103 wiersze segmentacji ani bloki tekstu. |
| `record.attributes.{http://www.nkjp.pl/ns/1.0}nps` | JSON, tekst | Znacznik braku spacji przed segmentem (193 443 wiersze segmentacji). |
| `record.attributes.{http://www.nkjp.pl/ns/1.0}rejected` | JSON, tekst | Znacznik odrzuconego segmentu (68 516 wierszy). |
| `record.attributes.{http://www.nkjp.pl/ns/1.0}manual` | JSON, tekst | Znacznik ręcznej korekty segmentacji (7 528 wierszy). |
| `record.attributes.n` | JSON, tekst | Numer akapitu bloku tekstu, np. `txt_2.8.8.2-p` (tylko `text.xml`). |
| `record.attributes.type` | JSON, tekst | Rodzaj segmentu (30 453 wiersze segmentacji). |
| `record.children.tag` | JSON, lista tekstów | Nazwy elementów zagnieżdżonych, po jednej na element, z przestrzenią nazw TEI. W warstwie morfosyntaktycznej zawsze `fs`, w segmentacji zawsze `w`, w bloku tekstu `foreign` (10 358), `pb` (6 212), `num`, `sic`, `g`, `uncertain` i `figure`. |
| `record.children.attributes` | JSON, lista (obiekt lub `null`) | Atrybuty każdego elementu zagnieżdżonego (`null`, gdy nie ma). |
| `record.children.text` | JSON, lista (tekst lub `null`) | Tekst każdego elementu zagnieżdżonego, np. `Ieżeli` w `w` (`null`, gdy nie ma). |
| `record.children.tail` | JSON, lista (tekst lub `null`) | Tekst po każdym elemencie zagnieżdżonym; w bloku tekstu to treść akapitu między znacznikami stron. |
| `record.children.children` | JSON, lista (lista obiektów lub `null`) | Elementy zagnieżdżone głębiej. W warstwie morfosyntaktycznej to `f` z `orth`, `translit`, `interps` (`base`, `ctag`, `msd`) i `disamb` (`choice`, `interpretation`). Puste komórki: 4 651 wierszy bez elementów zagnieżdżonych (103 segmentacji i 4 548 bloków tekstu). |
| `dataset` | tekst | `korba`. |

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
`record.klucz` (zasady jak w KORBA i Kaikki: komórka to lista JSON, po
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

### kaikki_enwiktionary (`kaikki_enwiktionary/records.tsv`, `inflected_forms.tsv`, `forms_tags_schemas.tsv`, 200 176 wierszy)

Polskie hasła angielskiego Wikisłownika. Aktywne rekordy (51 126
wierszy) są podzielone na dwie tabele główne i tabelę słownikową:

- `kaikki_enwiktionary/records.tsv` (23 kolumny, 3 819 wierszy, 2,02 MB)
  — lematy i pozostałe wpisy (wszystkie rekordy z etymologią, listą form,
  szablonem odmiany albo bez `senses.form_of.word`),
- `kaikki_enwiktionary/inflected_forms.tsv` (11 kolumn, 47 307 wierszy,
  9,22 MB) — aktywne formy fleksyjne z niepustym `senses.form_of.word` i
  pustymi wszystkimi 12 kolumnami lematowymi (`etymology_*`, `forms.*`,
  `inflection_templates.name`); tabela zawiera wyłącznie niepuste
  kolumny (`head_templates.name`, `head_templates.args.1`,
  `head_templates.args.2`, `pos`, `senses.glosses`, `senses.tags`,
  `senses.id`, `senses.categories.name`, `senses.form_of.word`, `word`,
  `dataset`),
- `kaikki_enwiktionary/forms_tags_schemas.tsv` (2 kolumny: `schema_id`,
  `forms.tags`, 61 wierszy, 41,7 KB) — słownik unikalnych schematów
  fleksyjnych dla kolumny `forms.tags` w `records.tsv`
  (`dictionary_columns` w `SUMMARY.yaml`); w `records.tsv` kolumna
  `forms.tags` przechowuje identyfikator schematu (`1`–`61`), a etap 00c
  odtwarza oryginalne listy z zachowaniem kolejności elementów.

Etap 00c odczytuje obie tabele aktywne i bezstratnie odtwarza wszystkie
przekształcone kolumny.

Pozostałe 149 050 rekordów trafia do
`deferred/kaikki_enwiktionary/records.tsv` (36 374 z powodu list
wieloelementowych `head_templates.*`/`inflection_templates.*`/`senses.*`,
111 049 z powodu niepustych kolumn z `dropped_sparse_columns` oraz
1 627 z powodu braku wartości w co najmniej jednej z 5 wymaganych kolumn
z `required_columns`: `head_templates.name`, `head_templates.args.1`,
`senses.glosses`, `senses.tags`, `senses.categories.name`, które
pozostają w obu tabelach aktywnych). Ponadto z aktywnej tabeli
`records.tsv` wydzielane jest 16 570 błędnie zinterpretowanych form
(`error-unrecognized-form` z 1 657 wierszy szablonu `pl-adecl`) do
osobnej tabeli `deferred/kaikki_enwiktionary/forms.tsv` (12 kolumn:
`record_row`, `word`, `pos`, `senses.id`, `form_index`, `form`,
`source`, `tags`, `table_tags`, `inflection_template`, `table_class`,
`defer_reason`; metadane w `deferred_forms_file`). W `records.tsv`
zostają zsynchronizowane listy `forms.form`, `forms.source` i
`forms.tags` zawierające poprawne formy oraz techniczne nagłówki tabel
fleksyjnych (`table-tags`, `inflection-template`, `class`); ewentualne
nagłówki osierocone bez poprawnych form trafiają do `deferred/forms.tsv`
z przyczyną `orphaned_table_header`.

Dodatkowe oczyszczanie aktywnych tabel `kaikki_enwiktionary`:

- `senses.glosses` i `senses.form_of.word` są rozpakowywane dwupoziomowo
  (`unwrapped_list_depths: {senses.glosses: 2, senses.form_of.word: 2}`)
  do wartości skalarnych (lub `null` przy braku `form_of`), podczas gdy
  pozostałe trzy aktywne kolumny `senses.*` (`senses.tags`, `senses.id`,
  `senses.categories.name`) mają rozpakowany pierwszy poziom;
- jednolite niepuste listy w `forms.source` (2 776 z 2 914 wierszy z
  formami) są upraszczane do pojedynczej wartości skalarnej
  (`collapsed_uniform_lists`), natomiast 138 przypadków mieszanych
  zachowuje pełną listę (etap 00c odtwarza listy z długości kolumny
  rodzeństwa `forms.form`);
- z aktywnych komórek `senses.categories.name` usuwanych jest osiem
  technicznych kategorii administracyjnych Wikisłownika (`Pages using
  etymon with no ID`, `Pages with 1 entry`, `Pages with entries`,
  `Polish entries referencing missing etymons`, `Polish entries with
  incorrect language header`, `Polish links with manual fragments`,
  `Polish links with redundant alt parameters`, `Polish links with
  redundant wikilinks`; wykaz w `filtered_values` w `SUMMARY.yaml`), a
  nieużywane przez 00c klucze `senses.categories.kind`, `source` i
  `_dis` są pomijane (`KAIKKI_EN_SKIP`).

Wiersze w `deferred/kaikki_enwiktionary/records.tsv` zachowują
oryginalne kolumny przed rozpakowaniem list i obiektów oraz oryginalne
nazwy kategorii (w tym `categories.name`, `derived.*`, `related.*`,
`head_templates.args`, `inflection_templates.args`, wszystkie klucze
`etymology_templates.args.*` i odkładane kolumny `senses.*`). W aktywnej
tabeli zostają m.in. `etymology_templates.args` (`1`–`3`, `text`,
`tree`), `head_templates.args.1` i `head_templates.args.2` (dla
`inflection_templates.args` aktywna lista kluczy jest pusta, a wiersze z
pustym `{}` odtwarzają obiekt bezstratnie), zaś pozostałe odkładane
kolumny występują wyłącznie w `deferred/`. Aktywna tabela nie zawiera
żadnej kolumny z obiektami JSON.

Nie są zachowane: `lang` (zawsze `Polish`), `lang_code` (zawsze `pl`),
`wikipedia`, `meronyms`, `coordinate_terms`, `descendants`,
`hyphenation`, `hyphenations`, `info_templates`, `sounds`,
`etymology_number`, `original_title` i `source`, a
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

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `etymology_links` | JSON, lista list tekstów | Odnośniki z etymologii (pary tekst i cel). |
| `etymology_templates.name` | JSON, lista tekstów | Nazwa szablonu etymologii, np. `ety`, `yesno`, `m-g`. Ma je każdy z 202 890 obiektów. Komórka pusta (brak listy) w ok. 55% wierszy. Przykład elementu: `"ety"`. |
| `etymology_templates.args.*` | JSON, lista (tekst lub `null`) | 5 aktywnych kluczy argumentów szablonów etymologii (`1`–`3`, `text`, `tree`); pozostałe 112 kluczy tylko w `deferred/`. |
| `etymology_text` | JSON, tekst | Etymologia jako tekst. Puste w ok. 52%. |
| `forms.form` | JSON, lista tekstów | Forma hasła; wiersze techniczne mają w tym miejscu `no-table-tags` lub nazwę szablonu odmiany (np. `pl-decl-noun-f`). Ma je każdy z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `"no-table-tags"`. |
| `forms.source` | JSON, lista (tekst lub `null`) | Skąd pochodzi forma: `declension` (odmiana rzeczownika), `conjugation` (koniugacja) lub `inflection`. Ma je 2 618 374 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `"declension"`. |
| `forms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy gramatyczne formy po angielsku, np. `genitive`, `singular`; techniczne wiersze mają `table-tags` lub `inflection-template`. Ma je 2 684 323 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `["table-tags"]`. |
| `head_templates.name` | JSON, tekst | Rozpakowana nazwa pojedynczego szablonu nagłówka hasła, np. `"pl-noun"` (wiersze z wieloma szablonami trafiają do `deferred/`). |
| `head_templates.args.1`, `head_templates.args.2` | JSON, tekst | Dwa aktywne klucze argumentów pojedynczego szablonu nagłówka; pozostałe 53 klucze odkładają wiersz do `deferred/`. |
| `inflection_templates.name` | JSON, tekst | Rozpakowana nazwa pojedynczego szablonu odmiany, np. `"pl-decl-noun-m-in"` (pusta komórka przy braku szablonu; wielokrotne szablony i szablony z niepustym `args` trafiają do `deferred/`). |
| `pos` | JSON, tekst | Część mowy: `noun`, `verb`, `name`, `adj` i inne (ok. 20 wartości). |
| `senses.glosses` | JSON, lista tekstów | Rozpakowana lista definicji jedynego znaczenia po angielsku. Przykład: `["perquisite, free gift"]`. |
| `senses.tags` | JSON, lista tekstów | Rozpakowana lista cech jedynego znaczenia po angielsku, np. `["inanimate", "masculine"]`. |
| `senses.id` | JSON, tekst lub `null` | Rozpakowany identyfikator jedynego znaczenia. |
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
