"""Report fixed Git failure metadata, never commands, URLs or stderr text."""
import subprocess
import re
from contextlib import contextmanager

STAGES = {'git', 'source-init', 'source-config', 'source-remote', 'source-fetch',
          'source-checkout', 'source-head', 'source-status', 'source-tree',
          'source-blobs', 'release-tag-fetch', 'handoff-fetch', 'release-tag-resolve',
          'release-record-read', 'full-plan-git', 'selection-plan-git', 'legacy-plan-git'}

_WINDOW = 8192
_HTTP_TRANSPORT = re.compile(
    r'\b(?:http(?:/[0-9]+(?:\.[0-9]+)?)?\s+|http code\s*=\s*|'
    r'the requested url returned error:\s*)(?:429|5[0-9]{2})\b')


def category(stderr):
    raw = stderr or b''
    # Keep the old prefix coverage and inspect terminal errors after progress.
    # Search separate windows: joining them could manufacture a marker across a gap.
    chunks = (raw,) if len(raw) <= 2 * _WINDOW else (raw[:_WINDOW], raw[-_WINDOW:])
    texts = tuple(chunk.decode('utf-8', errors='replace').lower() for chunk in chunks)
    for name, markers in [
        ('dns', ('could not resolve host', 'could not resolve proxy')),
        ('tls', ('ssl certificate problem', 'server certificate verification failed')),
        ('authentication', ('authentication failed', 'could not read username', 'terminal prompts disabled')),
        ('missing-ref', ("couldn't find remote ref", 'not our ref', 'reference is not a tree')),
        # Explicit local failures take precedence over secondary pack/RPC symptoms.
        ('local-repository', ('not a git repository', 'detected dubious ownership', 'unable to create',
                              'no space left on device', 'disk quota exceeded', 'read-only file system')),
        ('transport', ('connection timed out', 'failed to connect', 'connection reset', 'remote end hung up',
                       'remote: internal server error', 'rpc failed; curl', 'curl 92', 'http/2 stream',
                       'early eof', 'fetch-pack: unexpected disconnect', 'protocol error: bad pack header')),
    ]:
        if any(marker in text for text in texts for marker in markers):
            return name
    if any(_HTTP_TRANSPORT.search(text) for text in texts):
        return 'transport'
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
    except OSError:
        raise GitError(stage, None, 'process-unavailable') from None


def run(command, cwd=None, input=None, stage='git'):
    with operation(stage):
        return subprocess.run(command, cwd=cwd, input=input, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True).stdout
