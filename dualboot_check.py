#!/usr/bin/env python3
"""dualboot-check: find out in seconds whether Linux will install next to Windows on this PC.

Read-only. Runs the checks hop makes before it touches a disk (UEFI, ARM, GPT, BitLocker, RAID/RST,
Fast Startup, pending restarts, battery, memory, room on C:, Secure Boot) and reads the graphics
cards the way gputaskman names them, then says which Linux systems fit this PC. No admin needed.
"""
import argparse, json, os, subprocess, sys

# Vendor IDs as gputaskman's dxgi.py names them (MIT).
VENDORS = {0x10DE: "NVIDIA", 0x1002: "AMD", 0x8086: "Intel", 0x1414: "Microsoft", 0x5143: "Qualcomm"}
WINDOWS_RESERVE_GB, MIN_LINUX_GB, INSTALLER_GB, MARGIN_GB = 8, 25, 6, 1   # hop's Common.ps1, plus an ISO-sized installer
RAID_NAMES = ("Intel", "RST", "Rapid Storage", "VMD", "Volume Management", "Optane", "VROC", "RAID", "MegaRAID",
              "Smart Array", "PERC", "Adaptec")
# From hop's catalog (MIT): name, its one-word pitch, needs Secure Boot off, refuses BitLocker, least GB.
DISTROS = [
    ("Ubuntu", "Most popular", False, False, 0), ("Linux Mint", "Windows-like", False, False, 0),
    ("Zorin OS", "Windows-like", False, False, 0), ("Fedora Workstation", "Up to date", False, False, 0),
    ("elementary OS", "Mac-like", False, False, 0), ("Debian", "Rock solid", False, False, 0),
    ("Xubuntu", "Lightweight", False, False, 0), ("Lubuntu", "Lightest", False, False, 0),
    ("Pop!_OS", "Gaming", True, False, 0), ("CachyOS", "Fast, for gaming", True, False, 0),
    ("Arch Linux", "Do it yourself", True, False, 0), ("Omarchy", "Hyprland, ready to go", True, True, 33),
]
BOOT_KEYS = [("Micro-Star|MSI", "F11"), ("ASUS", "F8"), ("Hewlett|HP", "F9"),
             ("Acer|Dell|Lenovo|Gigabyte|Toshiba|Razer|Dynabook", "F12")]
BITLOCKER = {1: "on", 2: "off", 3: "encrypting", 4: "decrypting", 5: "paused", 6: "locked"}

# One PowerShell call, read-only, works without admin. Anything it cannot read comes back null.
PROBE = r"""
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
function Safe($b) { try { & $b } catch { $null } }
$cs = Get-CimInstance Win32_ComputerSystem
$sb = Safe { (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State').UEFISecureBootEnabled }
$bl = Safe { (New-Object -ComObject Shell.Application).NameSpace($env:SystemDrive + '\').Self.ExtendedProperty('System.Volume.BitLockerProtection') }
# The Storage classes are read straight through CIM: Get-Partition would load a module and cost seconds.
$ns = 'root/Microsoft/Windows/Storage'
$part = Safe { Get-CimInstance -Namespace $ns -ClassName MSFT_Partition -Filter "DriveLetter='$($env:SystemDrive.TrimEnd(':'))'" }
$disk = Safe { Get-CimInstance -Namespace $ns -ClassName MSFT_Disk -Filter "Number=$($part.DiskNumber)" }
$vol = Safe { Get-CimInstance -Namespace $ns -ClassName MSFT_Volume -Filter "DriveLetter='$($env:SystemDrive.TrimEnd(':'))'" }
$shrink = Safe { Invoke-CimMethod -InputObject $part -MethodName GetSupportedSize -ErrorAction Stop }
$bus = @{1='SCSI';3='ATA';7='USB';8='RAID';10='SAS';11='SATA';12='SD';14='Virtual';15='File Backed Virtual';16='Spaces';17='NVMe'}
$style = @{0='RAW';1='MBR';2='GPT'}; $health = @{0='Healthy';1='Warning';2='Unhealthy'}
$fs = @{4='FAT';6='FAT32';14='NTFS';15='ReFS'}
$bat = Get-CimInstance Win32_Battery | Select-Object -First 1
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
[pscustomobject]@{
  firmware = $env:firmware_type
  cpu_arch = (Get-CimInstance Win32_Processor -Property Architecture | Select-Object -First 1).Architecture
  manufacturer = $cs.Manufacturer; model = $cs.Model
  ram_gb = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
  secure_boot = $sb; bitlocker = $bl
  fast_startup = Safe { (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled }
  restart_pending = (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending') -or (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired')
  on_battery = [bool]($bat -and $bat.BatteryStatus -eq 1); battery_pct = $bat.EstimatedChargeRemaining
  disk = if ($disk) { [pscustomobject]@{ style = $style[[int]$disk.PartitionStyle]; bus = $bus[[int]$disk.BusType]; health = $health[[int]$disk.HealthStatus]; name = $disk.FriendlyName } } else { $null }
  c = if ($vol) { [pscustomobject]@{ fs = $fs[[int]$vol.FileSystemType]; health = $health[[int]$vol.HealthStatus]; size_gb = [math]::Round($vol.Size / 1GB, 1); free_gb = [math]::Round($vol.SizeRemaining / 1GB, 1) } } else { $null }
  shrink_gb = if ($shrink -and $shrink.ReturnValue -eq 0 -and $part) { [math]::Round(($part.Size - $shrink.SizeMin) / 1GB, 1) } else { $null }
  controllers = @(Get-CimInstance Win32_SCSIController | ForEach-Object { $_.Name })
  gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object { [pscustomobject]@{ name = $_.Name; pnp = $_.PNPDeviceID } })
  admin = $admin
} | ConvertTo-Json -Depth 4 -Compress
"""


