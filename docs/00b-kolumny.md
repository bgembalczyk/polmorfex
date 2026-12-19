# Etap 00b: co zawiera każda kolumna

Opis tabel w `data/stages/00b_source_words/` według stanu z 2026-12-19
(15 źródeł, 16 tabel). Etap 00b nie interpretuje danych: każda tabela jest
kopią tabeli z etapu 00a, jeden wiersz na rekord, w tej samej kolejności
(wyjątek: `ccpl` i `nkjp1m` mają wiersz na token).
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
  token, więc ta reguła dla nich nie obowiązuje (zob. następny punkt).
- **Wiersze tokenów (`ccpl`, `nkjp1m`).** Pierwsza kolumna `sentence`
  to numer rekordu (zdania) w tabeli 00a, liczony od 1 po wszystkich
  plikach źródła, a druga, `token_index`, to numer tokenu w zdaniu od
  1. Wiersze jednego zdania stoją obok siebie, od pierwszego tokenu.
  Komórki tokenu to wartości JSON (np. `\"Kot\"`, `false`), a
  kolumny wspólne dla zdania (`id`, `dataset`) są powtórzone w każdym
  wierszu. Komórki, które należą do zdania, a nie do tokenu, ma
  dodatkowy wiersz zdania z pustym `token_index`, ale tylko wtedy, gdy
  zdanie ma takie komórki albo nie ma tokenów. Etap 00c składa wiersze z
  powrotem w zdanie (`SUMMARY.yaml` ma klucz `token_rows`) i numeruje
  je wartością `sentence`, więc jego wynik jest taki sam jak z tabeli
  z wierszem na zdanie.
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
| `annotation_json.segmentation` | JSON, lista obiektów | Morfy formy po kolei: obiekt z kluczem `span`, czyli listą indeksów znaków formy (od 0). Spany pokrywają całą formę bez przerw i dają ten sam podział co `segmentation`. |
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

### ccpl (`ccpl/records.tsv`, 800 883 wiersze)

Korpus Colloquial Polish (CCPL), w formacie CCL XML. `record` z 00a jest
rozbity na kolumny według tagów tuż pod zdaniem (`tok`, `ns`, `lex`,
`chunk`), klucze tokenów `tok` mają kolumny `tok.klucz`, a każdy token ma
wiersz. Kolumny `member`, `layer`, `node_path` i `tag` z 00a nie są
zachowane.

Zdań (rekordów 00a) jest 48 283: najpierw te z `CCPL_rev_2.zip` (23 990),
potem z `ccpl-3.05.zip` (24 293), a `sentence` liczy je razem. Wierszy
tokenów jest 800 868, a do tego 15 wierszy zdania z pustym `token_index`:
2 zdania z `lex` pod zdaniem, 2 z samym `chunk`, 10 dokumentów z błędem
parsowania i 1 zdanie bez żadnej zawartości (`id` jest puste w 12 z
nich). Bez kolumny `member` nie widać, z którego dokumentu i archiwum
pochodzi zdanie. 5 987 dokumentów występuje w obu archiwach i każde
zdanie takiego dokumentu jest w tabeli dwa razy.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `sentence` | liczba całkowita | Numer zdania, czyli rekordu 00a (od 1, po obu archiwach). |
| `token_index` | liczba całkowita | Numer tokenu w zdaniu (od 1); puste w wierszu zdania. |
| `id` | tekst | Identyfikator zdania, np. `sent1`; puste dla wierszy bez zdania. |
| `tok.tag` | JSON, tekst | Nazwa elementu tokenu; zawsze `tok`. |
| `tok.text` | JSON, tekst | Tekst tokenu przed jego pierwszym elementem; zawsze same białe znaki (`\n` i spacje). |
| `tok.tail` | JSON, tekst | Tekst po tokenie; zawsze same białe znaki (`\n` i spacje). |
| `tok.children` | JSON, lista obiektów | Elementy tokenu: `orth` (forma), `lex` (lemat w `base`, tag NKJP w `ctag`, `disamb="1"` przy wybranej interpretacji; kilka `lex` w 1 322 tokenach) i `ann` (kanały nazw własnych `nam_*`, w `CCPL_rev_2` też `user`, `osoba`, `inne`, `www`, `miejsce`). Najczęstszy układ to `orth`, `lex` (543 039 tokenów), potem `orth`, `lex`, `ann` (169 674). |
| `ns` | JSON, wartość logiczna | `true`, gdy po tokenie stoi znacznik `ns` („bez spacji”), czyli następny token nie jest oddzielony spacją (160 194 tokenów). W 00a to była lista numerów tokenów; zapis odmawia znacznika przed pierwszym tokenem i znacznika powtórzonego. Puste w wierszu zdania. |
| `lex` | JSON, lista obiektów | Element `lex` stojący bezpośrednio pod zdaniem, a nie pod tokenem (2 wiersze zdania). |
| `chunk` | JSON, lista obiektów | Elementy `chunk` stojące bezpośrednio pod zdaniem; tokeny są wewnątrz nich i zostają w tej komórce (2 wiersze zdania). |
| `parse_error` | JSON, tekst | Komunikat błędu, gdy dokumentu nie dało się sparsować (10 wierszy zdania). W pozostałych puste. |
| `raw_xml` | JSON, tekst | Surowy tekst XML takiego dokumentu. W pozostałych puste. |
| `dataset` | tekst | `ccpl`. |

Tekst i przerwy wokół elementów zdania (`text`, `tail`, w całym zbiorze
tylko białe znaki) oraz atrybuty zdania poza `id` nie są zachowane;
zapis odmawia, gdyby w nich było coś innego niż białe znaki, i gdyby
pod zdaniem pojawił się tag bez kolumny.

### korba (`korba/records.tsv`, 1 859 411 wierszy)

Ręcznie anotowany podkorpus KORBA (teksty z XVII i XVIII wieku, TEI). Jeden
wiersz to jeden element z jednej z trzech warstw dokumentu. Tabela ma 15
kolumn. Z 00a nie zachowano kolumn, których etap 00c nie czyta:
`member` (plik w archiwum), `node_path`, `tag` oraz kluczy `tag`, `text`
i `tail` samego `record`. Utrata `record.text` dotyczy 6 233 bloków
warstwy `text.xml`, w których tekst ciągły zaczyna się przed pierwszym
znacznikiem strony; reszta tekstu jest w `record.children.tail`.

Dokumenty (2 091) idą jeden po drugim, a każdy ma warstwy w kolejności
`ann_morphosyntax.xml`, `ann_segmentation.xml`, `text.xml`; nowy dokument
zaczyna się od wiersza warstwy morfosyntaktycznej po innej warstwie.
Zapis sprawdza to względem `member` i odmawia, gdyby dokumentów z
warstwą segmentacji nie dało się tak rozdzielić.

Obiekt `record` jest rozbity na `record.attributes` i `record.children`, a
te na kolumny z kluczami. Pusta komórka znaczy, że element nie ma klucza.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `layer` | tekst | Warstwa: `ann_morphosyntax.xml` (924 420), `ann_segmentation.xml` (924 523) lub `text.xml` (10 468). |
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

### obserwatorium_uw (`obserwatorium_uw/records.tsv`, 2 903 wiersze)

Słownik neologizmów polskich Obserwatorium Językowego UW. Jedno hasło na
wiersz; tabela ma 50 kolumn. Numer hasła (`id`), adres hasła (`url`) i
adres pomocniczy (`lookup_url`) nie są zachowane.

