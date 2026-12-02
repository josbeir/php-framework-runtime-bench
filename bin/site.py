#!/usr/bin/env python3
import argparse
from collections import defaultdict
from datetime import datetime
from html import escape
import json
import math
from pathlib import Path
import re
from statistics import median
from string import Template
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
FRAMEWORKS = {'cakephp': 'CakePHP', 'laravel': 'Laravel', 'symfony': 'Symfony'}
RUNTIMES = {
    'frankenphp': 'FrankenPHP', 'swoole': 'Swoole', 'fpm': 'PHP-FPM', 'rust': 'Rust',
}
PROFILES = {
    'smoke': ('Smoke', '20 req/s', '5 seconds', 'Smoke checks response correctness at a light load.'),
    'preview': ('Preview', '100 req/s', '30 seconds',
                'This fixed-load preview measures latency and memory at 100 req/s. Capacity comparisons use the full ramp.'),
    'steady': ('Steady', '50 req/s', '5 minutes', 'Steady measures behavior under a constant arrival rate.'),
    'ramp': ('Ramp', '1–2,000 req/s', '20 minutes', 'Ramp increases the arrival rate to find where errors or drops begin.'),
}


def variant_order(name):
    framework, runtime, *_ = name.split('-')
    return (3 if runtime == 'rust' else list(FRAMEWORKS).index(framework),
            list(RUNTIMES).index(runtime), name)


def variant(name):
    framework, runtime, *options = name.split('-')
    label = FRAMEWORKS[framework] + (' Rust' if runtime == 'rust' else '')
    server = RUNTIMES[runtime]
    if 'trace' in options:
        server += ' + tracing JIT'
    return label, server, runtime


def number(value, decimals=2):
    return '—' if value is None else f'{value:,.{decimals}f}'