def collect():
    """Facts about this PC. Windows only."""
    if os.name != "nt":
        raise OSError("dualboot-check reads a Windows PC. Elsewhere, pass --facts FILE saved on that PC with --save.")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PROBE],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if r.returncode or not r.stdout.strip():
        raise OSError("could not read this PC: " + (r.stderr.strip()[:300] or "no output from PowerShell"))
    return json.loads(r.stdout)


def gpu_vendor(pnp):
    """'PCI\\VEN_10DE&DEV_...' -> 'NVIDIA'."""
    p = (pnp or "").upper()
    i = p.find("VEN_")
    if i < 0:
        return "unknown"
    try:
        return VENDORS.get(int(p[i + 4:i + 8], 16), "unknown")
    except ValueError:
        return "unknown"


def boot_key(maker):
    import re
    return next((k for pat, k in BOOT_KEYS if re.search(pat, maker or "")), "F12, F11, F9 or Esc")


def evaluate(f):
    """Pure rules: facts in, verdict out. Each check is (level, title, detail); level is ok, warn, block or unknown."""
    checks = []
    add = lambda lvl, title, detail="": checks.append({"level": lvl, "check": title, "detail": detail})
    fw = (f.get("firmware") or "").upper()
    if fw == "UEFI":
        add("ok", "UEFI firmware")
    elif fw:
        add("block", "Legacy BIOS firmware", "The PC starts in the old Legacy BIOS mode. Installers next to Windows need UEFI.")
    else:
        add("unknown", "Firmware mode", "Windows did not say whether this PC uses UEFI.")
    if f.get("cpu_arch") == 12:
        add("block", "ARM processor", "Most Linux installers are built for Intel and AMD processors, not ARM.")
    else:
        add("ok", "Intel or AMD processor")

    d = f.get("disk") or {}
    if not d:
        add("unknown", "Windows disk layout", "Could not read the disk C: is on.")
    elif d.get("style") != "GPT":
        add("block", f"Windows disk is {d.get('style') or 'unknown'}", "Installing next to Windows needs a GPT disk; this one uses the old MBR layout.")
    elif d.get("bus") in ("File Backed Virtual", "Spaces"):
        add("block", "Windows runs from a virtual disk", "A virtual disk or Storage Spaces cannot be resized for Linux.")
    else:
        add("ok", f"GPT disk ({d.get('bus') or 'unknown bus'})", d.get("name") or "")
    if d.get("health") in ("Warning", "Unhealthy"):
        add("block", "Disk health", "Windows reports a problem with this disk. Check it before changing partitions.")
    raid = d.get("bus") == "RAID" or any(n in c and ("RAID" in c or "RST" in c or "Rapid" in c or "VMD" in c or "Optane" in c)
                                        for c in f.get("controllers") or [] for n in RAID_NAMES)
    if raid:
        add("warn", "RAID or Intel RST mode", "Most Linux installers cannot see a drive set up this way. Switching to AHCI needs care so Windows still starts: look up the steps for this PC first.")

    c = f.get("c") or {}
    if c and c.get("fs") != "NTFS":
        add("block", f"C: is {c.get('fs')}", "Windows can only shrink NTFS drives.")
    if c.get("health") in ("Warning", "Unhealthy"):
        add("block", "C: health", "Run chkdsk C: /f in an administrator terminal and restart first.")
    room = None
    if c:
        room = c["free_gb"] - WINDOWS_RESERVE_GB - MARGIN_GB - INSTALLER_GB
        if f.get("shrink_gb") is not None:
            room = min(room, f["shrink_gb"] - MARGIN_GB - INSTALLER_GB)
        room = max(0, int(room))
        how = "Windows' own shrink limit" if f.get("shrink_gb") is not None else "free space; run as administrator for Windows' exact shrink limit"
        if room >= MIN_LINUX_GB:
            add("ok", f"Room for Linux: about {room} GB", f"{c['free_gb']} GB free on C:, keeping {WINDOWS_RESERVE_GB} GB for Windows and {INSTALLER_GB} GB for the installer ({how}).")
        else:
            add("block", f"Room for Linux: about {room} GB", f"Linux wants at least {MIN_LINUX_GB} GB. Free up space on C: ({c['free_gb']} GB free now) or use a second internal drive.")
    else:
        add("unknown", "Room on C:", "Could not read drive C:.")

    bl = BITLOCKER.get(f.get("bitlocker"))
    if bl in ("encrypting", "decrypting"):
        add("block", f"BitLocker is {bl} C:", "Wait for it to finish before resizing the drive.")
    elif bl in ("on", "locked", "paused"):
        add("warn", "BitLocker is on", "Changing the startup menu can make Windows ask for the recovery key. Save it first: account.microsoft.com/devices/recoverykey")
    elif bl == "off":
        add("ok", "BitLocker off")
    sb = f.get("secure_boot")
    if sb == 1:
        add("warn", "Secure Boot is on", "Fine for Ubuntu, Mint, Fedora and most others. Pop!_OS, CachyOS, Arch and Omarchy need it turned off in the BIOS.")
    elif sb == 0:
        add("ok", "Secure Boot off")
    else:
        add("unknown", "Secure Boot", "Windows did not say.")
    if f.get("fast_startup") == 1:
        add("warn", "Fast Startup is on", "It leaves Windows half-asleep and confuses Linux installers. Turn it off in Control Panel > Power Options > Choose what the power buttons do.")
    if f.get("restart_pending"):
        add("warn", "Windows is waiting to restart", "Restart and let the update finish before you start the installer.")
    if f.get("on_battery"):
        add("warn", f"On battery ({f.get('battery_pct')}%)", "Plug in the charger: losing power while the disk changes could stop Windows starting.")
    ram = f.get("ram_gb") or 0
    if ram and ram < 4:
        add("warn", f"{ram} GB of memory", "The live installer may be slow or fail. Lubuntu and Xubuntu need the least.")
    elif ram:
        add("ok", f"{ram:g} GB of memory")

    vendors = sorted({gpu_vendor(g.get("pnp")) for g in f.get("gpus") or []} - {"Microsoft", "unknown"})
    gpu_names = ", ".join(g.get("name") or "?" for g in f.get("gpus") or []) or "none found"
    if "NVIDIA" in vendors:
        hybrid = len(vendors) > 1
        add("warn", "NVIDIA graphics" + (" (hybrid laptop)" if hybrid else ""),
            f"{gpu_names}. Linux works out of the box on the open driver, but games and CUDA want NVIDIA's own driver: tick 'third-party drivers' in the Ubuntu or Mint installer"
            + (", or pick Pop!_OS's NVIDIA ISO with Secure Boot off" if sb != 1 else "; with Secure Boot on, set the MOK password it asks for and confirm it at the next restart")
            + (". The installer runs on the built-in graphics; the NVIDIA card is used after the driver is in." if hybrid else "."))
    elif vendors:
        add("ok", f"{' + '.join(vendors)} graphics", f"{gpu_names}. Open-source drivers ship with every major Linux; nothing to install.")
    else:
        add("unknown", "Graphics", f"{gpu_names}. Only a basic display adapter was found (a virtual machine?).")

    blocked = [x for x in checks if x["level"] == "block"]
    todo = [x for x in checks if x["level"] == "warn"]
    unknown = [x for x in checks if x["level"] == "unknown"]
    verdict = "blocked" if blocked else "unclear" if unknown else "ready, with steps first" if todo else "ready"
    picks = []
    for name, pitch, sb_off, no_bl, min_gb in DISTROS:
        why = ([] if not sb_off or sb != 1 else ["turn Secure Boot off"]) + ([] if not no_bl or bl not in ("on", "locked", "paused") else ["refuses BitLocker"])
        if min_gb and room is not None and room < min_gb:
            why.append(f"needs {min_gb} GB")
        if raid:
            why.append("switch the drive to AHCI")
        if ram and ram < 4 and name not in ("Lubuntu", "Xubuntu"):
            why.append("wants 4 GB of memory")
        if blocked:
            why.insert(0, "fix the STOP items first")
        picks.append({"name": name, "pitch": pitch, "fits": not why, "needs": why})
    picks.sort(key=lambda p: (not p["fits"], ("NVIDIA" in vendors) and p["name"] not in ("Ubuntu", "Linux Mint", "Pop!_OS")))
    return {"verdict": verdict, "pc": f"{f.get('manufacturer') or '?'} {f.get('model') or ''}".strip(), "checks": checks,
            "linux_room_gb": room, "boot_menu_key": boot_key(f.get("manufacturer")), "systems": picks,
            "admin": bool(f.get("admin"))}


