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

Pełne wyniki od etapu 02 korzystają także z
[Polish Word-Formation Network](https://ufal.mff.cuni.cz/derinet)
(Mateusz Lango, [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)).
Tabele prefiksów i sufiksów pochodzą z
[angielskiego](https://en.wiktionary.org/wiki/Category:Polish_prefixes)
i polskiego Wikisłownika (CC BY-SA 4.0).

## Etapy budowy zbioru (`data/stages/`)

Każdy etap zapisuje lokalnie pełne tabele i `SUMMARY.yaml`. Dotyczy to
również kolejek `deferred/`, `linguistic/` i raportów `removed/`.
W Gicie znajdują się próbki `sample*.tsv` i ich indeksy
`sample_SUMMARY.yaml`. Kolejne etapy czytają pełne tabele.

Wiersz próbki musi mieć co najmniej jedno źródło ze znaną licencją
dopuszczającą modyfikację i redystrybucję w dowolnym celu. Sprawdzane są
identyfikatory SPDX w manifestach `SOURCE.yaml`. W próbce podawane są
tylko źródła spełniające ten warunek, zgodnie z
[definicją otwartości](https://opendefinition.org/od/). Stałe zdefiniowane
w projekcie (np. interfiksy) też są publiczne i mają źródło `polmorfex`.
Tabele do 1000
wierszy danych włącznie zawierają w próbce wszystkie takie wiersze.
Powyżej tego progu działa deterministyczne próbkowanie haszem BLAKE2b,
z dotychczasową proporcją dla tabel, które już miały próbki.

- **01 — lematy bazowe (`data/stages/01_base_lemmas/`)** (`base-lemmas`, alias `stage01`):
  wszystkie unikatowe lematy bazowe (bez dopisków homonimów `:...`, po
  ujednoliceniu wielkości liter i odfiltrowaniu znaków spoza alfabetu
  łacińskiego) ze wszystkich 6 źródeł lematów (w tym KORBA; `lemmas.tsv`,
  [`sample.tsv`](data/stages/01_base_lemmas/sample.tsv),
  [`sample_SUMMARY.yaml`](data/stages/01_base_lemmas/sample_SUMMARY.yaml)).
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
  - oraz [`sample_SUMMARY.yaml`](data/stages/02_word_relations/sample_SUMMARY.yaml), kolejki
    `deferred/` (m.in. formy dawne — w tym wszystkie pary wyłącznie z KORBA —
    oraz gwarowe, rzadkie i kolidujące nazwy własne),
    `linguistic/` (konflikty morfów/POS oraz wielolematowe homografy) i trwałe
    odrzuty w `removed/`.
- **03a — segmentacja słowotwórcza (`data/stages/03a_segmentations/`)** (`segment-derivations`, alias `stage03a`):
  cięcie par z `derivations.tsv` i `ambiguous.tsv` po jawnych afiksach (bez
  oboczności) na `prefix_segmentations.tsv`, `suffix_segmentations.tsv`,
  `prefix_suffix_segmentations.tsv` i `no_cut.tsv`, listy morfów
  ([`sample_prefixes.tsv`](data/stages/03a_segmentations/sample_prefixes.tsv),
  [`sample_suffixes.tsv`](data/stages/03a_segmentations/sample_suffixes.tsv),
  [`sample_stems.tsv`](data/stages/03a_segmentations/sample_stems.tsv),
  [`sample_interfixes.tsv`](data/stages/03a_segmentations/sample_interfixes.tsv)) oraz
  [`sample_SUMMARY.yaml`](data/stages/03a_segmentations/sample_SUMMARY.yaml). Cięcia
  wielokrotne są odkładane do `deferred/several_cuts.tsv` (próbka
  [`sample_several_cuts.tsv`](data/stages/03a_segmentations/deferred/sample_several_cuts.tsv)),
  niecięte słowa bazowe znane tylko z Polish WFN do
  `deferred/wfn_only_bases.tsv` (próbka
  [`sample_wfn_only_bases.tsv`](data/stages/03a_segmentations/deferred/sample_wfn_only_bases.tsv)),
  a oboczności i niejednoznaczne cięcia do `linguistic/`.
- **03b — złożenia (`data/stages/03b_words/`)** (`detect-compounds`, alias `stage03b`):
  lista słów z etapu 03a oraz złożenia z interfiksami zgodne z granicami
  morfologicznymi 03a/02: [`sample_compounds_o.tsv`](data/stages/03b_words/sample_compounds_o.tsv)
  (wrostek `-o-`) i [`deferred/sample_compounds_other.tsv`](data/stages/03b_words/deferred/sample_compounds_other.tsv)
  ([`sample_SUMMARY.yaml`](data/stages/03b_words/sample_SUMMARY.yaml)).
- **03c — segmentacja fleksyjna (`data/stages/03c_inflections/`)** (`segment-inflections`, alias `stage03c`):
  segmentacja bezobocznościowa z `inflections.tsv`, `proper_name_inflections.tsv`
  i `identity_forms.tsv` z wykrywaniem prefiksów (`nie+`, `naj+`), separatorów
  ortograficznych (`-`, `'`, `’`), klityk czasownikowych (`+by`, `+m`, `+ś`,
  `+em`, `+eś`, `+śmy`, `+ście`), przysłówków odprzymiotnikowych oraz
  propagacją cięć 03a/03b (`propagated_segmentations.tsv`,
  [`sample_SUMMARY.yaml`](data/stages/03c_inflections/sample_SUMMARY.yaml)).
- **04 — inwentarz morfów (`data/stages/04_morphs/`)** (`morph-inventory`, alias `stage04`):
  ujednolicona tabela rozkładów obsługiwanych słów (`word_morphs.tsv`, próbka
  [`sample_word_morphs.tsv`](data/stages/04_morphs/sample_word_morphs.tsv))
  oraz bogate tabele typów morfów (`prefixes.tsv`, `suffixes.tsv`,
  `interfixes.tsv`, `separators.tsv`, `clitics.tsv`, `endings.tsv`, `stems.tsv`,
  `morph_roles.tsv`) i [`sample_SUMMARY.yaml`](data/stages/04_morphs/sample_SUMMARY.yaml).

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
