#!/usr/bin/env python3
"""Linux health monitoring (stdlib only). Exit 0 healthy, 1 alert, 2 error."""
import argparse
import logging
import shutil
import time
from pathlib import Path


def cpu_snapshot(proc=Path('/proc')):
    parts = (proc / 'stat').read_text().splitlines()[0].split()
    if parts[0] != 'cpu' or len(parts) < 5:
        raise ValueError('invalid /proc/stat')
    # guest and guest_nice are already included in user/nice.
    ticks = [int(n) for n in parts[1:9]]
    return sum(ticks), ticks[3] + (ticks[4] if len(ticks) > 4 else 0)


def cpu_percent(before, after):
    total = after[0] - before[0]
    idle = after[1] - before[1]
    if total <= 0 or not 0 <= idle <= total:
        raise ValueError('invalid CPU sample interval')
    return 100 * (total - idle) / total


def memory_percent(proc=Path('/proc')):
    data = {}
    for line in (proc / 'meminfo').read_text().splitlines():
        key, _, value = line.partition(':')
        if key in ('MemTotal', 'MemAvailable'):
            data[key] = int(value.split()[0])
    total, available = data['MemTotal'], data['MemAvailable']
    if total <= 0 or not 0 <= available <= total:
        raise ValueError('invalid memory metrics')
    return 100 * (total - available) / total


def process_counts(proc=Path('/proc')):
    total = running = zombies = 0
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            # comm may contain spaces and parentheses; state follows last ')'.
            state = (entry / 'stat').read_text().rsplit(')', 1)[1].split()[0]
        except (OSError, IndexError):
            continue  # process exited or is not visible to this user
        total += 1
        running += state == 'R'
        zombies += state == 'Z'
    return total, running, zombies


def collect(path, interval):
    before = cpu_snapshot()
    time.sleep(interval)
    cpu = cpu_percent(before, cpu_snapshot())
    disk = shutil.disk_usage(path)
    total, running, zombies = process_counts()
    return {'cpu': cpu, 'memory': memory_percent(), 'disk': 100 * disk.used / disk.total,
            'processes': total, 'running': running, 'zombies': zombies}


def alerts(metrics, limits):
    return [f'{key}={metrics[key]:.2f} exceeds {limit:g}'
            for key, limit in limits.items() if metrics[key] > limit]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('cpu', 'memory', 'disk'):
        p.add_argument(f'--{key}', type=float, default=80)
    p.add_argument('--processes', type=int, default=500)
    p.add_argument('--zombies', type=int, default=0)
    p.add_argument('--path', default='/')
    p.add_argument('--interval', type=float, default=1)
    p.add_argument('--log', help='Optional log file (console always enabled)')
    a = p.parse_args()
    if not all(0 <= getattr(a, key) <= 100 for key in ('cpu', 'memory', 'disk')) or not a.interval > 0 or min(a.processes, a.zombies) < 0:
        p.error('invalid thresholds or sampling interval')
    handlers = [logging.StreamHandler()]
    try:
        if a.log:
            handlers.append(logging.FileHandler(a.log))
        logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s', handlers=handlers)
        metrics = collect(a.path, a.interval)
        logging.info('CPU %.2f%% | Memory %.2f%% | Disk %.2f%% | Processes %d | Running %d | Zombies %d',
                     metrics['cpu'], metrics['memory'], metrics['disk'], metrics['processes'], metrics['running'], metrics['zombies'])
        problems = alerts(metrics, {key: getattr(a, key) for key in ('cpu', 'memory', 'disk', 'processes', 'zombies')})
        for problem in problems:
            logging.warning('ALERT: %s', problem)
        if not problems:
            logging.info('HEALTHY: all metrics within limits')
        return int(bool(problems))
    except (OSError, ValueError, KeyError, ZeroDivisionError) as exc:
        logging.error('Monitoring failed: %s', exc)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
