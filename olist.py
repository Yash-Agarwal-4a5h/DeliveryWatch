"""Convert the three Olist CSVs into a snapshot. No item-level joins."""
import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from pipeline import FIELDS, parse


def read(folder, table, fields):
    path = folder / f'olist_{table}_dataset.csv'
    with path.open(encoding='utf-8-sig', newline='') as source:
        rows = csv.DictReader(source, strict=True)
        missing = set(fields.split()) - set(rows.fieldnames or [])
        if missing:
            raise ValueError(f'{path} missing {missing}')
        yield from rows


def convert(folder, output, revision=1):
    if not 1 <= revision < 2**63:
        raise ValueError('Invalid revision')
    states = {r['customer_id']: r['customer_state'] for r in
              read(folder, 'customers', 'customer_id customer_state') if r['customer_id']}
    latest = {}
    for r in read(folder, 'order_reviews',
                  'order_id review_creation_date review_id review_score review_comment_message'):
        key = (r['review_creation_date'], r['review_id'])
        oid = r['order_id']
        if oid not in latest or key > latest[oid][0]:
            latest[oid] = key, r['review_score'], r['review_comment_message'] or ''
    stats = Counter(total=0, included=0, undelivered=0, unrated=0, missing_region=0,
                    invalid=0, duplicate_orders=0, with_text=0)
    seen = set()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', newline='', encoding='utf-8') as out:
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        for row in read(folder, 'orders', 'order_id customer_id order_status '
                        'order_estimated_delivery_date order_delivered_customer_date'):
            stats['total'] += 1
            oid = row['order_id']
            if oid in seen:
                stats['duplicate_orders'] += 1
                continue
            seen.add(oid)
            if row['order_status'] != 'delivered' or not row['order_delivered_customer_date']:
                stats['undelivered'] += 1
                continue
            if oid not in latest or not latest[oid][1]:
                stats['unrated'] += 1
                continue
            if not states.get(row['customer_id']):
                stats['missing_region'] += 1
                continue
            _, score, review = latest[oid]
            try:
                due, actual = [datetime.fromisoformat(row[k]).date().isoformat() for k in
                               ('order_estimated_delivery_date', 'order_delivered_customer_date')]
                values = [oid, str(revision), states[row['customer_id']], due, actual, score, review]
                writer.writerow(parse(dict(zip(FIELDS, values))))
            except (ValueError, TypeError, AttributeError):
                stats['invalid'] += 1
                continue
            stats['included'] += 1
            stats['with_text'] += bool(review.strip())
    stats['coverage_pct'] = round(100 * stats['included'] / max(stats['total'], 1), 2)
    output.with_suffix('.coverage.json').write_text(json.dumps(stats, indent=2), encoding='utf-8')
    return dict(stats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--output', type=Path, default=Path('olist.csv'))
    parser.add_argument('--revision', type=int, default=1)
    args = parser.parse_args()
    print(convert(args.folder, args.output, args.revision))
