# Dalszy rozwój

Stan na 2026-12-26 (listy zasobów zewnętrznych: 2026-12-17). Przegląd kodu i jego otwarte punkty są w
[`issues.md`](issues.md), a opis pobranych zbiorów w
[`data/sources/README.md`](data/sources/README.md).

## Kierunki prac

### Źródła zebrane, a jeszcze niewykorzystane

Etapy 00a i 00b na `master` czytają wszystkie 13 źródeł, które mają tu
manifest; wszystkie są w `lexical/`. Poza `master` albo poza potokiem są:

- źródła wyłączone z linii głównej, w tym wszystkie z grupy `texts/`: każde
  ma gałąź `source/<id>` (opis w wiki, strona „Moduły źródeł”);
- etap 00c (znormalizowane źródła) i etapy 01–04, które budują z niego listę
  słów, relacje i segmentacje: są na gałęziach `stage/*` (zob.
  [`README.md`](README.md));
- dane odłożone w 00b (`data/stages/00b_source_words/deferred/`): 6 008 426
  rekordów (w tym 797 448 tokenów `nkjp1m`) i pojedyncze elementy (formy,
  relacje, linki), których odczyt tabel nie oddaje. Część trzeba naprawić albo
  rozdzielić (np. rekordy Kaikki z wieloma znaczeniami), a część odłożyły
  warunki użytkownika i jest poprawna.

### Dane o słowach do wyciągnięcia

- Klasy fleksyjne wyprowadzone z tagów i form SGJP, dopóki nie ma dostępu do
  wzorów.

### Porządki techniczne

- Wspólne wyciąganie czystego tekstu dla `texts/`, żeby świeży klon dawał te
  same pliki `.txt`.

### Prawa do danych

Źródła bez otwartej licencji trzymamy tylko lokalnie (m.in. słowniki slangu
Magic: the Gathering, Slangu.pl i Obserwatorium Języka i Kultury Młodzieży).
Przed publikacją czegokolwiek na ich podstawie trzeba uzyskać zgodę.

## Źródła, do których trzeba napisać o udostępnienie danych

### Słowniki gramatyczne i semantyczne

| Źródło | O co poprosić |
| --- | --- |
| SGJP: [oznaczenia](https://sgjp.pl/oznaczenia/) | objaśnienia oznaczeń w postaci tabeli |
| SGJP: [wzory odmiany](https://sgjp.pl/wzory/) | wzory i przypisanie haseł do wzorów (`robots.txt` nie pozwala ich pobrać automatem) |
| UJ: [Słownik fleksyjny języka polskiego](https://epi.uj.edu.pl/zlk/nauka/badania/sfjp) | formy z kodami wzorów i oboczności |
| UJ: [Słownik semantyczny języka polskiego](https://epi.uj.edu.pl/zlk/nauka/badania/ssjp) | dane słownika i warunki użycia |
| UJ: [Eksperymentalna sieć leksykalna](https://epi.uj.edu.pl/zlk/nauka/badania/sljp) | dane sieci i warunki użycia |

### Korpusy

| Źródło | O co poprosić |
| --- | --- |
| [MoncoPL](https://monco-pl.clarin-pl.eu) | zrzut danych albo listy frekwencyjne |
| [Spokes](https://spokes.clarin-pl.eu) | transkrypcje mowy potocznej |
| [PELCRA: korpusy mówione offline](https://docs.pelcra.pl/doku.php?id=spoken_offline_corpora) | pliki korpusów (na stronie nie ma odnośników do pobrania) |

### Prace o slangu i zapożyczeniach

| Źródło | O co poprosić |
| --- | --- |
| [K. Faliszewska, anglicyzmy graczy Minecrafta](https://linguistische-treffen.pl/pl/articles/21-18) | korpus i pełną listę słów; sam artykuł jest na CC BY-SA |
| [R. Maćkowiak, *Socjolekt polskich graczy wideo*](https://repozytorium.uni.lodz.pl/handle/11089/26150?locale-attribute=pl) | korpus i słownik w postaci danych; praca z aneksem jest do pobrania na CC BY-NC-ND 3.0 PL |
| [D. Pańka, przełączanie kodów na Facebooku](https://journals.us.edu.pl/index.php/TAPSLA/article/view/7791) | korpus (824 posty, 2272 komentarze) |

### Słowniki slangu

| Źródło | O co poprosić | Kontakt |
| --- | --- | --- |
| [Miejski.pl](https://www.miejski.pl) | zrzut bazy haseł | `kontakt@miejski.pl` |

### Wzór wiadomości

> Temat: Prośba o udostępnienie danych do projektu językowego
>
> Dzień dobry,
>
> pracuję nad projektem o budowie i słowotwórstwie polskich wyrazów i chcę
> zapytać, czy można otrzymać \[dane\] z \[źródło\].
>
> Proszę też o informację, na jakich warunkach można z nich korzystać: czy do
> analiz lokalnych, czy można publikować wyniki (np. listy wyrazów z podziałem
> na morfemy), czy można udostępnić dane lub ich fragment w publicznym
> repozytorium i jak podawać źródło. Bez wyraźnej zgody nie udostępnię danych
> dalej. Dane osobowe nie są mi potrzebne.
>
> Pozdrawiam

## Potencjalne zbiory do nauki

Na później. Niczego z nich jeszcze nie pobieramy. Rozmiary i warunki według
stron tych zbiorów z 2026-12-17.

### Duży zbiór tekstów ogólnych

- [Polish DynaWord](https://huggingface.co/datasets/SlayerLab/polish-dynaword):
  ok. 3,1 mln dokumentów z 27 źródeł, format Parquet. Licencja zależy od
  rekordu. Karta zbioru ostrzega, że wersja może zawierać dane osobowe.

### Pytania i odpowiedzi

- [zapytaj](https://www.tiago.zip/datasets/zapytaj): archiwum
  zapytaj.onet.pl, 22,7 mln pytań, ok. 9,4 GB. Do badań, publikacji i
  uczenia modeli za darmo z podpisem „Data from tiago.zip/datasets”; użycie
  komercyjne wymaga wcześniejszej zgody.

### Dyskusje

- [Archiwum Polskiego Usenetu](https://usenet.nereid.pl/), narzędzia w
  [usenetarchive](https://github.com/wolfpld/usenetarchive): ok. 37 GiB po
  kompresji, własny format. Nie znaleźliśmy licencji, a posty zawierają
  nazwiska i adresy e-mail, więc przy wyciąganiu tekstu trzeba usuwać
  nagłówki i sygnatury.