Pola redakcyjne hasła (`fields`) są rozbite po etykietach: każdej z 22
etykiet odpowiadają kolumny `fields.etykieta.text` i
`fields.etykieta.html` z wartością pola (JSON, tekst), puste, gdy hasło
nie ma takiego pola. Etykieta występuje w haśle co najwyżej raz, a
zapis odmawia etykiety spoza listy. Kolejność pól w haśle nie jest
zachowana (w 00a miała 391 układów), co zmienia w 106 hasłach kolejność
`links` w etapie 00c (te same powiązania). Listy obiektów `senses` i
`tags` mają kolumny `kolumna.klucz` z listą wartości, po jednej na
element (`null`, gdy element nie ma klucza).

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `fields.Hasło opublikowane.text` | JSON, tekst | Data opublikowania hasła jako zwykły tekst. Ma je 2 903 z 2 903 haseł. Przykład: `2 maja 2022`. |
| `fields.Hasło opublikowane.html` | JSON, tekst | To samo pole jako HTML. W każdym haśle `html` jest taki sam jak `text`. |
| `fields.Opracowanie hasła.text` | JSON, tekst | Autor opracowania hasła jako zwykły tekst. Ma je 2 903 z 2 903 haseł. Przykład: `Agata Hącia`. |
| `fields.Opracowanie hasła.html` | JSON, tekst | To samo pole jako HTML. W każdym haśle `html` jest taki sam jak `text`. |
| `fields.Zgłoszenie hasła.text` | JSON, tekst | Osoba, która zgłosiła hasło jako zwykły tekst. Ma je 2 896 z 2 903 haseł. Przykład: `Agata Hącia`. |
| `fields.Zgłoszenie hasła.html` | JSON, tekst | To samo pole jako HTML. W każdym haśle `html` jest taki sam jak `text`. |
| `fields.Hasło zgłoszone.text` | JSON, tekst | Data zgłoszenia hasła jako zwykły tekst. Ma je 2 883 z 2 903 haseł. Przykład: `3 maja 2022`. |
| `fields.Hasło zgłoszone.html` | JSON, tekst | To samo pole jako HTML. W każdym haśle `html` jest taki sam jak `text`. |
| `fields.Odsyłacze.text` | JSON, tekst | Odsyłacze do innych haseł jako zwykły tekst. Ma je 1 395 z 2 903 haseł. Przykład: `zob. fanfik`. |
| `fields.Odsyłacze.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 1 381 z 1 395 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacje dodatkowe.text` | JSON, tekst | Dodatkowe informacje o haśle, np. formy odmiany jako zwykły tekst. Ma je 761 z 2 903 haseł. Przykład: `D. lp. flipu a. flipa`. |
| `fields.Informacje dodatkowe.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 649 z 761 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja o pochodzeniu jednostki.text` | JSON, tekst | Pochodzenie jednostki, np. wyraz obcy, z którego pochodzi jako zwykły tekst. Ma je 740 z 2 903 haseł. Przykład: `ang. fanfic`. |
| `fields.Informacja o pochodzeniu jednostki.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 723 z 740 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Hasło zaktualizowane.text` | JSON, tekst | Data aktualizacji hasła jako zwykły tekst. Ma je 519 z 2 903 haseł. Przykład: `8 maja 2023`. |
| `fields.Hasło zaktualizowane.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 519 z 519 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Aktualizacja hasła.text` | JSON, tekst | Autor aktualizacji hasła jako zwykły tekst. Ma je 492 z 2 903 haseł. Przykład: `Agata Hącia`. |
| `fields.Aktualizacja hasła.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 492 z 492 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacje pozajęzykowe.text` | JSON, tekst | Informacje pozajęzykowe o jednostce jako zwykły tekst. Ma je 423 z 2 903 haseł. Przykład: `zob. leming`. |
| `fields.Informacje pozajęzykowe.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 288 z 423 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja o rodzimości/obcości jednostki.text` | JSON, tekst | Ocena, czy jednostka jest rodzima, czy obca jako zwykły tekst. Ma je 394 z 2 903 haseł. Przykład: `Wyraz można traktować jako zapożyczenie lub derywat.`. |
| `fields.Informacja o rodzimości/obcości jednostki.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 203 z 394 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja słowotwórcza.text` | JSON, tekst | Informacja o budowie słowotwórczej jako zwykły tekst. Ma je 353 z 2 903 haseł. Przykład: `Wyraz utworzony od rzeczownika OP.`. |
| `fields.Informacja słowotwórcza.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 329 z 353 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Wymowa.text` | JSON, tekst | Wymowa jednostki jako zwykły tekst. Ma je 294 z 2 903 haseł. Przykład: `[fanfikowy]`. |
| `fields.Wymowa.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 16 z 294 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Warianty.text` | JSON, tekst | Warianty jednostki jako zwykły tekst. Ma je 265 z 2 903 haseł. Przykład: `podcasterka`. |
| `fields.Warianty.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 158 z 265 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja o przyczynie umieszczenia jednostki w słowniku.text` | JSON, tekst | Powód umieszczenia jednostki w słowniku jako zwykły tekst. Ma je 161 z 2 903 haseł. Przykład: `Słowo istniało w polszczyźnie, lecz było używane głównie w środowisku lekarskim.`. |
| `fields.Informacja o przyczynie umieszczenia jednostki w słowniku.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 136 z 161 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja gramatyczna.text` | JSON, tekst | Informacja gramatyczna, np. odmiana jako zwykły tekst. Ma je 152 z 2 903 haseł. Przykład: `D. lp rarytasa`. |
| `fields.Informacja gramatyczna.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 98 z 152 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja o wartościowaniu.text` | JSON, tekst | Wartościowanie (nacechowanie) jednostki jako zwykły tekst. Ma je 39 z 2 903 haseł. Przykład: `Gdy słowo to jest odnoszone do autora pasków grozy, zwykle ma nacechowanie negatywne.`. |
| `fields.Informacja o wartościowaniu.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 33 z 39 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja o typie kontaktu.text` | JSON, tekst | Typ kontaktu, w którym jednostka jest używana jako zwykły tekst. Ma je 29 z 2 903 haseł. Przykład: `Słowo najczęściej jest używane w środowiskach naukowców oraz działaczy społecznych i ekolo`. |
| `fields.Informacja o typie kontaktu.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 15 z 29 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja frazeologiczna.text` | JSON, tekst | Informacja frazeologiczna jako zwykły tekst. Ma je 26 z 2 903 haseł. Przykład: `Jednostka powstała od frazy Jebać PiS!`. |
| `fields.Informacja frazeologiczna.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 24 z 26 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Informacja o wartości ekspresywnej jednostki.text` | JSON, tekst | Wartość ekspresywna jednostki jako zwykły tekst. Ma je 11 z 2 903 haseł. Przykład: `Gdy słowo to jest odnoszone do autora pasków grozy, jest używane prześmiewczo.`. |
| `fields.Informacja o wartości ekspresywnej jednostki.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 9 z 11 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `fields.Kolokacje.text` | JSON, tekst | Kolokacje jednostki jako zwykły tekst. Ma je 1 z 2 903 haseł. Przykład: `pokolenie eluwiny`. |
| `fields.Kolokacje.html` | JSON, tekst | To samo pole jako HTML. W każdym haśle `html` jest taki sam jak `text`. |
| `fields.Przykłady użycia.text` | JSON, tekst | Przykłady użycia jednostki jako zwykły tekst. Ma je 1 z 2 903 haseł. Przykład: `Prognozy wskazują, że w nadchodzących dekadach seniorzy staną się jedną z największych i n`. |
| `fields.Przykłady użycia.html` | JSON, tekst | To samo pole jako HTML. Inny niż `text` w 1 z 1 haseł (tam ze znacznikami HTML), w pozostałych taki sam. |
| `headword` | JSON, tekst | Hasło, np. `smartfonistka`. 14 haseł występuje dwukrotnie. |
| `headword_source` | JSON, tekst | `definition`, gdy puste hasło odzyskano z wyróżnionego słowa w definicji (3 wiersze). W pozostałych puste. |
| `senses.tags` | JSON, lista list obiektów | Etykiety każdego znaczenia (lista obiektów `{"label": …}`). Wiersz bez znaczeń (552 hasła) ma `[]`. |
| `senses.fields` | JSON, lista list obiektów | Pola każdego znaczenia (lista obiektów z `label`, `text`, `html`): `Definicja`, `Przykłady użycia`, `Odsyłacze`, `Warianty`, `Informacja gramatyczna`, `Wymowa`. Tu pola nie są rozbite po etykietach. |
| `tags.label` | JSON, lista tekstów | Etykiety hasła, np. `Jednostka ciągła`, `Derywat prosty`, `Pochodzenie angielskie`, `Zarejestrowane w 2021` (45 różnych). |
| `dataset` | tekst | `obserwatorium_uw`. |

### plwordnet, tabela lexical_entries (`plwordnet/lexical_entries.tsv`, 196 528 wierszy)

Słowosieć 5.0 w formacie WN-LMF. Jeden wiersz to jedno hasło leksykalne.

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexicon` | tekst | Zawsze `plwn`. |
| `position` | liczba całkowita | Numer porządkowy elementu w pliku XML (liczba). |
| `id` | tekst | Identyfikator hasła, np. `plwn-ent-1`. |
| `written_form` | tekst | Zapis lematu, np. `dedlajn`, `zdolność aportowa`. |
| `part_of_speech` | tekst | `n` (ok. 70%), `a`, `v`, `r`. |
| `record` | JSON, obiekt | Element `LexicalEntry` z kluczami `tag`, `attributes`, `text`, `tail`, `children`. Dzieci to `Lemma`, jedno lub więcej `Sense` (z odnośnikiem `synset` do synsetu, relacjami `SenseRelation` i przykładami `Example`). |
| `dataset` | tekst | `plwordnet`. |

