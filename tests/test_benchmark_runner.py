"""Production TCP smoke tests and benchmark validation regressions."""
import csv
import json
import logging
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4
from datetime import datetime, timezone

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
from run_benchmark import run_benchmark, validate_row, summarize, main, verify_commits, validate_acceptance_config
from client.client import FileClient
from server.server import FileServer
from server.config import ServerConfig
from common.environment import collect_host
from unittest.mock import Mock, patch


@pytest.fixture
def setup(tmp_path):
    files = tmp_path / 'files'
    files.mkdir()
    (files / 'small.bin').write_bytes(bytes(range(256)) * 2048)
    server = FileServer(ServerConfig(host='127.0.0.1', port=0,
        storage_dir=tmp_path / 'storage', log_file=tmp_path / 'server.log'), logging.getLogger('benchmark-test'))
    server.start()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield dict(host='127.0.0.1', port=server.address[1], files_dir=files,
               results_dir=tmp_path / 'results', network_type='loopback', timeout=5)
    server.close()
    thread.join(5)
    assert not thread.is_alive()


def read_rows(root):
    with (root / 'raw.csv').open(newline='') as stream:
        return list(csv.DictReader(stream))


def test_matrix_real_server(setup):
    code, root = run_benchmark(**setup, repeats=1, download=True)
    rows = read_rows(root)
    assert code == 0
    assert len(rows) == (1 + 5 + 10) * 3 * 2
    assert len({r['run_id'] for r in rows}) == len(rows)
    assert {r['chunk_size_bytes'] for r in rows} == {'16384', '65536', '262144'}
    assert all(r['status'] == 'SUCCESS' and r['checksum_match'] == 'true' for r in rows)
    assert all(r['transferred_bytes'] == r['source_size_bytes'] for r in rows)
    assert len(list(root.glob('*/rep-*/environment.json'))) == 9


def test_five_independent_repetitions(setup):
    code, root = run_benchmark(**setup, repeats=5, num_clients=[1], chunk_sizes=[16384])
    rows = read_rows(root)
    assert code == 0
    assert len(rows) == 5
    assert len({r['session_id'] for r in rows}) == 5
    assert {r['repetition_index'] for r in rows} == {'1', '2', '3', '4', '5'}
    _, second = run_benchmark(**setup, repeats=1, num_clients=[1], chunk_sizes=[16384])
    assert root != second and len(read_rows(root)) == 5


@pytest.mark.parametrize('options', [dict(chunk_sizes=[12]), dict(num_clients=[2]),
    dict(repeats=0), dict(network_type='Wi-Fi'), dict(timeout=float('nan'))])
def test_invalid_configuration(setup, options):
    with pytest.raises(ValueError):
        run_benchmark(**(setup | options))


def test_metadata_mismatch(setup, tmp_path):
    metadata = tmp_path / 'server.json'
    metadata.write_text(json.dumps(dict(role='server', ip='127.0.0.2', network_type='loopback', chunk_size_bytes=65536)))
    with pytest.raises(ValueError, match='IP'):
        run_benchmark(**setup, server_metadata=metadata)


def test_one_worker_fails(setup):
    class BrokenClient(FileClient):
        def connect(self, host, port):
            if self.client_id == 'client-02':
                raise OSError('injected connection failure')
            return super().connect(host, port)
    code, root = run_benchmark(**setup, num_clients=[5], chunk_sizes=[65536], repeats=1,
                               download=True, client_factory=BrokenClient)
    rows = read_rows(root)
    assert code == 1 and len(rows) == 10
    failed = [r for r in rows if r['status'] == 'FAILED']
    assert len(failed) == 2
    assert all(r['transferred_bytes'] == '' and r['throughput_mbps'] == '' for r in failed)
    summary = json.loads((root / 'summary.json').read_text())
    assert sum(c['failures'] for c in summary['configurations']) == 2
    assert sum(c['completed_transfers'] for c in summary['configurations']) == 8


@pytest.mark.parametrize('change', [dict(throughput_mbps=float('nan')), dict(transfer_time_s=float('inf')),
    dict(file_size_bytes=42), dict(checksum_match=False), dict(run_id='bad'), dict(num_clients=10)])