MARK = {"ok": "[ ok ]", "warn": "[todo]", "block": "[STOP]", "unknown": "[ ?? ]"}


def report(r):
    lines = [f"dualboot-check: {r['pc']}", ""]
    for c in r["checks"]:
        lines.append(f"  {MARK[c['level']]} {c['check']}")
        if c["detail"] and c["level"] != "ok":
            lines.append(f"           {c['detail']}")
    fits = [p["name"] for p in r["systems"] if p["fits"]]
    lines += ["", f"Verdict: {r['verdict'].upper()}"]
    if r["verdict"] == "unclear":
        lines.append("Some checks could not be read ([ ?? ] above). Run again as administrator, or check those by hand.")
    if r["verdict"] != "blocked":
        lines.append(f"Fits this PC as it is: {', '.join(fits) or 'none'}")
        later = [f"{p['name']} ({', '.join(p['needs'])})" for p in r["systems"] if not p["fits"]]
        if later:
            lines.append(f"After a change: {'; '.join(later)}")
        lines.append(f"Boot menu key on this PC: {r['boot_menu_key']}")
    if not r["admin"]:
        lines.append("Not run as administrator: room is estimated from free space. Nothing was changed.")
    else:
        lines.append("Nothing was changed.")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dualboot-check", description="Will Linux install next to Windows on this PC? Read-only.")
    ap.add_argument("--facts", help="evaluate facts saved earlier with --save (any OS)")
    ap.add_argument("--save", help="also write the raw facts to this JSON file")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--demo", action="store_true", help="check three example PCs from examples/, then this one if it runs Windows")
    a = ap.parse_args(argv)
    if a.demo:
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples")
        for name in sorted(os.listdir(here)):
            print(f"--- example: {name}")
            print(report(evaluate(json.loads(open(os.path.join(here, name), encoding="utf-8").read()))) + "\n")
        if os.name != "nt":
            return 0
        print("--- this PC")
    try:
        facts = json.load(open(a.facts, encoding="utf-8-sig")) if a.facts else collect()
        if not isinstance(facts, dict):
            raise ValueError("facts must be a JSON object")
    except (OSError, ValueError) as e:
        print(f"dualboot-check: {e}", file=sys.stderr)
        return 2
    if a.save:
        json.dump(facts, open(a.save, "w", encoding="utf-8"), indent=1)
    r = evaluate(facts)
    print(json.dumps(r, indent=1) if a.json else report(r))
    return 0 if a.demo or r["verdict"] != "blocked" else 1


if __name__ == "__main__":
    sys.exit(main())
