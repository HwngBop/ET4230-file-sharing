"""Evidence integrity and failure accounting for the offline analysis pipeline."""
import csv
import importlib.util
import json
from pathlib import Path
import shutil
import statistics
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('analysis', ROOT / 'scripts/analyze_benchmark.py')
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)
SOURCE = ROOT / 'results/sprint4/official/source'


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.source = Path(self.temp.name) / 'source'
        shutil.copytree(SOURCE, self.source)

    def mutate(self, change):
        p = self.source / 'raw.csv'
        with p.open(newline='') as f:
            rows = list(csv.DictReader(f))
        change(rows)
        with p.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=rows[0]); w.writeheader(); w.writerows(rows)

    def test_official_counts_summary_and_single_raw_selection(self):
        # A duplicate descendant raw must have no effect on the root-only analysis.
        shutil.copy(self.source / 'raw.csv', self.source / 'c1-b16384-test_10MB.bin/rep-001/raw.csv')
        _, rows, groups, reps, aggregate, checks, _ = analysis.analyze(self.source)
        self.assertEqual((len(rows), len(groups), len(reps), len(aggregate)), (1440, 54, 405, 27))
        self.assertTrue(all(r['match'] for r in checks))
        r = next(r for r in reps if r['direction'] == 'combined')
        self.assertAlmostEqual(r['batch_goodput_mbps'], 8*r['verified_bytes']/1e6/r['makespan_s'])

    def test_rejects_duplicate_missing_nonfinite_wrong_size_checksum_and_mode(self):
        original = (self.source / 'raw.csv').read_bytes()
        mutations = [lambda rs: rs.append(dict(rs[0])), lambda rs: rs.pop(),
                     lambda rs: rs[0].update(transfer_time_s='nan'),
                     lambda rs: rs[0].update(throughput_mbps='inf'),
                     lambda rs: rs[0].update(transferred_bytes='1'),
                     lambda rs: rs[0].update(checksum_match='false'),
                     lambda rs: rs[0].update(run_mode='smoke'),
                     lambda rs: rs[0].update(run_id='invalid'),
                     lambda rs: rs[0].update(file_name='wrong.bin')]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                (self.source / 'raw.csv').write_bytes(original)
                self.mutate(mutation)
                with self.assertRaises(ValueError): analysis.analyze(self.source)

    def test_rejects_summary_and_metadata_mismatch(self):
        p = self.source / 'summary.json'; obj = json.loads(p.read_text())
        obj['configurations'][0]['mean_mbps'] += 1
        p.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, 'Summary mismatch'): analysis.analyze(self.source)
        shutil.copy(SOURCE / 'summary.json', p)
        p = self.source / 'experiment.json'; obj = json.loads(p.read_text())
        obj['server']['commit_sha'] = '0'*40; p.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, 'commit mismatch'): analysis.analyze(self.source)

    def test_inconsistent_acceptance_mode_and_worker(self):
        summary = self.source / 'summary.json'
        rep = self.source / 'c1-b16384-test_10MB.bin/rep-001/repetition.json'
        for path, message, mutate in [
            (summary, 'acceptance mismatch', lambda d: d.update(acceptance_status='FAIL')),
            (summary, 'mode mismatch', lambda d: d.update(run_mode='smoke')),
            (rep, 'Worker status mismatch', lambda d: d['workers'][0].update(status='FAIL', errors=['TIMEOUT'])),
            (summary, 'Summary repetition mismatch', lambda d: d['repetitions'][0].update(status='FAIL')),
        ]:
            with self.subTest(message=message):
                original = path.read_bytes()
                data = json.loads(original)
                mutate(data)
                path.write_text(json.dumps(data))
                try:
                    with self.assertRaisesRegex(ValueError, message):
                        analysis.analyze(self.source)
                finally:
                    path.write_bytes(original)

    def test_failed_is_counted_and_excluded_from_success_mean(self):
        self.mutate(lambda rs: rs[0].update(status='FAILED', checksum_match='false', throughput_mbps='',
                                          error_message='TIMEOUT', transferred_bytes='0', file_size_bytes='0'))
        p = self.source / 'summary.json'; obj = json.loads(p.read_text())
        with (self.source / 'raw.csv').open() as f: rows = list(csv.DictReader(f))
        rates = [float(r['throughput_mbps']) for r in rows if r['scenario_id']=='c1-b16384-test_10MB.bin'
                 and r['direction']=='upload' and r['status']=='SUCCESS']
        record = obj['configurations'][0]
        record.update(completed_transfers=4, failures=1, error_rate=.2, mean_mbps=statistics.mean(rates),
                      median_mbps=statistics.median(rates), std_mbps=statistics.stdev(rates))
        obj.update(status='FAIL', acceptance_status='FAIL')
        rep = obj['repetitions'][0]
        rep['status'] = 'FAIL'
        rep['workers'][0].update(status='FAIL', errors=['TIMEOUT'])
        p.write_text(json.dumps(obj))
        p=self.source/'c1-b16384-test_10MB.bin/rep-001/repetition.json'
        p.write_text(json.dumps(rep))
        groups=analysis.analyze(self.source)[2]
        item=next(r for r in groups if r['num_clients']==1 and r['chunk_size_bytes']==16384
                  and r['source_size_bytes']==10000000 and r['direction']=='upload')
        self.assertEqual((item['attempted_transfers'],item['completed_transfers'],item['failures']), (5,4,1))
        self.assertEqual(item['error_rate'], .2)
        self.assertEqual(analysis.stats([4])['std_mbps'], None)

    def test_setup_failure_and_skipped_download_have_no_duration(self):
        reasons = ['Connection refused', 'Skipped: upload did not succeed']

        def fail_pair(rows):
            for row, reason in zip(rows, reasons):
                row.update(status='FAILED', transfer_time_s='', throughput_mbps='', checksum_match='',
                           transferred_bytes='', file_size_bytes='', error_message=reason)
        self.mutate(fail_pair)
        path = self.source / 'summary.json'
        summary = json.loads(path.read_text())
        summary.update(status='FAIL', acceptance_status='FAIL')
        rep = summary['repetitions'][0]
        rep['status'] = 'FAIL'
        rep['workers'][0].update(status='FAIL', errors=reasons)
        (self.source / rep['scenario_id'] / 'rep-001/repetition.json').write_text(json.dumps(rep))
        with (self.source / 'raw.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        for record in summary['configurations']:
            if (record['num_clients'], record['chunk_size_bytes'], record['source_size_bytes']) != (1, 16384, 10000000):
                continue
            rates = [float(r['throughput_mbps']) for r in rows if r['scenario_id'] == rep['scenario_id']
                     and r['direction'] == record['direction'] and r['status'] == 'SUCCESS']
            record.update(completed_transfers=4, failures=1, error_rate=.2, mean_mbps=statistics.mean(rates),
                          median_mbps=statistics.median(rates), std_mbps=statistics.stdev(rates))
        path.write_text(json.dumps(summary))
        _, _, groups, reps, *_ = analysis.analyze(self.source)
        self.assertEqual(sum(g['error_rate'] == .2 for g in groups), 2)
        self.assertTrue(all(r['verified_bytes'] == 0 for r in reps if r['session_id'] == rep['session_id']))
        for invalid in ('-1', 'nan', 'inf'):
            with self.subTest(invalid=invalid):
                self.mutate(lambda rs: rs[0].update(transfer_time_s=invalid))
                with self.assertRaises(ValueError):
                    analysis.analyze(self.source)

    def test_sparse_repetitions_render_without_inventing_values(self):
        self.assertEqual(analysis.plot_summary([None] * 5), (None, None, 0))
        self.assertEqual(analysis.plot_summary([None, 12]), (12, None, 1))
        self.assertEqual(analysis.format_stat(None), 'NA')
        self.assertEqual(analysis.format_stat(12), '12.000')
        _, _, configs, reps, agg, *_ = analysis.analyze(self.source)
        for r in reps:
            if r['num_clients'] == 1 and (r['direction'] == 'upload' or
                                          (r['direction'] == 'download' and r['repetition_index'] > 1)):
                r['mean_mbps'] = None
        output = Path(self.temp.name)
        analysis.plots(output, configs, reps, agg)
        self.assertEqual(len(list(output.glob('*.png'))), 6)