def test_corrupt_result_cannot_pass(setup, change):
    class CorruptClient(FileClient):
        def upload(self, path):
            super().upload(path)
            self.last_result.update(change)
    code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1,
                               client_factory=CorruptClient)
    assert code == 1
    assert read_rows(root)[0]['validation_error']
    config = json.loads((root / 'summary.json').read_text())['configurations'][0]
    assert config['completed_transfers'] == 0 and config['failures'] == 1


def test_missing_row_cannot_pass(setup):
    class MissingClient(FileClient):
        def upload(self, path):
            self.last_result = None
    code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1, client_factory=MissingClient)
    assert code == 1
    assert read_rows(root)[0]['status'] == 'FAILED'


def test_duplicate_uuid_cannot_pass(setup):
    duplicate = str(uuid4())
    class DuplicateClient(FileClient):
        def upload(self, path):
            super().upload(path)
            self.last_result['run_id'] = duplicate
    code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=2, client_factory=DuplicateClient)
    assert code == 1
    assert 'Duplicate' in read_rows(root)[1]['validation_error']


def test_barrier_wait_excluded_from_transfer_time(setup):
    class SlowSetup(FileClient):
        def connect(self, host, port):
            if self.client_id == 'client-02':
                time.sleep(0.5)
            return super().connect(host, port)
    code, root = run_benchmark(**setup, num_clients=[5], chunk_sizes=[65536], repeats=1, client_factory=SlowSetup)
    assert code == 0
    summary = json.loads((root / 'summary.json').read_text())
    assert summary['total_wall_clock_s'] >= 0.5
    assert all(float(r['transfer_time_s']) < 0.5 for r in read_rows(root))


def test_cli_failure_code(setup):
    assert main(['--host', '127.0.0.1', '--port', '1', '--network-type', 'loopback',
        '--num-clients', '1', '--chunk-size', '16384', '--repeats', '1', '--timeout', '0.1',
        '--files-dir', str(setup['files_dir']), '--results-dir', str(setup['results_dir'])]) == 1


def test_lan_requires_real_server_metadata(setup):
    with pytest.raises(ValueError, match='server-metadata'):
        run_benchmark(**(setup | dict(host='192.0.2.1', network_type='Wi-Fi')))


def test_summary_counts_failures_and_uses_sample_std():
    base = dict(num_clients=1, chunk_size_bytes=16384, source_size_bytes=100,
                direction='upload', validation_error='')
    rows = [base | dict(status='SUCCESS', throughput_mbps=rate) for rate in (10, 20)]
    rows.append(base | dict(status='FAILED', throughput_mbps=None))
    result = summarize(rows)[0]
    assert result['attempted_transfers'] == 3
    assert result['completed_transfers'] == 2 and result['failures'] == 1
    assert result['error_rate'] == pytest.approx(1 / 3)
    assert result['mean_mbps'] == result['median_mbps'] == 15
    assert result['std_mbps'] == pytest.approx(50 ** 0.5)


def test_zip_does_not_inherit_parent_revision(tmp_path):
    from common import environment
    (tmp_path / '.git').mkdir()
    root = tmp_path / 'unpacked'
    root.mkdir()
    with patch.object(environment, 'ROOT', root), patch('subprocess.check_output') as git:
        assert environment._git_state() == (None, None)
        git.assert_not_called()


def test_archive_smoke_never_claims_a_verified_revision(setup):
    with patch('common.environment._git_state', return_value=(None, None)):
        code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1)
    summary = json.loads((root / 'summary.json').read_text())
    assert code == 0 and summary['commit_check'] == 'UNVERIFIED'
    assert summary['acceptance_status'] == 'NOT_APPLICABLE'
    with pytest.raises(ValueError, match='Client metadata'):
        verify_commits({'commit_sha': None}, {'commit_sha': None}, required=True)


