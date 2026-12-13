# Źródła danych językowych

Katalog `data/sources/` przechowuje surowe dane wejściowe pobrane z zewnętrznych
zasobów dla języka polskiego. Każde źródło ma własny podkatalog
`data/sources/<id>/` zawierający:

- `SOURCE.yaml` — metadane pochodzenia (repozytorium/URL, przypięty commit lub
  wersja, data importu, licencja, cytowanie, suma kontrolna SHA-256, schemat
  pliku i uwagi),
- oryginalne pliki ze źródła, zapisane bez modyfikacji (zgodne z SHA-256).

## Zaimportowane źródła

| ID | Źródło | Zakres (PL) | Pliki | Licencja | Manifest |
| --- | --- | --- | --- | --- | --- |
| `morphynet` | [MorphyNet](https://github.com/kbatsuren/MorphyNet) | Morfologia derywacyjna (58 711 par, 440 afiksów; brak danych fleksyjnych w upstream — issue #9) | [`pol.derivational.v1.tsv`](morphynet/pol.derivational.v1.tsv) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [`morphynet/SOURCE.yaml`](morphynet/SOURCE.yaml) |
| `unisegments_metamorphosis` | [UniSegments 1.5](http://hdl.handle.net/11234/1-6130) (`pol-Metamorphosis`) | Pełna ręczna segmentacja 200 form odmienionych (granice morfów bez etykiet typów, z UPOS, `UD_feats` i `PPM`) | [`pol-Metamorphosis.useg`](unisegments_metamorphosis/pol-Metamorphosis.useg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [`unisegments_metamorphosis/SOURCE.yaml`](unisegments_metamorphosis/SOURCE.yaml) |
