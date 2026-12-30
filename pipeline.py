"""Versioned delivery ingestion, analysis and offline report."""
import argparse
import csv
import re
import sqlite3
import unicodedata
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

from reporting import FIELDS, ROOT, write_report
REPORT = """
SELECT region, count(*) AS orders, sum(delivered > due) AS late_orders,
       round(100.0*sum(delivered > due)/count(*),1) AS late_pct,
       sum(delivered > due AND score <= 2) AS late_low_ratings
FROM deliveries GROUP BY region ORDER BY region
"""


def classify(review):
    """Independent English and Portuguese keyword flags. Never use delivery dates."""
    text = unicodedata.normalize('NFKD', review or '').encode('ascii', 'ignore').decode().lower()
    if not text.strip():
        return 'Unclassified'
    text = re.sub(r'\b(?:not (?:at all )?late|no delays?|sem atraso|nao atrasou|nao houve atraso|not damaged|sem avarias?)\b', '', text)
    delay = re.search(r'\b(?:late|delays?|delayed|overdue|atras\w+|demor\w+|fora do prazo|apos o prazo|depois do prazo)\b', text)
    damage = re.search(r'\b(?:damaged?|broken|cracked|dented|shattered|quebrad\w*|danificad\w*|avari\w+|amassad\w*)\b', text)
    if delay and damage:
        return 'Both'
    return 'Delay' if delay else 'Damage' if damage else 'Other'


def parse(row):
    if None in row or any(row[k] is None for k in FIELDS):
        raise ValueError('Wrong number of fields')
    oid, rev, region, due, actual, score, review = [row[k].strip() for k in FIELDS]
    if not oid or not region:
        raise ValueError('Missing order ID or region')
    if not re.fullmatch('[0-9]{1,19}', rev) or not 1 <= int(rev) < 2**63:
        raise ValueError('Expected a positive 64-bit revision')
    if not re.fullmatch('[1-5]', score):
        raise ValueError('Rating must be 1–5')
    for value in (due, actual):
        try:
            valid = date.fromisoformat(value).isoformat() == value
        except ValueError:
            valid = False
        if not valid:
            raise ValueError('Expected YYYY-MM-DD')
    return oid, int(rev), region.upper(), due, actual, int(score), review


def load(db, path=ROOT/'events.csv', **options):
    with open(path, encoding='utf-8-sig', newline='') as source:
        return ingest(db, source, name=Path(path).name, **options)


def ingest(db, source, name='upload.csv', max_reject_pct=100):
    """Commit orders, revision provenance and run counters as a single unit."""
    if not 0 <= max_reject_pct <= 100:
        raise ValueError('Rejection limit must be between 0 and 100')
    rows = csv.DictReader(source, strict=True)
    if sorted(rows.fieldnames or []) != sorted(FIELDS):
        raise ValueError('Expected columns ' + ', '.join(FIELDS))
    rejected = []
    db.execute('PRAGMA foreign_keys = ON')
    db.executescript((ROOT/'warehouse.sql').read_text(encoding='utf-8'))
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("INSERT OR IGNORE INTO history SELECT * FROM deliveries")
        run_id = db.execute("""INSERT INTO imports VALUES
            (NULL, ?, ?, 0, 0, 0, 0, 0, 0, 0)""",
            (datetime.now(timezone.utc).isoformat(timespec='seconds'), name)).lastrowid
        total = inserted = corrected = historical = duplicates = 0
        for total, row in enumerate(rows, 1):
            try:
                values = parse(row)
                old = db.execute("SELECT * FROM history WHERE order_id=? AND revision=?",
                                 values[:2]).fetchone()
                if old:
                    if tuple(old) != values:
                        raise ValueError('Conflicting content for an existing revision')
                    duplicates += 1
                    continue
            except ValueError as error:
                rejected.append((rows.line_num, str(error)))
                continue
            current = db.execute('SELECT revision FROM deliveries WHERE order_id=?',
                                 (values[0],)).fetchone()
            db.execute('INSERT INTO history VALUES (?,?,?,?,?,?,?)', values)
            db.execute('INSERT INTO revision_origin VALUES (?,?,?,?)',
                       (*values[:2], run_id, rows.line_num))
            if not current:
                inserted += 1
            elif current[0] < values[1]:
                corrected += 1
            else:
                historical += 1
                continue
            db.execute("""INSERT INTO deliveries VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(order_id) DO UPDATE SET revision=excluded.revision,
                region=excluded.region, due=excluded.due, delivered=excluded.delivered,
                score=excluded.score, review=excluded.review
                WHERE excluded.revision > deliveries.revision""", values)
        if len(rejected)*100 > max_reject_pct*total:
            raise ValueError(f'{len(rejected)} of {total} rows rejected. '
                             f'Limit of {max_reject_pct:g}% exceeded. Load rolled back.')
        db.executemany('INSERT INTO import_errors VALUES (?,?,?)',
                       ((run_id, line, reason) for line, reason in rejected))
        db.execute("""UPDATE imports SET input_rows=?, inserted=?, corrected=?,
                   historical=?, duplicates=?, rejected=?,
                   current_orders=(SELECT count(*) FROM deliveries) WHERE run_id=?""",
                   (total, inserted, corrected, historical, duplicates, len(rejected), run_id))
    return rejected


def records(db):
    for row in db.execute('SELECT * FROM deliveries ORDER BY order_id'):
        item = dict(zip(FIELDS, row))
        days = date.fromisoformat(item['delivered']) - date.fromisoformat(item['due'])
        yield {**item, 'days': days.days, 'topic': classify(item['review'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', nargs='?', type=Path, default=ROOT/'events.csv')
    parser.add_argument('--db', type=Path, default=ROOT/'demo.sqlite')
    parser.add_argument('--out', type=Path, default=ROOT/'report')
    parser.add_argument('--max-reject-pct', type=float, default=100,
                        help='Abort the transaction above this percentage of invalid rows')
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db)) as db:
        try:
            bad = load(db, args.input, max_reject_pct=args.max_reject_pct)
        except (csv.Error, ValueError) as exc:
            parser.error(str(exc))
        db.execute('BEGIN')
        data = list(records(db))
        print('Rejected rows:', len(bad))
        print('Region | Orders | Late | Late % | Late with 1–2 stars')
        for record in db.execute(REPORT):
            print(*record, sep=' | ')
        write_report(data, bad, args.out, args.input.name, db=db)
        print('Open', args.out/'dashboard.html')


if __name__ == '__main__':
    main()
