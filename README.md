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

- **Etap 01 — wszystkie unikatowe słowa** (`data/stages/01_unique_words/`):
  zbiera wszystkie unikatowe słowa (formy i lematy bazowe) ze wszystkich 5
  źródeł z flagami obecności w każdym źródle (`words.tsv`, ignorowany w Gicie)
  oraz zapisuje podsumowanie do repozytorium
  ([`SUMMARY.yaml`](data/stages/01_unique_words/SUMMARY.yaml)).

```sh
uv run polmorfex stage01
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
