"""Run the actual startup script with inert command fakes in a Linux container."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.name == 'posix' and Path('/workspace/runner/startup-script.sh').exists(),
                     'Run in the local controller image, with --network none')
class RunnerStartupTests(unittest.TestCase):
    def execute(self, mode='success'):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fakebin = root / 'bin'
            fakebin.mkdir()
            script = Path('/workspace/runner/startup-script.sh').read_text()
            for name in ('registration_token', 'removal_token', 'github_org', 'github_repo', 'runner_name'):
                script = script.replace('${' + name + '}', 'test-' + name)
            script = script.replace('/opt/github-runner', str(root / 'runner'))
            (root / 'startup.sh').write_text(script)
            trace = root / 'trace'
            fakes = {
                'apt-get': 'test "$MODE" != setup-failure',
                'id': 'exit 0', 'useradd': 'exit 0', 'usermod': 'exit 0',
                'systemctl': 'exit 0', 'chown': 'exit 0',
                'sha256sum': 'test "$MODE" != checksum-failure',
                'curl': '''case "$*" in
*project/project-id*) echo test-project;;
*instance/zone*) echo projects/test-project/zones/test-zone;;
*instance/name*) echo test-vm;;
*service-accounts/default/token*) echo '{"access_token":"short-cloud"}';;
*compute.googleapis.com*) echo delete >> "$TRACE";;
*github.com/actions/runner*) touch actions-runner.tar.gz;;
*) exit 2;;
esac''',
                'tar': '''cat > config.sh <<'EOF'
#!/bin/bash
if [ "$1" = remove ]; then
  echo deregister >> "$TRACE"
  rm -f .runner
else
  echo configure >> "$TRACE"
  touch .runner
fi
EOF
cat > run.sh <<'EOF'
#!/bin/bash
echo run >> "$TRACE"
test "$MODE" != runner-failure
EOF
chmod +x config.sh run.sh''',
                'runuser': 'shift 3; exec "$@"',
                'timeout': '''while [[ "$1" == --* || "$1" =~ ^[0-9]+[smh]$ ]]; do shift; done
if [[ "$MODE" == timeout && "$*" == *./run.sh* ]]; then
  echo timeout >> "$TRACE"; exit 124
fi
exec "$@"''',
            }
            for name, content in fakes.items():
                file = fakebin / name
                file.write_text('#!/bin/bash\nset -eu\n' + content + '\n')
                file.chmod(0o755)
            env = os.environ | {'PATH': str(fakebin) + ':' + os.environ['PATH'],
                'MODE': mode, 'TRACE': str(trace)}
            result = subprocess.run(['bash', str(root / 'startup.sh')], env=env,
                capture_output=True, timeout=10)
            events = trace.read_text().splitlines() if trace.exists() else []
            return result.returncode, events, result.stdout + result.stderr

    def test_success_deregisters_and_deletes_vm(self):
        code, events, output = self.execute()
        self.assertEqual(code, 0, output)
        self.assertEqual(events, ['configure', 'run', 'deregister', 'delete'])
        self.assertNotIn(b'test-registration_token', output)

    def test_setup_failure_still_deletes(self):
        code, events, _ = self.execute('setup-failure')
        self.assertNotEqual(code, 0)
        self.assertEqual(events, ['delete'])

    def test_checksum_failure_never_registers(self):
        code, events, _ = self.execute('checksum-failure')
        self.assertNotEqual(code, 0)
        self.assertEqual(events, ['delete'])

    def test_job_failure_still_deregisters_and_deletes(self):
        code, events, _ = self.execute('runner-failure')
        self.assertNotEqual(code, 0)
        self.assertEqual(events[-2:], ['deregister', 'delete'])

    def test_timeout_still_deregisters_and_deletes(self):
        code, events, _ = self.execute('timeout')
        self.assertEqual(code, 124)
        self.assertEqual(events[-3:], ['timeout', 'deregister', 'delete'])


if __name__ == '__main__':
    unittest.main()
