"""The finished page of a pick or an update stands on screen until the person closes it (v0.6.27 final; beta.6's live
acceptance, W4 - the requests and the sources: tests/test_finished_page_stands.py).

The setup window is compiled from the shipped sources and shown off screen, its finished page over a stand-in Dashboard,
with a runner that ends well at once; then each way the page could end without the person is tried on it - the Dashboard
minimized under it, another program's WM_CLOSE to the page, another program's WM_CLOSE to the Dashboard, the page hidden
outright - and the person closes it 1.5 s later. The loop follows the window as SettingsForm.InstallPick and
InstallUpdate do. Nothing is installed.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from test_finished_page_stands import CSC, POWERSHELL, build, run_probe  # noqa: E402

# The setup window's finished page over a stand-in Dashboard, shown off screen, and what each way a page could end
# without the person does to it. -How: owner (the Dashboard minimized), wmclose (another program's WM_CLOSE to the page),
# ownerclose (another program's WM_CLOSE to the Dashboard), hidden (the page hidden outright: a loop that ends anyway).
WINDOW = r"""
param([string]$How)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
# A failing probe fails its test: never a dialog on the desktop waiting for someone (every handler below exits with 3).
[System.Windows.Forms.Application]::SetUnhandledExceptionMode([System.Windows.Forms.UnhandledExceptionMode]::ThrowException)
function Stop-Probe([object]$Problem) { [Console]::Error.WriteLine('probe failed: ' + $Problem); [Environment]::Exit(3) }
$asm = [Reflection.Assembly]::LoadFile($env:CAR_EXE)
$script:any = [Reflection.BindingFlags]'Static,Instance,NonPublic,Public'
Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
using System; using System.Threading; using System.Runtime.InteropServices;
public static class CarFinishedRunner {
    public static int Run(object flow, Action<string> line, Action<double> unpacked) {
        line("  Installing"); Thread.Sleep(300); line("  Checking the installation"); return 0;
    }
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, int m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
}
'@
$flowType = $asm.GetType('CodexAutoResume.InstallerFlow', $true)
$script:windowType = $asm.GetType('CodexAutoResume.InstallerWindow', $true)
if ($null -eq $script:windowType.GetProperty('Shut', $script:any)) { Stop-Probe 'InstallerWindow has no Shut' }
$flow = [Activator]::CreateInstance($flowType, $script:any, $null,
                                    [object[]]@('update', 'C:\Users\ExampleUser\.codex-auto-resume', 'advanced', 'advanced', '0.6.26'), $null)