### plwordnet, tabela synsets (`plwordnet/synsets.tsv`, 231 449 wierszy)

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `lexicon` | tekst | Zawsze `plwn`. |
| `position` | liczba całkowita | Numer porządkowy elementu w pliku XML (liczba), liczony dalej po hasłach, np. 196529. |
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

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `antonyms.word` | JSON, lista tekstów | Hasło wyrazu przeciwstawnego (antonimu), po jednym na element listy. Ma je każdy z 22 103 obiektów. Komórka pusta (brak listy) w ok. 88% wierszy. Przykład elementu: `"półotworek"`. |
| `antonyms.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia hasła w polskim Wikisłowniku, którego dotyczy ta pozycja, np. `1.1`; przy kilku znaczeniach zakres lub lista, np. `1.1-2`. Ma je 22 043 z 22 103 obiektów. Komórka pusta (brak listy) w ok. 88% wierszy. Przykład elementu: `"1.6"`. |
| `antonyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu przeciwstawnego (antonimu) w znormalizowanej postaci angielskiej, np. `colloquial`, `obsolete`, `feminine`. Ma je 250 z 22 103 obiektów. Komórka pusta (brak listy) w ok. 88% wierszy. Przykład elementu: `["scornfully"]`. |
| `antonyms.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny przypisane pozycji (angielskie nazwy), np. `history`, `region`, `medicine`. Ma je 9 z 22 103 obiektów. Komórka pusta (brak listy) w ok. 88% wierszy. Przykład elementu: `["sports"]`. |
| `antonyms.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory wyrazu przeciwstawnego (antonimu) w brzmieniu ze strony, np. `stpol.` (staropolskie), `środ.` (środowiskowe). Ma je 7 z 22 103 obiektów. Komórka pusta (brak listy) w ok. 88% wierszy. Przykład elementu: `["stpol."]`. |
| `categories.name` | JSON, lista tekstów | Nazwa kategorii strony, np. `Polski (indeks)` (prawie wszystkie hasła), `Polskie przysłowia`, `Nieznany kod języka (formy fleksyjne)`. Ma je każdy z 130 494 obiektów. Przykład elementu: `"Polski (indeks)"`. |
| `categories.kind` | JSON, lista tekstów | Rodzaj kategorii; zawsze `other`. Ma je każdy z 130 494 obiektów. Przykład elementu: `"other"`. |
| `categories.parents` | JSON, lista pustych list | Kategorie nadrzędne; zawsze `[]`. Ma je każdy z 130 494 obiektów. Przykład elementu: `[]`. |
| `categories.source` | JSON, lista tekstów | Skąd kategoria pochodzi; zawsze `w`. Ma je każdy z 130 494 obiektów. Przykład elementu: `"w"`. |
| `categories.orig` | JSON, lista (tekst lub `null`) | Pierwotna nazwa kategorii, np. `polski (indeks)`; tylko przy kategorii `Polski (indeks)`. Ma je 126 101 z 130 494 obiektów. Przykład elementu: `"polski (indeks)"`. |
| `etymology_links` | JSON, lista list tekstów | Odnośniki z etymologii: para tekst i cel, np. `["czytać","czytać#czytać (język polski)"]`. Puste w ok. 64% wierszy. |
| `etymology_texts` | JSON, lista tekstów | Fragmenty etymologii, np. `prasł. *čitati < prasł. *čisti`. Puste w ok. 62% wierszy. |
| `forms.form` | JSON, lista tekstów | Forma odmieniona hasła (zapis wyrazu), np. `kontentym`; dla czasowników także złożone `będę trącić`. Ma je każdy z 2 233 092 obiektów. Komórka pusta (brak listy) w ok. 31% wierszy. Przykład elementu: `"czytam"`. |
| `forms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy gramatyczne formy po angielsku: przypadek, liczba, osoba, czas, tryb, np. `genitive`, `singular`, `third-person`, `conditional`. Ma je 2 232 967 z 2 233 092 obiektów. Komórka pusta (brak listy) w ok. 31% wierszy. Przykład elementu: `["singular", "first-person", "present"]`. |
| `forms.sense_index` | JSON, lista (tekst lub `null`) | Numery znaczeń, których dotyczy forma, np. `1.1`, `1.1-2`, `1`; zakres, gdy forma jest wspólna dla kilku znaczeń. Ma je 2 212 505 z 2 233 092 obiektów. Komórka pusta (brak listy) w ok. 31% wierszy. Przykład elementu: `"1.1-4"`. |
| `forms.raw_tags` | JSON, lista (lista tekstów lub `null`) | Dodatkowe uwagi do formy w brzmieniu ze strony, np. `sprawdzone`, `char.`, `tryb oznajmujący`. Ma je 207 z 2 233 092 obiektów. Komórka pusta (brak listy) w ok. 31% wierszy. Przykład elementu: `["sprawdzone"]`. |
| `holonyms.word` | JSON, lista tekstów | Hasło całości, której częścią jest hasło (holonimu), po jednym na element listy. Ma je każdy z 1 870 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"armata"`. |
| `holonyms.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia hasła w polskim Wikisłowniku, którego dotyczy ta pozycja, np. `1.1`; przy kilku znaczeniach zakres lub lista, np. `1.1-2`. Ma je 1 867 z 1 870 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"1.4"`. |
| `holonyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy całości, której częścią jest hasło (holonimu) w znormalizowanej postaci angielskiej, np. `colloquial`, `obsolete`, `feminine`. Ma je 12 z 1 870 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `["neuter"]`. |
| `holonyms.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny przypisane pozycji (angielskie nazwy), np. `history`, `region`, `medicine`. Ma je 2 z 1 870 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `["sports"]`. |
| `hypernyms.word` | JSON, lista tekstów | Hasło wyrazu nadrzędnego (hiperonimu), po jednym na element listy. Ma je każdy z 23 089 obiektów. Komórka pusta (brak listy) w ok. 86% wierszy. Przykład elementu: `"pies"`. |
| `hypernyms.sense_index` | JSON, lista tekstów | Numer znaczenia hasła w polskim Wikisłowniku, którego dotyczy ta pozycja, np. `1.1`; przy kilku znaczeniach zakres lub lista, np. `1.1-2`. Ma je każdy z 23 089 obiektów. Komórka pusta (brak listy) w ok. 86% wierszy. Przykład elementu: `"1.1"`. |
| `hypernyms.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny przypisane pozycji (angielskie nazwy), np. `history`, `region`, `medicine`. Ma je 7 z 23 089 obiektów. Komórka pusta (brak listy) w ok. 86% wierszy. Przykład elementu: `["zoology"]`. |
| `hypernyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu nadrzędnego (hiperonimu) w znormalizowanej postaci angielskiej, np. `colloquial`, `obsolete`, `feminine`. Ma je 87 z 23 089 obiektów. Komórka pusta (brak listy) w ok. 86% wierszy. Przykład elementu: `["contemporary"]`. |
| `hypernyms.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory wyrazu nadrzędnego (hiperonimu) w brzmieniu ze strony, np. `stpol.` (staropolskie), `środ.` (środowiskowe). Ma je 3 z 23 089 obiektów. Komórka pusta (brak listy) w ok. 86% wierszy. Przykład elementu: `["środ."]`. |
| `hyphenations.parts` | JSON, lista list tekstów | Podział hasła na sylaby; jeden element to lista sylab, np. `["je","den"]`. Ma je każdy z 2 156 obiektów. Komórka pusta (brak listy) w ok. 98% wierszy. Przykład elementu: `["Pol", "ska"]`. |
| `hyponyms.word` | JSON, lista tekstów | Hasło wyrazu podrzędnego (hiponimu), po jednym na element listy. Ma je każdy z 13 651 obiektów. Komórka pusta (brak listy) w ok. 98% wierszy. Przykład elementu: `"kasztel"`. |
| `hyponyms.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia hasła w polskim Wikisłowniku, którego dotyczy ta pozycja, np. `1.1`; przy kilku znaczeniach zakres lub lista, np. `1.1-2`. Ma je 13 649 z 13 651 obiektów. Komórka pusta (brak listy) w ok. 98% wierszy. Przykład elementu: `"1.1"`. |
| `hyponyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu podrzędnego (hiponimu) w znormalizowanej postaci angielskiej, np. `colloquial`, `obsolete`, `feminine`. Ma je 64 z 13 651 obiektów. Komórka pusta (brak listy) w ok. 98% wierszy. Przykład elementu: `["metaphoric"]`. |
| `hyponyms.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory wyrazu podrzędnego (hiponimu) w brzmieniu ze strony, np. `stpol.` (staropolskie), `środ.` (środowiskowe). Ma je 10 z 13 651 obiektów. Komórka pusta (brak listy) w ok. 98% wierszy. Przykład elementu: `["stpol."]`. |
| `hyponyms.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny przypisane pozycji (angielskie nazwy), np. `history`, `region`, `medicine`. Ma je 17 z 13 651 obiektów. Komórka pusta (brak listy) w ok. 98% wierszy. Przykład elementu: `["medicine"]`. |
| `meronyms.word` | JSON, lista tekstów | Hasło części hasła (meronimu), po jednym na element listy. Ma je każdy z 4 175 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"brzuch"`. |
| `meronyms.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia hasła w polskim Wikisłowniku, którego dotyczy ta pozycja, np. `1.1`; przy kilku znaczeniach zakres lub lista, np. `1.1-2`. Ma je 3 989 z 4 175 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"1.1"`. |
| `meronyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy części hasła (meronimu) w znormalizowanej postaci angielskiej, np. `colloquial`, `obsolete`, `feminine`. Ma je 17 z 4 175 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `["officially"]`. |
| `meronyms.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny przypisane pozycji (angielskie nazwy), np. `history`, `region`, `medicine`. Ma je 3 z 4 175 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `["history"]`. |
| `meronyms.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory części hasła (meronimu) w brzmieniu ze strony, np. `stpol.` (staropolskie), `środ.` (środowiskowe). Ma je 1 z 4 175 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `["stpol."]`. |
| `pos` | JSON, tekst | Część mowy po angielsku: `noun` (70 369), `adj` (22 577), `verb` (12 564), `name` (9 389), `adv`, `phrase`, `abbrev`, `proverb` i inne (25 wartości). |
| `pos_title` | JSON, tekst | Część mowy po polsku jak na stronie: `rzeczownik` (64 437), `przymiotnik`, `czasownik`, `nazwa własna`, `przysłowie polskie` itd. (45 wartości; puste w 42 hasłach). |
| `raw_tags` | JSON, lista tekstów | Cechy hasła w brzmieniu ze strony, np. `sposobu`, `dokonana`, `funkcji`, `rzeczownika` (200 wartości). Puste w ok. 98% wierszy. |
| `related.word` | JSON, lista tekstów | Hasło wyrazu pokrewnego, po jednym na element listy. Ma je każdy z 536 785 obiektów. Komórka pusta (brak listy) w ok. 27% wierszy. Przykład elementu: `"czytać książkę"`. |
| `related.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia hasła w polskim Wikisłowniku, którego dotyczy ta pozycja, np. `1.1`; przy kilku znaczeniach zakres lub lista, np. `1.1-2`. Ma je 121 452 z 536 785 obiektów. Komórka pusta (brak listy) w ok. 27% wierszy. Przykład elementu: `"1.1"`. |
| `related.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu pokrewnego: część mowy i rodzaj (`noun`, `adjective`, `feminine`, `masculine`) albo cecha stylistyczna (`diminutive`, `obsolete`). Ma je 369 706 z 536 785 obiektów. Komórka pusta (brak listy) w ok. 27% wierszy. Przykład elementu: `["noun", "neuter"]`. |
| `related.translation` | JSON, lista (tekst lub `null`) | Objaśnienie lub tłumaczenie podane na stronie przy wyrazu pokrewnego. Ma je 53 z 536 785 obiektów. Komórka pusta (brak listy) w ok. 27% wierszy. Przykład elementu: `"taki"`. |
| `related.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory wyrazu pokrewnego w brzmieniu ze strony, np. `stpol.` (staropolskie), `środ.` (środowiskowe). Ma je 165 z 536 785 obiektów. Komórka pusta (brak listy) w ok. 27% wierszy. Przykład elementu: `["stpol."]`. |
| `related.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny przypisane pozycji (angielskie nazwy), np. `history`, `region`, `medicine`. Ma je 342 z 536 785 obiektów. Komórka pusta (brak listy) w ok. 27% wierszy. Przykład elementu: `["mathematics"]`. |
| `senses.glosses` | JSON, lista list tekstów | Definicja znaczenia. Każdy element jest listą z jednym tekstem; po jednym na znaczenie. Ma je każdy z 174 192 obiektów. Przykład elementu: `["wypowiadać na głos zapisane słowa"]`. |
| `senses.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia w polskim Wikisłowniku, np. `1.1`, `1.2`, `2.1` (pierwsza liczba to numer części mowy lub układu, druga numer znaczenia). Ma je 174 189 z 174 192 obiektów. Przykład elementu: `"1.1"`. |
| `senses.examples` | JSON, lista (lista obiektów lub `null`) | Przykłady użycia znaczenia; lista obiektów z kluczami `text` (zdanie), `bold_text_offsets` (pozycje znaków wyróżnionego słowa), `ref` (przypis, np. źródło cytatu), `roman` (wersja z transliteracją), `translation` (tłumaczenie), `bold_translation_offsets` i `literal_meaning` (dosłowne znaczenie). Ma je 67 709 z 174 192 obiektów. Przykład elementu: `[{"text": "Jabłko to owoc.", "bold_text_offsets": [[7, 9]]}]`. |
| `senses.id` | JSON, lista tekstów | Identyfikator znaczenia w Wiktextract, np. `pl-czytać-pl-verb-e-kPXjVg`. Ma je każdy z 174 192 obiektów. Przykład elementu: `"pl-czytać-pl-verb-e-kPXjVg"`. |
| `senses.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny znaczenia (angielskie nazwy), np. `geography`, `medicine`, `botany`, `history`. Ma je 53 696 z 174 192 obiektów. Przykład elementu: `["cynology"]`. |
| `senses.notes` | JSON, lista (lista tekstów lub `null`) | Uwagi do znaczenia, np. `zobacz też: Indeks:Polski - Imiona` czy uwagi o pisowni. Ma je 30 865 z 174 192 obiektów. Przykład elementu: `["zobacz też: Indeks:Polski - Rasy psów"]`. |
| `senses.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory znaczenia w brzmieniu ze strony, np. `stpol.`, `środ.`, `syst.`, `hydron.`. Ma je 5 434 z 174 192 obiektów. Przykład elementu: `["środ."]`. |
| `senses.tags` | JSON, lista (lista tekstów lub `null`) | Cechy znaczenia po angielsku, np. `colloquial`, `obsolete`, `diminutive`, `metaphoric`, `dated`. Ma je 36 664 z 174 192 obiektów. Przykład elementu: `["offensive", "slang"]`. |
| `senses.form_of` | JSON, lista (lista obiektów lub `null`) | Odesłanie do hasła bazowego, gdy znaczenie jest formą innego wyrazu; lista obiektów `word` (np. `być`). Ma je 3 098 z 174 192 obiektów. Przykład elementu: `[{"word": "star"}]`. |
| `senses.categories` | JSON, lista (lista obiektów lub `null`) | Kategorie przypisane znaczeniu; lista obiektów `name`, `kind`, `parents`, `source` (a przy 158 `orig`), np. `Dialektyzmy polskie`. Ma je 19 149 z 174 192 obiektów. Przykład elementu: `[{"name": "Gwara lwowska", "kind": "other", "parents": [], "source": "w"}]`. |
| `senses.attestations` | JSON, lista (lista obiektów lub `null`) | Poświadczenia znaczenia; lista obiektów z kluczem `date`, np. `od 1850 r.`, `od XV wieku`. Ma je 53 z 174 192 obiektów. Przykład elementu: `[{"date": "od 1850 r."}]`. |
| `sounds.ipa` | JSON, lista (tekst lub `null`) | Zapis wymowy w IPA. Ma je 103 105 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"ˈt͡ʃɨtat͡ɕ"`. |
| `sounds.tags` | JSON, lista (lista tekstów lub `null`) | Oznaczenia wpisu: `Slavic-alphabet` (przy większości wpisów), `singular`, `plural`. Ma je 51 583 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `["Slavic-alphabet"]`. |
| `sounds.audio` | JSON, lista (tekst lub `null`) | Nazwa pliku z nagraniem w Wikimedia Commons, np. `Pl-jeden.ogg`. Ma je 100 621 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"Pl-czytać.ogg"`. |
| `sounds.ogg_url` | JSON, lista (tekst lub `null`) | Adres nagrania w formacie OGG. Ma je 100 550 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"https://commons.wikimedia.org/wiki/Special:FilePath/Pl-w.ogg"`. |
| `sounds.mp3_url` | JSON, lista (tekst lub `null`) | Adres nagrania w formacie MP3. Ma je 100 621 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"https://upload.wikimedia.org/wikipedia/commons/transcoded/8/8d/Pl-w.ogg/Pl-w.ogg.mp3"`. |
| `sounds.wav_url` | JSON, lista (tekst lub `null`) | Adres nagrania w formacie WAV. Ma je 73 701 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"https://commons.wikimedia.org/wiki/Special:FilePath/Tektyt.wav"`. |
| `sounds.homophone` | JSON, lista (tekst lub `null`) | Homofon, czyli wyraz o takiej samej wymowie, np. `Bóg` przy `Bug`. Ma je 342 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"polska"`. |
| `sounds.oga_url` | JSON, lista (tekst lub `null`) | Adres nagrania w formacie OGA. Ma je 71 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"https://commons.wikimedia.org/wiki/Special:FilePath/Pl-pa.oga"`. |
| `sounds.sense_index` | JSON, lista (tekst lub `null`) | Numery znaczeń, do których pasuje ta wymowa (wypełnione tylko wtedy, gdy wymowa różni się między znaczeniami). Ma je 574 z 204 068 obiektów. Komórka pusta (brak listy) w ok. 21% wierszy. Przykład elementu: `"1.1"`. |
| `synonyms.word` | JSON, lista tekstów | Hasło wyrazu bliskoznacznego (synonimu), po jednym na element listy. Ma je każdy z 111 745 obiektów. Komórka pusta (brak listy) w ok. 69% wierszy. Przykład elementu: `"warownia"`. |
| `synonyms.sense_index` | JSON, lista (tekst lub `null`) | Numer znaczenia hasła w polskim Wikisłowniku, którego dotyczy ta pozycja, np. `1.1`; przy kilku znaczeniach zakres lub lista, np. `1.1-2`. Ma je 111 465 z 111 745 obiektów. Komórka pusta (brak listy) w ok. 69% wierszy. Przykład elementu: `"1.1"`. |
| `synonyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu bliskoznacznego (synonimu) w znormalizowanej postaci angielskiej, np. `colloquial`, `obsolete`, `feminine`. Ma je 10 096 z 111 745 obiektów. Komórka pusta (brak listy) w ok. 69% wierszy. Przykład elementu: `["neutral"]`. |
| `synonyms.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny przypisane pozycji (angielskie nazwy), np. `history`, `region`, `medicine`. Ma je 849 z 111 745 obiektów. Komórka pusta (brak listy) w ok. 69% wierszy. Przykład elementu: `["history"]`. |
| `synonyms.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory wyrazu bliskoznacznego (synonimu) w brzmieniu ze strony, np. `stpol.` (staropolskie), `środ.` (środowiskowe). Ma je 489 z 111 745 obiektów. Komórka pusta (brak listy) w ok. 69% wierszy. Przykład elementu: `["stpol."]`. |
| `synonyms.translation` | JSON, lista (tekst lub `null`) | Objaśnienie lub tłumaczenie podane na stronie przy wyrazu bliskoznacznego (synonimu). Ma je 1 z 111 745 obiektów. Komórka pusta (brak listy) w ok. 69% wierszy. Przykład elementu: `"gąsior wódki"`. |
| `tags` | JSON, lista tekstów | Cechy hasła po angielsku: rodzaj (`masculine`, `feminine`, `neuter`, `inanimate`, `animate`), aspekt (`imperfective`, `perfective`), `transitive`, `reflexive`, `form-of` itd. (35 wartości). Puste w ok. 16% wierszy. |
| `word` | JSON, tekst | Hasło. |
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

