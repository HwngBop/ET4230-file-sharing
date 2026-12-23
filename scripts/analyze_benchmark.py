"""Analyze one experiment root raw.csv, never recursively concatenate CSV files."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import statistics
import sys
import uuid


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    result = float(value)
    require(math.isfinite(result), 'Non-finite number')
    return result


def stats(values):
    return dict(mean_mbps=statistics.mean(values) if values else None,
                median_mbps=statistics.median(values) if values else None,
                std_mbps=statistics.stdev(values) if len(values) > 1 else None)


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyze(source):
    """Fail closed on invalid evidence; recorded FAILED remain in error denominators."""
    source = Path(source)
    used = []

    def read(name):
        p = source / name
        used.append(p)
        return json.loads(p.read_text(encoding='utf-8-sig'))

    experiment = read('experiment.json')
    summary = read('summary.json')
    exp_id = experiment['experiment_id']
    uuid.UUID(exp_id)
    require(summary['experiment_id'] == exp_id, 'Summary experiment mismatch')
    require(experiment['run_mode'] == 'benchmark' and experiment['scope'] == 'LAN', 'Not LAN benchmark')
    require(summary.get('run_mode') == experiment['run_mode'], 'Summary mode mismatch')
    require(summary.get('status') in ('PASS', 'FAIL') and
            summary.get('acceptance_status') == summary['status'], 'Summary acceptance mismatch')
    require(experiment['repeats'] >= 5, 'At least five repetitions required')
    commit = experiment['client']['commit_sha']
    require(commit == experiment['server']['commit_sha'], 'Client/Server commit mismatch')
    for role, network in [('client', 'Wi-Fi'), ('server', 'Ethernet')]:
        meta = experiment[role]
        require(meta['working_tree_dirty'] is False and meta['network_type'] == network,
                'Dirty tree or unexpected network')
    require(experiment['host'] == experiment['server']['ip'], 'Server host mismatch')
    require(experiment['server']['chunk_size_bytes'] == 65536, 'Server chunk mismatch')
    configs = list(itertools.product(experiment['num_clients'], experiment['chunk_sizes'],
                                    experiment['files'].items()))
    require(set(experiment['num_clients']) == {1, 5, 10}, 'Client matrix mismatch')
    require(set(experiment['chunk_sizes']) == {16384, 65536, 262144}, 'Chunk matrix mismatch')
    require(set(experiment['files'].values()) == {1000000, 10000000, 50000000}, 'Size matrix mismatch')
    expected = {}
    sessions, environments = set(), set()
    for clients, chunk, (filename, size) in configs:
        scenario = f'c{clients}-b{chunk}-{filename}'
        for rep in range(1, experiment['repeats'] + 1):
            prefix = f'{scenario}/rep-{rep:03d}'
            manifest, env = read(prefix + '/repetition.json'), read(prefix + '/environment.json')
            for key, value in [('scenario_id', scenario), ('repetition_index', rep), ('run_mode', 'benchmark')]:
                require(manifest[key] == env[key] == value, 'Repetition identity mismatch')
            for field, seen in [('session_id', sessions), ('environment_id', environments)]:
                value = manifest[field]
                uuid.UUID(value)
                require(value == env[field] and value not in seen, 'Duplicate/mismatched identity')
                seen.add(value)
            require(env['experiment_id'] == exp_id and env['commit_check'] == 'MATCH', 'Environment identity mismatch')
            require(env['num_clients'] == clients and env['chunk_size_bytes'] == chunk, 'Environment configuration mismatch')
            for role in ['client', 'server']:
                require(env[role]['commit_sha'] == commit and env[role]['working_tree_dirty'] is False,
                        'Environment commit/dirty mismatch')
                require(env[role]['network_type'] == experiment[role]['network_type'], 'Network mismatch')
            require(env['server']['ip'] == env['host'] == experiment['host'], 'Environment host mismatch')
            require(env['server']['chunk_size_bytes'] == 65536 and env['client']['chunk_size_bytes'] == chunk,
                    'Environment buffer mismatch')
            require(number(manifest['makespan_s']) > 0, 'Invalid makespan')
            workers = {f'client-{i:02d}' for i in range(1, clients + 1)}
            require({w['client_id'] for w in manifest['workers']} == workers and len(manifest['workers']) == clients,
                    'Worker manifest mismatch')
            for worker, direction in itertools.product(sorted(workers), ['upload', 'download']):
                expected[(scenario, rep, worker, direction)] = (clients, chunk, size, manifest)
    raw_path = source / 'raw.csv'
    used.append(raw_path)
    with raw_path.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    ids, observed, groups, repetitions = set(), set(), defaultdict(list), defaultdict(list)
    for row in rows:
        rid = row['run_id']; uuid.UUID(rid)
        require(rid not in ids, 'Duplicate run_id'); ids.add(rid)
        for field in ['session_id', 'environment_id', 'experiment_id']:
            uuid.UUID(row[field])
        require(datetime.fromisoformat(row['timestamp']).tzinfo is not None, 'Timestamp without timezone')
        key = (row['scenario_id'], int(row['repetition_index']), row['client_id'], row['direction'])
        require(key in expected and key not in observed, 'Unexpected/duplicate operation')
        observed.add(key)
        clients, chunk, size, manifest = expected[key]
        require(row['experiment_id'] == exp_id and row['run_mode'] == 'benchmark' and row['commit'] == commit,
                'Raw experiment/mode/commit mismatch')
        require(row['session_id'] == manifest['session_id'] and row['environment_id'] == manifest['environment_id'],
                'Raw manifest identity mismatch')
        require(int(row['num_clients']) == clients and int(row['chunk_size_bytes']) == chunk and
                int(row['source_size_bytes']) == size, 'Raw configuration mismatch')
        require(not row['validation_error'], 'Invalid row')
        filename = key[0].split('-b', 1)[1].split('-', 1)[1]
        require(row['file_name'] == f"s3_{manifest['session_id']}_{row['client_id']}_{filename}", 'Remote filename mismatch')
        require(row['status'] in ('SUCCESS', 'FAILED'), 'Unknown status')
        if row['status'] == 'SUCCESS':
            require(row['checksum_match'].lower() == 'true' and not row['error_message'], 'Invalid success')
            require(int(row['file_size_bytes']) == int(row['transferred_bytes']) == size, 'Size mismatch')
            duration = number(row['transfer_time_s']); rate = number(row['throughput_mbps'])
            require(duration > 0 and math.isclose(rate, 8 * size / (1e6 * duration), rel_tol=1e-9), 'Mbps mismatch')
        else:
            # A setup failure or skipped operation may never have started its timer.
            if row['transfer_time_s'] != '':
                require(number(row['transfer_time_s']) >= 0, 'Negative duration')
            require(bool(row['error_message'].strip()) and not row['throughput_mbps'] and row['checksum_match'].lower() != 'true',
                    'FAILED cannot carry successful throughput/checksum')
        groups[(clients, chunk, size, row['direction'])].append(row)
        repetitions[(row['scenario_id'], int(row['repetition_index']))].append(row)
    require(observed == set(expected), f'Missing operations: {len(set(expected) - observed)}')
    calculated, per_rep = [], []
    for (clients, chunk, size, direction), items in sorted(groups.items()):
        successful = [r for r in items if r['status'] == 'SUCCESS']
        failed = len(items) - len(successful)
        calculated.append(dict(num_clients=clients, chunk_size_bytes=chunk, source_size_bytes=size,
                               direction=direction, repetitions=experiment['repeats'], attempted_transfers=len(items),
                               completed_transfers=len(successful), failures=failed, missing=0, invalid=0,
                               error_rate=failed / len(items), **stats([float(r['throughput_mbps']) for r in successful])))
    session_index = {(r['scenario_id'], r['repetition_index']): r for r in summary['repetitions']}
    require(len(session_index) == len(summary['repetitions']) and
            set(session_index) == set(repetitions), 'Summary repetitions mismatch')
    for (scenario, rep), items in sorted(repetitions.items()):
        manifest = expected[(scenario, rep, items[0]['client_id'], items[0]['direction'])][3]
        makespan = manifest['makespan_s']
        successful = [r for r in items if r['status'] == 'SUCCESS']
        failed_clients = {r['client_id'] for r in items if r['status'] == 'FAILED'}
        for worker in manifest['workers']:
            expected_status = 'FAIL' if worker['client_id'] in failed_clients else 'PASS'
            require(worker['status'] == expected_status and
                    bool(worker['errors']) == (expected_status == 'FAIL'), 'Worker status mismatch')
        require(manifest['status'] == ('FAIL' if failed_clients else 'PASS'), 'Manifest status mismatch')
        require(session_index[scenario, rep] == manifest, 'Summary repetition mismatch')
        for direction in ['upload', 'download', 'combined']:
            selected = [r for r in successful if direction == 'combined' or r['direction'] == direction]
            verified = sum(int(r['transferred_bytes']) for r in selected)
            per_rep.append(dict(scenario_id=scenario, repetition_index=rep, session_id=manifest['session_id'],
                                environment_id=manifest['environment_id'], num_clients=int(items[0]['num_clients']),
                                chunk_size_bytes=int(items[0]['chunk_size_bytes']), source_size_bytes=int(items[0]['source_size_bytes']),
                                direction=direction, n_success=len(selected), failures=sum(r['status'] == 'FAILED' for r in items
                                if direction == 'combined' or r['direction'] == direction), verified_bytes=verified,
                                makespan_s=makespan, batch_goodput_mbps=8 * verified / (1e6 * makespan),
                                **stats([float(r['throughput_mbps']) for r in selected])))
    ref = {(r['num_clients'], r['chunk_size_bytes'], r['source_size_bytes'], r['direction']): r
           for r in summary['configurations']}
    require(len(ref) == len(summary['configurations']) == len(calculated), 'Summary groups mismatch')
    comparisons = []
    for config in calculated:
        key = tuple(config[k] for k in ['num_clients', 'chunk_size_bytes', 'source_size_bytes', 'direction'])
        require(key in ref, 'Summary configuration missing')
        record = ref[key]
        for field in ['attempted_transfers', 'completed_transfers', 'failures', 'error_rate', 'mean_mbps', 'median_mbps', 'std_mbps']:
            actual, reference = config[field], record[field]
            match = actual is None and reference is None or actual is not None and reference is not None and math.isclose(
                number(actual), number(reference), rel_tol=1e-9, abs_tol=1e-10)
            require(match, f'Summary mismatch: {key} {field}')
            comparisons.append(dict(num_clients=key[0], chunk_size_bytes=key[1], source_size_bytes=key[2], direction=key[3],
                                    metric=field, calculated=actual, reference=reference, match=True))
        total = sum(r['makespan_s'] for r in per_rep if r['direction'] == config['direction'] and
                    r['num_clients'] == key[0] and r['chunk_size_bytes'] == key[1] and r['source_size_bytes'] == key[2])
        require(math.isclose(total, record['total_repetition_makespan_s'], rel_tol=1e-9), 'Summary makespan mismatch')
    require((summary['status'] == 'PASS') == all(r['status'] == 'SUCCESS' for r in rows), 'Summary status mismatch')
    aggregate = []
    for clients, chunk, (filename, size) in configs:
        items = [r for r in per_rep if r['num_clients'] == clients and r['chunk_size_bytes'] == chunk and
                 r['source_size_bytes'] == size and r['direction'] == 'combined']
        rates = [r['batch_goodput_mbps'] for r in items]
        aggregate.append(dict(num_clients=clients, chunk_size_bytes=chunk, source_size_bytes=size,
                              repetitions=len(items), **stats(rates),
                              makespan_mean_s=statistics.mean(r['makespan_s'] for r in items),
                              makespan_std_s=statistics.stdev(r['makespan_s'] for r in items)))
    hashes = {p.relative_to(source).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(used)}
    return experiment, rows, calculated, per_rep, aggregate, comparisons, hashes


def plot_summary(means):
    valid = [value for value in means if value is not None]
    summary = stats(valid)
    return summary['mean_mbps'], summary['std_mbps'], len(valid)


def format_stat(value):
    return 'NA' if value is None else f'{value:.3f}'


def plots(output, configs, repetitions, aggregate):
    repeats = configs[0]['repetitions']
    os.environ.setdefault('MPLCONFIGDIR', str(output / '.mpl-cache'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 9, 'figure.dpi': 140})
    for variable, levels, label, filename in [
        ('num_clients', [1, 5, 10], 'Concurrent clients', 'clients'),
        ('chunk_size_bytes', [16384, 65536, 262144], 'Client chunk (KiB)', 'chunk'),
        ('source_size_bytes', [1000000, 10000000, 50000000], 'File size (decimal MB)', 'size')]:
        other = [k for k in ['num_clients', 'chunk_size_bytes', 'source_size_bytes'] if k != variable]
        alevels = sorted({r[other[0]] for r in configs}); blevels = sorted({r[other[1]] for r in configs})
        fig, axes = plt.subplots(3, 3, figsize=(13, 10), sharey=True)
        for ax, (a, b) in zip(axes.flat, itertools.product(alevels, blevels)):
            for direction, color in [('upload', '#176b9b'), ('download', '#c46822')]:
                ys, errors = [], []
                for level in levels:
                    items = [r for r in repetitions if r[variable] == level and r[other[0]] == a and r[other[1]] == b
                             and r['direction'] == direction]
                    mean, sd, count = plot_summary(r['mean_mbps'] for r in items)
                    if count < repeats:
                        ax.text(level, .97 if direction == 'upload' else .87,
                                f'{direction[0].upper()} n={count}', color=color,
                                transform=ax.get_xaxis_transform(), ha='center', va='top', fontsize=7)
                    # A gap represents no successful repetition. A singleton has no SD.
                    ys.append(math.nan if mean is None else mean)
                    errors.append(math.nan if sd is None else sd)
                ax.errorbar(levels, ys, yerr=errors, marker='o', capsize=3, label=direction, color=color)
            def display(key, value):
                return f'C={value}' if key == 'num_clients' else f'{value//1024} KiB' if key == 'chunk_size_bytes' else f'{value//1000000} MB'
            ax.set_title(f'{display(other[0], a)}, {display(other[1], b)}')
            ax.set_xticks(levels, [str(v // 1024 if variable == 'chunk_size_bytes' else v // 1000000
                                        if variable == 'source_size_bytes' else v) for v in levels])
            ax.set_xlabel(label); ax.set_ylabel('Per-client throughput (Mbps)'); ax.grid(alpha=.2)
        axes.flat[0].legend()
        fig.suptitle(f'Mean of available repetition means (R={repeats} planned); bars = sample SD for n ≥ 2 (not CI)')
        fig.tight_layout(rect=(0, 0, 1, .96)); fig.savefig(output / f'{filename}.png'); plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for ax, size in zip(axes, [1000000, 10000000, 50000000]):
        for chunk in [16384, 65536, 262144]:
            items = sorted([r for r in aggregate if r['source_size_bytes'] == size and r['chunk_size_bytes'] == chunk],
                           key=lambda r: r['num_clients'])
            ax.errorbar([r['num_clients'] for r in items], [r['mean_mbps'] for r in items],
                        yerr=[r['std_mbps'] for r in items], marker='o', capsize=3, label=f'{chunk//1024} KiB')
        ax.set_xticks([1, 5, 10])
        ax.set_title(f'{size//1000000} MB'); ax.set_xlabel('Concurrent clients'); ax.grid(alpha=.2)
    axes[0].set_ylabel('Combined verified batch goodput (Mbps)'); axes[0].legend()
    fig.suptitle(f'Upload + download / full repetition makespan; mean ± sample SD, R={repeats}')
    fig.tight_layout(); fig.savefig(output / 'aggregate.png'); plt.close(fig)


    plot_completion(plt, output, aggregate)
    plot_errors(plt, output, configs)


def plot_completion(plt, output, aggregate):
    """One observation per session, irrespective of worker count or direction."""
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.8), sharey=False)
    colors = ['#175b88', '#008574', '#bb5427']
    for ax, clients in zip(axes, (1, 5, 10)):
        for i, chunk in enumerate((16, 64, 256)):
            group = sorted((r for r in aggregate if r['num_clients'] == clients
                            and r['chunk_size_bytes'] == chunk * 1024),
                           key=lambda r: r['source_size_bytes'])
            sizes = [r['source_size_bytes'] / 1e6 for r in group]
            ax.errorbar(sizes, [r['makespan_mean_s'] for r in group],
                        yerr=[r['makespan_std_s'] for r in group], marker='os^'[i],
                        color=colors[i], capsize=4, label=f'{chunk} KiB')
        ax.set_title(f'{clients} Client', weight='bold', color='#123550')
        ax.set_xticks([1, 10, 50])
        ax.set_ylim(bottom=0)
        ax.grid(axis='y', alpha=.25)
        ax.set_xlabel('Kích thước tệp mỗi Client (MB)')
    axes[0].set_ylabel('Thời gian hoàn thành cả phiên (giây)')
    axes[0].legend(title='Bộ đệm Client', loc='upper left')
    fig.suptitle('Thời gian hoàn thành theo kích thước tệp', fontsize=16,
                 color='#123550', weight='bold')
    fig.text(.5, .035, f"Tải lên và tải xuống  •  Trung bình ± 1 độ lệch chuẩn mẫu giữa {aggregate[0]['repetitions']} phiên  •  Thang trục dọc riêng từng ô"
             '  •  Máy chủ 64 KiB', ha='center', fontsize=10)
    fig.tight_layout(rect=(0, .075, 1, .95))
    fig.savefig(output / 'completion-time.png', dpi=180)
    plt.close(fig)


def plot_errors(plt, output, configs):
    """Show exact counts even for zero failures, without inventing bar heights."""
    lookup = {(r['num_clients'], r['chunk_size_bytes']//1024,
               r['source_size_bytes']//1000000, r['direction']): r for r in configs}
    fig, axes = plt.subplots(1, 2, figsize=(11, 7))
    labels = list(itertools.product((1, 5, 10), (16, 64, 256)))
    for ax, direction, title in zip(axes, ('upload', 'download'), ('Tải lên', 'Tải xuống')):
        ax.set_title(title, color='#123550', weight='bold', fontsize=14, pad=16)
        ax.set_xticks(range(3), ['1 MB', '10 MB', '50 MB'])
        ax.xaxis.tick_top()
        ax.set_yticks(range(9), [f'{c} × {k} KiB' for c, k in labels])
        ax.set(xlim=(-.5, 2.5), ylim=(8.5, -.5))
        ax.set_frame_on(False)
        ax.tick_params(length=0, pad=6, labelsize=10)
        for y, (clients, chunk) in enumerate(labels):
            for x, size in enumerate((1, 10, 50)):
                r = lookup[clients, chunk, size, direction]
                failed, n = r['failures'], r['attempted_transfers']
                bg = '#ffdfca' if failed else ['#e5f4f1', '#edf3fa'][y//3 % 2]
                ax.add_patch(plt.Rectangle((x-.49, y-.48), .98, .96, color=bg))
                ax.text(x, y, f"{100*r['error_rate']:.2f}%  ({failed}/{n})".replace('.', ','),
                        ha='center', va='center', color='#123550', fontsize=10)
    fig.suptitle('Tỷ lệ lỗi theo kịch bản và chiều truyền', fontsize=16,
                 color='#123550', weight='bold')
    fig.text(.5, .035, f"Hàng: số Client × bộ đệm Client     •     Ô: tỷ lệ lỗi (lượt lỗi / tổng lượt) qua {configs[0]['repetitions']} phiên",
             ha='center', fontsize=11)
    fig.tight_layout(rect=(0, .07, 1, .95), w_pad=2)
    fig.savefig(output / 'error-rate.png', dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='Experiment directory containing the single root raw.csv')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.resolve().is_relative_to(args.source.resolve()), 'Output must be outside source')
    exp, rows, configs, reps, aggregate, comparisons, hashes = analyze(args.source)
    args.output.mkdir(parents=True, exist_ok=True)
    for filename, data in [('transfers.csv', rows), ('statistics.csv', configs), ('repetitions.csv', reps),
                           ('aggregate.csv', aggregate), ('summary-comparison.csv', comparisons)]:
        write_csv(args.output / filename, data)
    paired = []
    for combined in [r for r in reps if r['direction'] == 'combined']:
        pair = {r['direction']: r for r in reps if r['scenario_id'] == combined['scenario_id'] and
                r['repetition_index'] == combined['repetition_index']}
        up, down = pair['upload']['mean_mbps'], pair['download']['mean_mbps']
        paired.append(dict(scenario_id=combined['scenario_id'], repetition_index=combined['repetition_index'],
                           session_id=combined['session_id'], upload_mean_mbps=up, download_mean_mbps=down,
                           download_minus_upload_mbps=down-up if up is not None and down is not None else None))
    write_csv(args.output / 'upload-download.csv', paired)
    table = ['# Thống kê từng cấu hình × hướng', '',
             'Nguồn: duy nhất raw.csv gốc của experiment ' + exp['experiment_id'] + '.', '',
             'Std là sample SD trên các transfer SUCCESS; R là session repetitions. Đơn vị Mbps; error rate là tỷ lệ 0–1.', '',
             '| Clients | KiB | MB | Direction | R | n success/attempted | Mean | Median | Std | Error rate |',
             '| ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for r in configs:
        metrics = ' | '.join(format_stat(r[key]) for key in ('mean_mbps', 'median_mbps', 'std_mbps'))
        table.append(f"| {r['num_clients']} | {r['chunk_size_bytes']//1024} | {r['source_size_bytes']//1000000} "
                     f"| {r['direction']} | {r['repetitions']} | {r['completed_transfers']}/{r['attempted_transfers']} "
                     f"| {metrics} | {r['error_rate']:.3f} |")
    (args.output / 'statistics.md').write_text('\n'.join(table) + '\n', encoding='utf-8', newline='\n')
    plots(args.output, configs, reps, aggregate)
    manifest = dict(experiment_id=exp['experiment_id'], raw_selection='raw.csv only; no recursive CSV concatenation',
                    input_sha256=hashes, run_ids=[r['run_id'] for r in rows], transfer_rows=len(rows),
                    configurations=len(configs), session_repetitions=len(reps)//3,
                    summary_comparison='MATCH', std_definition='sample standard deviation, ddof=1',
                    script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    python=sys.version.split()[0])
    import matplotlib
    manifest['matplotlib'] = matplotlib.__version__
    manifest['output_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(args.output.iterdir())
                                 if p.is_file() and p.name != 'provenance.json'}
    (args.output / 'provenance.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(f'Validated {len(rows)} rows, {len(configs)} groups; summary MATCH')


if __name__ == '__main__':
    main()
