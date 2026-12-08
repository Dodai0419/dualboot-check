<div align="center">

# dualboot-check

**Find out in two seconds whether Linux will install next to Windows on your PC, and which Linux fits it.**

hop showed that installing Linux next to Windows can be one click, after a long list of checks. gputaskman showed what Windows knows about your graphics card. dualboot-check runs those checks on their own, read-only, so you or your agent know the answer before anything touches the disk.

Works with **Claude Code** and **Codex**.

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg) ![Status: prototype](https://img.shields.io/badge/status-prototype-orange.svg) [![CI](https://github.com/Dodai0419/dualboot-check/actions/workflows/ci.yml/badge.svg)](https://github.com/Dodai0419/dualboot-check/actions/workflows/ci.yml)

<img src="docs/gaming-desktop.svg" alt="dualboot-check report for a gaming desktop: ready with steps first; BitLocker on, Secure Boot on, Fast Startup on, NVIDIA graphics; Ubuntu, Mint, Fedora and others fit as they are" width="820">

<sub>Real output for <code>examples/1-gaming-desktop.json</code>, drawn as a terminal window.</sub>

</div>

## Install in Claude Code

```bash
/plugin marketplace add Dodai0419/dualboot-check
/plugin install dualboot-check@dualboot-check
```

Codex: `git clone https://github.com/Dodai0419/dualboot-check && cp -r dualboot-check/skills/* ~/.codex/skills/`

Then ask: *"can I dual boot Linux on this PC?"*


## Use with Codex
```bash
codex plugin marketplace add Dodai0419/dualboot-check
```
Or copy the skill: `git clone https://github.com/Dodai0419/dualboot-check && cp -r dualboot-check/skills/* ~/.codex/skills/`, or copy `AGENTS.md` into your project root.

## Quick start

```bash
git clone https://github.com/Dodai0419/dualboot-check && cd dualboot-check
python dualboot_check.py
```

Python 3 standard library only (tested on 3.11). Windows 10 or 11. No admin rights needed, nothing is changed.

Output for the bundled hybrid laptop (`python dualboot_check.py --facts examples/2-hybrid-laptop.json`):

```
dualboot-check: Dell Inc. XPS 15 9530

  [ ok ] UEFI firmware
  [ ok ] Intel or AMD processor
  [ ok ] GPT disk (RAID)
  [todo] RAID or Intel RST mode
           Most Linux installers cannot see a drive set up this way. Switching to AHCI needs care so Windows still starts: look up the steps for this PC first.
  [ ok ] Room for Linux: about 181 GB
  [todo] BitLocker is on
           Changing the startup menu can make Windows ask for the recovery key. Save it first: account.microsoft.com/devices/recoverykey
  [todo] Secure Boot is on
           Fine for Ubuntu, Mint, Fedora and most others. Pop!_OS, CachyOS, Arch and Omarchy need it turned off in the BIOS.
  [todo] Windows is waiting to restart
           Restart and let the update finish before you start the installer.
  [todo] On battery (41%)
           Plug in the charger: losing power while the disk changes could stop Windows starting.
  [ ok ] 15.7 GB of memory
  [todo] NVIDIA graphics (hybrid laptop)
           Intel(R) Iris(R) Xe Graphics, NVIDIA GeForce RTX 4060 Laptop GPU. Linux works out of the box on the open driver, but games and CUDA want NVIDIA's own driver: tick 'third-party drivers' in the Ubuntu or Mint installer; with Secure Boot on, set the MOK password it asks for and confirm it at the next restart. The installer runs on the built-in graphics; the NVIDIA card is used after the driver is in.

Verdict: READY, WITH STEPS FIRST
Fits this PC as it is: none
After a change: Ubuntu (switch the drive to AHCI); Linux Mint (switch the drive to AHCI); Pop!_OS (turn Secure Boot off, switch the drive to AHCI); Zorin OS (switch the drive to AHCI); Fedora Workstation (switch the drive to AHCI); elementary OS (switch the drive to AHCI); Debian (switch the drive to AHCI); Xubuntu (switch the drive to AHCI); Lubuntu (switch the drive to AHCI); CachyOS (turn Secure Boot off, switch the drive to AHCI); Arch Linux (turn Secure Boot off, switch the drive to AHCI); Omarchy (turn Secure Boot off, refuses BitLocker, switch the drive to AHCI)
Boot menu key on this PC: F12
Nothing was changed.
```

## The problem

- Linux installers fail in ways that look like nothing happened: the PC just starts Windows again. Usually it was Secure Boot, BitLocker, Intel RST or Fast Startup, and you only find out after making a USB stick.
- The answers are spread over four Windows tools (msinfo32, Disk Management, Settings, Device Manager), and some of them need admin.
- "Which Linux should I pick?" depends on things you cannot see from the download page: Secure Boot state, a hybrid NVIDIA laptop, BitLocker, room on C:.

## The solution

| Idea | Fixes |
|------|-------|
| **hop's checks, without the installer** | Legacy BIOS, ARM, MBR disk, virtual disk, NTFS, disk health, BitLocker state, RAID/RST, Fast Startup, pending update restart, battery, memory, room on C: and Secure Boot, in one report |
| **The graphics card, by vendor ID** | NVIDIA, hybrid Intel+NVIDIA, AMD or Intel, read the way gputaskman names them, with the driver advice that follows (third-party drivers, MOK password with Secure Boot on) |
| **Systems that fit this PC** | 12 systems from hop's catalog, each marked "fits as it is" or with what it needs (Secure Boot off, BitLocker off, AHCI, more room, more memory) |
| **Read-only and no admin** | The probe only reads CIM classes, two registry values and one Explorer property. A test checks it contains no command that changes anything |
| **Fast** | The storage facts are read straight through CIM, not through the Storage module: about 2 s instead of 10.6 s for the same facts |

## Gallery

All three are real output for the bundled example PCs. Run them with `python dualboot_check.py --demo`.

**Gaming desktop, NVIDIA, BitLocker and Secure Boot on** (top of this page): ready, with steps first. Eight systems fit as they are; Pop!_OS, CachyOS, Arch and Omarchy need Secure Boot off; Omarchy also refuses BitLocker.

**Hybrid laptop in Intel RST mode, on battery, update waiting:**

<img src="docs/hybrid-laptop.svg" alt="dualboot-check report for an XPS 15 laptop: RST mode, battery, pending restart, hybrid NVIDIA; every system needs the drive switched to AHCI" width="820">

**A 2011 laptop in Legacy BIOS on an MBR disk:**

<img src="docs/old-laptop.svg" alt="dualboot-check report for an old HP laptop: blocked by Legacy BIOS and the MBR disk, 3.9 GB of memory" width="820">

## What it checks

| Check | Level when it fails | Where the rule comes from |
|---|---|---|
| UEFI firmware (not Legacy BIOS) | STOP | hop `System.ps1` |
| Intel or AMD processor (not ARM) | STOP | hop `System.ps1` |
| Windows disk is GPT, not MBR | STOP | hop `Drives.ps1` |
| Windows not on a virtual disk or Storage Spaces | STOP | hop `Drives.ps1` |
| C: is NTFS and healthy, disk healthy | STOP | hop `Drives.ps1` |
| BitLocker not encrypting or decrypting C: | STOP | hop `Drives.ps1` |
| Room for Linux: free space minus 8 GB for Windows, 1 GB margin and 6 GB for the installer, at least 25 GB | STOP | hop `Common.ps1`, `Disk.ps1` |
| RAID or Intel RST (bus type, or controller name) | todo | hop `System.ps1` |
| BitLocker on: save the recovery key | todo | hop `System.ps1` |
| Secure Boot on: which systems need it off | todo | hop `SecureBoot.ps1`, `Catalog.ps1` |
| Fast Startup on | todo | hop `System.ps1` |
| Windows waiting to restart for an update | todo | hop `System.ps1` |
| On battery | todo | hop `System.ps1` |
| Under 4 GB of memory | todo | hop `System.ps1` |
| NVIDIA, hybrid, AMD or Intel graphics | todo or ok | vendor table from gputaskman `dxgi.py` |

Anything Windows does not report is shown as `[ ?? ]` and makes the verdict `unclear`. It is never guessed as fine.

## Use it from an agent

```bash
python dualboot_check.py --json
```

```json
{
 "verdict": "ready, with steps first",
 "pc": "Micro-Star International Co., Ltd. MS-7D75",
 "checks": [{"level": "warn", "check": "Secure Boot is on", "detail": "Fine for Ubuntu, Mint, Fedora ..."}],
 "linux_room_gb": 625,
 "boot_menu_key": "F11",
 "systems": [{"name": "Ubuntu", "pitch": "Most popular", "fits": true, "needs": []},
             {"name": "Pop!_OS", "pitch": "Gaming", "fits": false, "needs": ["turn Secure Boot off"]}],
 "admin": false
}
```

Exit codes: 0 not blocked, 1 blocked, 2 bad input (missing or invalid `--facts` file, or the PC could not be read). `--demo` always exits 0.

Checking a friend's PC from yours: on their PC run `python dualboot_check.py --save facts.json`, send the file, and run `python dualboot_check.py --facts facts.json` anywhere.

## Why this instead of the sources

| | hop | gputaskman | dualboot-check |
|---|---|---|---|
| Job | installs Linux next to Windows | shows what is using your GPU | says whether Linux will install, and which one |
| Changes your PC | yes, after its checks pass (that is its job) | no | **never** |
| Needs admin | yes | no | no (admin only sharpens the room estimate) |
| GPU-aware advice | no | GPU only, not Linux | yes |
| Answer for an agent | GUI app | TUI | text or JSON, exit codes |

**Use hop** when you are ready to install: it does the whole job, including making room and the boot menu. **Use dualboot-check** first, to know whether you are ready, and to let an agent answer "can I?" without touching anything.

## Benchmarks

Windows 11, Python 3.11, laptop, each probe in a fresh PowerShell, 3 runs, twice. Run it yourself with `python bench/bench.py`. Times depend heavily on how busy the machine is, so both an idle run and a busy run are shown.

| | hop-style cmdlets | dualboot-check |
|---|---|---|
| Read the PC's facts (idle machine) | 10.2 to 11.7 s | 2.1 to 2.6 s |
| Read the PC's facts (busy machine) | 14.2 to 20.3 s | 5.1 to 12.2 s |
| Apply the rules to the facts (1000 warm calls) | not applicable | 0.03 ms idle, 0.12 ms busy |
| Code for the checks | 640 lines of PowerShell (`System.ps1`, `Drives.ps1`, `SecureBoot.ps1`), inside a 4,108-line engine and a 4,872-line C# app | 262 lines of Python, one file |
| Dependencies | .NET 8 app, admin | Python standard library |

"hop-style cmdlets" is the same set of read-only queries hop's engine makes (`Get-Partition`, `Get-Disk`, `Get-Volume`, `Win32_*`, `Confirm-SecureBootUEFI`, ...), run as a script in `bench/bench.py`. hop itself was not run: it is an installer that needs admin and changes disks. Most of the difference is `Get-Partition` loading the Storage module; dualboot-check reads the same `MSFT_Partition`, `MSFT_Disk` and `MSFT_Volume` classes directly. In hop the checks are a few seconds of a much longer install, so this matters for a quick answer, not for hop.

## Known limits

- Checks the drive Windows is on (C:). A second internal drive with free space is not looked at yet; hop can use one.
- Without admin, the room is estimated from free space. Unmovable files can make Windows refuse to shrink as far; run as administrator for Windows' own limit.
- Does not read an ISO, so it cannot tell whether a specific download is signed for Secure Boot (hop does this when installing).
- BitLocker state comes from Explorer's property; on some editions it reports nothing and the check is skipped.
- Windows only for the live check. `--facts` works anywhere.

## Inspired by

- [Arjun-Ingole/hop](https://github.com/Arjun-Ingole/hop) (MIT) - the pre-install checks, their wording, the size constants (8 GB Windows reserve, 25 GB minimum), the boot-menu keys and the system catalog flags.
- [shanselman/gputaskman](https://github.com/shanselman/gputaskman) (MIT) - the GPU vendor table and the idea of telling people what their graphics card really is.

## Roadmap

- [ ] Look at second internal drives and unallocated space, as hop does.
- [ ] Read a downloaded ISO's boot loader signature against the PC's Secure Boot list.
- [ ] Laptop model notes for RST to AHCI switching.

## License

MIT. See [LICENSE](LICENSE) and [NOTICE](NOTICE) for the hop and gputaskman notices.
