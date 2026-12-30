import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pipeline import FIELDS, ingest, load, records, write_report
from reporting import audit, query
from verify import verify

HEADER = ','.join(FIELDS) + '\n'
ROW = 'X,1,sp,2024-02-28,2024-02-29,1,late\n'


class Warehouse(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def read(self, body, limit=100):
        return ingest(self.db, io.StringIO(HEADER+body), 'source.csv', limit)

    def test_idempotent_replay_has_distinct_run_metrics(self):
        load(self.db)
        load(self.db)
        second, first = audit(self.db)['runs']
        self.assertEqual((first['input_rows'], first['inserted'], first['corrected'],
                          first['duplicates'], first['rejected']), (7, 4, 1, 1, 1))
        self.assertEqual((second['inserted'], second['duplicates'], second['rejected']), (0, 6, 1))
        self.assertEqual(self.db.execute('SELECT count(*) FROM import_errors').fetchone(), (2,))
        self.assertEqual(self.db.execute('SELECT DISTINCT run_id FROM revision_origin').fetchall(), [(1,)])

    def test_rejection_gate_and_bad_csv_rollback_every_table(self):
        self.read(ROW)
        before = audit(self.db)
        newer = ROW.replace('X,1', 'X,2')
        with self.assertRaisesRegex(ValueError, 'rolled back'):
            self.read(newer+'invalid\n', 49.99)
        with self.assertRaises(csv.Error):
            self.read(newer+'"bad')
        self.assertEqual(audit(self.db), before)
        self.assertEqual(next(records(self.db))['revision'], 1)
        self.read(newer+'invalid\n', 50)
        self.assertEqual(next(records(self.db))['revision'], 2)

    def test_backfill_and_conflict(self):
        self.read(ROW.replace('X,1', 'X,2'))
        self.read(ROW+ROW.replace('late', 'damaged'))
        meta = audit(self.db)
        self.assertEqual(meta['runs'][0]['historical'], 1)
        self.assertEqual(meta['runs'][0]['rejected'], 1)
        self.assertEqual([r[-2:] for r in meta['versions']['X']], [[1, 2], [2, 2]])
        self.assertEqual(query(self.db, 'SELECT * FROM delivery_daily')[0]['late_days'], 1)

    def test_legacy_database(self):
        self.db.execute('CREATE TABLE deliveries(order_id TEXT PRIMARY KEY, revision INTEGER, '
                        'region TEXT, due TEXT, delivered TEXT, score INTEGER, review TEXT)')
        self.db.execute("INSERT INTO deliveries VALUES('X',1,'SP','2024-02-28','2024-02-29',1,'late')")
        self.db.commit()
        self.read(ROW.replace('X,1', 'X,2'))
        self.assertIsNone(audit(self.db)['versions']['X'][1][-1])
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_verified_publication_and_tamper_detection(self):
        bad = load(self.db)
        write_report(list(records(self.db)), bad, self.folder, 'events.csv', db=self.db)
        self.assertEqual(verify(self.folder), 4)
        (self.folder/'orders.csv').write_text('unexpected', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Checksum mismatch'):
            verify(self.folder)

    def test_empty_report(self):
        bad = self.read('invalid\n')
        write_report([], bad, self.folder, 'source.csv', db=self.db)
        self.assertEqual(verify(self.folder), 0)

    def test_script_escaping_and_exact_large_revision(self):
        self.read(ROW.replace('X,1', 'X,9223372036854775807').replace('late', '</script>'))
        write_report(list(records(self.db)), [], self.folder, '</script>', db=self.db)
        html = (self.folder/'dashboard.html').read_text(encoding='utf-8')
        self.assertEqual(html.count('</script>'), 1)
        self.assertIn('"9223372036854775807"', html)
        for token in ('__STYLE__', '__APP__', '__DATA__'):
            self.assertNotIn(token, html)
