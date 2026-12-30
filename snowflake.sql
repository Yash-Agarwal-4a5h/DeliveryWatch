-- Optional cloud design. Run in a dedicated empty schema with a warehouse selected.
CREATE STAGE IF NOT EXISTS delivery_stage
  FILE_FORMAT=(TYPE=CSV SKIP_HEADER=1 FIELD_OPTIONALLY_ENCLOSED_BY='"');
CREATE TABLE IF NOT EXISTS raw_delivery (
  order_id VARCHAR, rev VARCHAR, region VARCHAR, due_raw VARCHAR,
  delivered_raw VARCHAR, score_raw VARCHAR, review_text VARCHAR
);
CREATE PIPE IF NOT EXISTS delivery_pipe AUTO_INGEST=FALSE AS
  COPY INTO raw_delivery FROM @delivery_stage;
-- Upload events.csv to delivery_stage before running the next statement.
ALTER PIPE delivery_pipe REFRESH;
-- Wait for asynchronous loading before querying.
SELECT SYSTEM$PIPE_STATUS('DELIVERY_PIPE');
SELECT COUNT(*) FROM raw_delivery;
CREATE OR REPLACE VIEW valid_versions AS
WITH parsed AS (
  SELECT TRIM(order_id) AS oid, TRY_TO_NUMBER(rev) AS revision,
    UPPER(TRIM(region)) AS area, TRY_TO_DATE(due_raw,'YYYY-MM-DD') AS due_date,
    TRY_TO_DATE(delivered_raw,'YYYY-MM-DD') AS actual_date,
    TRY_TO_NUMBER(score_raw) AS rating, review_text
  FROM raw_delivery WHERE REGEXP_LIKE(rev,'[0-9]+') AND REGEXP_LIKE(score_raw,'[1-5]')
)
SELECT DISTINCT * FROM parsed
WHERE oid <> '' AND area <> '' AND revision > 0 AND due_date IS NOT NULL AND actual_date IS NOT NULL
;
-- Investigate any conflicting versions before consuming the report.
CREATE OR REPLACE VIEW revision_conflicts AS
SELECT oid, revision, COUNT(*) AS variants FROM valid_versions GROUP BY oid, revision HAVING COUNT(*)>1;
SELECT * FROM revision_conflicts;
CREATE OR REPLACE VIEW current_delivery AS
SELECT v.* FROM valid_versions v
WHERE NOT EXISTS (SELECT 1 FROM revision_conflicts c WHERE c.oid=v.oid AND c.revision=v.revision)
QUALIFY ROW_NUMBER() OVER (PARTITION BY oid ORDER BY revision DESC)=1;
SELECT area, COUNT(*) AS orders, AVG(IFF(actual_date>due_date,100,0)) AS late_pct,
  SUM(IFF(actual_date>due_date AND rating<=2,1,0)) AS late_low_ratings
FROM current_delivery GROUP BY area;
