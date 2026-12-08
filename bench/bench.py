"""Reads the same PC facts two ways, each in a fresh PowerShell, and times them. Windows only.

  hop-style: the cmdlets hop's engine calls (Get-Partition, Get-Disk, Get-Volume, Win32_* classes, ...)
  dualboot-check: its one probe (Storage classes read straight through CIM)

Usage: python bench/bench.py [runs]
"""
import os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dualboot_check as dc  # noqa: E402

HOP_STYLE = r"""
$ErrorActionPreference = 'SilentlyContinue'
$null = Get-CimInstance Win32_Processor | Select-Object -First 1
$null = Get-CimInstance Win32_ComputerSystem
$c = Get-Partition -DriveLetter $env:SystemDrive.TrimEnd(':')
$null = Get-Disk -Number $c.DiskNumber
$null = Get-Volume -DriveLetter $env:SystemDrive.TrimEnd(':')
$null = Get-CimInstance -Namespace 'root/CIMV2/Security/MicrosoftVolumeEncryption' -ClassName Win32_EncryptableVolume -Filter "DriveLetter='$env:SystemDrive'"
$null = try { Confirm-SecureBootUEFI } catch { $null }
$null = Get-CimInstance Win32_Battery | Select-Object -First 1
$null = @(Get-CimInstance Win32_SCSIController) + @(Get-CimInstance Win32_IDEController)
$null = Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending'
$null = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled
$null = Get-CimInstance Win32_VideoController
'done'
"""


def timed(script):
    t = time.perf_counter()
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, check=True)
    return time.perf_counter() - t


if os.name != "nt":
    sys.exit("Windows only")
runs = int(sys.argv[1]) if len(sys.argv) > 1 else 3
timed("'warm'")  # PowerShell's own first start is not counted
for label, script in (("hop-style cmdlets", HOP_STYLE), ("dualboot-check probe", dc.PROBE)):
    ts = [timed(script) for _ in range(runs)]
    print(f"{label}: {min(ts):.2f} to {max(ts):.2f} s over {runs} runs")
with open(os.path.join(os.path.dirname(dc.__file__), "examples", "2-hybrid-laptop.json")) as fh:
    facts = dc.json.load(fh)
n = 1000
t = time.perf_counter()
for _ in range(n):
    dc.evaluate(facts)
print(f"evaluate the rules: {(time.perf_counter() - t) / n * 1000:.3f} ms per PC ({n} warm runs)")
