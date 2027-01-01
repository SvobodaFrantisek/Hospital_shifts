# Dokumentace - Hospital Shifts

- **Název projektu:** Hospital Shifts (Plánování směn v malé nemocnici)
- **Autor:** František Michael Svoboda
- **Kontakt:** sfanda396@gmail.com
- **Škola:** SPŠE Ječná, Praha 2
- **Typ práce:** Školní projekt do předmětu PV
- **Datum:** 31. 12. 2026
- **Verze:** 1.0

## 1. Požadavky

Cílem programu je najít přípustné rozpisy 12hodinových denních a nočních směn lékařů podle zadání v JSON souboru. Zadání bylo možné měnit pro různé nemocnice bez úprav zdrojového kódu.

Základní požadavky:

- Skutečné paralelní vyhledávání rozpisů ve více procesech bez duplicitní práce.
- Tři režimy běhu: `UNLIMITED` (všechna řešení), `LIMIT` (najde zadaný počet řešení a skončí) a `TIMEOUT` (hledá maximálně zadaný čas v sekundách).
- Program po spuštění nic sám nepočítá a čeká na příkazy uživatele.
- Interaktivní příkazy za běhu: `start`, `pause`, `resume`, `status` (včetně přehledu jednotlivých workerů), `stop`, `restart`, `show`, `show all`, `load <soubor>`, `exit`.
- Vlastní funkce navíc: `export`, který uloží nalezené rozpisy do textového souboru ve složce `exports/` jak podle dnů, tak po jednotlivých lékařích.
- Průběžný zápis událostí do souboru `logs/solver.log` pro pozdější kontrolu.
- Spuštění bez IDE pomocí `bin\run.bat`.

## 2. Architektura projektu

Složky v projektu:

- `src/` - zdrojový kód aplikace
- `config/` - ukázkové JSON konfigurace (`basic.json`, `availability.json`, `qualifications.json`, `rules.json`, `large.json`)
- `bin/` - spouštěcí skript `run.bat`
- `test/` - automatické testy (`test_solver.py`)
- `doc/` - tato dokumentace
- `logs/` - log soubor `solver.log` (vytvoří se automaticky, není v Gitu)
- `exports/` - exportované rozpisy (vytvoří se automaticky, nejsou v Gitu)

Soubory ve složce `src/`:

- `main.py` - načtení vybraného configu, smyčka s příkazy uživatele, výpis výsledků a export do souboru.
- `config_loader.py` - přečtení JSON souboru a kontrola základních hodnot.
- `solver.py` - pravidla směn, generování kombinací pro jeden den (`get_day_options`), rozdělení práce, funkce `worker_task` a třída `ShiftPlanner`.
- `save_logs.py` - zápis událostí s časem do `logs/solver.log` a okamžitým `flush()`.

```mermaid
classDiagram
    class main {
        +get_config_path(file_name)
        +pick_config_file()
        +print_config_info(file_name, config)
        +export_schedules(file_name, config, planner)
        +main()
    }
    class config_loader {
        +load_config(path)
    }
    class ShiftPlanner {
        -_config
        -_lock
        -_solutions
        -_processes
        -_result_queue
        -_stop_event
        -_run_event
        +start()
        +pause()
        +resume()
        +stop(reason)
        +restart()
        +wait()
        +get_status()
        +get_solutions()
    }
    class worker_task {
        +backtrack()
    }
    class save_logs {
        +log_event(message)
    }

    main --> config_loader : načítá config
    main --> ShiftPlanner : ovládá výpočet
    main --> save_logs : zapisuje události
    ShiftPlanner --> worker_task : spouští procesy
    ShiftPlanner --> save_logs : zapisuje stav
    worker_task --> save_logs : zapisuje start a konec
```

## 3. Běh aplikace a synchronizace

