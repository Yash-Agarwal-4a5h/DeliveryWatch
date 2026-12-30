from pipeline import load, sqlite3, REPORT
import unittest

class Checks(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.bad = load(self.db)
        self.addCleanup(self.db.close)

    def test_invalid_score(self):
        self.assertEqual([n for n,_ in self.bad], [8])

    def test_replay_and_old_versions(self):
        load(self.db)
        self.assertEqual(self.db.execute('SELECT count(*) FROM deliveries').fetchone(), (4,))
        self.assertEqual(self.db.execute("SELECT revision,score FROM deliveries WHERE order_id='A4'").fetchone(), (2,4))

    def test_region_metrics(self):
        self.assertEqual(self.db.execute(REPORT).fetchall(), [('RJ',2,1,50.0,1),('SP',2,1,50.0,1)])

if __name__ == '__main__':
    unittest.main()
