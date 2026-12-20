"""Repeatable application-throughput benchmark; no Sprint 2 READY gate."""
import argparse
import csv
import ipaddress
import json
import math
import os
import re
from pathlib import Path
import shutil
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from client.client import FileClient, sha256_file
from common.csv_logger import CONCURRENT_FIELDS
from common.environment import collect_host, read_host, METHOD

CHUNKS = (16384, 65536, 262144)
RAW_FIELDS = CONCURRENT_FIELDS + ['experiment_id', 'scenario_id', 'repetition_index',
    'commit', 'source_size_bytes', 'transferred_bytes', 'validation_error', 'run_mode']


def write_json(path, document):
    Path(path).write_text(json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def write_csv(path, rows, fields):
    with Path(path).open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: (str(v).lower() if type(v) is bool else v) for k, v in row.items()} for row in rows)


def validate_row(row, *, size, chunk, clients, client_id, session_id, environment_id, direction, filename):
    errors = []
    try:
        UUID(row['run_id'])
        if datetime.fromisoformat(row['timestamp']).utcoffset() is None:
            raise ValueError('timezone missing')
    except (KeyError, TypeError, ValueError, AttributeError):
        errors.append('Invalid run UUID/timestamp')
    expected = dict(chunk_size_bytes=chunk, num_clients=clients, client_id=client_id,
                    session_id=session_id, environment_id=environment_id,
                    direction=direction, file_name=filename)
    if any(str(row.get(k)) != str(v) for k, v in expected.items()):
        errors.append('Configuration/identity mismatch')
    if row.get('status') == 'SUCCESS':
        try:
            elapsed, rate = float(row['transfer_time_s']), float(row['throughput_mbps'])
            valid = (str(row['file_size_bytes']) == str(size) and elapsed > 0
                     and math.isfinite(elapsed) and math.isfinite(rate)
                     and math.isclose(rate, size * 8 / (elapsed * 1e6), rel_tol=1e-12, abs_tol=1e-12))
        except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError):
            valid = False
        if str(row.get('checksum_match')).lower() != 'true' or not valid:
            errors.append('Invalid successful size/checksum/throughput')
    elif row.get('status') == 'FAILED':
        if row.get('throughput_mbps') not in (None, '') or not row.get('error_message'):
            errors.append('Invalid failed measurement')
    else:
        errors.append('Invalid status')
    return '; '.join(errors)


def summarize(rows, planned_keys=None):
    if planned_keys is None:
        planned_keys = [(r['num_clients'], r['chunk_size_bytes'], r['source_size_bytes'], r['direction'])
                        for r in rows]
    if len(planned_keys) != len(rows):
        raise ValueError('Summary requires one planned configuration per attempt')
    groups = {}
    for row, key in zip(rows, planned_keys):
        groups.setdefault(key, []).append(row)
    output = []
    for key, values in groups.items():
        rates = [float(r['throughput_mbps']) for r in values
                 if r.get('status') == 'SUCCESS' and not r['validation_error']]
        failures = len(values) - len(rates)
        output.append(dict(zip(('num_clients', 'chunk_size_bytes', 'source_size_bytes', 'direction'), key),
            attempted_transfers=len(values), completed_transfers=len(rates), failures=failures,
            error_rate=failures / len(values), mean_mbps=statistics.mean(rates) if rates else None,
            median_mbps=statistics.median(rates) if rates else None,
            std_mbps=statistics.stdev(rates) if len(rates) > 1 else None))
    return output



def verify_commits(client, server, required):
    """Compare full revisions declared by independently collected host metadata."""
    if server is None and not required:
        return 'UNVERIFIED'
    revisions = []
    for role, host in (('Client', client), ('Server', server or {})):
        value = host.get('commit_sha')
        if not isinstance(value, str) or re.fullmatch(r'[0-9a-fA-F]{40}', value) is None:
            raise ValueError(f'{role} metadata must contain a full 40-character commit SHA')
        revisions.append(value.lower())
    if revisions[0] != revisions[1]:
        raise ValueError(f'Client/Server commit SHA mismatch: {revisions[0]} != {revisions[1]}')
    return 'MATCH'