Po příkazu `start` zavolá `ShiftPlanner` funkci `get_day_one_options`, která vytvoří všechny platné kombinace denní a noční směny pro první den. Pokud žádné neexistují, výpočet rovnou skončí s 0 řešeními. Jinak se větve rozdělí rovnoměrně mezi `multiprocessing.Process` workery.

Každý worker prochází své větve pomocí rekurze (`backtrack`). Když najde platný rozpis, pošle ho do `multiprocessing.Queue(maxsize=1000)` (díky limitu fronty se nezaplní paměť ani u velkých zadání). Během hledání kontroluje `run_event` (pauza) a `stop_event` (ukončení). V hlavním procesu běží vlákno `_read_results`, které vybírá výsledky z fronty, hlídá režimy `LIMIT` a `TIMEOUT`, počítá všechna nalezená řešení v `_found_count` a do paměti (`_solutions`) ukládá pro `show` a `export` maximálně 10 000 rozpisů (`max_stored`). Vše chrání `threading.Lock` a čas pauzy se od celkového času odečítá.

```mermaid
sequenceDiagram
    participant U as Uživatel
    participant R as ShiftPlanner
    participant C as Reader Thread
    participant W as Worker procesy

    U->>R: start
    R->>W: spuštění procesů s přidělenými větvemi
    R->>C: spuštění sběracího vlákna
    loop Hledání rozpisů
        W->>C: result_queue.put(rozpis)
        U->>R: pause / resume / status
        R->>W: run_event.clear() / set()
    end
    C->>W: stop_event.set() (limit, timeout nebo stop)
    W-->>C: ukončení procesů (join)
    C-->>U: done | reason | found | time
    U->>R: export / exit
```

## 4. Použité technologie a závislosti

- Jazyk: Python 3.8+
- Operační systém: Windows (spouštění přes `bin\run.bat`)
- Knihovny třetích stran: žádné
- Použité moduly ze standardní knihovny Pythonu: `itertools`, `multiprocessing`, `queue`, `threading`, `time`, `datetime`, `json`, `os`, `sys`, `unittest`, `tempfile`

## 5. Popis konfigurace

Vstupní data jsou uložená v JSON souborech ve složce `config/`.

| Klíč | Povinný | Význam a povolené hodnoty |
| --- | --- | --- |
| `run.mode` | ano | `"UNLIMITED"`, `"LIMIT"` nebo `"TIMEOUT"` |
| `run.workers` | ne | Počet worker procesů, celé číslo >= 1 (výchozí 2 ve solveru) |
| `run.limit_count` | pro `LIMIT` | Počet hledaných řešení >= 1 |
| `run.timeout_sec` | pro `TIMEOUT` | Časový limit v sekundách > 0 |
| `run.max_stored` | ne | Maximální počet rozpisů uložených v paměti pro `show` a `export` (výchozí 10000) |
| `schedule.days` | ano | Počet dnů plánu >= 1 |
| `schedule.start_weekday` | ne | Den prvního dne v týdnu (1 = pondělí až 7 = neděle, výchozí 1) |
| `schedule.shifts` | ne | Nastavení pro `day` a `night`: `weekday_count`, `weekend_count`, `required_quals` |
| `rules.no_day_after_night` | ne | `true`/`false` - po noční nesmí být další den denní |
| `rules.no_consecutive_nights` | ne | `true`/`false` - zákaz dvou nočních po sobě |
| `rules.max_consecutive_days` | ne | Maximální počet pracovních dnů v řadě |
| `rules.cannot_work_together` | ne | Seznam dvojic lékařů, kteří nesmí mít stejnou směnu |
| `rules.must_work_together` | ne | Seznam dvojic lékařů, kteří musí být na směně spolu |
| `doctors` | ano | Neprázdný seznam lékařů s unikátním a neprázdným `name` |

Volitelná pole u každého lékaře v `doctors`: `qualifications`, `allowed_shifts` (výchozí `["day", "night"]`), `unavailable_days`, `unavailable_weekdays`, `unavailable_ranges` (dvojice `[od, do]`), `available_days_override`, `min_shifts`, `max_shifts`, `must_work_with_any`, `no_consecutive_nights` a `max_consecutive_days` (přepíší globální pravidlo jen pro daného lékaře).

