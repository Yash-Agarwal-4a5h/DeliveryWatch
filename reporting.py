"""Publish a portable dashboard and auditable SQLite extracts."""
import csv
import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
FIELDS = "order_id revision region due delivered score review".split()
COLUMNS = FIELDS + ['days', 'topic']


def query(db, sql):
    cursor = db.execute(sql)
    keys = [column[0] for column in cursor.description]
    return [dict(zip(keys, row)) for row in cursor]


def audit(db):
    runs = query(db, 'SELECT * FROM imports ORDER BY run_id DESC LIMIT 50')
    versions = {}
    for oid, rev, region, due, delivered, score, run, line in db.execute("""
        SELECT order_id, revision, region, due, delivered, score, run_id, source_line
        FROM revision_lineage WHERE order_id IN
        (SELECT order_id FROM history GROUP BY order_id HAVING count(*)>1)
        ORDER BY order_id, revision DESC"""):
        versions.setdefault(oid, []).append([str(rev), region, due, delivered, score, run, line])
    return dict(runs=runs, versions=versions,
                revisions=db.execute('SELECT count(*) FROM history').fetchone()[0])


def render_html(data, rejected, name, metadata=None, demo=False):
    # Keep 64-bit revisions exact in JavaScript, including during CSV export.
    orders = [[str(r[k]) if k == 'revision' else r[k] for k in COLUMNS] for r in data]
    payload = dict(name=name, columns=COLUMNS, orders=orders, rejected=rejected,
                   demo=demo, **(metadata or {}))
    page = (ROOT/'template.html').read_text(encoding='utf-8')
    for tag, path in [('__STYLE__', 'web/dashboard.css'), ('__APP__', 'web/dashboard.js')]:
        page = page.replace(tag, (ROOT/path).read_text(encoding='utf-8'))
    encoded = json.dumps(payload, separators=(',', ':')).replace('<', r'\u003c')
    return page.replace('__DATA__', encoded)


def write_csv(path, header, rows):
    with path.open('w', newline='', encoding='utf-8') as out:
        writer = csv.writer(out)
        writer.writerow(header)
        writer.writerows(rows)


@contextmanager
def staging_folder(folder):
    # TemporaryDirectory sets a private Windows ACL that survives file moves.
    # Inherit the report directory's permissions instead.
    stage = folder / ('.stage-' + uuid4().hex)
    stage.mkdir()
    try:
        yield stage
    finally:
        for path in stage.iterdir():
            path.unlink()
        stage.rmdir()


def write_report(data, rejected, folder, name, db=None, demo=False):
    """Stage all files before replacing outputs. Publish the manifest last."""
    folder.mkdir(parents=True, exist_ok=True)
    metadata = audit(db) if db is not None else {}
    with staging_folder(folder) as stage:
        write_csv(stage/'orders.csv', COLUMNS, ([r[k] for k in COLUMNS] for r in data))
        write_csv(stage/'rejected.csv', ['line', 'reason'], rejected)
        if db is not None:
            for view, order in [('delivery_daily', 'delivered, region'),
                                ('imports', 'run_id DESC'),
                                ('revision_lineage', 'order_id, revision')]:
                cursor = db.execute(f'SELECT * FROM {view} ORDER BY {order}')
                write_csv(stage/f'{view}.csv', [c[0] for c in cursor.description], cursor)
        html = render_html(data, rejected, name, metadata, demo)
        (stage/'dashboard.html').write_text(html, encoding='utf-8')
        files = sorted(stage.iterdir())
        manifest = dict(source=name, synthetic_demo=demo, orders=len(data),
                        last_import=next(iter(metadata.get('runs', [])), None),
                        sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
        index = stage/'manifest.json'
        index.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        for path in [*files, index]:
            path.replace(folder/path.name)
