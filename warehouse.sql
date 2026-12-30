-- Additive migration. Keep the original seven-column tables compatible.
CREATE TABLE IF NOT EXISTS deliveries (
    order_id TEXT PRIMARY KEY, revision INTEGER, region TEXT,
    due TEXT, delivered TEXT, score INTEGER, review TEXT
);
CREATE TABLE IF NOT EXISTS history (
    order_id TEXT, revision INTEGER, region TEXT, due TEXT, delivered TEXT,
    score INTEGER, review TEXT, PRIMARY KEY (order_id, revision)
);
CREATE INDEX IF NOT EXISTS by_delivery ON deliveries(delivered, region);

CREATE TABLE IF NOT EXISTS imports (
    run_id INTEGER PRIMARY KEY,
    loaded_utc TEXT NOT NULL,
    source TEXT NOT NULL,
    input_rows INTEGER NOT NULL,
    inserted INTEGER NOT NULL,
    corrected INTEGER NOT NULL,
    historical INTEGER NOT NULL,
    duplicates INTEGER NOT NULL,
    rejected INTEGER NOT NULL,
    current_orders INTEGER NOT NULL,
    CHECK (input_rows = inserted + corrected + historical + duplicates + rejected)
);
CREATE TABLE IF NOT EXISTS revision_origin (
    order_id TEXT, revision INTEGER, run_id INTEGER NOT NULL, source_line INTEGER NOT NULL,
    PRIMARY KEY (order_id, revision),
    FOREIGN KEY (order_id, revision) REFERENCES history(order_id, revision),
    FOREIGN KEY (run_id) REFERENCES imports(run_id)
);
CREATE INDEX IF NOT EXISTS by_run ON revision_origin(run_id);
CREATE TABLE IF NOT EXISTS import_errors (
    run_id INTEGER REFERENCES imports(run_id),
    source_line INTEGER, reason TEXT NOT NULL, PRIMARY KEY (run_id, source_line)
);

-- Additive measures support weighted roll-ups over arbitrary time ranges.
CREATE VIEW IF NOT EXISTS delivery_daily AS
SELECT delivered, region, count(*) AS orders,
       sum(delivered < due) AS early, sum(delivered = due) AS on_due_date,
       sum(delivered > due) AS late,
       sum(CASE WHEN delivered > due THEN CAST(julianday(delivered) - julianday(due) AS INTEGER)
                ELSE 0 END) AS late_days,
       sum(score) AS rating_points,
       sum(review <> '') AS written,
       sum(delivered > due AND score <= 2) AS late_low,
       sum(delivered > due AND score <= 2 AND review <> '') AS late_low_written
FROM deliveries GROUP BY delivered, region;

CREATE VIEW IF NOT EXISTS revision_lineage AS
SELECT h.order_id, h.revision, h.region, h.due, h.delivered, h.score,
       h.revision = d.revision AS is_current,
       o.run_id, o.source_line, i.source, i.loaded_utc
FROM history h JOIN deliveries d USING(order_id)
LEFT JOIN revision_origin o USING(order_id, revision)
LEFT JOIN imports i USING(run_id);
