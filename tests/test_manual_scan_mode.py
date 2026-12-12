"""Exercise the actual workflow mode-selection shell, without a network or scan."""
import os,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class ManualScanMode(unittest.TestCase):
 def test_manual_override_and_daily_guard(self):
    workflow=(ROOT/'.github/workflows/scan.yml').read_text()
    block=re.search(r'id: scan-mode\n[\s\S]*?        run: \|\n((?:          [^\n]*\n)+)',workflow)[1]
    script='\n'.join(line[10:] for line in block.splitlines())
    self.assertIn("github.ref == 'refs/heads/main'",workflow)
    self.assertIn("group: psicoavvisi-scan",workflow)
    self.assertIn('cancel-in-progress: false',workflow)
    with tempfile.TemporaryDirectory() as tmp:
      folder=Path(tmp);(folder/'site').mkdir()
      (folder/'python3').write_text('#!/bin/sh\nprintf guard >> "$GUARD_LOG"\nexit 0\n')
      (folder/'curl').write_text('#!/bin/sh\nexit 1\n')
      for name in ('python3','curl'):(folder/name).chmod(0o755)
      output=folder/'out';guard=folder/'guard'
      env={**os.environ,'PATH':str(folder)+':'+os.environ['PATH'],'RUNNER_TEMP':tmp,
           'GITHUB_OUTPUT':str(output),'GUARD_LOG':str(guard),'GITHUB_RUN_ID':'test','BEFORE':''}
      for event,mode,expected,checked in [('workflow_dispatch','force_scan','scan',False),
             ('workflow_dispatch','scan','publish_only',True),('schedule','','publish_only',True),
             ('workflow_dispatch','publish_only','publish_only',False)]:
        output.write_text('');guard.unlink(missing_ok=True)
        subprocess.run(['bash','-e','-c',script],cwd=folder,env={**env,'EVENT':event,'REQUESTED_MODE':mode},check=True,capture_output=True)
        self.assertIn('mode='+expected,output.read_text().splitlines())
        self.assertEqual(guard.exists(),checked)