@pytest.mark.parametrize('server_chunk', [16384, 65536, 262144])
def test_production_server_chunks_and_metadata(tmp_path, server_chunk, monkeypatch):
    # Only Git is simulated. Both endpoints use the same test-only revision.
    # The sockets, transfers, metadata and commit checks are real.
    monkeypatch.setattr('common.environment._git_state', lambda: ('a1' * 20, False))
    files = tmp_path / 'files'
    files.mkdir()
    # Deliberately nonaligned with all three chunks.
    (files / 'odd.bin').write_bytes(bytes(range(256)) * 1024 + b'odd')
    server = FileServer(ServerConfig(host='127.0.0.1', port=0, chunk_size=server_chunk,
        storage_dir=tmp_path / 'storage', log_file=tmp_path / 'server.log'), logging.getLogger('chunk-integration'))
    server.start()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    metadata = tmp_path / 'server.json'
    metadata.write_text(json.dumps(collect_host('server', '127.0.0.1', 'loopback', server_chunk)))
    try:
        code, root = run_benchmark('127.0.0.1', port=server.address[1], num_clients=[1, 5, 10],
            files_dir=files, results_dir=tmp_path / 'results', repeats=1, download=True,
            server_metadata=metadata, network_type='loopback', timeout=10)
        rows = read_rows(root)
        assert code == 0 and len(rows) == 96
        assert json.loads((root / 'summary.json').read_text())['commit_check'] == 'MATCH'
        assert all(r['checksum_match'] == 'true' for r in rows)
        for path in root.glob('*/rep-*/environment.json'):
            env = json.loads(path.read_text())
            assert env['server']['chunk_size_bytes'] == server_chunk
            assert env['client']['chunk_size_bytes'] == env['chunk_size_bytes']
            assert env['client']['ip'] == '127.0.0.1'
    finally:
        server.close()
        thread.join(5)
        assert not thread.is_alive()


def test_noninteger_source_size_rejected(setup):
    class FractionalSize(FileClient):
        def upload(self, path):
            super().upload(path)
            self.last_result['file_size_bytes'] += 0.5
    code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1, client_factory=FractionalSize)
    assert code == 1
    assert read_rows(root)[0]['validation_error']


@pytest.mark.parametrize('change', [dict(num_clients=10), dict(chunk_size_bytes=16384), dict(direction='bogus')])
def test_invalid_rows_count_against_planned_configuration(setup, change):
    class CorruptConfig(FileClient):
        def upload(self, path):
            super().upload(path)
            self.last_result.update(change)
    code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1, client_factory=CorruptConfig)
    assert code == 1
    # Raw evidence is untouched; summary errors belong to the attempted configuration.
    raw = read_rows(root)[0]
    assert all(raw[k] == str(v) for k, v in change.items())
    config = json.loads((root / 'summary.json').read_text())['configurations'][0]
    assert (config['num_clients'], config['chunk_size_bytes'], config['direction']) == (1, 65536, 'upload')
    assert config['failures'] == config['attempted_transfers'] == 1
    assert config['error_rate'] == 1 and config['mean_mbps'] is None


@pytest.mark.parametrize('field', ['status', 'run_id'])
def test_missing_required_measurement_field_is_failure(setup, field):
    class MissingField(FileClient):
        def upload(self, path):
            super().upload(path)
            self.last_result.pop(field)
    code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1, client_factory=MissingField)
    assert code == 1
    assert read_rows(root)[0]['validation_error']


def test_sprint1_and_sprint2_data_untouched(setup, tmp_path):
    sentinels = [tmp_path / 'results' / 'raw' / 'baseline.csv', tmp_path / 'results' / 'sprint2' / 'all-transfers.csv']
    for path in sentinels:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'RETAIN HISTORICAL DATA\r\n')
    code, _ = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1)
    assert code == 0
    assert all(path.read_bytes() == b'RETAIN HISTORICAL DATA\r\n' for path in sentinels)


def test_s301_rejects_variable_server_chunk_on_lan(setup, tmp_path):
    metadata = tmp_path / 'lan-server.json'
    metadata.write_text(json.dumps(dict(role='server', ip='192.0.2.1', network_type='Ethernet',
        chunk_size_bytes=16384, os='Windows', python_version='3.11.9', cpu='test fixture',
        commit_sha='fixture', ram_bytes=1024, logical_cpu_count=1)))
    with pytest.raises(ValueError, match='fixed Server'):
        run_benchmark(**(setup | dict(host='192.0.2.1', network_type='Wi-Fi', server_metadata=metadata)))