$flowType.GetField('Another', $script:any).SetValue($flow, $true)
$words = [Activator]::CreateInstance($asm.GetType('CodexAutoResume.InstallerWords', $true), $script:any, $null, [object[]]@($null, 'en'), $null)
$runner = [Delegate]::CreateDelegate($script:windowType.GetNestedType('Runner', $script:any), [CarFinishedRunner].GetMethod('Run'))
$script:window = [Activator]::CreateInstance($script:windowType, $script:any, $null, [object[]]@($flow, $words, $null, $runner, $null, $null), $null)
$script:owner = New-Object System.Windows.Forms.Form
$script:owner.ShowInTaskbar = $false
$script:owner.StartPosition = 'Manual'; $script:owner.Location = New-Object System.Drawing.Point(-4000, -4000)
$script:window.StartPosition = 'Manual'; $script:window.Location = New-Object System.Drawing.Point(-4000, -3000)
$script:how = $How
$script:acted = $null
$script:personClosed = $false
$script:r = @{ how = $How; returns_before_person = 0 }
function Get-Window([string]$Name) { return $script:windowType.GetProperty($Name, $script:any).GetValue($script:window) }
$script:owner.add_Shown({
  try {
    $script:tick = New-Object System.Windows.Forms.Timer; $script:tick.Interval = 100
    $script:tick.add_Tick({
      try {
        if ($null -eq $script:acted) {
          if ((Get-Window 'Running') -or (Get-Window 'Page') -ne 'finish') { return }
          $script:acted = Get-Date
          if ($script:how -eq 'owner') { [void][CarFinishedRunner]::ShowWindow($script:owner.Handle, 6) }
          elseif ($script:how -eq 'wmclose') { [void][CarFinishedRunner]::PostMessage($script:window.Handle, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) }
          elseif ($script:how -eq 'ownerclose') { [void][CarFinishedRunner]::PostMessage($script:owner.Handle, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) }
          else { $script:window.Hide() }
          return
        }
        if (((Get-Date) - $script:acted).TotalMilliseconds -lt 1500 -or $script:personClosed) { return }
        # What stands 1.5 s after it, and then the person's close (its Finish button: the window's own Close).
        $script:r.visible_after = $script:window.IsHandleCreated -and [CarFinishedRunner]::IsWindowVisible($script:window.Handle)
        $script:r.owner_open = -not $script:owner.IsDisposed
        $script:personClosed = $true
        $script:tick.Stop()
        $script:window.Close()
      } catch { Stop-Probe $_ }
    })
    $script:tick.Start()
    # As SettingsForm.InstallPick and InstallUpdate follow the window: shown again until it was closed.
    $shows = 0
    while ($shows -lt 4 -and -not $script:window.IsDisposed -and -not $script:owner.IsDisposed) {
      $shows++
      $null = $script:window.ShowDialog($script:owner)
      if (-not $script:personClosed) { $script:r.returns_before_person++ }
      if ([bool](Get-Window 'Shut')) { break }
      if ([CarFinishedRunner]::ShowWindow($script:owner.Handle, 9)) { }
    }
    $script:r.shut = [bool](Get-Window 'Shut')
    $script:r.closed_by_person = $script:personClosed
    $script:r.code = Get-Window 'Code'
    $script:r.page = Get-Window 'Page'
    if (-not $script:owner.IsDisposed) { $script:owner.BeginInvoke([Action]{ $script:owner.Close() }) | Out-Null }
  } catch { Stop-Probe $_ }
})
[System.Windows.Forms.Application]::Run($script:owner)
$script:r | ConvertTo-Json -Compress
"""



@unittest.skipUnless(os.name == "nt" and CSC.is_file() and POWERSHELL.is_file(),
                     "needs Windows, the in-box compiler and PowerShell")
class WindowTests(unittest.TestCase):
    HOWS = ("owner", "wmclose", "ownerclose", "hidden")

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        work = Path(cls.folder.name)
        exe, cls.built = build(work)
        cls.answers, cls.failures = {}, {}
        for how in cls.HOWS:
            if cls.built.returncode != 0:
                cls.failures[how] = cls.built.stdout[-3000:]
                continue
            probe = work / ("window-%s.ps1" % how)
            probe.write_text(WINDOW, encoding="utf-8-sig")
            result = run_probe(probe, ["-How", how], 90, CAR_EXE=str(exe))
            lines = result.stdout.strip().splitlines()
            if result.returncode == 0 and lines:
                cls.answers[how] = json.loads(lines[-1])
            else:
                cls.failures[how] = (result.stderr or result.stdout)[-3000:]

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def answer(self, how: str) -> dict:
        if how not in self.answers:
            self.fail("the probe did not run: " + self.failures.get(how, ""))
        return self.answers[how]

    def assert_stood_until_the_person_closed_it(self, seen: dict):
        self.assertEqual((seen["code"], seen["page"]), (0, "finish"))
        self.assertTrue(seen["closed_by_person"] and seen["shut"], seen)
        self.assertEqual(seen["returns_before_person"], 0, "the page's loop ended before the person closed it: %s" % seen)

    def test_the_dashboard_minimized_under_the_finished_page_does_not_hide_it(self):
        seen = self.answer("owner")
        self.assert_stood_until_the_person_closed_it(seen)
        self.assertTrue(seen["visible_after"], seen)

    def test_another_programs_close_leaves_the_finished_page_standing(self):
        seen = self.answer("wmclose")
        self.assert_stood_until_the_person_closed_it(seen)
        self.assertTrue(seen["visible_after"], seen)

    def test_the_dashboards_own_close_leaves_the_finished_page_and_the_dashboard_standing(self):
        seen = self.answer("ownerclose")
        self.assert_stood_until_the_person_closed_it(seen)
        self.assertTrue(seen["visible_after"] and seen["owner_open"], seen)

    def test_a_finished_page_hidden_outright_is_shown_again_until_it_was_closed(self):
        seen = self.answer("hidden")
        self.assertEqual((seen["code"], seen["page"]), (0, "finish"))
        self.assertTrue(seen["closed_by_person"] and seen["shut"], seen)
        self.assertEqual(seen["returns_before_person"], 1, "hidden, its loop ended once and it was shown again: %s" % seen)
        self.assertTrue(seen["visible_after"], seen)



if __name__ == "__main__":
    unittest.main()
