"""Build the group report and the standalone experimental chapter using the edited Word documents as templates.

Requires python-docx and matplotlib. Run from the repository root.
"""

import csv
import hashlib
import json
import os
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'results/sprint4/official'
FINAL = ROOT / 'report/sprint4/final'
OUT = ROOT / 'build' / 'reports'
OUT.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR', str(DATA / 'processed/.mpl-cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
EXP = json.loads((DATA / 'source/experiment.json').read_text())
PROV = json.loads((DATA / 'processed/provenance.json').read_text())
EXPID = EXP['experiment_id']
COMMIT = EXP['client']['commit_sha']
RAW_SHA = hashlib.sha256((DATA / 'source/raw.csv').read_bytes()).hexdigest()
assert RAW_SHA == PROV['input_sha256']['raw.csv']


def rows(name):
    with (DATA / 'processed' / name).open() as f:
        return list(csv.DictReader(f))


CONFIGS = rows('statistics.csv')
REPS = rows('repetitions.csv')
AGG = rows('aggregate.csv')


def fmt(x, digits=3):
    return f'{float(x):.{digits}f}'.replace('.', ',')


def chart(kind):
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.7), sharey=kind != 'aggregate')
    plt.rcParams.update({'font.size': 10})
    for ax, direction in zip(axes, ['upload', 'download']):
        if kind == 'clients':
            key, levels, fixed, label = 'num_clients', [1, 5, 10], {'source_size_bytes':50000000,'chunk_size_bytes':262144}, 'Số Client'
        elif kind == 'chunk':
            key, levels, fixed, label = 'chunk_size_bytes', [16384,65536,262144], {'source_size_bytes':50000000,'num_clients':1}, 'Chunk Client (KiB)'
        elif kind == 'size':
            key, levels, fixed, label = 'source_size_bytes', [1000000,10000000,50000000], {'chunk_size_bytes':262144,'num_clients':1}, 'File (MB thập phân)'
        else:
            # Compare aggregate and per-client in separate panels, without conflating windows.
            items = sorted([r for r in AGG if int(r['source_size_bytes'])==50000000 and int(r['chunk_size_bytes'])==262144], key=lambda r:int(r['num_clients']))
            values = [float(r['mean_mbps']) for r in items] if direction=='upload' else [float(r['makespan_mean_s']) for r in items]
            errors = [float(r['std_mbps']) for r in items] if direction=='upload' else [float(r['makespan_std_s']) for r in items]
            ax.errorbar([1,5,10], values, yerr=errors, marker='o', capsize=4)
            ax.set_xticks([1,5,10]); ax.set_xlabel('Số Client')
            ax.set_title('Combined goodput' if direction=='upload' else 'Full repetition makespan')
            ax.set_ylabel('Mbps' if direction=='upload' else 'Giây');ax.grid(alpha=.25)
            continue
        means, errors = [], []
        for level in levels:
            subset = [r for r in REPS if r['direction']==direction and int(r[key])==level and all(int(r[k])==v for k,v in fixed.items())]
            vals = [float(r['mean_mbps']) for r in subset]
            assert len(vals)==5
            means.append(statistics.mean(vals));errors.append(statistics.stdev(vals))
        labels = [str(v//1024 if kind=='chunk' else v//1000000 if kind=='size' else v) for v in levels]
        ax.errorbar(levels, means, yerr=errors, marker='o', capsize=4, color='#176b9b' if direction=='upload' else '#b65a20')
        ax.set_xticks(levels, labels);ax.set_xlabel(label);ax.set_ylabel('Mbps / Client');ax.set_title(direction.capitalize());ax.grid(alpha=.25)
    for axis in axes:
        axis.set_ylim(bottom=0)
    fig.tight_layout()
    path=OUT/f'figure-{kind}.png';fig.savefig(path,dpi=200);plt.close(fig)
    return path


FIGS = {kind:chart(kind) for kind in ['clients','chunk','size','aggregate']}



def rebuild(template):
    # The two edited documents retain front matter, narrative, diagrams and TOC.
    doc = Document(template)
    if len(doc.tables[-1].rows) != len(CONFIGS) + 1:
        raise ValueError('Unexpected appendix length')
    for row, item in zip(doc.tables[-1].rows[1:], CONFIGS):
        values = [item['num_clients'], str(int(item['chunk_size_bytes']) // 1024),
                  str(int(item['source_size_bytes']) // 1000000), item['direction'][0].upper(),
                  item['completed_transfers'], fmt(item['mean_mbps']), fmt(item['median_mbps']),
                  fmt(item['std_mbps']), fmt(float(item['error_rate']) * 100, 0) + '%']
        if [cell.text for cell in row.cells] != values:
            raise ValueError('Dataset changed. Review the text and tables before exporting.')
    figures = list(FIGS.values())
    if template.name.startswith('Bao_cao'):
        figures.insert(1, FINAL.parent / 'figures' / 'ET4230-F06.png')
    figures.extend(DATA / 'processed' / name for name in ('completion-time.png', 'error-rate.png'))
    if len(doc.inline_shapes) != len(figures) + (4 if template.name.startswith('Bao_cao') else 1):
        raise ValueError('Unexpected number of diagrams or charts')
    for shape, path in zip(list(doc.inline_shapes)[-len(figures):], figures):
        blip = shape._inline.graphic.graphicData.pic.blipFill.blip
        part = doc.part.related_parts[blip.embed]
        part._blob = path.read_bytes()
    doc.save(OUT / template.name)


for name in ('Bao_cao_TCP_tong_hop.docx', 'S4_04_Nguyet_ket_qua_va_danh_gia.docx'):
    rebuild(FINAL / name)
