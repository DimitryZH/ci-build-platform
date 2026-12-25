"""Report fixed Git failure metadata, never commands, URLs or stderr text."""
import subprocess
import re
from contextlib import contextmanager

STAGES = {'git', 'source-init', 'source-config', 'source-remote', 'source-fetch',
          'source-checkout', 'source-head', 'source-status', 'source-tree',
          'source-blobs', 'release-tag-fetch', 'handoff-fetch', 'release-tag-resolve',
          'release-record-read', 'full-plan-git', 'selection-plan-git', 'legacy-plan-git'}

_WINDOW = 8192
_UNSET = object()
_HTTP_TRANSPORT = re.compile(
    r'\b(?:http(?:/[0-9]+(?:\.[0-9]+)?)?\s+|http code\s*=\s*|'
    r'the requested url returned error:\s*)(?:429|5[0-9]{2})\b')


def category(stderr):
    raw = stderr if type(stderr) is bytes else b''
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


def stderr_prefixes(stderr):
    """Return only fixed ASCII line-prefix labels from bounded original windows."""
    if type(stderr) is not bytes:
        return None
    windows = ((0, stderr),) if len(stderr) <= 2 * _WINDOW else (
        (0, stderr[:_WINDOW]), (len(stderr) - _WINDOW, stderr[-_WINDOW:]))
    found = set()
    for offset, chunk in windows:
        for match in re.finditer(rb'(?:^|\n)(fatal|error|remote):', chunk):
            # Check the original boundary before the label, not before its LF.
            label_start = offset + match.start(1)
            if label_start and stderr[label_start - 1] != 10:
                continue
            found.add(match.group(1).decode('ascii'))
    return sorted(found)


# Literal, case-sensitive templates. Export only their closed identifiers.
_MESSAGE_IDS = (
    (b'fatal: unable to access ', 'url-access-failed'),
    (b'fatal: Could not read from remote repository.', 'remote-read-failed'),
    (b'fatal: fetch-pack: invalid index-pack output', 'pack-output-invalid'),
)


def stderr_message_ids(stderr):
    """Recognize fixed message families without exporting any message text."""
    if type(stderr) is not bytes:
        return None
    windows = ((0, stderr),) if len(stderr) <= 2 * _WINDOW else (
        (0, stderr[:_WINDOW]), (len(stderr) - _WINDOW, stderr[-_WINDOW:]))
    found = set()
    for offset, chunk in windows:
        for template, identifier in _MESSAGE_IDS:
            for match in re.finditer(rb'(?:^|\n)(' + re.escape(template) + rb')', chunk):
                label_start = offset + match.start(1)
                if label_start and stderr[label_start - 1] != 10:
                    continue
                found.add(identifier)
    return sorted(found)


def capture_details(stdout, stderr):
    """Only measured byte lengths; unavailable or non-byte output stays unknown."""
    stdout_bytes = len(stdout) if type(stdout) is bytes else None
    stderr_bytes = len(stderr) if type(stderr) is bytes else None
    return dict(diagnosticVersion=2, stdoutBytes=stdout_bytes, stderrBytes=stderr_bytes,
                stderrScanTruncated=stderr_bytes > 2 * _WINDOW if stderr_bytes is not None else None)


class GitError(ValueError):
    def __init__(self, stage, exit_code, reason, *, stdout=_UNSET, stderr=_UNSET,
                 include_prefixes=False, include_message_ids=False):
        self.details = dict(stage=stage, exitCode=exit_code, category=reason)
        # Existing three-argument callers keep their original v1 details/message.
        if stdout is not _UNSET or stderr is not _UNSET:
            self.details.update(capture_details(stdout, stderr))
        if include_prefixes or include_message_ids:
            self.details.update(diagnosticVersion=3, stderrPrefixes=stderr_prefixes(stderr))
        if include_message_ids:
            self.details.update(diagnosticVersion=4, stderrMessageIds=stderr_message_ids(stderr))
        super().__init__(f'Git operation failed: stage={stage}, exitCode={exit_code}, category={reason}')


@contextmanager
def operation(stage):
    if stage not in STAGES:
        raise ValueError('unsupported Git diagnostic stage')
    try:
        yield
    except subprocess.CalledProcessError as error:
        raise GitError(stage, error.returncode, category(error.stderr),
                       stdout=error.stdout, stderr=error.stderr,
                       include_message_ids=True) from None
    except OSError:
        raise GitError(stage, None, 'process-unavailable', stdout=None, stderr=None, include_message_ids=True) from None


def run(command, cwd=None, input=None, stage='git'):
    with operation(stage):
        return subprocess.run(command, cwd=cwd, input=input, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True).stdout