def validate_acceptance_config(*, mode, loopback, network_type, server, client,
                               num_clients, chunk_sizes, sizes, repeats, download):
    if mode not in ('smoke', 'benchmark'):
        raise ValueError('mode must be smoke or benchmark')
    if mode == 'smoke':
        return
    if loopback or network_type != 'Wi-Fi' or not server or server.get('network_type') != 'Ethernet':
        raise ValueError('Acceptance benchmark requires a LAN Wi-Fi Client and Ethernet Server')
    if server.get('chunk_size_bytes') != 65536:
        raise ValueError('Acceptance benchmark requires Server chunk 65536')
    if set(num_clients) != {1, 5, 10} or set(chunk_sizes) != set(CHUNKS):
        raise ValueError('Acceptance benchmark requires clients 1/5/10 and chunks 16384/65536/262144')
    if sorted(sizes.values()) != [1_000_000, 10_000_000, 50_000_000]:
        raise ValueError('Acceptance benchmark requires exactly the decimal 1/10/50 MB fixtures')
    if repeats < 5 or not download:
        raise ValueError('Acceptance benchmark requires at least 5 repetitions and --download')
    for role, host in (('Client', client), ('Server', server)):
        if host.get('working_tree_dirty') is not False:
            raise ValueError(f'Acceptance benchmark requires a verified clean {role} working tree')
        if not str(host.get('python_version', '')).startswith('3.11.'):
            raise ValueError(f'Acceptance benchmark requires Python 3.11 on {role}')


