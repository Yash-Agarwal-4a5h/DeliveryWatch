"""Check a pipeline publication before downstream reporting or distribution."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from reporting import ROOT

FILES = {'dashboard.html', 'orders.csv', 'rejected.csv', 'delivery_daily.csv',
         'revision_lineage.csv', 'imports.csv'}


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as source:
        yield from csv.DictReader(source, strict=True)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify(folder):
    manifest = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    check(set(manifest['sha256']) == FILES, 'Expected a full pipeline publication')
    for name in sorted(FILES):
        digest = hashlib.sha256()
        with (folder/name).open('rb') as source:
            for chunk in iter(lambda: source.read(1024*1024), b''):
                digest.update(chunk)
        check(digest.hexdigest() == manifest['sha256'][name], f'Checksum mismatch for {name}')

    # Rebuild the additive measures from the published facts independently of SQL.
    actual = {}
    current = {}
    for order in rows(folder/'orders.csv'):
        oid = order['order_id']
        check(oid not in current, 'Duplicate current order')
        current[oid] = int(order['revision'])
        days, score = int(order['days']), int(order['score'])
        written = bool(order['review'])
        late_low = days > 0 and score <= 2
        bucket = actual.setdefault((order['delivered'], order['region']), Counter())
        bucket.update(orders=1, early=int(days < 0), on_due_date=int(days == 0),
                      late=int(days > 0), late_days=max(0, days), rating_points=score,
                      written=int(written), late_low=int(late_low),
                      late_low_written=int(late_low and written))
    check(len(current) == manifest['orders'], 'Order count differs from manifest')
    for day in rows(folder/'delivery_daily.csv'):
        bucket = actual.pop((day.pop('delivered'), day.pop('region')), None)
        check(bucket is not None and dict(bucket) == {k: int(v) for k, v in day.items()},
              'Daily totals differ from order facts')
    check(not actual, 'Missing daily totals')

    for revision in rows(folder/'revision_lineage.csv'):
        oid, rev = revision['order_id'], int(revision['revision'])
        check(oid in current and rev <= current[oid], 'Orphan or newer revision')
        check((rev == current[oid]) == (revision['is_current'] == '1'), 'Wrong current flag')
        if rev == current[oid]:
            del current[oid]  # Lineage export is ordered by order ID and ascending revision.
    check(not current, 'Missing current revisions')
    imports = list(rows(folder/'imports.csv'))
    check(bool(imports), 'No import history')
    for row in imports:
        total = sum(int(row[k]) for k in ('inserted', 'corrected', 'historical', 'duplicates', 'rejected'))
        check(total == int(row['input_rows']), 'Import row counts do not balance')
    check(imports[0] == {k: str(v) for k, v in manifest['last_import'].items()},
          'Last import differs from manifest')
    check(int(imports[0]['current_orders']) == manifest['orders'], 'Snapshot count differs from import')
    check(int(imports[0]['rejected']) == sum(1 for _ in rows(folder/'rejected.csv')),
          'Rejected row count differs from import')
    return manifest['orders']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', default=ROOT/'report')
    args = parser.parse_args()
    try:
        print(f'Verified {verify(args.folder):,} orders, daily totals, revisions and import counts.')
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.error(str(exc))
