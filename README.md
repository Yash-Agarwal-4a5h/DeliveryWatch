# DeliveryWatch

[🚀 Live Dashboard](https://deliverywatch-yash.streamlit.app)

# DeliveryWatch

DeliveryWatch is a local delivery analytics project with a repeatable CSV pipeline, a versioned SQLite warehouse, an offline HTML dashboard and an optional Streamlit upload app. It connects late deliveries to what customers wrote, and preserves the evidence behind corrections.

## Try the dashboard

Open **[report/dashboard.html](report/dashboard.html)** in a browser. No server, CDN or install is needed. The bundled example simulates 18,902 orders in eight Brazilian states from June through November 2026. Its ratings and delays are generated, so the example cannot establish real regional or customer behavior.

| View | What to try |
|---|---|
| Overview | Switch between daily, weekly and 30-day volume. Hover or focus a date for counts. Open a delivery timing category to inspect matching orders. |
| Regions | Change the on-time target, see the shortfall at current volume, compare delays by weekday and open the 7+ day group. |
| Review insights | Compare ratings by lateness. Open the delayed and low-rated reviews that mention a delay. |
| Order explorer | Search IDs or text, filter by topic, sort by delay and select an order ID for review and revision details. Export includes every matching page. |
| Data pipeline | Check the latest import, download rejection reasons and inspect the last 50 committed runs. This view ignores business filters. |

The showcase opens on the last 30 delivery dates. Custom snapshots open on the whole dataset. Presets end at the latest available date. Reset filters restores all dates. The comparison uses the preceding equal-length window and the same region, only when that window fits within the overall date span and contains orders. Missing dates within the snapshot count as zero volume. Check source completeness before interpreting changes.

**Example investigation.** On the default November view, 386 of 3,471 deliveries were late. Open **Regions** to check the 90% target. Meeting it at the same volume would have required 39 more on-time deliveries. Select **See late orders** to inspect the underlying records.

## Build and verify

The core pipeline, generator and unit tests require Python 3.10+ and the standard library. Run commands from this directory. On Windows, `py` can replace `python`.

```sh
# Recreate the six synthetic batches in memory and publish the showcase
python showcase.py --out report
python verify.py report

# Exercise duplicates, a correction and an invalid score in a separate small example
python pipeline.py events.csv --db demo.sqlite --out small_report
python verify.py small_report

# Run an incremental load with a maximum rejection rate of 2 percent
python pipeline.py my_events.csv --db my_orders.sqlite --out my_report --max-reject-pct 2
python verify.py my_report
```

Use a separate database and output folder per dataset. **Running `python pipeline.py` without arguments publishes the four-order fixture to `report/`**, replacing the showcase in that folder. Rebuild it with `python showcase.py`. The simulation uses a fixed seed by default. Its import timestamps reflect the actual build time.

```text
events.csv / Olist converter
  → CSV validation and revision checks
  → SQLite transaction
      history + revision_origin       all first-seen valid versions
      deliveries                      current order facts
      imports + import_errors         run counters and rejected source lines
  → delivery_daily + revision_lineage  SQL views
  → dashboard.html + CSV extracts + manifest.json
  → verify.py                         reconciliation and checksum checks
```

### Input contract and incremental behavior

Use UTF-8 CSV with the seven names in [events.csv](events.csv). Quote commas and embedded newlines. Each row describes one delivered order at one revision. Outer whitespace is trimmed.

| Field | Rule |
|---|---|
| order_id | Nonempty, case-sensitive identifier |
| revision | Positive signed 64-bit integer, up to 19 decimal digits |
| region | Nonempty, normalized to uppercase |
| due, delivered | Calendar dates in YYYY-MM-DD format |
| score | Integer from 1 to 5 |
| review | May be blank |

The first valid version of each (order_id, revision) wins. Identical repeats count as duplicates. Conflicting repeats are rejected. Higher revisions replace the current order. Unseen lower revisions are kept for history. Missing orders remain in the warehouse. Replaying a batch leaves order facts unchanged and creates a new audit entry. Pre-migration revisions have no source line or run ID.

Invalid rows are identified by their ending CSV line number. The optional rejection limit defaults to 100%. A higher rejection percentage than the configured limit rolls back the entire batch, including its audit entry. Invalid headers and malformed quoting also abort ingestion. Committed imports alone appear in history. Use one publisher per output directory. Database commits happen before file generation. Files are staged and replaced individually, with the manifest published last. Run verification before distributing a report.

### Outputs

| File | Grain and purpose |
|---|---|
| dashboard.html | Self-contained report with current review text, multi-version details and recent audit history |
| orders.csv | Latest valid revision per order with signed delay days and review topic |
| delivery_daily.csv | One row per delivery date and region. Sum additive counts before computing percentages. |
| revision_lineage.csv | Source run, line, dates, rating and current flag per accepted revision |
| imports.csv | Full committed run history with mutually exclusive input outcomes |
| rejected.csv | Ending line and reason for each rejection in the latest load |
| manifest.json | Latest run, snapshot size and SHA-256 checksums for the six published files |

`verify.py` checks file hashes, uniqueness, current revision flags, totals by delivery date and region, input counts and the latest rejection count. It exits with a nonzero status on mismatch. Checksums detect changes relative to the manifest. Keep all customer files private. The raw pipeline exports preserve text exactly after normalization. Import spreadsheet text columns as text. Interactive CSV exports prefix formula-like text with an apostrophe.

### Metric definitions

On-time deliveries include early arrivals and arrivals on the promised day. Average delay and the nearest-rank 90th percentile use late deliveries only. Average rating includes every selected order. Delay mentions count **Delay** and **Both** among written reviews of late orders rated 1 or 2. Blank reviews are excluded from this denominator. English and Portuguese keyword matching handles limited negation. Other means no matching keyword. Unclassified includes blank or unsupported text. A mention cannot prove why someone gave a rating.

### Streamlit upload app

```sh
python -m pip install -r requirements.txt
python -m streamlit run dashboard.py
```

Choose the six-month simulation or the small fixture, or upload an events-format CSV. Each upload is processed independently in memory and cached within its session. Use the sidebar to select dates and multiple regions. The **Orders** view exports the filtered selection. **Full offline dashboard** packages the whole source, including rows outside active filters. The Streamlit app never writes to the persistent CLI database.

### Tests and development

```sh
python -m unittest -v
python verify.py report
node tests/dashboard.mjs
```

The optional browser smoke test uses Node 22+ and a local Chrome installation. Set the `CHROME` environment variable to your executable path if needed. It expects the default showcase. Edit `template.html`, `web/dashboard.css` and `web/dashboard.js`, then run `python showcase.py` to bundle changes. The report embeds current records in memory. For very large imports, query the SQLite views directly.

## Olist data

Place the original olist_orders_dataset.csv, olist_customers_dataset.csv and olist_order_reviews_dataset.csv in a data folder. Original Olist data is not bundled.

    python olist.py data --output olist.csv
    python pipeline.py olist.csv --db olist.sqlite --out olist_report

The converter expects the original ISO timestamps. It joins customer_state through customer_id, selects the greatest (review_creation_date, review_id) per order and avoids item-level duplication. It writes olist.coverage.json with mutually exclusive exclusions, inclusion percentage and a separate with_text count. For a corrected snapshot supply --revision 2 or a later integer. Use a fresh database to reflect removals. The converter stores customer and review lookups in memory. The offline report embeds all current records, so large imports need more browser memory.

## Review evaluation

    python evaluate.py labels_demo.csv

The five synthetic examples demonstrate precision, recall and a missed Portuguese phrase. For meaningful results independently label a representative held-out sample of nonblank reviews using the same review,label columns and Delay, Damage, Both, Other or Unclassified. Run evaluate.py on that file and inspect the confusion counts. The examples do not measure real-world accuracy.

## Optional Snowflake path

Use a dedicated empty sandbox schema with a selected warehouse and stage and pipe privileges. Charges may apply. Run snowflake.sql through CREATE PIPE. Upload events.csv to delivery_stage, run REFRESH once, then check pipe status and wait for seven raw rows. Run the views and check for zero conflicts and four current orders. The cloud view excludes all variants of a conflicting key because this raw table has no arrival sequence. Resolve conflicts before using its results. For continuous ingestion configure notifications or explicitly submit files. The local dashboards use the Python pipeline.

Run cortex.sql separately only with authorized Cortex access and approved de-identified text. Its single-label AI output is independent of the local rules. Neither cloud script was executed in a Snowflake account.

[Snowpipe](https://docs.snowflake.com/en/user-guide/data-load-snowpipe-manage) · [AI_CLASSIFY](https://docs.snowflake.com/en/sql-reference/functions/ai_classify)
