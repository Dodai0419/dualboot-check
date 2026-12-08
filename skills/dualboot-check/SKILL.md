---
name: dualboot-check
description: Check, read-only, whether Linux can be installed next to Windows on this PC - UEFI, ARM, GPT, BitLocker, RAID/Intel RST, Secure Boot, Fast Startup, pending restarts, battery, memory, room on C:, and the graphics card - then list which Linux systems fit. Use when the user asks "can I dual boot Linux", "will Ubuntu work on my PC", "is my PC ready for Linux", or before any Linux install on a Windows machine.
---

# dualboot-check

Answers "will Linux install next to Windows on this PC?" in about 2 seconds, without changing anything and without admin rights.

## When to use
- "Can I dual boot Linux on this laptop?", "Which Linux should I install?", "Why won't my PC boot the Linux USB?"
- Before running any Linux installer, hop, Rufus or Ventoy on a Windows PC.

## Commands (run from the repo folder, on the Windows PC)
```bash
python dualboot_check.py                       # check this PC
python dualboot_check.py --json                # the same, as JSON
python dualboot_check.py --save facts.json     # also keep the raw facts
python dualboot_check.py --facts facts.json    # re-check saved facts on any OS
python dualboot_check.py --demo                # three example PCs, then this one
```
Run from an administrator terminal to get Windows' exact shrink limit for C:; without admin the room is estimated from free space.

## Reading the result
- `[ ok ]` fine, `[todo]` do this first, `[STOP]` this blocks installing next to Windows, `[ ?? ]` could not be read.
- Verdict: `ready`, `ready, with steps first`, `unclear`, or `blocked`.
- "Fits this PC as it is" lists systems that need no change; "After a change" says what each other one needs (Secure Boot off, BitLocker off, AHCI, more room).

## Exit codes
- 0: not blocked (ready, steps first, or unclear). `--demo` always exits 0.
- 1: blocked.
- 2: bad input (missing or invalid `--facts` file, or the PC could not be read).

## Safety
The probe only reads: CIM classes, two registry values and one Explorer property. It never changes BitLocker, Secure Boot, Fast Startup, partitions or the boot menu. Tell the user what to change; do not change it for them unless they ask.
