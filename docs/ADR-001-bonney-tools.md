# ADR-001: One extension, Bonney Tools

**Status:** Accepted. **Date:** 2026-11-25. **Decider:** the owner.
**Supersedes:** the decision to keep Param as a plugin separate from Handover (Param's former CLAUDE.md, 2026-11-24; still in the git history).

## Context
Handover (transmittals) and Param (shared parameters) were built as two pyRevit extensions, each with its own GitHub repo,
tab, installer, release script and a hand-kept copy of the same theme files. Nothing had been rolled out to other users yet.

## Decision
Combine them into one extension, **Bonney Tools**: the owner's personal toolkit, used at the office and at home.

| Topic | Decision |
|---|---|
| Why | Fewer extensions in Revit; less work to download, install and update |
| Name | Bonney Tools; tab "Bonney Tools"; repo `bonneyandrewsd/BonneyTools`; folder `BonneyTools.extension` |
| Repo | New repo carrying both old repos' full history; old repos archived (read-only), not deleted |
| Visibility | Private until "complete", then public (so the one-link installer works) |
| Scope | Restructure plus one consistent look; no new features in this step |
| Ribbon | Panels Handover (button renamed **Transmittal**), Parameters, About |
| Version | One number for everything, starting at 1.0.0 (`lib/bonneytools/__init__.py`) |
| Naming rule | Unchanged, stays in `config/naming.json` |
| Code | `lib/bonneytools` shared (theme, compat, version, About); `lib/transmittal`, `lib/param` per tool |
| Icons | One style for every button (3D axo), plus a Bonney Tools mark for About |
| Installer | `Install Bonney Tools.bat`; removes an old Handover or Param install if found |

History was carried over by moving each old repo's files into the new layout (one commit per repo) and merging both
with `--allow-unrelated-histories`, so `git log --follow` still reaches each file's first commit.

## Consequences
- One install and one update for everyone; one theme instead of two copies drifting apart.
- Revit must be fully restarted once after switching (button folders changed).
- The old folders must not be loaded next to the new one (both define `transmittal` and `param` packages).
- pyRevit settings are stored per button name, so Transmittal starts a new `[Transmittal_config]` section: the last
  "Save to" folder is asked for once. A `cloud_region` set under Handover would need setting again (not set on the main PC).
- Version numbers restart at 1.0.0; the old Handover 0.11.1 / Param 0.5.0 numbers stay in the history.
