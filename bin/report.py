#!/usr/bin/env python3
import argparse
from collections import defaultdict
from datetime import datetime
import gzip
import json
import math
from pathlib import Path
import re


DURATIONS = {'smoke': 5, 'preview': 30, 'steady': 300, 'ramp': 1200}


def percentile(ordered, fraction):
    if not ordered:
        return None
    index = (len(ordered) - 1) * fraction
    lower = math.floor(index)
    upper = math.ceil(index)
    return round(ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower), 3)


def totals(bucket, duration):
    latencies = sorted(bucket['ok'])
    return {
        'successful_requests': len(latencies),
        'successful_rps': round(len(latencies) / duration, 3),
        'p50_ms': percentile(latencies, 0.50),
        'p95_ms': percentile(latencies, 0.95),
        'p99_ms': percentile(latencies, 0.99),
        'http_failures': bucket['http_failure'],
        'response_check_failures': bucket['check_failure'],
        'dropped_iterations': bucket['drops'],
    }


def bucket():
    return {'ok': [], 'http_failure': 0, 'check_failure': 0, 'drops': 0}


def memory_peaks(path):
    units = {'B': 1 / 2**20, 'KiB': 1 / 2**10, 'MiB': 1, 'GiB': 2**10, 'TiB': 2**20}
    peaks = defaultdict(float)
    for line in path.read_text().splitlines():
        sample = json.loads(line)
        match = re.match(r'^([\d.]+)\s*(B|KiB|MiB|GiB|TiB)\s*/', sample['MemUsage'])
        if match:
            value, unit = match.groups()
            peaks[sample['Name']] = max(peaks[sample['Name']], float(value) * units[unit])
    if not peaks:
        raise ValueError(f'No Docker memory samples recorded in {path}')
    return {name: round(value, 3) for name, value in peaks.items()}


def score(run, profile, name=None, repeat=None, duration_seconds=None):
    duration = DURATIONS[profile] if duration_seconds is None else duration_seconds
    samples = run / 'samples.json.gz'
    with gzip.open(samples, 'rb') as stream:
        starts = [json.loads(line)['data']['value'] for line in stream
                  if b'"metric":"chirper_load_start_ms"' in line and b'"type":"Point"' in line]
    if not starts:
        raise ValueError(f'No k6 load start recorded in {samples}')

    start = min(starts) / 1000
    entire_run = bucket()
    windows = defaultdict(bucket)
    with gzip.open(samples, 'rb') as stream:
        for line in stream:
            if b'"type":"Point"' not in line or not any(marker in line for marker in (
                b'"metric":"chirper_latency_ms"', b'"metric":"dropped_iterations"',
            )):
                continue
            sample = json.loads(line)
            point = sample['data']
            offset = datetime.fromisoformat(point['time'].replace('Z', '+00:00')).timestamp() - start
            window = math.floor(offset / 10)
            buckets = [entire_run]
            if 0 <= window < duration // 10:
                buckets.append(windows[window])

            for entry in buckets:
                if sample['metric'] == 'dropped_iterations':
                    entry['drops'] += int(point['value'])
                else:
                    outcome = point['tags']['outcome']
                    if outcome == 'ok':
                        entry['ok'].append(point['value'])
                    else:
                        entry[outcome] += 1

    eligible = [(window, entry) for window, entry in windows.items() if entry['ok'] and not (
        entry['http_failure'] or entry['check_failure'] or entry['drops']
    )]
    best = None
    if profile == 'ramp' and eligible:
        window, entry = max(eligible, key=lambda pair: (len(pair[1]['ok']), -pair[0]))
        best = {'start_seconds': window * 10, **totals(entry, 10)}

    return {
        'run': name or run.name,
        'profile': profile,
        'repeat': repeat,
        'duration_seconds': duration,
        **totals(entire_run, duration),
        'peak_memory_mib': memory_peaks(run / 'resources.jsonl'),
        'best_ramp_window': best,
    }


def summary(root):
    print('| Variant | Profile | Repeat | Successful req/s | p50 ms | p95 ms | p99 ms | HTTP failures | Response failures | Drops | Peak app MiB | Best ramp req/s |')
    print('| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for path in sorted(root.rglob('score.json')):
        data = json.loads(path.read_text())
        peak = max((value for name, value in data['peak_memory_mib'].items() if not name.endswith('-db-1')), default=None)
        row = [data.get('run', path.parent.name), data['profile'], data.get('repeat'), data['successful_rps'], data['p50_ms'], data['p95_ms'],
               data['p99_ms'], data['http_failures'], data['response_check_failures'], data['dropped_iterations'],
               peak, (data['best_ramp_window'] or {}).get('successful_rps')]
        print('| ' + ' | '.join('—' if value is None else str(value) for value in row) + ' |')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('profile', choices=DURATIONS, nargs='?')
    parser.add_argument('--name')
    parser.add_argument('--repeat', type=int)
    parser.add_argument('--duration-seconds', type=int)
    args = parser.parse_args()
    if args.duration_seconds is not None and (args.profile != 'steady' or args.duration_seconds <= 0):
        parser.error('--duration-seconds requires the steady profile and a positive duration')
    if args.profile:
        print(json.dumps(score(args.directory, args.profile, args.name, args.repeat, args.duration_seconds), indent=2))
    else:
        summary(args.directory)


if __name__ == '__main__':
    main()
