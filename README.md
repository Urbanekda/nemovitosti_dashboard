# Sreality Scraper & Dashboard

Datová aplikace pro přehled českého trhu s nemovitostmi. Stahuje inzeráty
z veřejného API portálu **sreality.cz**, ukládá je do PostgreSQL, průběžně
je čistí a transformuje do analytických datových martů a výsledky zobrazuje
v interaktivním React dashboardu — včetně skóre, které hledá nejvýhodnější
nabídky na trhu.

---

## Ukázky

### Market — cenová mapa a rozdělení cen

![Stránka Market: cenová mapa ČR a histogram ceny za m²](docs/screenshots/landing_page.png)

Celý trh na jedné obrazovce. Vlevo mapa s inzeráty obarvenými podle ceny za m²
(zelená = levné, červená = drahé, vždy relativně k aktuálnímu výběru), vpravo
histogram rozdělení ceny za m². Nahoře filtry na město, okres a cenové rozpětí —
oba grafy reagují okamžitě. V hlavičce je datum snapshotu, počet inzerátů
a tlačítko pro ruční spuštění pipeline.

### Opportunities — žebříček nejvýhodnějších nabídek

![Stránka Opportunities: karty inzerátů s rozpadem value score](docs/screenshots/opportunities_page.png)

Inzeráty seřazené podle kompozitního value score 0–100. Každá karta ukazuje
lokalitu, dispozici, výměru, cenu, počet dní na trhu a hlavně rozpad skóre na
pět dílčích složek (price ×40 %, nearby ×20 %, trend ×20 %, fresh ×15 %,
type ×5 %), takže je vidět, *proč* je daná nabídka zajímavá. Odkaz vede přímo
na detail inzerátu na sreality.cz.

## Co aplikace dělá

1. **Scrapuje** — Scrapy spider volá `https://www.sreality.cz/api/cs/v2/estates`
   a projde všech 15 kombinací kategorie × typ (byty / domy / pozemky / komerční /
   ostatní × prodej / pronájem / dražba). Rozdělení na kategorie je obcházení
   limitu API, které vrátí maximálně ~60 stránek na dotaz.
2. **Historizuje** — raw data se ukládají do bronze tabulky `sreality` se SCD2
   historizací, takže je vidět, jak se inzerát v čase měnil a kdy zmizel z trhu.
3. **Čistí a normalizuje** — z textových polí se parsuje dispozice, výměra v m²,
   město, okres a ulice; dopočítá se URL detailu inzerátu. Následují kontroly
   datové kvality a odstranění cenových outlierů (IQR). Výsledek jde do silver
   tabulek `s_listings_sale` (prodej) a `s_listings_rental` (pronájem).
4. **Agreguje** — nad silver vrstvou se počítá 9 gold tabulek (`g_*`),
   každá se `snapshot_date`, takže vznikne časová řada vývoje trhu.
5. **Zobrazuje** — FastAPI backend servíruje data a React dashboard je kreslí
   do mapy, histogramu a přehledu příležitostí.

## Pro koho to je

- **Pro kupující a investory**, kteří chtějí vidět celý trh pohromadě, poznat
  cenovou hladinu v konkrétní lokalitě a rychle najít podhodnocené inzeráty.
- **Pro analytiky a datové nadšence**, kteří chtějí mít historii českého
  realitního trhu ve vlastní databázi a stavět nad ní vlastní dotazy.
- **Jako referenční projekt** moderního datového stacku (scraping → medallion
  architektura → API → dashboard) v jednom repozitáři.

## Hlavní funkce dashboardu

**Stránka Market**
- Cenová mapa (MapLibre GL, basemap CartoDB Dark Matter) — inzeráty jako body
  obarvené podle ceny za m². Barevná škála se počítá z kvantilů P20/P40/P60/P80
  *aktuálně vyfiltrované* množiny, je tedy relativní k tomu, co je na obrazovce.
- Histogram rozdělení ceny za m² (40 binů) nad stejným filtrem.
- Filtry na města, okresy a rozsah ceny za m² (slider je debouncovaný na 350 ms,
  aby se API nevolalo při každém pixelu).

**Stránka Opportunities**
Řazený seznam nejzajímavějších nabídek podle kompozitního skóre 0–100
(`g_value_scores`), složeného z pěti dílčích skóre:

| Dílčí skóre | Váha | Co měří |
|---|---|---|
| `price_score` | 40 % | percentil ceny za m² v rámci okresu (obráceně — čím levnější, tím lépe) |
| `nearby_score` | 20 % | sleva proti mediánu 20 nejbližších inzerátů podle GPS |
| `trend_score` | 20 % | cenový trend okresu proti předchozímu snapshotu |
| `freshness_score` | 15 % | lineární pokles od data vložení, nula po 90 dnech |
| `disposition_score` | 5 % | atraktivita dispozice na českém trhu |

Filtrovat lze podle měst, okresů, dispozice, minimálního skóre a počtu dní na trhu.

**Ruční spuštění pipeline** — tlačítko v hlavičce zavolá `POST /api/pipeline/run`,
který pustí celý běh na pozadí; stav se zjišťuje přes `GET /api/pipeline/status`.

