# Źródła danych językowych

Katalog `data/sources/` przechowuje katalog i metadane zasobów wejściowych
dla języka polskiego. Każde źródło ma własny podkatalog `data/sources/<grupa>/<id>/`.
Wszystkie obecne, czyli zbiory z metadanymi o słowach, są w grupie
`morfs/`; zbiory samych tekstów dostaną osobną grupę. Podkatalog
zawiera:

- `SOURCE.yaml` — metadane pochodzenia (repozytorium/URL, przypięty commit lub
  wersja, data importu, licencja, cytowanie, suma kontrolna SHA-256, schemat
  pliku i uwagi),
- oryginalne pliki ze źródła (`storage: git`, domyślne) zapisane w repozytorium
  bez modyfikacji — albo oznaczenie `storage: external` dla dużych słowników
  pobieranych lokalnie do ignorowanego katalogu `data/downloads/<grupa>/<id>/`.

## Pobieranie i weryfikacja źródeł

```sh
# Pobierz brakujące zewnętrzne źródła (SGJP, PoliMorf) i zweryfikuj SHA-256:
uv run polmorfex fetch

# Pobierz tylko wybrane źródło:
uv run polmorfex fetch --source sgjp

# Zweryfikuj sumy SHA-256 obecnych plików bez pobierania:
uv run polmorfex verify
```

## Zaimportowane źródła

| ID | Źródło | Przechowywanie | Zakres (PL) | Pliki | Licencja | Manifest |
| --- | --- | --- | --- | --- | --- | --- |
| `morphynet` | [MorphyNet](https://github.com/kbatsuren/MorphyNet) | git | Morfologia derywacyjna (58 711 par, 440 afiksów; brak danych fleksyjnych w upstream — issue #9) | [`pol.derivational.v1.tsv`](morfs/morphynet/pol.derivational.v1.tsv) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [`morfs/morphynet/SOURCE.yaml`](morfs/morphynet/SOURCE.yaml) |
| `unisegments_metamorphosis` | [UniSegments 1.5](http://hdl.handle.net/11234/1-6130) (`pol-Metamorphosis`) | git | Pełna ręczna segmentacja 200 form odmienionych (granice morfów bez etykiet typów, z UPOS, `UD_feats` i `PPM`) | [`pol-Metamorphosis.useg`](morfs/unisegments_metamorphosis/pol-Metamorphosis.useg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`morfs/unisegments_metamorphosis/SOURCE.yaml`](morfs/unisegments_metamorphosis/SOURCE.yaml) |
| `sgjp` | [SGJP](https://sgjp.pl/) (`20261115`) | external (`data/downloads/morfs/sgjp/`) | Słownik fleksyjny SGJP (7 458 563 wiersze, 5 028 891 form, 387 401 lematów; brak jawnych granic morfów) | `sgjp-20261115.tab.gz` | BSD-2-Clause | [`morfs/sgjp/SOURCE.yaml`](morfs/sgjp/SOURCE.yaml) |
| `polimorf` | [PoliMorf](https://zil.ipipan.waw.pl/PoliMorf) (`20261115`) | external (`data/downloads/morfs/polimorf/`) | Słownik fleksyjny SGJP + Morfologik (8 505 685 wierszy, 5 459 492 formy, 389 822 lematy; brak jawnych granic morfów) | `polimorf-20261115.tab.gz` | BSD-2-Clause | [`morfs/polimorf/SOURCE.yaml`](morfs/polimorf/SOURCE.yaml) |
| `nkjp1m` | [NKJP1M](https://huggingface.co/datasets/ipipan/nkjp1m) (`v1.3.2`) | external (`data/downloads/morfs/nkjp1m/`) | Ręcznie ujednoznaczniony korpus 1M tokenów (85 662 zdania, 1 215 881 tokenów; lematy, tagi Morfeusz 2/SGJP, podział aglutynantów) | `nkjp1m_{train,dev,test}.jsonl.gz` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | [`morfs/nkjp1m/SOURCE.yaml`](morfs/nkjp1m/SOURCE.yaml) |
| `polish_wfn` | [Polish WFN](https://ufal.mff.cuni.cz/derinet) (`0.5`) | external (`data/downloads/morfs/polish_wfn/`) | Sieć relacji słowotwórczych (189 217 par, bez afiksów i części mowy); użyte tylko pary różniące się znanym afiksem | `polish-wfn-0.5.zip` | [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) | [`morfs/polish_wfn/SOURCE.yaml`](morfs/polish_wfn/SOURCE.yaml) |
| `wiktionary_prefixes` | Wikisłowniki [en](https://en.wiktionary.org/wiki/Category:Polish_prefixes) i [pl](https://pl.wiktionary.org/wiki/Kategoria:J%C4%99zyk_polski_-_przedrostki) | git | 317 prefiksów z metadanymi; dodatkowe „znane prefiksy” dla par Polish WFN | [`prefixes.tsv`](morfs/wiktionary_prefixes/prefixes.tsv) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`morfs/wiktionary_prefixes/SOURCE.yaml`](morfs/wiktionary_prefixes/SOURCE.yaml) |
| `wiktionary_suffixes` | Wikisłowniki en ([sufiksy](https://en.wiktionary.org/wiki/Category:Polish_suffixes), [formy](https://en.wiktionary.org/wiki/Category:Polish_suffix_forms)) i [pl](https://pl.wiktionary.org/wiki/Kategoria:J%C4%99zyk_polski_-_przyrostki) | git | 3461 sufiksów i form z metadanymi; dodatkowe „znane sufiksy” dla par Polish WFN | [`suffixes.tsv`](morfs/wiktionary_suffixes/suffixes.tsv) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`morfs/wiktionary_suffixes/SOURCE.yaml`](morfs/wiktionary_suffixes/SOURCE.yaml) |
