# polmorfex

## Źródła danych

Zewnętrzne zasoby morfologiczne dla języka polskiego są przechowywane osobno
dla każdego źródła w [`data/sources/`](data/sources/README.md) w grupach
`lexical/` (metadane gramatyczne, morfologiczne lub słowotwórcze) i `texts/`
(teksty i zasoby bez analizy gramatycznej czy słowotwórczej), wraz z
plikami metadanych `SOURCE.yaml` (pochodzenie, commit/wersja, licencja,
cytowanie i sumy kontrolne).

Zbiory zewnętrzne pobierz lokalnie i zweryfikuj ich sumy kontrolne poleceniem:

```sh
uv run polmorfex fetch
```

Polecenie `uv run polmorfex fetch --source plwiktionary` sprawdza aktualny zrzut
treści polskiego Wikisłownika i pobiera go, gdy lokalny plik wymaga aktualizacji.

Tabele w `data/stages/` od etapu 02 zawierają materiał z
[Polish Word-Formation Network](https://ufal.mff.cuni.cz/derinet)
(Mateusz Lango) na licencji
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/):
tylko do użytku niekomercyjnego, z uznaniem autorstwa i na tych samych
warunkach. Tabele prefiksów i sufiksów pochodzą z
[angielskiego](https://en.wiktionary.org/wiki/Category:Polish_prefixes)
i polskiego Wikisłownika (CC BY-SA 4.0).

## Etapy budowy zbioru (`data/stages/`)

Każdy etap zapisuje pełne tabele lokalnie (ignorowane w Gicie) oraz commitowane
artefakty do podglądu i weryfikacji: `SUMMARY.yaml` (rozkłady i statystyki),
deterministyczne próbki kontrolne `sample*.tsv` oraz kolejki `deferred/`,
`linguistic/` i raporty odrzutów `removed/`. Kolejne etapy czytają wyłącznie
wstecz aktywne wyniki poprzedników.

- **01 — lematy bazowe (`data/stages/01_base_lemmas/`)** (`base-lemmas`, alias `stage01`):
  wszystkie unikatowe lematy bazowe (bez dopisków homonimów `:...`, po
  ujednoliceniu wielkości liter i odfiltrowaniu znaków spoza alfabetu
  łacińskiego) ze wszystkich 6 źródeł lematów (w tym KORBA; `lemmas.tsv`,
  [`sample.tsv`](data/stages/01_base_lemmas/sample.tsv),
  [`SUMMARY.yaml`](data/stages/01_base_lemmas/SUMMARY.yaml)).
- **02 — relacje słów (`data/stages/02_word_relations/`)** (`word-relations`, alias `stage02`):
  rozłączne tabele par na bazie lematów z etapu 01, wzbogacone o frekwencje
  NKJP1M i pełne tagi gramatyczne:
  - `inflections.tsv` — jednoznaczne, nietożsamościowe pary fleksyjne
    wyrazów pospolitych (próbka [`sample_inflections.tsv`](data/stages/02_word_relations/sample_inflections.tsv)),
  - `proper_name_inflections.tsv` — jednoznaczne, niekolidujące pary fleksyjne
    nazw własnych (próbka [`sample_proper_name_inflections.tsv`](data/stages/02_word_relations/sample_proper_name_inflections.tsv)),
  - `identity_forms.tsv` — formy tożsamościowe `word == base_lemma` z grubym
    POS (próbka [`sample_identity_forms.tsv`](data/stages/02_word_relations/sample_identity_forms.tsv)),
  - `derivations.tsv` — czyste pary słowotwórcze z MorphyNet i Polish WFN
    (próbka
    [`sample_derivations.tsv`](data/stages/02_word_relations/sample_derivations.tsv)),
  - `ambiguous.tsv` — pary obecne jednocześnie w źródłach fleksyjnych
    i słowotwórczych (próbka [`sample_ambiguous.tsv`](data/stages/02_word_relations/sample_ambiguous.tsv)),
  - oraz [`SUMMARY.yaml`](data/stages/02_word_relations/SUMMARY.yaml), kolejki
    `deferred/` (m.in. formy dawne — w tym wszystkie pary wyłącznie z KORBA —
    oraz gwarowe, rzadkie i kolidujące nazwy własne),
    `linguistic/` (konflikty morfów/POS oraz wielolematowe homografy) i trwałe
    odrzuty w `removed/`.
- **03a — segmentacja słowotwórcza (`data/stages/03a_segmentations/`)** (`segment-derivations`, alias `stage03a`):
  cięcie par z `derivations.tsv` i `ambiguous.tsv` po jawnych afiksach (bez
  oboczności) na `prefix_segmentations.tsv`, `suffix_segmentations.tsv`,
  `prefix_suffix_segmentations.tsv` i `no_cut.tsv`, listy morfów
  ([`prefixes.tsv`](data/stages/03a_segmentations/prefixes.tsv),
  [`suffixes.tsv`](data/stages/03a_segmentations/suffixes.tsv),
  [`stems.tsv`](data/stages/03a_segmentations/stems.tsv),
  [`interfixes.tsv`](data/stages/03a_segmentations/interfixes.tsv)) oraz
  [`SUMMARY.yaml`](data/stages/03a_segmentations/SUMMARY.yaml). Cięcia
  wielokrotne trafiają do [`deferred/several_cuts.tsv`](data/stages/03a_segmentations/deferred/several_cuts.tsv),
  niecięte słowa bazowe znane tylko z Polish WFN do
  [`deferred/wfn_only_bases.tsv`](data/stages/03a_segmentations/deferred/wfn_only_bases.tsv),
  a oboczności i niejednoznaczne cięcia do `linguistic/`.
- **03b — złożenia (`data/stages/03b_words/`)** (`detect-compounds`, alias `stage03b`):
  lista słów z etapu 03a oraz złożenia z interfiksami zgodne z granicami
  morfologicznymi 03a/02: [`compounds_o.tsv`](data/stages/03b_words/compounds_o.tsv)
  (wrostek `-o-`) i [`deferred/compounds_other.tsv`](data/stages/03b_words/deferred/compounds_other.tsv)
  ([`SUMMARY.yaml`](data/stages/03b_words/SUMMARY.yaml)).
- **03c — segmentacja fleksyjna (`data/stages/03c_inflections/`)** (`segment-inflections`, alias `stage03c`):
  segmentacja bezobocznościowa z `inflections.tsv`, `proper_name_inflections.tsv`
  i `identity_forms.tsv` z wykrywaniem prefiksów (`nie+`, `naj+`), separatorów
  ortograficznych (`-`, `'`, `’`), klityk czasownikowych (`+by`, `+m`, `+ś`,
  `+em`, `+eś`, `+śmy`, `+ście`), przysłówków odprzymiotnikowych oraz
  propagacją cięć 03a/03b (`propagated_segmentations.tsv`,
  [`SUMMARY.yaml`](data/stages/03c_inflections/SUMMARY.yaml)).
- **04 — inwentarz morfów (`data/stages/04_morphs/`)** (`morph-inventory`, alias `stage04`):
  ujednolicona tabela rozkładów obsługiwanych słów (`word_morphs.tsv`, próbka
  [`sample_word_morphs.tsv`](data/stages/04_morphs/sample_word_morphs.tsv))
  oraz bogate tabele typów morfów (`prefixes.tsv`, `suffixes.tsv`,
  `interfixes.tsv`, `separators.tsv`, `clitics.tsv`, `endings.tsv`, `stems.tsv`,
  `morph_roles.tsv`) i [`SUMMARY.yaml`](data/stages/04_morphs/SUMMARY.yaml).

Uruchomienie całego potoku albo poszczególnych kroków:

```sh
uv run polmorfex run

# lub pojedyncze kroki (stare aliasy stage01..stage04 nadal działają):
uv run polmorfex base-lemmas
uv run polmorfex word-relations
uv run polmorfex segment-derivations
uv run polmorfex detect-compounds
uv run polmorfex segment-inflections
uv run polmorfex morph-inventory
```

## Pre-commit (obowiązkowy)

Każdy commit i push przechodzi przez [pre-commit](https://pre-commit.com/)
(`.pre-commit-config.yaml`): higiena plików, wykrywanie sekretów i kluczy prywatnych
(`detect-private-key`, gitleaks), `pyupgrade`, `ruff check` + `ruff format`, `mypy --strict`,
`codespell`, `typos`, `yamllint --strict`, walidacja `compose.yaml`, `markdownlint-cli2`
oraz sprawdzenie zgodności `uv.lock`. Przy pushu uruchamiany jest dodatkowo `pytest`.

```sh
uv sync
hooks_dir="$(git rev-parse --path-format=absolute --git-common-dir)/quality-hooks"
mkdir -p "$hooks_dir"
install -m 755 .githooks/prepare-commit-msg .githooks/pre-push "$hooks_dir"
git config --local core.hooksPath "$hooks_dir"
uv run pre-commit run --all-files
```

Reguły ruff (`select = ["ALL"]`) obowiązują bez wyjątków dla kodu aplikacji; w `ignore`
zostały tylko reguły wykluczające się nawzajem lub kolidujące z formatterem (oraz `CPY`).
Hook `prepare-commit-msg` uruchamia kontrolę również dla
`git commit --no-verify`. Lokalny hook `pre-push` blokuje zwykły push,
gdy kontrola zawiedzie. Do egzekwowania kontroli na serwerze potrzebna jest
ochrona gałęzi z wymaganym statusem CI.
