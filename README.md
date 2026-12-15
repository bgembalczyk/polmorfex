# polmorfex

## Źródła danych

Zewnętrzne zasoby morfologiczne dla języka polskiego są przechowywane osobno
dla każdego źródła w [`data/sources/`](data/sources/README.md) wraz z
plikami metadanych `SOURCE.yaml` (pochodzenie, commit/wersja, licencja,
cytowanie i sumy kontrolne SHA-256).

Duże zbiory zewnętrzne (`sgjp`, `polimorf`, `nkjp1m`) nie są trzymane w
Gicie; pobierz je lokalnie i zweryfikuj sumy kontrolne poleceniem:

```sh
uv run polmorfex fetch
```

## Etapy budowy zbioru (`data/stages/`)

Każdy etap zapisuje pełny plik lokalnie (ignorowany w Gicie) oraz commitowane
artefakty do podglądu i wizualizacji: `SUMMARY.yaml` (rozkłady i statystyki)
oraz deterministyczną próbkę kontrolną `sample.tsv` (w kolejnych etapach
czyszczenia także `removed/<reguła>.tsv`).

- **Etap 01 — wszystkie unikatowe lematy bazowe**
  (`data/stages/01_base_lemmas/`): wyłącznie lematy bazowe (bez dopisków
  homonimów `:...`) ze wszystkich 5 źródeł (`lemmas.tsv`,
  [`sample.tsv`](data/stages/01_base_lemmas/sample.tsv),
  [`SUMMARY.yaml`](data/stages/01_base_lemmas/SUMMARY.yaml)).
- **Etap 02 — relacje słów (`data/stages/02_word_relations/`)**:
  budowany na bazie zaakceptowanych lematów z Etapu 01 (`lemmas.tsv`), z
  rozbiciem na rozłączne tabele:
  - `inflections.tsv` — jednoznaczne, nietożsamościowe pary wyłącznie
    fleksyjne (`word → base_lemma`, `word != base_lemma`, dokładnie jeden
    `base_lemma` na słowo; próbka
    [`sample_inflections.tsv`](data/stages/02_word_relations/sample_inflections.tsv)),
  - `identity_forms.tsv` — wyrazy bazowe / formy tożsamościowe
    (`word == base_lemma`, próbka
    [`sample_identity_forms.tsv`](data/stages/02_word_relations/sample_identity_forms.tsv)),
  - `derivations.tsv` — pary wyłącznie słowotwórcze z MorphyNet (`word ←
    base_lemma` wraz z afiksem i POS, próbka
    [`sample_derivations.tsv`](data/stages/02_word_relations/sample_derivations.tsv)),
  - `ambiguous.tsv` — pary występujące jednocześnie w źródłach fleksyjnych i
    słowotwórczych (np. odsłowniki `ger`, imiesłowy, homografy jak `adriana ←
    adrian`; próbka
    [`sample_ambiguous.tsv`](data/stages/02_word_relations/sample_ambiguous.tsv)),
  - oraz [`SUMMARY.yaml`](data/stages/02_word_relations/SUMMARY.yaml),
    odłożone do późniejszego rozstrzygnięcia:
    [`deferred/conflicting_morphemes.tsv`](data/stages/02_word_relations/deferred/conflicting_morphemes.tsv),
    [`deferred/conflicting_pos.tsv`](data/stages/02_word_relations/deferred/conflicting_pos.tsv)
    oraz lokalny `deferred/multi_lemma_inflections.tsv` (pary fleksyjne dla
    słów o >1 `base_lemma`, próbka
    [`deferred/sample_multi_lemma_inflections.tsv`](data/stages/02_word_relations/deferred/sample_multi_lemma_inflections.tsv)),
    a także katalog trwałych odrzutów `removed/`.
