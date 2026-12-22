# Zależności importów w pakiecie `polmorfex`

Dokument opisuje aktualny graf zależności importów w `src/polmorfex/`
na dwóch poziomach: pakiety najwyższego poziomu (`core`, `sources`,
`readers`, `pipeline`, `cli`) oraz podpakiety i moduły wewnątrz
`pipeline/`. Służy jako punkt odniesienia dla ustalania dozwolonych
kierunków importów (zadanie REF-179).

Graf odtworzysz jednorazowym skryptem wykorzystującym funkcję
`build_edges` z `tests/test_import_graph.py` (lekki test AST z
REF-179a), np.:

```bash
uv run python - <<'EOF'
import importlib.util
from pathlib import Path

root = Path('.').resolve()
spec = importlib.util.spec_from_file_location(
    'tig', root / 'tests' / 'test_import_graph.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
for edge in mod.build_edges(root):
    print(edge.source, '->', edge.target, edge.kind)
EOF
```

Każdą krawędź klasyfikuje się jako:

- `runtime` — import wykonywany w czasie uruchomienia,
- `TC/local` (type_checking/local) — import w bloku
  `TYPE_CHECKING` albo lokalny import wewnątrz funkcji.

Stan odpowiada commitowi `ae733c9` (gałąź `opencode`).

## Aktualny graf importów

### Poziom 1: pakiety najwyższego poziomu

Krawędzie liczone są między pakietami najwyższego poziomu
(bez krawędzi wewnątrz pakietu). Jedynym węzłem spoza listy
pakietów jest moduł `__main__.py`, który importuje `cli`
(runtime: 1; TC/local: 0).

- `cli` importuje:
  - `core` — runtime: 16; TC/local: 0
  - `pipeline` — runtime: 24; TC/local: 0
  - `sources` — runtime: 2; TC/local: 0
- `core` importuje:
  - `sources` — runtime: 7; TC/local: 0
- `pipeline` importuje:
  - `core` — runtime: 461; TC/local: 0
  - `readers` — runtime: 60; TC/local: 0
  - `sources` — runtime: 9; TC/local: 0
- `readers` importuje:
  - `core` — runtime: 16; TC/local: 0
  - `sources` — runtime: 1; TC/local: 0
- `sources` — nie importuje innych pakietów najwyższego
  poziomu.

### Poziom 2: podpakiety i moduły w `pipeline/`

Węzłami są podpakiety (katalogi) oraz pojedyncze moduły bezpośrednio
w `pipeline/` (`benchmark`, `bucket_spill`, `constants`,
`etymology_cleanup`, `form_cleanup`, `form_headers`,
`inflected_cleanup`, `nested_columns`, `sample_words`,
`singleton_lists`, `source_registry`, `typed_segments`, `types`).
Krawędzie liczone są bez importów wewnątrz jednego węzła.

- `base_lemmas` importuje:
  - `constants` — runtime: 1; TC/local: 0
- `benchmark` importuje:
  - `runner` — runtime: 4; TC/local: 0
- `bucket_spill` importuje:
  - `constants` — runtime: 1; TC/local: 0
- `ccpl_table` importuje:
  - `token_rows` — runtime: 1; TC/local: 0
- `compound_detection` importuje:
  - `constants` — runtime: 4; TC/local: 0
- `etymology_cleanup` importuje:
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `form_cleanup` importuje:
  - `singleton_lists` — runtime: 1; TC/local: 0
- `form_headers` importuje:
  - `form_cleanup` — runtime: 2; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `inflected_cleanup` importuje:
  - `form_cleanup` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 1; TC/local: 0
- `inflectional_segmentation` importuje:
  - `morph_stats` — runtime: 6; TC/local: 0
  - `typed_segments` — runtime: 3; TC/local: 0
- `manual_segmentations` importuje:
  - `parsed_parquet` — runtime: 3; TC/local: 0
  - `parsed_sources` — runtime: 1; TC/local: 0
- `morph_inventory` importuje:
  - `constants` — runtime: 11; TC/local: 0
  - `manual_segmentations` — runtime: 3; TC/local: 0
  - `morph_stats` — runtime: 9; TC/local: 0
  - `typed_segments` — runtime: 1; TC/local: 0
- `morph_stats` importuje:
  - `constants` — runtime: 11; TC/local: 0
- `parsed_parquet` importuje:
  - `nested_columns` — runtime: 3; TC/local: 0
- `parsed_sources` importuje:
  - `nested_columns` — runtime: 1; TC/local: 0
  - `normalized_words` — runtime: 1; TC/local: 0
  - `parsed_parquet` — runtime: 7; TC/local: 0
  - `word_extraction` — runtime: 2; TC/local: 0
