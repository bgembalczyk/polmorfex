# Źródła danych językowych

Katalog `data/sources/` przechowuje katalog i metadane zasobów wejściowych
dla języka polskiego. Każde źródło ma własny podkatalog `data/sources/<grupa>/<id>/`.
Grupy to `lexical/` (zbiory z metadanymi gramatycznymi, morfologicznymi lub
słowotwórczymi: słowniki fleksyjne, sieci derywacyjne, listy afiksów,
etymologie, korpusy anotowane morfologicznie) oraz
[`texts/`](texts/README.md) (korpusy tekstowe i zasoby bez analizy
gramatycznej czy słowotwórczej — również wtedy, gdy zawierają same definicje
haseł lub etykiety pozalingwistyczne, np. sentyment). Podkatalog źródła zawiera:

- `SOURCE.yaml` — metadane pochodzenia (repozytorium/URL, przypięty commit lub
  wersja, data importu, licencja, cytowanie, suma kontrolna lub adres listy
  sum, schemat pliku i uwagi),
- pliki zapisane w repozytorium (`storage: git`, domyślne) albo dane spoza
  Gita w `data/downloads/<grupa>/<id>/`. `storage: external` oznacza plik
  pobierany z URL. `storage: local` oznacza lokalnie przygotowany zbiór,
  np. plik złożony z wielu stron HTML. `fetch` sprawdza jego sumę, gdy plik
  jest dostępny. `verify` zgłasza brak zadeklarowanego pliku.

## Pobieranie i weryfikacja źródeł

```sh
# Pobierz brakujące lub zaktualizowane źródła i zweryfikuj sumy:
uv run polmorfex fetch

# Pobierz tylko wybrane źródło:
uv run polmorfex fetch --source sgjp

# Sprawdź najnowszą wersję polskiego Wikisłownika i pobierz ją w razie potrzeby:
uv run polmorfex fetch --source plwiktionary

# Zweryfikuj sumy obecnych plików bez pobierania zbiorów:
uv run polmorfex verify
```

Dla `plwiktionary` oba polecenia sprawdzają bieżącą sumę SHA-1 z Wikimedia.
Plik jest wymieniany po pomyślnej weryfikacji. Zrzut służy jako źródło do
pobrania i wymaga osobnego odczytu XML.

## Gdy pliki Kaikki znikną lub się zmienią

Kaikki nadpisuje pliki pod tym samym adresem, a oba pliki z samymi
polskimi hasłami oznacza jako przeznaczone do usunięcia. Polecenie
`fetch` zatrzymuje się na pierwszym błędzie, a `kaikki_*` są na początku
listy, więc pozostałe źródła pobieraj wtedy z `--source`.

**Suma się nie zgadza (nowa wersja pod tym samym adresem).** Pobierz plik
ręcznie i wpisz nowe `sha256`, `bytes` i daty w `SOURCE.yaml`:

```sh
cd data/downloads/lexical/kaikki_enwiktionary
curl -sSfL -o enwiktionary-pl.jsonl.gz \
  https://kaikki.org/dictionary/Polish/kaikki.org-dictionary-Polish.jsonl.gz
shasum -a 256 enwiktionary-pl.jsonl.gz
wc -c enwiktionary-pl.jsonl.gz
```

**Plik zniknął (404).** Pobierz surowy zrzut i zostaw tylko hasła polskie:

| Źródło | Surowy plik (wszystkie języki) | Rozmiar `.gz` |
| --- | --- | --- |
| `kaikki_plwiktionary` | <https://kaikki.org/plwiktionary/raw-wiktextract-data.jsonl.gz> | ok. 138 MB |
| `kaikki_enwiktionary` | <https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz> | ok. 2,9 GB |

```sh
set -o pipefail
curl -sSfL https://kaikki.org/plwiktionary/raw-wiktextract-data.jsonl.gz |
  gunzip |
  uv run python -X utf8 -c '
import json, sys
for line in sys.stdin:
    if json.loads(line).get("lang_code") == "pl":
        sys.stdout.write(line)
' |
  gzip > data/downloads/lexical/kaikki_plwiktionary/plwiktionary-pl.jsonl.gz
```

Potem wpisz nowe `sha256` i `bytes`, a w `url` adres surowego pliku.
`fetch` nie filtruje, więc na świeżym klonie trzeba najpierw wykonać to
polecenie.

- Dla polskiego Wikisłownika surowy zrzut z 2026-12-01 miał tyle samo
  polskich haseł, etymologii, powiązań, form i przykładów co plik
  `język polski`. Dla angielskiego tego nie porównano.
