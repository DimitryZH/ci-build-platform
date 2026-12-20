"""Report fixed Git failure metadata, never commands, URLs or stderr text."""
import subprocess
from contextlib import contextmanager

STAGES = {'git', 'source-init', 'source-config', 'source-remote', 'source-fetch',
          'source-checkout', 'source-head', 'source-status', 'source-tree',
          'source-blobs', 'release-tag-fetch', 'handoff-fetch', 'release-tag-resolve',
          'release-record-read', 'full-plan-git', 'selection-plan-git', 'legacy-plan-git'}


def category(stderr):
    text = (stderr or b'')[:8192].decode('utf-8', errors='replace').lower()
    for name, markers in [
        ('dns', ('could not resolve host', 'could not resolve proxy')),
        ('tls', ('ssl certificate problem', 'server certificate verification failed')),
        ('authentication', ('authentication failed', 'could not read username', 'terminal prompts disabled')),
        ('missing-ref', ("couldn't find remote ref", 'not our ref', 'reference is not a tree')),
        ('transport', ('connection timed out', 'failed to connect', 'connection reset', 'remote end hung up',
                       'http 500', 'http 502', 'http 503', 'http 504')),
        ('local-repository', ('not a git repository', 'detected dubious ownership', 'unable to create')),
    ]:
        if any(marker in text for marker in markers):
            return name
    return 'unclassified'


class GitError(ValueError):
    def __init__(self, stage, exit_code, reason):
        self.details = dict(stage=stage, exitCode=exit_code, category=reason)
        super().__init__(f'Git operation failed: stage={stage}, exitCode={exit_code}, category={reason}')


@contextmanager
def operation(stage):
    if stage not in STAGES:
        raise ValueError('unsupported Git diagnostic stage')
    try:
        yield
    except subprocess.CalledProcessError as error:
        raise GitError(stage, error.returncode, category(error.stderr)) from None


def run(command, cwd=None, input=None, stage='git'):
    with operation(stage):
        try:
            return subprocess.run(command, cwd=cwd, input=input, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, check=True).stdout
        except OSError:
            raise GitError(stage, None, 'process-unavailable') from None
