"""Cartservice-only BuildKit envelope; no host resizing or automatic retries."""
from contextlib import contextmanager
import json
from pathlib import Path
import uuid

from .online_shop import require, write

MIB = 1024 * 1024
LIMIT = 3072 * MIB
AVAILABLE = 3328 * MIB


def preflight(path=Path('/proc/meminfo')):
    values = {}
    for line in path.read_text(encoding='ascii').splitlines():
        fields = line.split()
        if fields and fields[0] in ('MemTotal:', 'MemAvailable:'):
            require(len(fields) == 3 and fields[2] == 'kB' and fields[1].isdigit(),
                    'Invalid runner memory accounting')
            require(fields[0] not in values, 'Duplicate runner memory accounting')
            values[fields[0]] = int(fields[1]) * 1024
    require(set(values) == {'MemTotal:', 'MemAvailable:'} and
            values['MemTotal:'] >= values['MemAvailable:'] >= AVAILABLE,
            'Cartservice needs at least 3328 MiB MemAvailable; do not retry automatically')
    return dict(totalBytes=values['MemTotal:'], availableBytes=values['MemAvailable:'])


def counters(raw):
    result = {}
    for line in raw.decode('ascii').splitlines():
        key, value = line.split()
        require(key not in result and value.isdigit(), 'Invalid cgroup memory events')
        result[key] = int(value)
    require({'max', 'oom', 'oom_kill'} <= result.keys(), 'Missing cgroup memory events')
    return {key: result[key] for key in ('max', 'oom', 'oom_kill')}


@contextmanager
def scope(component, output, execute):
    if component['id'] != 'cartservice':
        yield None
        return
    evidence = dict(memoryBudgetVersion=1, componentId='cartservice', buildkitLimitBytes=LIMIT,
                    guestAllowanceMiB=768, emergencyReserveMiB=256, status='failed')
    name = 'cart-budget-' + uuid.uuid4().hex
    container = 'buildx_buildkit_' + name + '0'
    created = False
    try:
        evidence['hostBefore'] = preflight()
        # Mark before create so partially-created builders also receive cleanup.
        created = True
        execute(['docker', 'buildx', 'create', '--name', name, '--driver', 'docker-container',
                 '--driver-opt', 'memory=3072m,memory-swap=3072m'])
        execute(['docker', 'buildx', 'inspect', '--bootstrap', name])
        inspect = json.loads(execute(['docker', 'inspect', container]))[0]
        require(inspect['HostConfig']['Memory'] == LIMIT and
                inspect['HostConfig']['MemorySwap'] == LIMIT and inspect['State']['Running'],
                'Cartservice builder memory/swap limits not enforced')
        def read(file):
            return execute(['docker', 'exec', container, 'cat', '/sys/fs/cgroup/' + file])
        require(read('memory.max').strip() == str(LIMIT).encode() and
                read('memory.swap.max').strip() == b'0', 'Cartservice requires verified cgroup v2 limits')
        evidence.update(limitsVerified=True, swapLimitBytes=0)
        evidence['eventsBefore'] = counters(read('memory.events'))
        require(not evidence['eventsBefore']['oom'] and not evidence['eventsBefore']['oom_kill'],
                'Cartservice builder recorded OOM during bootstrap')
        try:
            yield name
        finally:
            # Collect even on build failure. Never continue to load/push if accounting fails.
            evidence['eventsAfter'] = counters(read('memory.events'))
            # Ubuntu 22.04 kernels can lack memory.peak; events/limits remain mandatory.
            peak = execute(['docker', 'exec', container, 'sh', '-c',
                            'if test -r /sys/fs/cgroup/memory.peak; then '
                            'cat /sys/fs/cgroup/memory.peak; else printf unavailable; fi']).strip()
            require(peak == b'unavailable' or peak.isdigit(), 'Invalid cgroup memory peak')
            evidence['peakBytes'] = int(peak) if peak.isdigit() else None
        require(all(evidence['eventsAfter'][key] == evidence['eventsBefore'][key]
                    for key in ('oom', 'oom_kill')), 'Cartservice builder recorded OOM')
        evidence['status'] = 'passed'
    finally:
        try:
            if created:
                execute(['docker', 'buildx', 'rm', '--force', name])
            evidence['cleanup'] = 'removed' if created else 'not-created'
        except Exception:
            evidence.update(status='failed', cleanup='failed')
            raise
        finally:
            write(output / 'cartservice.memory-budget.json', evidence)
