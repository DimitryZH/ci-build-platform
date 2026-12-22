"""Cartservice-only BuildKit envelope; no host resizing or automatic retries."""
from contextlib import contextmanager
import json
from pathlib import Path
import uuid

from .online_shop import require, write

MIB = 1024 * 1024
LIMIT = 3072 * MIB
AVAILABLE = 3328 * MIB
MEASUREMENT_PHASE = 'post-source-revalidation-and-buildx-docker-setup-before-dedicated-builder'


def preflight(path=Path('/proc/meminfo')):
    assessment = dict(totalBytes=None, availableBytes=None, requiredAvailableBytes=AVAILABLE,
                      status='failed', reason='read-error')
    try:
        text = path.read_text(encoding='ascii')
    except OSError:
        return assessment
    except UnicodeError:
        return assessment | dict(reason='malformed-accounting')
    names = {'MemTotal:': 'totalBytes', 'MemAvailable:': 'availableBytes'}
    seen, malformed = set(), False
    for line in text.splitlines():
        fields = line.split()
        if not fields or fields[0] not in names:
            continue
        name = names[fields[0]]
        valid = (name not in seen and len(fields) == 3 and fields[2] == 'kB' and
                 fields[1].isascii() and fields[1].isdigit() and len(fields[1]) <= 20)
        seen.add(name)
        if not valid:
            assessment[name] = None
            malformed = True
        else:
            assessment[name] = int(fields[1]) * 1024
    total, available = assessment['totalBytes'], assessment['availableBytes']
    if malformed:
        assessment['reason'] = 'malformed-accounting'
    elif total is None or available is None:
        assessment['reason'] = 'missing-accounting'
    elif total <= 0 or available > total:
        assessment['reason'] = 'malformed-accounting'
    elif available < AVAILABLE:
        assessment['reason'] = 'insufficient-memory'
    else:
        assessment.update(status='passed', reason='sufficient-memory')
    return assessment


def counters(raw):
    result = {}
    for line in raw.decode('ascii').splitlines():
        key, value = line.split()
        require(key not in result and value.isdigit(), 'Invalid cgroup memory events')
        result[key] = int(value)
    require({'max', 'oom', 'oom_kill'} <= result.keys(), 'Missing cgroup memory events')
    return {key: result[key] for key in ('max', 'oom', 'oom_kill')}


def measure(output, reference):
    """Collect only; no executor, builder scope or publication calls on any result."""
    assessment = preflight()
    valid = assessment['reason'] in ('sufficient-memory', 'insufficient-memory')
    record = dict(memoryBudgetVersion=2, evidenceKind='measurement-only', componentId='cartservice',
                  status='passed' if valid else 'failed',
                  hostBefore={key: assessment[key] for key in ('totalBytes', 'availableBytes')},
                  preflight={key: assessment[key] for key in ('requiredAvailableBytes', 'status', 'reason')},
                  measurement=dict(mode='measurement-only', phase=MEASUREMENT_PHASE,
                                   **{key: reference[key] for key in
                                      ('runId', 'attempt', 'toolingRevision', 'workflowRevision')},
                                   buildxDriver='docker', acceptanceBuildxDriver='docker-container',
                                   defaultBuildkitContainerStarted=False,
                                   registryLoginPerformed=False, publicationPrecheckPerformed=False),
                  buildkitLimitBytes=LIMIT, guestAllowanceMiB=768, emergencyReserveMiB=256,
                  builderCreated=False, cleanup='not-created')
    write(output / 'cartservice.memory-measurement.json', record)
    require(valid, 'Cartservice measurement failed: ' + assessment['reason'])
    return record


@contextmanager
def scope(component, output, execute):
    if component['id'] != 'cartservice':
        yield None
        return
    evidence = dict(memoryBudgetVersion=2, componentId='cartservice', buildkitLimitBytes=LIMIT,
                    guestAllowanceMiB=768, emergencyReserveMiB=256, status='failed')
    name = 'cart-budget-' + uuid.uuid4().hex
    container = 'buildx_buildkit_' + name + '0'
    created = False
    try:
        assessment = preflight()
        evidence['hostBefore'] = {key: assessment[key] for key in ('totalBytes', 'availableBytes')}
        evidence['preflight'] = {key: assessment[key] for key in ('requiredAvailableBytes', 'status', 'reason')}
        # Persist measurements and their fixed assessment before the gate can raise.
        write(output / 'cartservice.memory-budget.json', evidence)
        require(assessment['status'] == 'passed', 'Cartservice memory preflight failed: ' + assessment['reason'])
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
