# Otwarte sprawy

## `src/polmorfex/sources.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`.

### Błędy

- [ ] `id: ../../esc` w manifeście wychodzi poza `downloads_dir`, bo kontrola
  ścieżki liczy bazę już z `source_id` (`:133-140`). Wymagać
  `id == manifest_path.parent.name`; wykryje to też powtórzone `id`.
- [ ] Po błędzie SHA-256 zły plik zostaje pod docelową ścieżką (`:240-241`),
  a etapy czytają go bez sprawdzania. Weryfikować `.part`, potem `replace`.
- [ ] Nieistniejący `sources_dir` daje `[]` (`:123`), więc `verify` kończy się
  sukcesem bez sprawdzenia czegokolwiek. Rzucać `SourceError`, gdy brak
  manifestów.
- [ ] Zepsuty YAML rzuca `ParserError` (`:98`), a CLI łapie tylko
  `SourceError`. To samo z `OSError` i błędami sieci (`:170`). Opakować
  w `SourceError`.
- [ ] `sha256: zz` przechodzi parsowanie (`:59`). Walidować
  `re.fullmatch(r"[0-9a-f]{64}", ...)`.
- [ ] `urlopen` bez `timeout` może wisieć bez końca (`:170`).

### Reużywalność i podział

- [ ] Etapy omijają manifesty: `stages/common.py`
  i `stages/stage02_word_relations.py` mają na sztywno nazwy plików
  (np. `sgjp-20261115.tab.gz`). Użyć `load_manifest` i `resolve_file_path`,
  zachowując obsługę rozpakowanych `.tab` i `.jsonl`.
- [ ] `compute_sha256` i `_CHUNK_SIZE` są zduplikowane w `stages/common.py`.
  Zostawić jedną wersję.
- [ ] `sync_sources` filtruje, pobiera, weryfikuje i formatuje napisy.
  Wydzielić `select_manifests(manifests, ids)` i `sync_file(...) -> Status`
  (`StrEnum`: `OK`, `CACHED`, `DOWNLOADED`); teksty raportu składać w CLI.
- [ ] Opcjonalnie, gdy moduł urośnie: podział na `manifest.py` (model
  i parsowanie) oraz `fetch.py` (sieć i weryfikacja).

### Współczesny Python

- [ ] `type StorageMode = Literal["git", "external"]` (PEP 695) albo `StrEnum`.
- [ ] `hashlib.file_digest(handle, "sha256")` zamiast własnej pętli.
- [ ] `shutil.copyfileobj(response, output)` zamiast pętli w `download_file`.
- [ ] `urlopen(url, timeout=60)` bez osobnego `Request` (jeden `noqa` mniej).

### Drobne

- [ ] Plik z cache jest hashowany dwa razy (`:228-229`). Sprawdzić rozmiar,
  potem hashować raz.
- [ ] `if item.url is None` (`:234`) to w praktyce martwy kod, służy tylko
  zawężeniu typu.
- [ ] `except Exception` nie sprząta `.part` po Ctrl-C.

### Testy do dopisania

- [ ] Zły `id`, zepsuty YAML, brak katalogu, zły format SHA-256, nieudane
  pobranie nie zostawia pliku.

### Czego nie dodawać

Pydantic, `Protocol` dla downloadera, hierarchii klas. Ręczna walidacja
wystarczy po dokręceniu.

## `src/polmorfex/__init__.py` — przegląd kodu (2026-12-14)

Numery linii odnoszą się do commita `11001ae`.

### Błędy

- [ ] Błędy etapów kończą się tracebackiem (`stage01`, `stage02`, `graphs`);
  `SourceError` jest łapany tylko dla `fetch` i `verify` (`:221-280`). Łapać
  `SourceError`, `OSError` i `ValueError` w jednym miejscu w `main`.
- [ ] `--workers -3` jest przyjmowane i po cichu zamieniane na 1. Dodać typ
  `positive_int`.
- [ ] `--port 99999` kończy się `OverflowError` z tracebackiem. Walidować
  zakres 0-65535.
- [ ] `verify --sources-dir <nieistniejący>` kończy się kodem 0 bez żadnego
  komunikatu. Przyczyna i poprawka w `sources.py` (sekcja wyżej).

### Podział

- [ ] `__init__.py` to całe CLI i importuje wszystkie etapy, więc
  `import polmorfex.sources` ładuje też `networkx`, `rustworkx`, `ipysigma`
  i `IPython` (ok. 295 ms, z czego samo `sources` ok. 37 ms). Przenieść CLI do
  `cli.py`, w `__init__.py` zostawić docstring, a w `pyproject.toml` ustawić
  `polmorfex = "polmorfex.cli:main"`.
- [ ] Drabinę `if args.command == ...` zastąpić funkcjami `_cmd_fetch`,
  `_cmd_stage01` itd. podpiętymi przez `set_defaults(handler=...)`.
- [ ] `--sources-dir` i `--downloads-dir` są zdefiniowane dwa razy. Wydzielić
  parser nadrzędny i użyć `parents=[...]`.
- [ ] `_DEFAULT_SOURCES_DIR` i `_DEFAULT_DOWNLOADS_DIR` powielają stałe
  z `stages/common.py`. Zostawić jedną definicję w lekkim module.

### Drobne

- [ ] `--serve` i `--serve-only` powinny być w grupie wzajemnie wykluczającej.
- [ ] `graph_res`, `res02`, `result`: ujednolicić nazwy.
- [ ] `build_stage02` dostaje `workers` obok `Stage02Options`, a
  `build_stage02_graphs` wszystko w opcjach. Ujednolicić.
- [ ] Brak `__main__.py`, więc `python -m polmorfex` nie działa.
- [ ] Domyślne ścieżki są względne wobec katalogu roboczego. Napisać to
  w `--help`.

### Testy do dopisania

- [ ] CLI nie ma testów. Dodać: parsowanie podkomend, złe `--workers`
  i `--port`, brak danych wejściowych daje `error: ...` i kod 1.

### Czego nie dodawać

`click`, `typer`, klas komend, rejestru pluginów. `argparse` wystarczy.
