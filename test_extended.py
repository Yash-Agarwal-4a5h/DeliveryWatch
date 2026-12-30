import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from pipeline import classify, ingest, records, write_report, FIELDS
from olist import convert

HEADER = ','.join(FIELDS) + '\n'
ROW = 'X,1,sp,2024-02-28,2024-02-29,1,late\n'


class Extended(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def read(self, body):
        return ingest(self.db, io.StringIO(HEADER + body))

    def test_conflict_after_correction(self):
        self.read(ROW + ROW.replace('X,1', 'X,2'))
        bad = self.read(ROW.replace('late', 'broken'))
        self.assertEqual(len(bad), 1)
        self.assertEqual(next(records(self.db))['revision'], 2)

    def test_invalid_newer(self):
        self.read(ROW.replace('X,1', 'X,3').replace('02-29', '02-30') + ROW)
        self.assertEqual(next(records(self.db))['days'], 1)

    def test_bad_rows(self):
        self.assertEqual(len(self.read('x,2\n' + ROW.replace('X,1', 'X,9223372036854775808')
                                      + ROW.replace('2024-02-28', '20240228') + ROW.strip()+',x')), 4)

    def test_header(self):
        with self.assertRaises(ValueError):
            ingest(self.db, io.StringIO('score\n1'))

    def test_atomic(self):
        with self.assertRaises(csv.Error):
            self.read(ROW + '"broken')
        self.assertEqual(list(records(self.db)), [])

    def test_topics(self):
        for review, topic in [('Chegou com atraso e quebrado', 'Both'), ('', 'Unclassified'),
                              ('Sem atraso', 'Other'), ('NÃO atrasou', 'Other'),
                              ('Está danificado', 'Damage'), ('Arrived late', 'Delay')]:
            self.assertEqual(classify(review), topic)

    def test_safe_report(self):
        self.read(ROW.replace('late', '"</script>,\nlate"'))
        write_report(list(records(self.db)), [], self.folder, 'demo')
        page = (self.folder/'dashboard.html').read_text(encoding='utf-8')
        self.assertEqual(page.count('</script>'), 1)

    def test_olist(self):
        def save(table, body):
            (self.folder/f'olist_{table}_dataset.csv').write_text(body, encoding='utf-8')
        save('customers', 'customer_id,customer_state\nc,sp\n')
        save('orders', 'order_id,customer_id,order_status,order_estimated_delivery_date,order_delivered_customer_date\n'
             'a,c,delivered,2024-01-01,2024-01-02 00:01:00\nb,c,canceled,,\nd,c,delivered,2024-01-01,2024-01-02\n')
        save('order_reviews', 'order_id,review_creation_date,review_id,review_score,review_comment_message\n'
             'a,2024-01-03,b,2,atrasado\na,2024-01-03,a,5,ok\na,2024-01-02,c,1,broken\n')
        path = self.folder/'out.csv'
        stats = convert(self.folder, path)
        self.assertEqual((stats['included'], stats['unrated'], stats['undelivered']), (1,1,1))
        with path.open(encoding='utf-8') as source:
            ingest(self.db, source)
        self.assertEqual(next(records(self.db))['topic'], 'Delay')

    def test_evaluation(self):
        from evaluate import evaluate
        counts = evaluate([dict(review='late and broken', label='Both'),
                           dict(review='arrived after the deadline', label='Delay')])
        self.assertEqual(counts['Both', 'Both'], 1)
        self.assertEqual(counts['Delay', 'Other'], 1)