def run_benchmark(host, port=5000, num_clients=(1, 5, 10), chunk_sizes=CHUNKS,
                  files_dir=ROOT / 'client_data/uploads', results_dir=ROOT / 'results/sprint3',
                  repeats=5, server_metadata=None, network_type='unknown', download=False,
                  timeout=60.0, client_factory=FileClient, mode='smoke'):
    if mode not in ('smoke', 'benchmark'):
        raise ValueError('mode must be smoke or benchmark')
    address = ipaddress.IPv4Address(host)
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('Invalid port')
    if not num_clients or any(type(n) is not int or n not in (1, 5, 10) for n in num_clients):
        raise ValueError('num_clients must be 1, 5 or 10')
    if not chunk_sizes or any(type(c) is not int or c not in CHUNKS for c in chunk_sizes):
        raise ValueError('chunk size must be 16384, 65536 or 262144')
    if len(set(num_clients)) != len(num_clients) or len(set(chunk_sizes)) != len(chunk_sizes):
        raise ValueError('Duplicate configuration')
    if type(repeats) is not int or repeats < 1:
        raise ValueError('repeats must be positive (official benchmark: at least 5)')
    if not math.isfinite(timeout) or not 0 < timeout <= 86400:
        raise ValueError('Invalid timeout')
    if network_type not in ('loopback', 'Wi-Fi', 'Ethernet'):
        raise ValueError('Specify the actual client network: loopback, Wi-Fi or Ethernet')
    if address.is_unspecified or address.is_multicast or address.is_loopback != (network_type == 'loopback'):
        raise ValueError('Host and network type disagree')
    server = read_host(server_metadata, 'server') if server_metadata else None
    if server:
        if server.get('ip') != host:
            raise ValueError('Server metadata IP must match --host exactly')
        if server.get('network_type') not in ('loopback', 'Wi-Fi', 'Ethernet'):
            raise ValueError('Server metadata must declare actual network type')
        if (server['network_type'] == 'loopback') != address.is_loopback:
            raise ValueError('Server network type disagrees with host')
        if type(server.get('chunk_size_bytes')) is not int or not 1 <= server['chunk_size_bytes'] <= 1048576:
            raise ValueError('Server metadata must record its configured chunk size')
        if not address.is_loopback:
            if server['chunk_size_bytes'] != 65536:
                raise ValueError('S3-01 LAN benchmark requires fixed Server chunk_size_bytes=65536')
            required = ('os', 'python_version', 'cpu', 'commit_sha', 'ram_bytes', 'logical_cpu_count')
            if any(server.get(key) in (None, '', 'unknown') for key in required):
                raise ValueError('LAN server metadata lacks OS/Python/hardware/commit')
    elif not address.is_loopback:
        raise ValueError('LAN benchmarks require --server-metadata')
    files = sorted(Path(files_dir).glob('*.bin'))
    if not files or any(not p.is_file() or p.stat().st_size < 1 for p in files):
        raise ValueError('files-dir must contain nonempty .bin fixtures')
    sizes = {p.name: p.stat().st_size for p in files}
    client_host = collect_host('client', network_type=network_type)
    commit_check = verify_commits(client_host, server, required=not address.is_loopback or mode == 'benchmark')
    validate_acceptance_config(mode=mode, loopback=address.is_loopback, network_type=network_type,
        server=server, client=client_host, num_clients=num_clients, chunk_sizes=chunk_sizes,
        sizes=sizes, repeats=repeats, download=download)
    fixture_sha256 = {p.name: sha256_file(p) for p in files}
    experiment = str(uuid4())
    root = Path(results_dir) / mode / experiment
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / 'experiment.json', dict(experiment_id=experiment, client=client_host,
        server=server, host=host, port=port, repeats=repeats, chunk_sizes=list(chunk_sizes),
        num_clients=list(num_clients), files=sizes, fixture_sha256=fixture_sha256, timing_method=METHOD,
        server_metadata_complete=bool(server_metadata),
        run_mode=mode, commit_check=commit_check,
        timing_method_detail='Start barrier before requests; no READY gate',
        scope='loopback smoke only' if address.is_loopback else 'LAN',
        server_chunk_policy='S3-01: LAN Server fixed at 65536; vary Client buffers only. Other Server chunks are loopback correctness tests.',
        contract_reference='CN21-19 V1; owner decision recorded in PR13 review on 2026-12-05',
        ordering='clients, chunk, filename, repetition; workers upload then optional download',
        storage_policy='Unique remote names retained; no automatic server deletion'))
    experiment_started = time.perf_counter()
    all_rows, repetitions, seen, planned_keys = [], [], set(), []
    for count in num_clients:
        for chunk in chunk_sizes:
            for source in files:
                scenario = f'c{count}-b{chunk}-{source.name}'
                for repetition in range(1, repeats + 1):
                    session, environment_id = str(uuid4()), str(uuid4())
                    directory = root / scenario / f'rep-{repetition:03d}'
                    directory.mkdir(parents=True)
                    if source.stat().st_size != sizes[source.name] or sha256_file(source) != fixture_sha256[source.name]:
                        raise ValueError('Fixture changed during experiment')
                    barrier = threading.Barrier(count)
                    environment = dict(environment_id=environment_id, experiment_id=experiment,
                        scenario_id=scenario, repetition_index=repetition, session_id=session,
                        run_mode=mode, commit_check=commit_check,
                        client=dict(client_host, chunk_size_bytes=chunk), server=server, host=host, port=port,
                        chunk_size_bytes=chunk, num_clients=count, network_type=network_type)
                    def worker(index):
                        client_id = f'client-{index:02d}'
                        folder = directory / client_id
                        name = f's3_{session}_{client_id}_{source.name}'
                        target = folder / name
                        rows, errors = [], []
                        client = None
                        setup_error = None
                        local_ip = None
                        try:
                            folder.mkdir()
                            try:
                                os.link(source, target)
                            except OSError:
                                shutil.copyfile(source, target)
                            client = client_factory(csv_path=folder / 'client-transfers.csv',
                                csv_fields=CONCURRENT_FIELDS, environment_id=environment_id,
                                chunk_size=chunk, num_clients=count, client_id=client_id,
                                session_id=session, auto_environment=False, socket_timeout=timeout,
                                download_dir=folder / 'downloads')
                            client.connect(host, port)
                            local_ip = client.sock.getsockname()[0]
                            if mode == 'benchmark' and local_ip == host:
                                raise ValueError('Acceptance benchmark requires different Client and Server hosts')
                        except Exception as exc:
                            setup_error = str(exc) or type(exc).__name__
                        try:
                            barrier.wait(timeout)
                        except threading.BrokenBarrierError:
                            setup_error = setup_error or 'Start barrier timed out'
                        uploaded = False
                        try:
                            for direction in (('upload', 'download') if download else ('upload',)):
                                error = setup_error
                                if direction == 'download' and not uploaded:
                                    error = error or 'Skipped: upload did not succeed'
                                if not error:
                                    client.last_result = None
                                    try:
                                        if direction == 'upload':
                                            client.upload(str(target))
                                        else:
                                            client.download(name)
                                    except Exception as exc:
                                        error = str(exc) or type(exc).__name__
                                row = dict(client.last_result) if client and isinstance(client.last_result, dict) and client.last_result and not setup_error and not (direction == 'download' and not uploaded) else {}
                                if not row:
                                    # An attempted/skipped operation, not a fabricated measurement.
                                    row = dict.fromkeys(CONCURRENT_FIELDS)
                                    row.update(run_id=str(uuid4()), timestamp=datetime.now(timezone.utc).isoformat(),
                                        direction=direction, file_name=name, chunk_size_bytes=chunk,
                                        num_clients=count, client_id=client_id, session_id=session,
                                        environment_id=environment_id, status='FAILED',
                                        error_message=error or 'Missing measurement row')
                                validation = validate_row(row, size=sizes[source.name], chunk=chunk, clients=count,
                                    client_id=client_id, session_id=session, environment_id=environment_id,
                                    direction=direction, filename=name)
                                if error:
                                    errors.append(error)
                                if validation:
                                    errors.append(validation)
                                success = row.get('status') == 'SUCCESS' and not validation and not error
                                if direction == 'upload':
                                    uploaded = success
                                row.update(experiment_id=experiment, scenario_id=scenario,
                                    repetition_index=repetition, commit=client_host['commit_sha'], run_mode=mode,
                                    source_size_bytes=sizes[source.name],
                                    transferred_bytes=sizes[source.name] if success else None,
                                    validation_error=validation or (error if row.get('status') == 'SUCCESS' else '') or '')
                                rows.append(row)
                        finally:
                            if client:
                                try:
                                    client.quit()
                                except Exception as exc:
                                    errors.append(str(exc))
                        result = dict(client_id=client_id, status='PASS' if not errors and all(r.get('status') == 'SUCCESS' for r in rows) else 'FAIL', errors=errors, local_ip=local_ip)
                        write_json(folder / 'worker-result.json', result)
                        return rows, result
                    started = time.perf_counter()
                    with ThreadPoolExecutor(max_workers=count) as pool:
                        futures = [pool.submit(worker, index) for index in range(1, count + 1)]
                        outcomes = [future.result() for future in futures]
                    wall = time.perf_counter() - started
                    rows = [row for outcome, _ in outcomes for row in outcome]
                    for worker_rows, result in outcomes:
                        for row in worker_rows:
                            try:
                                run_uuid = UUID(row['run_id'])
                            except (KeyError, TypeError, ValueError, AttributeError):
                                continue
                            if run_uuid in seen:
                                result['status'] = 'FAIL'
                                result['errors'].append('Duplicate run UUID')
                                write_json(directory / result['client_id'] / 'worker-result.json', result)
                                row['validation_error'] = (row['validation_error'] + '; Duplicate run UUID').strip('; ')
                            seen.add(run_uuid)
                    write_csv(directory / 'raw.csv', rows, RAW_FIELDS)
                    environment['client_socket_ips'] = sorted({r['local_ip'] for _, r in outcomes if r['local_ip']})
                    if len(environment['client_socket_ips']) == 1:
                        environment['client']['ip'] = environment['client_socket_ips'][0]
                    write_json(directory / 'environment.json', environment)
                    record = dict(scenario_id=scenario, repetition_index=repetition,
                        session_id=session, environment_id=environment_id, makespan_s=wall, run_mode=mode,
                        status='PASS' if all(r['status'] == 'PASS' for _, r in outcomes) and not any(r['validation_error'] for r in rows) else 'FAIL',
                        workers=[r for _, r in outcomes])
                    write_json(directory / 'repetition.json', record)
                    repetitions.append(record)
                    all_rows.extend(rows)
                    directions = ('upload', 'download') if download else ('upload',)
                    planned_keys.extend((count, chunk, sizes[source.name], direction)
                                        for _ in outcomes for direction in directions)
    write_csv(root / 'raw.csv', all_rows, RAW_FIELDS)
    summary = dict(experiment_id=experiment, status='PASS' if all(r['status'] == 'PASS' for r in repetitions) else 'FAIL',
        total_wall_clock_s=time.perf_counter() - experiment_started,
        makespan_definition='Per repetition: before worker pool setup through worker cleanup; includes connection, hashing and start barrier',
        configurations=summarize(all_rows, planned_keys), repetitions=repetitions)
    summary.update(run_mode=mode, commit_check=commit_check,
        acceptance_status=summary['status'] if mode == 'benchmark' else 'NOT_APPLICABLE',
        result_classification='acceptance_benchmark' if mode == 'benchmark' else 'smoke_only')
    for config in summary['configurations']:
        matching = [r for r in repetitions if r['scenario_id'].startswith(f"c{config['num_clients']}-b{config['chunk_size_bytes']}-")
                    and sizes[r['scenario_id'].split('-', 2)[2]] == config['source_size_bytes']]
        config['total_repetition_makespan_s'] = sum(r['makespan_s'] for r in matching)
    write_json(root / 'summary.json', summary)
    return (0 if summary['status'] == 'PASS' else 1), root


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', '--run-mode', choices=['smoke', 'benchmark'], default='smoke',
                        help='smoke checks correctness only; benchmark enforces the acceptance matrix')
    parser.add_argument('--host', required=True)
    parser.add_argument('--port', type=int, default=5000)
    parser.add_argument('--num-clients', nargs='+', type=int, default=[1, 5, 10])
    parser.add_argument('--chunk-size', '--chunk-size-bytes', dest='chunk_sizes', nargs='+', type=int, default=list(CHUNKS))
    parser.add_argument('--files-dir', type=Path, default=ROOT / 'client_data/uploads')
    parser.add_argument('--results-dir', type=Path, default=ROOT / 'results/sprint3')
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--server-metadata', type=Path)
    parser.add_argument('--network-type', required=True, choices=['loopback', 'Wi-Fi', 'Ethernet'])
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--timeout', type=float, default=60)
    args = parser.parse_args(argv)
    try:
        code, directory = run_benchmark(**vars(args))
    except (ValueError, OSError) as exc:
        parser.exit(2, f'Benchmark failed: {exc}\n')
    if args.mode == 'smoke':
        print('SMOKE ONLY: this run does not establish benchmark acceptance.')
    print(f'Mode: {args.mode}; Results: {directory}; {"PASS" if code == 0 else "FAIL"}')
    return code


if __name__ == '__main__':
    raise SystemExit(main())