| Kolumna | Typ | Zawartość |
| --- | --- | --- |
| `antonyms.word` | JSON, lista tekstów | Hasło antonimu. Ma je każdy z 47 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"zły"`. |
| `antonyms.source` | JSON, lista (tekst lub `null`) | Skąd pochodzi pozycja antonimu: strona tezaurusa Wikisłownika, np. `Thesaurus:mierny`. Ma je 41 z 47 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"Thesaurus:dobry"`. |
| `antonyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy antonimu po angielsku, np. `noun`, `perfective`, `colloquial`. Ma je 4 z 47 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `["perfective"]`. |
| `categories.name` | JSON, lista tekstów | Nazwa kategorii hasła, np. `People`, `Pages with entries`. Ma je każdy z 4 593 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"Espionage"`. |
| `categories.kind` | JSON, lista tekstów | Rodzaj kategorii; zawsze `other`. Ma je każdy z 4 593 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"other"`. |
| `categories.parents` | JSON, lista pustych list | Kategorie nadrzędne; zawsze `[]`. Ma je każdy z 4 593 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `[]`. |
| `categories.source` | JSON, lista tekstów | Skąd kategoria pochodzi; zawsze `w+disamb`. Ma je każdy z 4 593 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"w+disamb"`. |
| `categories.orig` | JSON, lista (tekst lub `null`) | Pierwotna nazwa kategorii z przedrostkiem języka, np. `pl:People`. Ma je 2 844 z 4 593 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"pl:Espionage"`. |
| `categories.langcode` | JSON, lista (tekst lub `null`) | Kod języka kategorii; zawsze `pl`. Ma je 2 844 z 4 593 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"pl"`. |
| `categories._dis` | JSON, lista tekstów | Techniczne pole `_dis` z Wiktextract: liczby rozdzielone spacją, np. `0 0 0`; źródło go nie opisuje. Ma je każdy z 4 593 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"0 0"`. |
| `coordinate_terms.word` | JSON, lista tekstów | Hasło terminu współrzędnego. Ma je każdy z 519 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"jeden"`. |
| `coordinate_terms._dis1` | JSON, lista tekstów | Techniczne pole `_dis1` z Wiktextract przy pozycji terminu współrzędnego: liczby rozdzielone spacją, np. `0 0`; źródło go nie opisuje. Ma je każdy z 519 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"0 0 0 0"`. |
| `coordinate_terms.sense` | JSON, lista (tekst lub `null`) | Opis znaczenia lub grupy, do której należy pozycja terminu współrzędnego, po angielsku. Ma je 11 z 519 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"matka (“mother”)nursery"`. |
| `coordinate_terms.english` | JSON, lista (tekst lub `null`) | Angielskie objaśnienie pozycji terminu współrzędnego. Ma je 398 z 519 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"parent"`. |
| `coordinate_terms.translation` | JSON, lista (tekst lub `null`) | Tłumaczenie pozycji terminu współrzędnego (w danych takie samo jak `english`). Ma je 398 z 519 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"parent"`. |
| `derived.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu pochodnego po angielsku, np. `noun`, `perfective`, `colloquial`. Ma je 34 034 z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `["adjective"]`. |
| `derived.word` | JSON, lista tekstów | Hasło wyrazu pochodnego. Ma je każdy z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"jak psu z gardła wyjęty"`. |
| `derived._dis1` | JSON, lista tekstów | Techniczne pole `_dis1` z Wiktextract przy pozycji wyrazu pochodnego: liczby rozdzielone spacją, np. `0 0`; źródło go nie opisuje. Ma je każdy z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"0 0 0 0 0 0 0 0"`. |
| `derived.sense` | JSON, lista (tekst lub `null`) | Opis znaczenia lub grupy, do której należy pozycja wyrazu pochodnego, po angielsku. Ma je 410 z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"preposition"`. |
| `derived.english` | JSON, lista (tekst lub `null`) | Angielskie objaśnienie pozycji wyrazu pochodnego. Ma je 5 z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"to be a monarch: to rule; to reign"`. |
| `derived.translation` | JSON, lista (tekst lub `null`) | Tłumaczenie pozycji wyrazu pochodnego (w danych takie samo jak `english`). Ma je 5 z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"to be a monarch: to rule; to reign"`. |
| `derived.roman` | JSON, lista (tekst lub `null`) | Zapis łaciński lub dodatkowa uwaga przy pozycji wyrazu pochodnego. Ma je 7 z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"e.g. adres, petycję, skargę"`. |
| `derived.alt` | JSON, lista (tekst lub `null`) | Alternatywny zapis pozycji wyrazu pochodnego, np. nazwa miejscowa. Ma je 2 z 34 978 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"Kielce"`. |
| `descendants.lang` | JSON, lista tekstów | Nazwa języka potomka, np. `Ukrainian`, `Kashubian`. Ma je każdy z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"Yiddish"`. |
| `descendants.lang_code` | JSON, lista tekstów | Kod języka potomka, np. `uk`, `csb`. Ma je każdy z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"yi"`. |
| `descendants.word` | JSON, lista (tekst lub `null`) | Wyraz potomka w innym języku, np. `żubrówka`. Ma je 2 481 z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"אַבי"`. |
| `descendants.raw_tags` | JSON, lista (lista tekstów lub `null`) | Cechy w brzmieniu ze strony, np. `borrowed`, `uncertain`. Ma je 2 361 z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `["borrowed"]`. |
| `descendants.roman` | JSON, lista (tekst lub `null`) | Zapis łaciński potomka, np. `Varšáva`. Ma je 1 264 z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"abi"`. |
| `descendants.descendants` | JSON, lista (lista obiektów lub `null`) | Potomkowie zagnieżdżeni głębiej: lista obiektów z `lang`, `lang_code`, `word` itd. Ma je 220 z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `[{"lang": "Slovak", "lang_code": "sk", "word": "krehľa"}]`. |
| `descendants.sense` | JSON, lista (tekst lub `null`) | Znaczenie, do którego odnosi się potomek, po angielsku. Ma je 4 z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `"wheelbarrow"`. |
| `descendants.tags` | JSON, lista (lista tekstów lub `null`) | Cechy potomka, np. `calque`, `dialectal`, `rare`. Ma je 80 z 2 484 obiektów. Komórka pusta (brak listy) w ok. 99% wierszy. Przykład elementu: `["regional"]`. |
| `etymology_links` | JSON, lista list tekstów | Odnośniki z etymologii. Puste w ok. 59%. |
| `etymology_number` | JSON, tekst | Numer etymologii hasła o kilku etymologiach (puste w ok. 96%). |
| `etymology_templates.name` | JSON, lista tekstów | Nazwa szablonu etymologii, np. `ety`, `yesno`, `m-g`. Ma je każdy z 202 890 obiektów. Komórka pusta (brak listy) w ok. 55% wierszy. Przykład elementu: `"ety"`. |
| `etymology_templates.args` | JSON, lista obiektów | Argumenty szablonu etymologii (obiekt), np. `{"1":"pl","rfe":"1"}`. Ma je każdy z 202 890 obiektów. Komórka pusta (brak listy) w ok. 55% wierszy. Przykład elementu: `{"1": "pl", "id": "letter"}`. |
| `etymology_templates.expansion` | JSON, lista tekstów | Tekst, w który szablon etymologii się rozwija. Ma je każdy z 202 890 obiektów. Komórka pusta (brak listy) w ok. 55% wierszy. Przykład elementu: `"A"`. |
| `etymology_text` | JSON, tekst | Etymologia jako tekst. Puste w ok. 52%. |
| `forms.form` | JSON, lista tekstów | Forma hasła; wiersze techniczne mają w tym miejscu `no-table-tags` lub nazwę szablonu odmiany (np. `pl-decl-noun-f`). Ma je każdy z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `"no-table-tags"`. |
| `forms.source` | JSON, lista (tekst lub `null`) | Skąd pochodzi forma: `declension` (odmiana rzeczownika), `conjugation` (koniugacja) lub `inflection`. Ma je 2 618 374 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `"declension"`. |
| `forms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy gramatyczne formy po angielsku, np. `genitive`, `singular`; techniczne wiersze mają `table-tags` lub `inflection-template`. Ma je 2 684 323 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `["table-tags"]`. |
| `forms.links` | JSON, lista (lista list tekstów lub `null`) | Odnośniki w formie: pary tekst i cel strony, np. `["-(e)m","-m#Polish"]`. Ma je 127 662 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `[["a", "a/languages M to Z"]]`. |
| `forms.head_nr` | JSON, lista (liczba całkowita lub `null`) | Numer nagłówka, gdy hasło ma kilka (1 lub 2). Ma je 8 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `2`. |
| `forms.roman` | JSON, lista (tekst lub `null`) | Zapis łaciński formy (kilka form). Ma je 4 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `"jest"`. |
| `forms.raw_tags` | JSON, lista (lista tekstów lub `null`) | Uwagi do formy w brzmieniu ze strony, np. `for word "męka"`. Ma je 8 z 2 684 405 obiektów. Komórka pusta (brak listy) w ok. 51% wierszy. Przykład elementu: `["in capitals", "in correspondence"]`. |
| `head_templates.name` | JSON, lista tekstów | Nazwa szablonu nagłówka hasła, np. `head`, `pl-noun`, `pl-proper noun`. Ma je każdy z 199 407 obiektów. Przykład elementu: `"pl-noun"`. |
| `head_templates.args` | JSON, lista obiektów | Argumenty szablonu nagłówka (obiekt), np. `{"1":"pl","2":"verb form"}`. Ma je każdy z 199 407 obiektów. Przykład elementu: `{"1": "m-in"}`. |
| `head_templates.expansion` | JSON, lista tekstów | Tekst nagłówka hasła po rozwinięciu szablonu. Ma je każdy z 199 407 obiektów. Przykład elementu: `"gratis m inan"`. |
| `hypernyms.word` | JSON, lista tekstów | Hasło hiperonimu. Ma je każdy z 11 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"duchowny"`. |
| `hypernyms.source` | JSON, lista tekstów | Skąd pochodzi pozycja hiperonimu: strona tezaurusa Wikisłownika, np. `Thesaurus:mierny`. Ma je każdy z 11 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"Thesaurus:ksiądz"`. |
| `hypernyms._dis1` | JSON, lista tekstów | Techniczne pole `_dis1` z Wiktextract przy pozycji hiperonimu: liczby rozdzielone spacją, np. `0 0`; źródło go nie opisuje. Ma je każdy z 11 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"0 0 0 0 0 0 0"`. |
| `hyphenation` | JSON, lista tekstów | Podział na sylaby jako teksty (puste w ok. 7%). |
| `hyphenations.parts` | JSON, lista list tekstów | Podział hasła na sylaby; jeden element to lista sylab. Ma 837 wpisów `[please specify syllabification]`. Ma je każdy z 185 742 obiektów. Komórka pusta (brak listy) w ok. 7% wierszy. Przykład elementu: `["gra‧tis"]`. |
| `hyponyms.word` | JSON, lista tekstów | Hasło hiponimu. Ma je każdy z 42 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"blant"`. |
| `hyponyms.source` | JSON, lista tekstów | Skąd pochodzi pozycja hiponimu: strona tezaurusa Wikisłownika, np. `Thesaurus:mierny`. Ma je każdy z 42 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"Thesaurus:marihuana"`. |
| `hyponyms._dis1` | JSON, lista tekstów | Techniczne pole `_dis1` z Wiktextract przy pozycji hiponimu: liczby rozdzielone spacją, np. `0 0`; źródło go nie opisuje. Ma je każdy z 42 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"0 0"`. |
| `inflection_templates.name` | JSON, lista tekstów | Nazwa szablonu odmiany, np. `pl-decl-noun-m-pr`, `pl-decl-noun-f`, `pl-adecl`. Ma je każdy z 76 238 obiektów. Komórka pusta (brak listy) w ok. 62% wierszy. Przykład elementu: `"pl-decl-noun-m-in"`. |
| `inflection_templates.args` | JSON, lista obiektów | Argumenty szablonu odmiany (obiekt), np. `{"tantum":"s"}`; w 40 427 przypadkach `{}`. Ma je każdy z 76 238 obiektów. Komórka pusta (brak listy) w ok. 62% wierszy. Przykład elementu: `{}`. |
| `info_templates.args` | JSON, lista obiektów | Argumenty szablonu informacyjnego (obiekt), np. `{"1":"pl","2":"gen"}`. Ma je każdy z 73 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `{"1": "pl", "2": "gen"}`. |
| `info_templates.name` | JSON, lista tekstów | Nazwa szablonu informacyjnego; zawsze `+obj` (rząd przypadka). Ma je każdy z 73 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"+obj"`. |
| `info_templates.extra_data` | JSON, lista obiektów | Dodatkowe dane szablonu: `tags` z cechą (np. `genitive`) lub `words`. Ma je każdy z 73 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `{"tags": ["genitive"]}`. |
| `info_templates.expansion` | JSON, lista tekstów | Tekst, w który szablon się rozwija, np. `[with genitive]`. Ma je każdy z 73 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"[with genitive]"`. |
| `meronyms.word` | JSON, lista tekstów | Hasło meronimu. Ma je każdy z 19 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"cewka moczowa"`. |
| `meronyms.source` | JSON, lista (tekst lub `null`) | Skąd pochodzi pozycja meronimu: strona tezaurusa Wikisłownika, np. `Thesaurus:mierny`. Ma je 3 z 19 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"Thesaurus:prącie"`. |
| `meronyms._dis1` | JSON, lista tekstów | Techniczne pole `_dis1` z Wiktextract przy pozycji meronimu: liczby rozdzielone spacją, np. `0 0`; źródło go nie opisuje. Ma je każdy z 19 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"0 0"`. |
| `meronyms.sense` | JSON, lista (tekst lub `null`) | Opis znaczenia lub grupy, do której należy pozycja meronimu, po angielsku. Ma je 16 z 19 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"constituent settlements of the rural gmina"`. |
| `meronyms.english` | JSON, lista (tekst lub `null`) | Angielskie objaśnienie pozycji meronimu. Ma je 16 z 19 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"village"`. |
| `meronyms.translation` | JSON, lista (tekst lub `null`) | Tłumaczenie pozycji meronimu (w danych takie samo jak `english`). Ma je 16 z 19 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"village"`. |
| `original_title` | JSON, tekst | Pojawia się w sześciu rekordach, np. `a/languages M to Z`. |
| `pos` | JSON, tekst | Część mowy: `noun`, `verb`, `name`, `adj` i inne (ok. 20 wartości). |
| `related.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wyrazu pokrewnego po angielsku, np. `noun`, `perfective`, `colloquial`. Ma je 43 257 z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `["adverb"]`. |
| `related.word` | JSON, lista tekstów | Hasło wyrazu pokrewnego. Ma je każdy z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"piesko"`. |
| `related._dis1` | JSON, lista tekstów | Techniczne pole `_dis1` z Wiktextract przy pozycji wyrazu pokrewnego: liczby rozdzielone spacją, np. `0 0`; źródło go nie opisuje. Ma je każdy z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"0 0 0 0 0 0 0 0"`. |
| `related.sense` | JSON, lista (tekst lub `null`) | Opis znaczenia lub grupy, do której należy pozycja wyrazu pokrewnego, po angielsku. Ma je 60 z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"conjunctions"`. |
| `related.english` | JSON, lista (tekst lub `null`) | Angielskie objaśnienie pozycji wyrazu pokrewnego. Ma je 56 z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"Congo, Democratic Republic of the Congo"`. |
| `related.translation` | JSON, lista (tekst lub `null`) | Tłumaczenie pozycji wyrazu pokrewnego (w danych takie samo jak `english`). Ma je 56 z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"Congo, Democratic Republic of the Congo"`. |
| `related.source` | JSON, lista (tekst lub `null`) | Skąd pochodzi pozycja wyrazu pokrewnego: strona tezaurusa Wikisłownika, np. `Thesaurus:mierny`. Ma je 16 z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"Thesaurus:pić"`. |
| `related.roman` | JSON, lista (tekst lub `null`) | Zapis łaciński lub dodatkowa uwaga przy pozycji wyrazu pokrewnego. Ma je 3 z 44 365 obiektów. Komórka pusta (brak listy) w ok. 96% wierszy. Przykład elementu: `"internetową"`. |
| `senses.links` | JSON, lista (lista list tekstów lub `null`) | Odnośniki w definicji: lista par tekst i cel strony, np. `["iść","iść#Polish"]`. Ma je 266 408 z 267 966 obiektów. Przykład elementu: `[["dog", "dog"], ["Canidae", "Canidae#Translingual"]]`. |
| `senses.glosses` | JSON, lista (lista tekstów lub `null`) | Definicje znaczenia po angielsku; jeden element to lista z definicją. Ma je 267 927 z 267 966 obiektów. Przykład elementu: `["perquisite, free gift"]`. |
| `senses.tags` | JSON, lista (lista tekstów lub `null`) | Cechy znaczenia po angielsku, np. `feminine`, `masculine`, `person`, `inanimate`. Ma je 259 153 z 267 966 obiektów. Przykład elementu: `["inanimate", "masculine"]`. |
| `senses.id` | JSON, lista tekstów | Identyfikator znaczenia, np. `en-gratis-pl-adv-Tq5JknaM`. Ma je każdy z 267 966 obiektów. Przykład elementu: `"en-gratis-pl-noun-2yQ0j459"`. |
| `senses.synonyms` | JSON, lista (lista obiektów lub `null`) | Synonimy przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 48 420 z 267 966 obiektów. Przykład elementu: `[{"word": "glina"}, {"word": "gliniarz"}]`. |
| `senses.antonyms` | JSON, lista (lista obiektów lub `null`) | Antonimy przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 3 656 z 267 966 obiektów. Przykład elementu: `[{"word": "odpłatnie"}, {"word": "płatnie"}]`. |
| `senses.derived` | JSON, lista (lista obiektów lub `null`) | Wyrazy pochodne przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 8 957 z 267 966 obiektów. Przykład elementu: `[{"tags": ["adjective"], "word": "quizowy"}]`. |
| `senses.categories` | JSON, lista (lista obiektów lub `null`) | Kategorie znaczenia; lista obiektów `name`, `kind`, `parents`, `source`, `orig`, ... (puste `[]` w 13 707 znaczeniach). Ma je 255 941 z 267 966 obiektów. Przykład elementu: `[{"name": "Biecz Polish", "kind": "other", "parents": [], "source": "w"}]`. |
| `senses.topics` | JSON, lista (lista tekstów lub `null`) | Dziedziny znaczenia po angielsku, np. `law`, `military`. Ma je 21 618 z 267 966 obiektów. Przykład elementu: `["hobbies", "hunting", "lifestyle"]`. |
| `senses.raw_glosses` | JSON, lista (lista tekstów lub `null`) | Definicje z kwalifikatorami w nawiasie, np. `(reflexive with się, colloquial) ...`. Ma je 103 199 z 267 966 obiektów. Przykład elementu: `["(hunting) male fox or badger"]`. |
| `senses.qualifier` | JSON, lista (tekst lub `null`) | Kwalifikator dialektu lub zakresu, np. `Near Masovian`, `Central Greater Poland`. Ma je 7 227 z 267 966 obiektów. Przykład elementu: `"children's games"`. |
| `senses.wikipedia` | JSON, lista (lista tekstów lub `null`) | Tytuły artykułów Wikipedii powiązanych ze znaczeniem. Ma je 386 z 267 966 obiektów. Przykład elementu: `["History of Polish orthography"]`. |
| `senses.related` | JSON, lista (lista obiektów lub `null`) | Wyrazy pokrewne przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 16 672 z 267 966 obiektów. Przykład elementu: `[{"tags": ["noun"], "word": "abandonware"}]`. |
| `senses.examples` | JSON, lista (lista obiektów lub `null`) | Przykłady użycia; lista obiektów z `text` i innymi kluczami. Ma je 11 298 z 267 966 obiektów. Przykład elementu: `[{"text": "a- + społeczny → aspołeczny", "type": "example"}]`. |
| `senses.coordinate_terms` | JSON, lista (lista obiektów lub `null`) | Terminy współrzędne przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 1 497 z 267 966 obiektów. Przykład elementu: `[{"word": "poronienie"}]`. |
| `senses.form_of` | JSON, lista (lista obiektów lub `null`) | Odesłanie do hasła, którego formą jest znaczenie; lista obiektów `word`, np. `iść`. Ma je 101 226 z 267 966 obiektów. Przykład elementu: `[{"word": "kuna"}]`. |
| `senses.alt_of` | JSON, lista (lista obiektów lub `null`) | Odesłanie do hasła, którego wariantem jest znaczenie; lista obiektów `word`. Ma je 8 745 z 267 966 obiektów. Przykład elementu: `[{"word": "no", "extra": "yes"}]`. |
| `senses.info_templates` | JSON, lista (lista obiektów lub `null`) | Szablony informacyjne znaczenia, np. rząd przypadka `[with genitive]`; lista obiektów `args`, `name`, `extra_data`, `expansion`. Ma je 6 675 z 267 966 obiektów. |
| `senses.raw_tags` | JSON, lista (lista tekstów lub `null`) | Kwalifikatory znaczenia w brzmieniu ze strony, np. `with się`, `of people`. Ma je 12 973 z 267 966 obiektów. Przykład elementu: `["used in descriptions"]`. |
| `senses.senseid` | JSON, lista (lista tekstów lub `null`) | Identyfikatory znaczenia w Wikisłowniku, np. `pl:plant`, `pl:fruit`. Ma je 1 414 z 267 966 obiektów. Przykład elementu: `["pl:vocative"]`. |
| `senses.wikidata` | JSON, lista (lista tekstów lub `null`) | Identyfikatory Wikidata znaczenia, np. `Q15416`. Ma je 262 z 267 966 obiektów. Przykład elementu: `["Q12280"]`. |
| `senses.hypernyms` | JSON, lista (lista obiektów lub `null`) | Hiperonimy przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 2 982 z 267 966 obiektów. Przykład elementu: `[{"word": "szal"}]`. |
| `senses.attestations` | JSON, lista (lista obiektów lub `null`) | Poświadczenia znaczenia; lista obiektów `date` (np. `from 20th c.`) i `references`. Ma je 247 z 267 966 obiektów. Przykład elementu: `[{"date": "from 1546", "references": []}]`. |
| `senses.head_nr` | JSON, lista (liczba całkowita lub `null`) | Numer nagłówka, do którego należy znaczenie (1 lub 2). Ma je 37 z 267 966 obiektów. Przykład elementu: `1`. |
| `senses.hyponyms` | JSON, lista (lista obiektów lub `null`) | Hiponimy przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 13 z 267 966 obiektów. Przykład elementu: `[{"word": "lody włoskie"}, {"word": "lody amerykańskie"}]`. |
| `senses.holonyms` | JSON, lista (lista obiektów lub `null`) | Holonimy przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 28 z 267 966 obiektów. Przykład elementu: `[{"word": "biust"}]`. |
| `senses.meronyms` | JSON, lista (lista obiektów lub `null`) | Meronimy przypisane znaczeniu; jeden element to lista obiektów z kluczami `word`, a czasem `source`, `tags`, `sense`. Ma je 26 z 267 966 obiektów. Przykład elementu: `[{"word": "sutek"}]`. |
| `senses.taxonomic` | JSON, lista (tekst lub `null`) | Uwaga taksonomiczna; w czterech znaczeniach `Wikimedia jargon`. Ma je 4 z 267 966 obiektów. Przykład elementu: `"Wikimedia jargon"`. |
| `sounds.ipa` | JSON, lista (tekst lub `null`) | Zapis wymowy w IPA, np. `[ˈbɛs]`. Ma je 231 357 z 426 431 obiektów. Przykład elementu: `"/ˈɡra.tis/"`. |
| `sounds.rhymes` | JSON, lista (tekst lub `null`) | Rym (końcówka), np. `-aɲɛ`. Ma je 179 430 z 426 431 obiektów. Przykład elementu: `"-atis"`. |
| `sounds.tags` | JSON, lista (lista tekstów lub `null`) | Cechy wymowy: `Middle`, `Polish` (polszczyzna średniopolska), `Łowicz`, `standard`. Ma je 8 514 z 426 431 obiektów. Przykład elementu: `["Middle", "Polish"]`. |
| `sounds.note` | JSON, lista (tekst lub `null`) | Uwaga do wymowy, np. `normal speech`, `prescriptive`. Ma je 42 011 z 426 431 obiektów. Przykład elementu: `"Kuyavia"`. |
| `sounds.homophone` | JSON, lista (tekst lub `null`) | Homofon, np. `Kurz`, `Bóg`. Ma je 15 635 z 426 431 obiektów. Przykład elementu: `"a"`. |
| `sounds.other` | JSON, lista (tekst lub `null`) | Inny zapis wymowy (3 wpisy), np. `/piˈsi/`. Ma je 3 z 426 431 obiektów. Przykład elementu: `"/piˈsi/"`. |
| `sounds.audio` | JSON, lista (tekst lub `null`) | Nazwa pliku z nagraniem (6 wpisów), np. `LL-Q809 (pol)-Poemat-siekierka.wav`. Ma je 6 z 426 431 obiektów. Przykład elementu: `"LL-Q809 (pol)-KaMan-cukinię.wav"`. |
| `sounds.ogg_url` | JSON, lista (tekst lub `null`) | Adres nagrania w formacie OGG (6 wpisów). Ma je 6 z 426 431 obiektów. |
| `sounds.mp3_url` | JSON, lista (tekst lub `null`) | Adres nagrania w formacie MP3 (6 wpisów). Ma je 6 z 426 431 obiektów. |
| `source` | JSON, tekst | Pojawia się w pięciu rekordach, np. `thesaurus`. |
| `synonyms.word` | JSON, lista tekstów | Hasło synonimu. Ma je każdy z 1 440 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"bladź"`. |
| `synonyms.source` | JSON, lista (tekst lub `null`) | Skąd pochodzi pozycja synonimu: strona tezaurusa Wikisłownika, np. `Thesaurus:mierny`. Ma je 1 426 z 1 440 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"Thesaurus:prostytutka"`. |
| `synonyms._dis1` | JSON, lista tekstów | Techniczne pole `_dis1` z Wiktextract przy pozycji synonimu: liczby rozdzielone spacją, np. `0 0`; źródło go nie opisuje. Ma je każdy z 1 440 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"0 0"`. |
| `synonyms.tags` | JSON, lista (lista tekstów lub `null`) | Cechy synonimu po angielsku, np. `noun`, `perfective`, `colloquial`. Ma je 629 z 1 440 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `["dialectal", "imperfective"]`. |
| `synonyms.english` | JSON, lista (tekst lub `null`) | Angielskie objaśnienie pozycji synonimu. Ma je 1 z 1 440 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"around"`. |
| `synonyms.translation` | JSON, lista (tekst lub `null`) | Tłumaczenie pozycji synonimu (w danych takie samo jak `english`). Ma je 1 z 1 440 obiektów. Komórka pusta (brak listy) w ok. 100% wierszy. Przykład elementu: `"around"`. |
| `word` | JSON, tekst | Hasło. |
| `dataset` | tekst | `kaikki_enwiktionary`. |
