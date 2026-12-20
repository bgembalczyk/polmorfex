# AGENTS.md — instrukcje dla agentów pracujących z `polmorfex`

## Zasady projektu i jakość kodu

- Środowisko: Python 3.14 zarządzany przez `uv` (`uv sync`, `uv run ...`).
- Zawsze staraj się korzystać z gotowych, sprawdzonych rozwiązań. Przed
  napisaniem własnej implementacji sprawdź bibliotekę standardową Pythona,
  istniejące zależności projektu oraz dojrzałe biblioteki zewnętrzne.
  Preferuj rozwiązania zgodne z wymaganiami projektu, łatwe w utrzymaniu
  i wydajne. Własną implementację wybieraj, gdy dostępne rozwiązania nie
  spełniają konkretnych potrzeb, i uzasadnij ten wybór. Przy zmianach
  wydajnościowych porównuj rozwiązania na reprezentatywnych danych.
- Obowiązkowe bramki jakości (`.pre-commit-config.yaml` i lokalne hooki w
  `.git/quality-hooks` podpięte przez `core.hooksPath`):
  - `ruff check` (`select = ["ALL"]`, limit 79 znaków dla kodu i 72 znaki dla
    docstringów/komentarzy) + `ruff format`,
  - `mypy --strict` dla `src` i `tests`,
  - `yamllint --strict`, `markdownlint-cli2`, `codespell`, `typos`, `gitleaks`,
    `uv lock --check`,
  - `pytest` przy `pre-push`.
- Hook `prepare-commit-msg` uruchamia `pre-commit` również dla
  `git commit --no-verify`. Nie omijaj kontroli i nie osłabiaj reguł bez
  wyraźnej prośby użytkownika.
- Commituj spójne etapy pracy na bieżąco; nigdy nie wykonuj `git push`, chyba że
  użytkownik wyraźnie o to poprosi.

## Lokalna pamięć agenta (`agents/`)

Katalog `agents/` jest **niezależnym, zagnieżdżonym repozytorium Git bez
remote'a**, całkowicie ignorowanym przez główny Git (`/agents/` w `.gitignore`,
bez submodułu). Narzędzia głównego projektu (`ruff`, `yamllint`,
`markdownlint-cli2`, `typos`) omijają `agents/` i nie modyfikują transkryptów.

### 1. Początek sesji — czytanie wiki

Na początku każdej nowej sesji:

1. Przeczytaj indeks wiki: `agents/wiki/README.md`.
2. Przeczytaj strony wiki powiązane z bieżącym zadaniem (architektura, źródła,
   etapy/decyzje, narzędzia, otwarte sprawy).

### 2. Transkrypty sesji (`agents/sessions/`)

- Każda nowa sesja ma dokładnie jeden plik w `agents/sessions/`, np.
  `agents/sessions/2026-12-13-transkrypt-sesji.md`. Jeśli nazwa jest zajęta,
  dodaj numer (`-2`, `-3`, ...). Przy wznowieniu tej samej sesji dopisuj do
  istniejącego pliku.
- Dopisuj chronologicznie i dosłownie wiadomości, polecenia, dostępne wyniki
  narzędzi i błędy.
- **Zachowuj poprzednią treść bajt w bajt** — tylko dopisuj na końcu. Nie twórz
  dodatkowych podsumowań sesji i nie uruchamiaj formaterów ani linterów
  modyfikujących treść na plikach w `agents/sessions/`.
- Korzystaj z dostępnego zapisu interfejsu (log sesji). Jeśli jakiegoś fragmentu
  nie da się odzyskać, wyraźnie odnotuj brak zamiast odtwarzać go z pamięci.
- Przed zapisem usuń sekrety i zbędne dane osobowe (np. adresy e-mail, tokeny,
  klucze).

### 3. Wiki projektu (`agents/wiki/`)

- `agents/wiki/README.md` jest głównym indeksem stron wiki.
- Po zmianie zachowania projektu, architektury, źródeł danych, etapów lub
  procedur aktualizuj **istniejące** strony wiki i ich dwustronne odnośniki.
- Dodawaj nową stronę tylko wtedy, gdy dotychczasowe strony nie obejmują
  danego tematu (i dodaj ją od razu do `agents/wiki/README.md`).
- Linkuj powiązane strony wiki w obie strony tam, gdzie ułatwia to pracę.
- Używaj względnych odnośników do plików kodu, testów i konfiguracji projektu
  (np. `../../src/polmorfex/...`, `../../pyproject.toml`).
- Przy ważnych decyzjach podawaj źródło lub identyfikator commita.
- Przy zmiennych obserwacjach i otwartych sprawach dodawaj datę (`YYYY-MM-DD`)
  i wyraźnie oddzielaj je od potwierdzonych reguł działania.

### 4. Kontrola sekretów i commity w `agents/`

- Wewnętrzne repozytorium `agents/` ma własną kontrolę sekretów (`gitleaks`,
  `detect-private-key`) podpiętą jako obowiązkowy hook Git.
- Commituj transkrypt i aktualizacje wiki osobno przez `git -C agents ...` po
  spójnych etapach pracy.
- Zmiany w głównym repozytorium commituj osobno, zgodnie z jego regułami.
- Nie dodawaj remote'a do `agents/` i nie wykonuj pushu.