- `polish_wfn` importuje:
  - `relation_partition` — runtime: 1; TC/local: 0
  - `types` — runtime: 1; TC/local: 0
- `raw_sources` importuje:
  - `sample_words` — runtime: 3; TC/local: 0
- `relation_partition` importuje:
  - `constants` — runtime: 4; TC/local: 0
- `relations` importuje:
  - `bucket_spill` — runtime: 7; TC/local: 0
  - `constants` — runtime: 1; TC/local: 0
  - `parsed_parquet` — runtime: 3; TC/local: 0
  - `parsed_sources` — runtime: 1; TC/local: 0
- `run_manifest` importuje:
  - `constants` — runtime: 1; TC/local: 0
- `runner` importuje:
  - `base_lemmas` — runtime: 2; TC/local: 0
  - `compound_detection` — runtime: 2; TC/local: 0
  - `constants` — runtime: 1; TC/local: 0
  - `derivational_segmentation` — runtime: 2; TC/local: 0
  - `inflectional_segmentation` — runtime: 2; TC/local: 0
  - `morph_inventory` — runtime: 2; TC/local: 0
  - `parsed_sources` — runtime: 2; TC/local: 0
  - `raw_sources` — runtime: 2; TC/local: 0
  - `run_manifest` — runtime: 5; TC/local: 0
  - `source_words` — runtime: 2; TC/local: 0
  - `word_relations` — runtime: 2; TC/local: 0
  - `words` — runtime: 2; TC/local: 0
- `sample_words` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
- `singleton_lists` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
  - `lifted_tables` — runtime: 19; TC/local: 0
- `source_registry` importuje:
  - `lifted_tables` — runtime: 2; TC/local: 0
  - `normalized_words` — runtime: 1; TC/local: 0
  - `raw_sources` — runtime: 1; TC/local: 0
  - `singleton_lists` — runtime: 2; TC/local: 0
  - `word_extraction` — runtime: 2; TC/local: 0
- `source_words` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
  - `etymology_cleanup` — runtime: 7; TC/local: 0
  - `form_cleanup` — runtime: 21; TC/local: 0
  - `form_headers` — runtime: 8; TC/local: 0
  - `inflected_cleanup` — runtime: 6; TC/local: 0
  - `lifted_tables` — runtime: 10; TC/local: 0
  - `sample_words` — runtime: 3; TC/local: 0
  - `singleton_lists` — runtime: 54; TC/local: 0
  - `token_rows` — runtime: 2; TC/local: 0
  - `word_extraction` — runtime: 1; TC/local: 0
- `token_rows` importuje:
  - `lifted_tables` — runtime: 1; TC/local: 0
- `typed_segments` importuje:
  - `morph_stats` — runtime: 1; TC/local: 0
- `word_extraction` importuje:
  - `ccpl_table` — runtime: 1; TC/local: 0
  - `etymology_cleanup` — runtime: 1; TC/local: 0
  - `form_cleanup` — runtime: 5; TC/local: 0
  - `form_headers` — runtime: 1; TC/local: 0
  - `inflected_cleanup` — runtime: 2; TC/local: 0
  - `lifted_tables` — runtime: 4; TC/local: 0
  - `singleton_lists` — runtime: 14; TC/local: 0
  - `token_rows` — runtime: 4; TC/local: 0
  - `types` — runtime: 1; TC/local: 0
- `word_relations` importuje:
  - `bucket_spill` — runtime: 2; TC/local: 0
  - `parsed_parquet` — runtime: 3; TC/local: 0
  - `parsed_sources` — runtime: 2; TC/local: 0
  - `polish_wfn` — runtime: 4; TC/local: 0
  - `relation_partition` — runtime: 3; TC/local: 0
  - `relation_tables` — runtime: 3; TC/local: 0
  - `relations` — runtime: 6; TC/local: 0
- `words` importuje:
  - `bucket_spill` — runtime: 9; TC/local: 0
  - `constants` — runtime: 1; TC/local: 0
  - `parsed_parquet` — runtime: 2; TC/local: 0
  - `parsed_sources` — runtime: 1; TC/local: 0

### Cykle

Na poziomie pakietów najwyższego poziomu cykle importów: brak
(porządek: `cli`/`core`/`readers` -> `sources`/`pipeline` ->
`core` -> `sources`; `pipeline` nie tworzy cyklu z `core` ani
`readers`). Również wewnątrz `pipeline/` nie ma cykli.
