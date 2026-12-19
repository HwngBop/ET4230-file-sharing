"""Cross-check the original LAN ZIP without adding worker data to the sample."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

DATA = Path(__file__).resolve().parents[1] / 'results/sprint4/official'


def audit(path):
    intake = json.loads((DATA / 'intake.json').read_text(encoding='utf-8'))
    if hashlib.sha256(path.read_bytes()).hexdigest() != intake['archive_sha256']:
        raise ValueError('Archive hash differs from intake')
    base = intake['selected_csv'].removesuffix('raw.csv')
    with ZipFile(path) as archive:
        def read(name):
            return archive.read(base + name)

        def records(name):
            return list(csv.DictReader(io.StringIO(read(name).decode('utf-8-sig'))))

        for source in (DATA / 'source').rglob('*'):
            if source.is_file() and read(source.relative_to(DATA / 'source').as_posix()) != source.read_bytes():
                raise ValueError(f'Archived input differs: {source.name}')
        raw = records('raw.csv')
        lookup = {row['run_id']: row for row in raw}
        if len(raw) != len(lookup):
            raise ValueError('Duplicate root run ID')
        checked = set()
        sessions = {(row['scenario_id'], int(row['repetition_index'])) for row in raw}
        workers = 0
        for scenario, rep in sorted(sessions):
            folder = f'{scenario}/rep-{rep:03d}/'
            manifest = json.loads(read(folder + 'repetition.json'))
            for worker in manifest['workers']:
                client = worker['client_id']
                prefix = folder + client + '/'
                if json.loads(read(prefix + 'worker-result.json')) != worker:
                    raise ValueError(f'Worker manifest mismatch: {prefix}')
                workers += 1
                rows = records(prefix + 'client-transfers.csv')
                if [row['direction'] for row in rows] != ['upload', 'download']:
                    raise ValueError(f'Incomplete worker: {prefix}')
                for row in rows:
                    uid = row['run_id']
                    ref = lookup[uid]
                    if (uid in checked or ref['scenario_id'] != scenario or
                            int(ref['repetition_index']) != rep or ref['client_id'] != client or
                            set(row) != set(list(ref)[:16]) or any(ref[k] != v for k, v in row.items())):
                        raise ValueError(f'Worker CSV mismatch: {uid}')
                    checked.add(uid)
        if checked != lookup.keys():
            raise ValueError('Incomplete run ID coverage')
        print(f"ZIP SHA-256 {intake['archive_sha256']}")
        print(f'{len(sessions)} sessions, {workers} worker JSON/CSV pairs, {len(checked)} unique runs MATCH')
        print('Statistical input: experiment root raw.csv only')


if __name__ == '__main__':
    audit(Path(sys.argv[1]))