## 6. Instalace, spuštění a použití

Instalace není potřeba, stačí mít nainstalovaný Python 3.8+. Postup spuštění a tabulka příkazů jsou v souboru [README.md](../README.md). Aplikace se pouští z kořene projektu přes `bin\run.bat` nebo s parametrem `bin\run.bat basic.json`.

## 7. Chybové stavy

| Chyba / výpis | Příčina | Jak ji vyřešit |
| --- | --- | --- |
| `config error: [Errno 2] No such file or directory` | Soubor neexistuje na zadané cestě ani ve složce `config/` | Zkontroluj název souboru nebo ho dej do `config/` |
| `config error: Expecting ...` (`ValueError`) | Rozbitý JSON (chybějící čárka, závorka apod.) | Oprav syntaxi JSON souboru |
| `config error: Invalid mode ...` / jiný `ValueError` | Neplatný režim, `workers < 1`, `days < 1`, `limit_count < 1`, `timeout_sec <= 0`, prázdný seznam lékařů nebo duplicitní jméno | Uprav hodnoty podle tabulky v kapitole 5 |
| `done \| completed \| found: 0` | Zadaná pravidla nemají žádné přípustné řešení | Zkontroluj omezení v configu (dostupnost, kvalifikace, `min_shifts`) |
| `nothing to export` | Příkaz `export` byl spuštěný dřív, než existovalo nějaké řešení | Nejdřív spusť `start` a počkej na první výsledky |

## 8. Testování

Automatické testy jsou v souboru `test/test_solver.py` a používají vestavěný modul `unittest`.

Co testy kontrolují:

- `TestConfigLoader` - načtení platného configu (`basic.json`) a vyhození `ValueError` u rozbitého JSONu, špatného režimu, `workers: 0`, `limit_count: 0`, `timeout_sec: 0`, `days: 0`, prázdného seznamu lékařů a duplicitních jmen.
- `TestSolverRules` - výpočet dne v týdnu (`get_weekday`) a kontrolu dostupnosti včetně výjimky `available_days_override` (`is_available`).
- `TestSolverRun` - správné počty řešení pro `basic.json` (4), `availability.json` (8), `qualifications.json` (4) a `rules.json` (4), kontrolu, že žádný lékař nemá ve stejný den denní i noční směnu, režim `LIMIT` (2 řešení), režim `TIMEOUT` (1 sekunda) a neřešitelné zadání (0 řešení).

Spuštění z kořene projektu:

```bash
python -m unittest discover -s test -v
```

Testy byly spuštěny a ověřeny: všech 8 testovacích metod prošlo bez chyby.

## 9. Verze a známá omezení

- **v1.0 (31. 12. 2026)** - paralelní solver, interaktivní ovládání, výběr a přepínání configu (`load`), export rozpisů, logování do souboru s `flush()`, unit testy a dokumentace.

Známá omezení:

- Práce se dělí jen podle kombinací 1. dne. Když má 1. den málo možností, neběží víc workerů než kolik je těchto větví.
- Každý proces používá v `save_logs.py` svůj vlastní `threading.Lock()`. Když skončí víc workerů přesně ve stejný okamžik, může se některý řádek v `logs/solver.log` přepsat nebo vynechat.
- Nejsou udělané měkké preference (např. že někdo jen preferuje denní směny, ale není to povinné), týdenní minima, omezení dvojic jen na víkendy ani omezení povolených směn jen na část období.

## 10. Licence a autorství

Projekt napsal František Michael Svoboda jako školní práci pro SPŠE Ječná. Kód je vlastní prací autora a je poskytnut pod licencí MIT pro studijní účely. Při ladění, testování a tvorbě dokumentace byly jako pomocný nástroj využity nástroje AI.
