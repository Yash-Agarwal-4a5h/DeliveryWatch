"""Evaluate independent labels on written reviews."""
import csv
import sys
from collections import Counter
from pipeline import classify

LABELS = ('Delay', 'Damage', 'Both', 'Other', 'Unclassified')


def evaluate(rows):
    matrix = Counter()
    for row in rows:
        actual = row['label'].strip()
        if actual not in LABELS or not row['review'].strip():
            raise ValueError('Provide a valid label and nonblank review for every row')
        matrix[actual, classify(row['review'])] += 1
    if not matrix:
        raise ValueError('No labeled examples')
    return matrix


def ratio(n, d):
    return f'{n/d:.1%}' if d else 'n/a'


if __name__ == '__main__':
    with open(sys.argv[1], newline='', encoding='utf-8-sig') as f:
        counts = evaluate(csv.DictReader(f))
    print('Sample size', sum(counts.values()))
    print('Label | Support | Precision | Recall')
    for label in LABELS:
        tp = counts[label, label]
        support = sum(counts[label, k] for k in LABELS)
        predicted = sum(counts[k, label] for k in LABELS)
        print(label, support, ratio(tp, predicted), ratio(tp, support), sep=' | ')
    for (actual, predicted), count in counts.items():
        if actual != predicted:
            print(actual, 'predicted as', predicted, count)