- Zapasowo polską edycję podaje też
  <https://kaikki.org/dictionary/downloads/pl/pl-extract.jsonl.gz>.
  To polski Wikisłownik, nie polskie hasła angielskiego.
- W ostateczności zostaje zrzut XML (`plwiktionary` albo zrzut
  angielskiego Wikisłownika z <https://dumps.wikimedia.org/enwiktionary/>)
  przetworzony lokalnie narzędziem
  [wiktextract](https://github.com/tatuylonen/wiktextract).

## Zaimportowane źródła

| ID | Źródło | Przechowywanie | Zakres (PL) | Pliki | Licencja | Manifest |
| --- | --- | --- | --- | --- | --- | --- |
| `morphynet` | [MorphyNet](https://github.com/kbatsuren/MorphyNet) | git | Morfologia derywacyjna (58 711 par, 440 afiksów; brak danych fleksyjnych w upstream — issue #9) | [`pol.derivational.v1.tsv`](lexical/morphynet/pol.derivational.v1.tsv) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [`lexical/morphynet/SOURCE.yaml`](lexical/morphynet/SOURCE.yaml) |
| `unisegments_metamorphosis` | [UniSegments 1.5](http://hdl.handle.net/11234/1-6130) (`pol-Metamorphosis`) | git | Pełna ręczna segmentacja 200 form odmienionych (granice morfów bez etykiet typów, z UPOS, `UD_feats` i `PPM`) | [`pol-Metamorphosis.useg`](lexical/unisegments_metamorphosis/pol-Metamorphosis.useg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/unisegments_metamorphosis/SOURCE.yaml`](lexical/unisegments_metamorphosis/SOURCE.yaml) |
| `sgjp` | [SGJP](https://sgjp.pl/) (`20261115`) | external (`data/downloads/lexical/sgjp/`) | Słownik fleksyjny SGJP (7 458 563 wiersze, 5 028 891 form, 387 401 lematów; brak jawnych granic morfów) | `sgjp-20261115.tab.gz` | BSD-2-Clause | [`lexical/sgjp/SOURCE.yaml`](lexical/sgjp/SOURCE.yaml) |
| `polimorf` | [PoliMorf](https://zil.ipipan.waw.pl/PoliMorf) (`20261115`) | external (`data/downloads/lexical/polimorf/`) | Słownik fleksyjny SGJP + Morfologik (8 505 685 wierszy, 5 459 492 formy, 389 822 lematy; brak jawnych granic morfów) | `polimorf-20261115.tab.gz` | BSD-2-Clause | [`lexical/polimorf/SOURCE.yaml`](lexical/polimorf/SOURCE.yaml) |
| `nkjp1m` | [NKJP1M](https://huggingface.co/datasets/ipipan/nkjp1m) (`v1.3.2`) | external (`data/downloads/lexical/nkjp1m/`) | Ręcznie ujednoznaczniony korpus 1M tokenów (85 662 zdania, 1 215 881 tokenów; lematy, tagi Morfeusz 2/SGJP, podział aglutynantów) | `nkjp1m_{train,dev,test}.jsonl.gz` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [`lexical/nkjp1m/SOURCE.yaml`](lexical/nkjp1m/SOURCE.yaml) |
| `polish_wfn` | [Polish WFN](https://ufal.mff.cuni.cz/derinet) (`0.5`) | external (`data/downloads/lexical/polish_wfn/`) | Sieć relacji słowotwórczych (189 217 par, bez afiksów i części mowy); użyte tylko pary różniące się znanym afiksem | `polish-wfn-0.5.zip` | [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) | [`lexical/polish_wfn/SOURCE.yaml`](lexical/polish_wfn/SOURCE.yaml) |
| `wiktionary_prefixes` | Wikisłowniki [en](https://en.wiktionary.org/wiki/Category:Polish_prefixes) i [pl](https://pl.wiktionary.org/wiki/Kategoria:J%C4%99zyk_polski_-_przedrostki) | git | 317 prefiksów z metadanymi; dodatkowe „znane prefiksy” dla par Polish WFN | [`prefixes.tsv`](lexical/wiktionary_prefixes/prefixes.tsv) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/wiktionary_prefixes/SOURCE.yaml`](lexical/wiktionary_prefixes/SOURCE.yaml) |
| `wiktionary_suffixes` | Wikisłowniki en ([sufiksy](https://en.wiktionary.org/wiki/Category:Polish_suffixes), [formy](https://en.wiktionary.org/wiki/Category:Polish_suffix_forms)) i [pl](https://pl.wiktionary.org/wiki/Kategoria:J%C4%99zyk_polski_-_przyrostki) | git | 3461 sufiksów i form z metadanymi; dodatkowe „znane sufiksy” dla par Polish WFN | [`suffixes.tsv`](lexical/wiktionary_suffixes/suffixes.tsv) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/wiktionary_suffixes/SOURCE.yaml`](lexical/wiktionary_suffixes/SOURCE.yaml) |
| `plwiktionary` | [Polski Wikisłownik](https://dumps.wikimedia.org/plwiktionary/) | external (`data/downloads/lexical/plwiktionary/`) | Najnowszy zrzut treści wielojęzycznego słownika | `plwiktionary-latest-pages-articles.xml.bz2` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/plwiktionary/SOURCE.yaml`](lexical/plwiktionary/SOURCE.yaml) |
| `kaikki_plwiktionary` | [Kaikki](https://kaikki.org/plwiktionary/) | external (`data/downloads/lexical/kaikki_plwiktionary/`) | Polskie hasła polskiego Wikisłownika (126 815): etymologie, wyrazy pokrewne, formy, przykłady zdań | `plwiktionary-pl.jsonl.gz` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/kaikki_plwiktionary/SOURCE.yaml`](lexical/kaikki_plwiktionary/SOURCE.yaml) |
| `kaikki_enwiktionary` | [Kaikki](https://kaikki.org/dictionary/Polish/) | external (`data/downloads/lexical/kaikki_enwiktionary/`) | Polskie hasła angielskiego Wikisłownika (200 176): rozbiory morfologiczne w etymologiach, formy, przykłady zdań | `enwiktionary-pl.jsonl.gz` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/kaikki_enwiktionary/SOURCE.yaml`](lexical/kaikki_enwiktionary/SOURCE.yaml) |
| `ccpl` | [Corpus of the Colloquial Polish Language](https://hdl.handle.net/11321/637) (`rev_2`, `3.05`) | external (`data/downloads/lexical/ccpl/`) | Ręcznie tagowany korpus języka potocznego z sieci. Dwie wersje mają 5 987 wspólnych identyfikatorów dokumentów. | `CCPL_rev_2.zip`, `ccpl-3.05.zip` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [`lexical/ccpl/SOURCE.yaml`](lexical/ccpl/SOURCE.yaml) |
| `polish_youth_slang_classification` | [Polish Youth Slang Classification](https://huggingface.co/datasets/jziebura/polish_youth_slang_classification) | external (`data/downloads/texts/polish_youth_slang_classification/`) | Przykłady użycia polskiego slangu młodzieżowego z definicjami i sentymentem (5 422 wiersze, 4 040 haseł; bez anotacji gramatycznej/słowotwórczej) | `{train,validation,test}.parquet` | brak deklaracji w repo HF (`NOASSERTION`) | [`texts/polish_youth_slang_classification/SOURCE.yaml`](texts/polish_youth_slang_classification/SOURCE.yaml) |
| `ban_pl` | [BAN-PL](https://github.com/NASK-NLP/BAN-PL) | external (`data/downloads/texts/ban_pl/`) | 24 000 wpisów i komentarzy z Wykopu (połowa zablokowana przez moderację); tylko etykiety całych wpisów; treści obraźliwe | `BAN-PL_2.zip` (z hasłem) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [`texts/ban_pl/SOURCE.yaml`](texts/ban_pl/SOURCE.yaml) |
| `ban_pl_vulgarisms` | [BAN-PL](https://github.com/NASK-NLP/BAN-PL) | external (`data/downloads/lexical/ban_pl_vulgarisms/`) | Lista 6482 form wulgarnych, bez lematów i tagów | `polish_vulgarisms.txt` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [`lexical/ban_pl_vulgarisms/SOURCE.yaml`](lexical/ban_pl_vulgarisms/SOURCE.yaml) |
| `8tags` | [8TAGS](https://huggingface.co/datasets/sdadas/8tags) | external (`data/downloads/texts/8tags/`) | 49 373 zdania z nagłówków i opisów artykułów z wykop.pl w 8 kategoriach tematycznych (bez anotacji gramatycznej/słowotwórczej) | `{train,validation,test}.jsonl` | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) | [`texts/8tags/SOURCE.yaml`](texts/8tags/SOURCE.yaml) |
| `mtg_sociolect_wojcik` | [Słownik socjolektu graczy MtG](https://psychatog.pl/wp-content/uploads/2021/02/Slownik-socjolektu-MtG-Armin-Wojcik.pdf) (A. Wójcik, 2015) | external (`data/downloads/texts/mtg_sociolect_wojcik/`) | Praca licencjacka ze słownikiem slangu graczy, czytana jako tekst | `slownik.pdf` | brak otwartej licencji | [`texts/mtg_sociolect_wojcik/SOURCE.yaml`](texts/mtg_sociolect_wojcik/SOURCE.yaml) |
| `psychatog_mtg_slang` | [Psychatog.pl](https://psychatog.pl/jak-zaczac/slownik-slangu-magicowego/) | external (`data/downloads/texts/psychatog_mtg_slang/`) | Słownik slangu magicowego ze strony, czytany jako tekst | `page.json` | brak otwartej licencji | [`texts/psychatog_mtg_slang/SOURCE.yaml`](texts/psychatog_mtg_slang/SOURCE.yaml) |
| `zabawa_english_loans` | [M. Zabawa, *English Lexical Loans in Informal Polish of Computer Users*](https://doi.org/10.31261/PN.4301) (2025) | git (`loans.tsv`), external (`data/downloads/lexical/zabawa_english_loans/`) | 548 zapożyczeń z angielskiego: polski zapis, angielski wzór, liczba wystąpień | `loans.tsv`, `book.pdf` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/zabawa_english_loans/SOURCE.yaml`](lexical/zabawa_english_loans/SOURCE.yaml) |
| `it_english_borrowings` | [English > Polish borrowings in IT](https://github.com/krzwierz79/IT_english_borrowings) | git (`borrowings.tsv`, `LICENSE.txt`), external (`data/downloads/lexical/it_english_borrowings/`) | 150 angielskich terminów IT, ich spolszczenia i polskie odpowiedniki | `borrowings.tsv`, `upstream-readme.txt` | [GNU GPL v3](https://www.gnu.org/licenses/gpl-3.0.html) | [`lexical/it_english_borrowings/SOURCE.yaml`](lexical/it_english_borrowings/SOURCE.yaml) |
| `slangu_pl` | [Slangu.pl](https://www.slangu.pl/) | local (`data/downloads/texts/slangu_pl/`) | 392 hasła slangu z definicjami, przykładami i tagami, stan z 2026-12-17 | `entries.jsonl` | brak deklaracji (`NOASSERTION`) | [`texts/slangu_pl/SOURCE.yaml`](texts/slangu_pl/SOURCE.yaml) |
| `klauze_dog_names` | [M. Klauze, nazwy ras psów w socjolekcie miłośników psów](https://pressto.amu.edu.pl/index.php/pspsj/article/view/11993) (2017) | external (`data/downloads/lexical/klauze_dog_names/`) | Nieoficjalne nazwy ras z podziałem na sposoby tworzenia | `article.pdf` | [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) | [`lexical/klauze_dog_names/SOURCE.yaml`](lexical/klauze_dog_names/SOURCE.yaml) |
| `korba` | [KORBA](https://www.korba.edu.pl/download) (`2.0`) | external (`data/downloads/lexical/korba/`) | Ręcznie anotowany podkorpus polszczyzny XVII–XVIII w. (2 091 dokumentów TEI NKJP, 826 569 ujednoznacznionych segmentów); pary wyłącznie z KORBA odkładane w etapie 02 do `deferred/archaic_inflections.tsv` | `korba_xml.zip` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`lexical/korba/SOURCE.yaml`](lexical/korba/SOURCE.yaml) |
| `ojikm_slownik` | [Słownik Obserwatorium Języka i Kultury Młodzieży](https://obserwatorium-mlodziezy.ujk.edu.pl/slownik/) (UJK) | local (`data/downloads/lexical/ojikm_slownik/`) | 514 haseł języka młodzieży z definicjami i przykładami, część z opisem pochodzenia słowa, stan z 2026-12-17 | `entries.jsonl` | brak otwartej licencji | [`lexical/ojikm_slownik/SOURCE.yaml`](lexical/ojikm_slownik/SOURCE.yaml) |
| `ojikm_korpus` | [Korpus językowy OJiKM](https://obserwatorium-mlodziezy.ujk.edu.pl/korpus/) (UJK) | local (`data/downloads/texts/ojikm_korpus/`) | 1989 cytatów z jednostkami slangu, stan z 2026-12-17 | `units.jsonl` | brak otwartej licencji | [`texts/ojikm_korpus/SOURCE.yaml`](texts/ojikm_korpus/SOURCE.yaml) |
| `obserwatorium_uw` | [Słownik neologizmów polskich OJ UW](https://obserwatoriumjezykowe.uw.edu.pl/hasla/) | local (`data/downloads/lexical/obserwatorium_uw/`) | 2 901 wpisów z definicjami, odsyłaczami lub metadanymi gramatycznymi i słowotwórczymi, stan z 2026-12-17 | `entries.jsonl` | brak deklaracji (`NOASSERTION`) | [`lexical/obserwatorium_uw/SOURCE.yaml`](lexical/obserwatorium_uw/SOURCE.yaml) |