def elapsed(seconds):
    value, unit = (seconds // 60, 'minute') if seconds % 60 == 0 else (seconds, 'second')
    return f'{value} {unit}' + ('s' if value != 1 else '')


def app_memory(score):
    return max((value for name, value in score['peak_memory_mib'].items()
                if not name.endswith('-db-1')), default=None)


def environment(path):
    text = path.read_text()
    lines = text.splitlines()
    settings = dict(line.split('=', 1) for line in lines if line.startswith('BENCH_') and '=' in line)
    versions = defaultdict(set)
    framework_versions = re.findall(r'^([a-z-]+) FRAMEWORK (.+)$', text, re.MULTILINE)
    for name, version in sorted(framework_versions, key=lambda row: variant_order(row[0])):
        label, _, _ = variant(name)
        versions[label].add(version)
    versions['FrankenPHP'].update(re.findall(r'^[a-z-]+ FrankenPHP v?(\S+)', text, re.MULTILINE))
    php = re.findall(r'^[a-z-]+ PHP (.+)$', text, re.MULTILINE)
    versions['Swoole'].update(build.split(' with Swoole ', 1)[1] for build in php if ' with Swoole ' in build)
    cpu = dict((key.strip(), value.strip()) for key, value in
               (line.split(':', 1) for line in lines if ':' in line))
    memory = next((int(line.split()[1]) for line in lines if line.startswith('Mem:')), None)
    threads = cpu.get('CPU(s)')
    cores = None
    if cpu.get('Socket(s)', '').isdigit() and cpu.get('Core(s) per socket', '').isdigit():
        cores = int(cpu['Socket(s)']) * int(cpu['Core(s) per socket'])
    date = settings.get('BENCH_DATE_UTC')
    if date:
        date = datetime.fromisoformat(date).strftime('%d %b %Y')
    return {
        'date': date,
        'cpu': cpu.get('Model name', 'Unknown CPU'),
        'arch': cpu.get('Architecture'),
        'cores': cores,
        'threads': threads,
        'memory_gib': memory / 1024 if memory is not None else None,
        'os': settings.get('BENCH_OS'),
        'kernel': settings.get('BENCH_KERNEL'),
        'docker': settings.get('BENCH_DOCKER_VERSION'),
        'compose': settings.get('BENCH_COMPOSE_VERSION'),
        'jit': settings.get('BENCH_PHP_JIT'),
        'apcu': {'0': 'Disabled', '1': 'Enabled'}.get(settings.get('BENCH_APCU')),
        'cakephp_schema_cache': {'file': 'Files', 'apcu': 'APCu'}.get(
            settings.get('BENCH_CAKEPHP_SCHEMA_CACHE')),
        'php': sorted({build.split(' with Swoole ', 1)[0] for build in php}),
        'versions': [(label, ', '.join(sorted(values))) for label, values in versions.items() if values],
    }


def score_groups(root):
    groups = defaultdict(lambda: defaultdict(list))
    for path in sorted(root.rglob('score.json')):
        score = json.loads(path.read_text())
        groups[score['profile']][score['run']].append(score)
    if not groups:
        raise ValueError(f'No score.json files in {root}')
    return groups


def chart(groups, title, direction, unit, metric, decimals):
    results = {}
    for name, scores in groups.items():
        values = [value for score in scores if (value := metric(score)) is not None]
        results[name] = median(values) if values else None
    maximum = max((value for value in results.values() if value is not None), default=0) or 1
    magnitude = 10 ** math.floor(math.log10(maximum))
    step = next(multiple * magnitude for multiple in (.1, .2, .5, 1, 2, 5, 10)
                if multiple * magnitude * 4 >= maximum)
    ceiling = step * 4
    ticks = ''.join(f'<span>{number(step * i, min(decimals, 2) if step < 1 else 0)}</span>'
                    for i in range(5))
    rows = []
    previous_group = None
    for name in sorted(results, key=variant_order):
        group, label, tone = variant(name)
        value = results[name]
        if group != previous_group:
            if rows:
                rows.append('</ul></div>')
            rows.append(f'<div class="chart-series"><h5>{escape(group)}</h5><ul class="bars">')
            previous_group = group
        width = 100 * value / ceiling if value is not None else 0
        rows.append(f'''<li class="bar-row tone-{tone}">
            <span class="bar-label">{escape(label)}</span>
            <span class="bar-track" aria-hidden="true"><span class="bar-fill" style="--width:{width:.2f}%"></span></span>
            <span class="bar-value">{number(value, decimals)}</span>
        </li>''')
    if rows:
        rows.append('</ul></div>')
    return f'''<section class="chart surface">
        <div class="chart-title"><h4>{escape(title)}</h4><span>{escape(unit)}</span></div>
        <p class="chart-direction">{escape(direction)}</p>
        <div class="chart-axis" aria-hidden="true">{ticks}</div>
        {''.join(rows)}
    </section>'''


def data_table(profile, groups):
    ramp = profile == 'ramp'
    headings = ['Configuration', 'Run', 'OK req/s', 'p50 ms', 'p95 ms', 'p99 ms',
                'Peak MiB', 'HTTP errors', 'Check errors', 'Drops']
    precision = [0, 1, 2, 2, 2, 1, 0, 0, 0]
    if ramp:
        headings.append('Best ramp req/s')
        precision.append(1)
    rows = []
    for name in sorted(groups, key=variant_order):
        _, _, runtime = variant(name)
        for score in sorted(groups[name], key=lambda score: score['repeat'] or 0):
            values = [
                score['repeat'], score['successful_rps'], score['p50_ms'], score['p95_ms'], score['p99_ms'],
                app_memory(score), score['http_failures'], score['response_check_failures'], score['dropped_iterations'],
            ]
            if ramp:
                values.append((score['best_ramp_window'] or {}).get('successful_rps'))
            tags = ''.join(f'<td data-value="{"" if value is None else value}">{number(value, decimals)}</td>'
                           for value, decimals in zip(values, precision, strict=True))
            rows.append(f'<tr><th scope="row" data-value="{escape(name)}"><i class="swatch tone-{runtime}" aria-hidden="true"></i>'
                        f'{escape(name)}</th>{tags}</tr>')
    headers = ''.join(f'<th scope="col"><button class="sort-button" type="button">{heading}'
                      '<span aria-hidden="true"></span></button></th>' for heading in headings)
    return f'''<details class="score-table surface" open>
        <summary>Results by configuration and run</summary>
        <div class="table-scroll" tabindex="0" role="region" aria-label="{PROFILES[profile][0]} result table">
            <table data-sort-table>
                <thead><tr>{headers}</tr></thead>
                <tbody>{''.join(rows)}</tbody>
            </table>
        </div>
    </details>'''


def result_section(profile, groups):
    title, rate, duration, description = PROFILES[profile]
    repeats = max(map(len, groups.values()))
    aggregation = ('Charts show the median for configurations with repeated runs.' if repeats > 1
                   else 'One measured run per configuration.')
    scores = [score for entries in groups.values() for score in entries]
    if profile == 'steady':
        durations = sorted({score['duration_seconds'] for score in scores})
        duration = ' / '.join(elapsed(seconds) for seconds in durations)
    totals = [sum(score[key] for score in scores) for key in
              ('http_failures', 'response_check_failures', 'dropped_iterations')]
    charts = [
        chart(groups, 'p95 response latency', 'Lower is better', 'ms', lambda s: s['p95_ms'], 2),
        chart(groups, 'Peak app memory', 'Lower is better', 'MiB', app_memory, 1),
    ]
    if profile == 'ramp':
        charts.insert(0, chart(groups, 'Best clean ramp window', 'Higher is better', 'req/s',
                               lambda s: (s['best_ramp_window'] or {}).get('successful_rps'), 1))
    return f'''<section id="{profile}" class="profile" aria-labelledby="{profile}-heading">
        <div class="profile-heading">
            <div><h3 id="{profile}-heading">{title}</h3><p>{description} {aggregation}</p></div>
            <span class="profile-meta">{rate} · {duration}</span>
        </div>
        <dl class="outcomes">
            <div><dt>HTTP failures</dt><dd>{totals[0]:,}</dd></div>
            <div><dt>Response check failures</dt><dd>{totals[1]:,}</dd></div>
            <div><dt>Dropped iterations</dt><dd>{totals[2]:,}</dd></div>
        </dl>
        <div class="charts">{''.join(charts)}</div>
        {data_table(profile, groups)}
    </section>'''


def facts(items):
    return ''.join(f'<div><dt>{escape(label)}</dt><dd>{escape(str(value))}</dd></div>'
                   for label, value in items if value is not None)


def render(batch):
    groups = score_groups(batch)
    machine = environment(batch / 'environment.txt')
    profiles = [profile for profile in PROFILES if profile in groups]
    if len(profiles) != len(groups):
        raise ValueError(f'Unexpected profiles in {batch}')
    configurations = set().union(*(group.keys() for group in groups.values()))
    run_label = 'Full benchmark' if set(profiles) == {'steady', 'ramp'} else PROFILES[profiles[0]][0]
    date = f'<span>{escape(machine["date"])} UTC</span>' if machine['date'] else ''
    topology = (f'{machine["cores"]} cores · {machine["threads"]} threads'
                if machine['cores'] and machine['threads'] else None)
    runtime = ', '.join(machine['php']) or None
    system = [
        ('Architecture', machine['arch']), ('CPU topology', topology),
        ('OS-visible RAM', f'{number(machine["memory_gib"], 1)} GiB' if machine['memory_gib'] else None),
        ('Host OS', machine['os']), ('Linux kernel', machine['kernel']), ('Docker Engine', machine['docker']),
        ('Docker Compose', machine['compose']), ('PHP build', runtime), ('PHP JIT', machine['jit']),
        ('PHP APCu', machine['apcu']), ('CakePHP schema cache', machine['cakephp_schema_cache']),
    ]
    load = (('Offered load', PROFILES[profiles[0]][1]) if len(profiles) == 1
            else ('Profiles', ' + '.join(PROFILES[profile][0] for profile in profiles)))
    stats = [('Configurations', len(configurations)), load, ('Database', 'MariaDB 11.8')]
    version_facts = facts(machine['versions'])
    versions = (f'<h3>Framework and server versions</h3><dl class="facts version-facts">{version_facts}</dl>'
                if version_facts else '')
    template = Template((ROOT / 'report' / 'index.html.in').read_text())
    return template.substitute(
        styles=(ROOT / 'report' / 'styles.css').read_text(),
        sort_script=(ROOT / 'report' / 'sort.js').read_text(),
        run_label=run_label,
        date=date,
        hero_stats=facts(stats),
        results='\n'.join(result_section(profile, groups[profile]) for profile in profiles),
        cpu=escape(machine['cpu']),
        hardware=facts(system),
        versions=versions,
    )


def main():
    parser = argparse.ArgumentParser(description='Render a standalone static benchmark report.')
    parser.add_argument('batch', type=Path, help='Run directory containing environment.txt and score.json files')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs' / 'index.html')
    args = parser.parse_args()
    page = render(args.batch)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as directory:
        staged = Path(directory) / args.output.name
        staged.write_text(page, encoding='utf-8')
        staged.replace(args.output)
    print(args.output)


if __name__ == '__main__':
    main()
