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
