# Źródła danych językowych

Katalog `data/sources/` przechowuje katalog i metadane zasobów wejściowych
dla języka polskiego. Każde źródło ma własny podkatalog `data/sources/<grupa>/<id>/`.
Grupy to `lexical/` (zbiory z metadanymi o słowach: słowniki, listy,
anotowane korpusy) i [`texts/`](texts/README.md) (same teksty, na razie
pusta). Podkatalog źródła zawiera:

- `SOURCE.yaml` — metadane pochodzenia (repozytorium/URL, przypięty commit lub
  wersja, data importu, licencja, cytowanie, suma kontrolna lub adres listy
  sum, schemat pliku i uwagi),
- oryginalne pliki ze źródła (`storage: git`, domyślne) zapisane w repozytorium
  bez modyfikacji — albo oznaczenie `storage: external` dla dużych słowników
  pobieranych lokalnie do ignorowanego katalogu `data/downloads/<grupa>/<id>/`.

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