---

## Architektura

### Vrstvy (medallion)

| Vrstva | Tabulky | Klíč |
|---|---|---|
| Bronze | `sreality` | `(hash_id, start_date)` |
| Silver — prodej | `s_listings_sale` | `(hash_id, start_date)` |
| Silver — pronájem | `s_listings_rental` | `(hash_id, start_date)` |
| Gold | 9 tabulek `g_*` | různé, vždy obsahují `snapshot_date` |

Všechny vrstvy používají SCD2: `end_date IS NULL` znamená aktuálně aktivní
záznam, u expirovaných se nastaví `end_date = CURRENT_DATE`.

Gold vrstva se počítá pouze z aktivních záznamů prodeje (`s_listings_sale`);
pronájmy v gold zatím nejsou. Přepočet je idempotentní — opakovaný běh ve
stejný den dnešní snapshot aktualizuje, nezduplikuje.

### Gold tabulky

`g_district_sale_prices`, `g_listing_type_proportions`, `g_district_stats`,
`g_district_price_per_sqm`, `g_company_stats`, `g_disposition_distribution`,
`g_map_data`, `g_best_deals`, `g_value_scores`.

### Struktura modulů

- `sreality/spiders/sreality_spider.py` — Scrapy spider nad veřejným API.
- `sreality/pipelines.py` — item pipelines: `ValidationPipeline` →
  `CountVerificationPipeline` → `PostgreSQLPipeline`. Alternativně je
  k dispozici `CSVPipeline`; přepíná se v `sreality/settings.py → ITEM_PIPELINES`.
- `sreality/data_pipelines/silver.py` — inkrementální transformace bronze → silver.
- `sreality/data_pipelines/gold.py` — výpočet gold tabulek a value score.
- `sreality/data_pipelines/orchestration.py` — spustí scraping, silver a gold v řadě.
- `sreality/scheduler.py` — APScheduler, který pouští celou pipeline každou hodinu
  (30 s odklad na start DB kontejneru). Běží jako samostatná Docker služba.
- `sreality/cleaning/cleaning.py` — kontroly datové kvality a odstranění outlierů.
- `sreality/helpers/helpers.py` — připojení k DB, DDL silver tabulek, inkrementální SQL.
- `sreality/api/` — FastAPI, routery `/api/listings`, `/api/cities`, `/api/districts`,
  `/api/price-range`, `/api/opportunities`, `/api/pipeline` (+ `/health`).
  Žádné pandas — veškeré filtrování je parametrizované SQL.
- `frontend/` — React 18 + TypeScript + Vite + Tailwind, TanStack Query,
  react-map-gl / MapLibre GL, Recharts.

### Technologie

Python 3 · Scrapy · PostgreSQL · pandas · FastAPI · APScheduler ·
React 18 · TypeScript · Vite · Tailwind CSS · MapLibre GL · Recharts · Docker

---

## Instalace a spuštění

### Předpoklady

- Python 3.10+
- Node.js 18+
- Docker a Docker Compose (pro databázi a produkční běh)

### 1. Konfigurace

V rootu projektu vytvoř soubor `.env`:

```
POSTGRES_USER=
POSTGRES_PASSWORD=
POSTGRES_DB=
POSTGRES_HOST=        # výchozí localhost; uvnitř Dockeru nastav na 'db'
POSTGRES_PORT=        # výchozí 5432
PGADMIN_DEFAULT_EMAIL=
PGADMIN_DEFAULT_PASSWORD=
CSV_OUTPUT_DIR=       # volitelné, pro CSVPipeline
CSV_FILENAME=         # volitelné, pro CSVPipeline
```

### 2. Infrastruktura a závislosti

```bash
docker-compose up -d        # PostgreSQL + pgadmin + api + frontend + scheduler
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd frontend && npm install
```

### 3. Naplnění dat (z rootu projektu)

```bash
scrapy crawl sreality                                        # 1. scraping → bronze
.venv/bin/python -m sreality.data_pipelines.silver           # 2. bronze → silver
.venv/bin/python -m sreality.data_pipelines.gold             # 3. silver → gold
.venv/bin/python -m sreality.data_pipelines.orchestration    # všechny 3 kroky v řadě
```

### 4. Lokální vývoj (dva terminály)

```bash
# Terminál 1 — API
.venv/bin/uvicorn sreality.api.main:app --reload --port 8000

# Terminál 2 — frontend
cd frontend && npm run dev   # Vite na :5173, proxuje /api/* na :8000
```

### 5. Produkce (Docker)

```bash
docker-compose build api frontend
docker-compose up -d
# Aplikace: http://localhost:3000   API: http://localhost:8000
```

### Kontrola typů a build frontendu

```bash
cd frontend && npx tsc --noEmit   # pouze type-check
cd frontend && npm run build      # tsc + vite build → dist/
```

---

## Upozornění

Aplikace čte veřejné API sreality.cz a je určená pro osobní a analytické použití.
Data jsou vlastnictvím provozovatele portálu; respektujte jeho podmínky použití
a nenastavujte scraping agresivněji, než je potřeba.

## Licence

Projekt je šířen pod licencí MIT — detaily v souboru `LICENSE`.
