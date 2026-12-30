"""A reproducible six-month logistics simulation, isolated from demo.sqlite."""
import argparse
import csv
import io
import math
import random
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from pipeline import FIELDS, ROOT, ingest, records, write_report

STATES = ['SP', 'RJ', 'MG', 'PR', 'RS', 'BA', 'SC', 'PE']
WEIGHTS = [30, 17, 15, 10, 9, 8, 6, 5]
RISK = dict(zip(STATES, [.065, .125, .08, .09, .14, .21, .06, .18]))
REVIEWS = {
    'good': ['Everything arrived as promised.', 'Muito bom, recomendo!', 'Well packed, thank you.',
             'Entrega rápida, produto excelente.', 'Would order again.', 'Great service.'],
    'delay': ['Arrived late, but the item is fine.', 'Chegou com atraso.', 'Delivery was delayed.',
              'My parcel was late for the birthday.', 'Demorou muito para chegar.'],
    'damage': ['The box was damaged.', 'Produto quebrado.', 'The lid was cracked.'],
    'both': ['Arrived late with a dented box.', 'Chegou atrasado e quebrado.'],
    'other': ['Wrong colour.', 'Missing one item.', 'Quality could be better.', 'Tamanho errado.']
}


def batches(seed=42):
    rng = random.Random(seed)
    start = date(2026, 6, 1)
    serial = 0
    for month in range(6, 12):
        source = io.StringIO(newline='')
        writer = csv.writer(source)
        writer.writerow(FIELDS)
        while start.month == month:
            dow = start.weekday()
            volume = int((89 + (month-6)*6 + 17*math.sin(start.day/3))
                         * [.94, 1.04, 1.24, 1.12, 1.22, .79, .56][dow] * rng.uniform(.8, 1.18))
            for _ in range(volume):
                serial += 1
                region = rng.choices(STATES, WEIGHTS)[0]
                risk = RISK[region] + (.045 if month == 10 else 0) + (.07 if dow == 0 else 0)
                late = rng.random() < risk
                days = (rng.choices([1, 2, 3, 4, 5, 6, 8, 11], [35, 25, 15, 9, 7, 5, 3, 1])[0]
                        if late else rng.choices([0, -1, -2, -3], [64, 20, 11, 5])[0])
                score = rng.choices(range(1, 6), [23, 29, 25, 16, 7] if late
                                    else [2, 3, 7, 24, 64])[0]
                topic = rng.choices(['delay', 'damage', 'both', 'other', 'good'],
                                    [55, 12, 12, 19, 2] if late and score <= 2 else
                                    [26, 3, 1, 15, 55] if late else
                                    [1, 42, 1, 55, 1] if score <= 2 else [0, 1, 0, 5, 94])[0]
                text = rng.choice(REVIEWS[topic]) if rng.random() > .21 else ''
                row = [f'DW-{100000+serial}', 1, region, start-timedelta(days=days), start, score, text]
                if serial % 37 == 0:
                    writer.writerow([*row[:4], start+timedelta(days=2), score, text])
                    row[1] = 2
                writer.writerow(row)
                if serial % 53 == 0:
                    writer.writerow(row)
                if serial % 67 == 0:
                    invalid = row.copy()
                    invalid[rng.choice([2, 3, 5])] = ''
                    writer.writerow(invalid)
            start += timedelta(days=1)
        source.seek(0)
        yield f'synthetic-2026-{month:02}.csv', source


def simulate(db, seed=42):
    for name, source in batches(seed):
        rejected = ingest(db, source, name)
    return list(records(db)), rejected, name


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'report')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    with closing(sqlite3.connect(':memory:')) as db:
        data, rejected, name = simulate(db, args.seed)
        write_report(data, rejected, args.out, name, db=db, demo=True)
        print(f'{len(data):,} synthetic orders | Open {args.out / "dashboard.html"}')