- **Etap 03a — podział na morfy (`data/stages/03a_segmentations/`)**:
  dwie listy po jednym słowie w wierszu (`word`, `morphs`) z tabel
  `derivations.tsv` i `ambiguous.tsv`: `prefix_segmentations.tsv` (próbka
  [`sample_prefix_segmentations.tsv`](data/stages/03a_segmentations/sample_prefix_segmentations.tsv))
  i `suffix_segmentations.tsv` (próbka
  [`sample_suffix_segmentations.tsv`](data/stages/03a_segmentations/sample_suffix_segmentations.tsv));
  `+` oddziela morfy. Trzecia lista,
  [`no_cut.tsv`](data/stages/03a_segmentations/no_cut.tsv), to słowa bez
  żadnego cięcia (np. `biec`), sama kolumna `word`. Z dwóch pierwszych list
  powstają [`prefixes.tsv`](data/stages/03a_segmentations/prefixes.tsv),
  [`suffixes.tsv`](data/stages/03a_segmentations/suffixes.tsv) i
  [`stems.tsv`](data/stages/03a_segmentations/stems.tsv) (`morph`, `words`:
  w ilu słowach występuje). Do tego [`interfixes.tsv`](data/stages/03a_segmentations/interfixes.tsv):
  interfiksy polskie `o`, `i`, `y`, `u` i `0` (pusty). Cięcia wynikają z podanego afiksu (`abdykow+anie`,
  `prze+biec`). Pary fleksyjne są na razie pominięte, bo bez podanego
  afiksu nie da się w nich wykryć oboczności.
  - `deferred/several_cuts.tsv` — słowa, które po złączeniu mają więcej niż
    jedno cięcie; nie ma ich w żadnej z dwóch list
    ([plik](data/stages/03a_segmentations/deferred/several_cuts.tsv)),
  - `deferred/alternations.tsv` — pary z obocznościami lub niezgodnym afiksem
    (kolumna `reason`).
- **Etap 03b — dalsze cięcie tematów
  (`data/stages/03b_expanded_segmentations/`)**: jeśli temat z etapu 3a sam
  ma tam rozkład, jest on podstawiany, także wielokrotnie (`ręcznik+owy`
  staje się `ręcz+nik+owy`). Po tematach cięte są tak samo
  przedrostki, które są słowami listy przedrostkowej 3a (`po+nad`), i
  przyrostki, które są słowami listy przyrostkowej (`an+ka`); obie części
  zachowują typ. Jedna lista `segmentations.tsv` dla słów z
  obu list 3a: słowo, kolejne rozkłady (`split_N`, po jednym cięciu więcej:
  kolejność taka, by każde cięcie odcinało jak najdłuższy fragment:
  `ameryk+anka`, `ameryk+an+ka`), a potem pary (`morph_N`, `type_N`) od lewej; typ to
  `stem` (temat), `prefix` (odcięty przed tematem) albo `suffix` (odcięty za
  tematem). Próbka:
  [`sample_segmentations.tsv`](data/stages/03b_expanded_segmentations/sample_segmentations.tsv).
  Rozkłady odłożone w 3a nie są używane.

```sh
uv run polmorfex stage01
uv run polmorfex stage02
uv run polmorfex stage03a
uv run polmorfex stage03b
uv run polmorfex graphs --serve
```

Polecenie `polmorfex graphs` eksportuje pełnoekranowe, akcelerowane GPU (WebGL)
**grafy skierowane** w **rustworkx + ipysigma (Sigma.js)** do samodzielnych
plików HTML w `data/stages/02_word_relations/graphs/` (z wyszukiwarką słów,
klikalną legendą, panelem inspektora i strzałkami kierunkowymi; opcjonalnie
`--word <słowo>` wyróżnia wybrany wyraz). Flagi `--serve` (po wygenerowaniu)
i `--serve-only` (bez ponownego budowania, domyślny port `--port 8000`)
udostępniają pliki po `http://127.0.0.1:8000/`, co omija blokadę protokołu
`file://` w przeglądarkach działających w sandboxie (np. Flatpak).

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