@pytest.mark.parametrize('server_sha', ['0' * 40, None, 'unknown', '446a32c', True])
def test_server_commit_mismatch_or_missing_refused_before_connection(setup, tmp_path, server_sha, monkeypatch):
    monkeypatch.setattr('common.environment._git_state', lambda: ('a1' * 20, False))
    metadata = collect_host('server', '127.0.0.1', 'loopback', 65536)
    metadata['commit_sha'] = server_sha
    path = tmp_path / 'server-commit.json'
    path.write_text(json.dumps(metadata))
    factory = Mock()
    with pytest.raises(ValueError, match='commit SHA'):
        run_benchmark(**setup, server_metadata=path, client_factory=factory)
    factory.assert_not_called()
    assert not setup['results_dir'].exists()


def test_missing_client_commit_refused(setup, tmp_path):
    metadata = collect_host('server', '127.0.0.1', 'loopback', 65536)
    path = tmp_path / 'server-commit.json'
    path.write_text(json.dumps(metadata))
    client = collect_host('client', '127.0.0.1', 'loopback', 65536)
    client['commit_sha'] = None
    with patch('run_benchmark.collect_host', return_value=client):
        with pytest.raises(ValueError, match='Client metadata'):
            run_benchmark(**setup, server_metadata=path)


def test_full_matching_commits_are_case_insensitive():
    sha = 'a123456789' * 4
    assert verify_commits({'commit_sha': sha}, {'commit_sha': sha.upper()}, required=True) == 'MATCH'
    with pytest.raises(ValueError, match='Server metadata'):
        verify_commits({'commit_sha': sha}, None, required=True)


def test_smoke_pass_is_not_acceptance_pass(setup):
    code, root = run_benchmark(**setup, num_clients=[1], chunk_sizes=[65536], repeats=1, download=True)
    assert code == 0 and root.parent.name == 'smoke'
    summary = json.loads((root / 'summary.json').read_text())
    experiment = json.loads((root / 'experiment.json').read_text())
    assert summary['status'] == 'PASS'
    assert summary['acceptance_status'] == 'NOT_APPLICABLE'
    assert summary['result_classification'] == 'smoke_only'
    assert summary['run_mode'] == experiment['run_mode'] == 'smoke'
    assert all(r['run_mode'] == 'smoke' for r in read_rows(root))


@pytest.fixture
def acceptance_config():
    return dict(mode='benchmark', loopback=False, network_type='Wi-Fi',
        server=dict(network_type='Ethernet', chunk_size_bytes=65536, working_tree_dirty=False, python_version='3.11.9'),
        client=dict(working_tree_dirty=False, python_version='3.11.9'),
        num_clients=[1, 5, 10], chunk_sizes=[16384, 65536, 262144],
        sizes={'one.bin': 1_000_000, 'ten.bin': 10_000_000, 'fifty.bin': 50_000_000}, repeats=5, download=True)


def test_acceptance_preflight_allows_complete_contract(acceptance_config):
    validate_acceptance_config(**acceptance_config)


@pytest.mark.parametrize('change', [dict(repeats=1), dict(download=False), dict(num_clients=[1]),
    dict(chunk_sizes=[65536]), dict(loopback=True), dict(network_type='Ethernet'),
    dict(sizes={'a.bin': 1048576, 'b.bin': 10485760, 'c.bin': 52428800}),
    dict(client=dict(working_tree_dirty=True, python_version='3.11.9')),
    dict(client=dict(working_tree_dirty=False, python_version='3.12.0')),
    dict(server=dict(network_type='Wi-Fi', chunk_size_bytes=65536)),
    dict(server=dict(network_type='Ethernet', chunk_size_bytes=16384)),
    dict(server=dict(network_type='Ethernet', chunk_size_bytes=65536, working_tree_dirty=None, python_version='3.11.9'))])
def test_incomplete_smoke_cannot_be_acceptance(acceptance_config, change):
    with pytest.raises(ValueError):
        validate_acceptance_config(**(acceptance_config | change))


def test_benchmark_mode_rejected_before_connect_on_smoke_inputs(setup):
    factory = Mock()
    with pytest.raises(ValueError):
        run_benchmark(**setup, mode='benchmark', num_clients=[1], chunk_sizes=[65536], repeats=1, client_factory=factory)
    factory.assert_not_called()
    assert not setup['results_dir'].exists()
