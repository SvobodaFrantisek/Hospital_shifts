# Hospital Shifts

Program v Pythonu pro plánování 12hodinových denních a nočních směn lékařů v nemocnici. Vznikl jako školní projekt do předmětu PV na SPŠE Ječná (autor: František Michael Svoboda).

## Požadavky

- Python 3.11 nebo novější
- Pouze standardní knihovna Pythonu (nic dalšího se neinstaluje)

## Spuštění

Program se spouští bez IDE přes skript `bin\run.bat`:

- `bin\run.bat` - vypíše dostupné configy ze složky `config/` a nechá tě vybrat soubor (když dáš jen Enter, načte se `large.json`).
- `bin\run.bat basic.json` - načte rovnou zadaný soubor.

Po spuštění se výpočet sám nezapíná, čeká na příkaz `start`.

## Příkazy

| Příkaz | Co dělá |
| --- | --- |
| `start` | Spustí paralelní hledání rozpisů |
| `pause` | Pozastaví všechny výpočetní procesy |
| `resume` | Znovu spustí pozastavený výpočet |
| `status` | Vypíše stav výpočtu, počet nalezených řešení, čas a stav jednotlivých workerů |
| `stop` | Zastaví běžící výpočet |
| `restart` | Zastaví výpočet a pustí ho od začátku |
| `show` | Vypíše prvních 10 nalezených rozpisů |
| `show all` | Vypíše všechny nalezené rozpisy |
| `export` | Uloží nalezené rozpisy do textového souboru ve složce `exports/` (po dnech i po lékařích) |
| `load <soubor>` | Zastaví aktuální běh a načte jiný JSON config |
| `exit` | Zastaví procesy a ukončí program |

## Konfigurace

Konfigurační soubory jsou v `config/*.json` a mají 4 hlavní části:

- `run`: režim `mode` (`UNLIMITED`, `LIMIT`, `TIMEOUT`), počet procesů `workers`, případně `limit_count` nebo `timeout_sec`.
- `schedule`: počet dnů `days`, počáteční den v týdnu `start_weekday` (1 až 7) a nastavení denních a nočních směn `shifts` (`weekday_count`, `weekend_count`, `required_quals`).
- `rules`: pravidla pro všechny lékaře (`no_day_after_night`, `no_consecutive_nights`, `max_consecutive_days`, `cannot_work_together`, `must_work_together`).
- `doctors`: seznam lékařů se jménem `name` a volitelnými omezeními (`qualifications`, `allowed_shifts`, `unavailable_days`, `unavailable_weekdays`, `unavailable_ranges`, `available_days_override`, `min_shifts`, `max_shifts`, `must_work_with_any`, `no_consecutive_nights`, `max_consecutive_days`).

## Jak to funguje

- **Paralelismus:** Funkce `get_day_one_options` vygeneruje všechny možné kombinace pro 1. den a ty se rozdělí mezi jednotlivé procesy (`multiprocessing.Process`), takže každý worker řeší jinou část a nedělá se stejná práce dvakrát.
- **Komunikace a řízení:** Workery posílají hotové rozpisy do `multiprocessing.Queue`. V hlavním procesu běží sběrací vlákno (`threading.Thread`), které čte frontu a pod zámkem `threading.Lock` ukládá výsledky a hlídá režimy `LIMIT` a `TIMEOUT`. Pauza a zastavení fungují přes `multiprocessing.Event` (`run_event` a `stop_event`).
- **Logování:** Důležité události (načtení configu, start a konec workerů, pauza, obnovení, stop, export, chyby) se průběžně zapisují do `logs/solver.log`. Po každém řádku se volá `flush()`, aby se záznam uložil na disk hned a nečekal v bufferu.

## Testy

Z kořenové složky projektu:

```bash
python -m unittest discover -s test -v
```

Podrobnější popis projektu je v [doc/dokumentace.md](doc/dokumentace.md).
