# ADR-002: How Handover Is Rolled Out to Users

**Status:** Superseded by ADR-003 (GitHub). Kept for the reasoning.
**Date:** 2026-11-24
**Deciders:** Plugin owner (you), BIM lead (pilot group). IT only to confirm a folder and to allow the installer.

---

## Context

Handover (ADR-001) works on your PC. It now has to reach colleagues on Revit 2024 or later, on shared and standalone models. Most of them aren't technical, and the setup has to be **as easy as possible**. You also need to **keep developing it**: build new features, test them yourself, then push updates to everyone without visiting their PCs.

---

## Decision

### Everything lives in one shared folder that people can already open

"Read access to a share" just means **being able to open files in a network folder**. Everyone already has this for the project drive. So instead of asking IT for a new folder, put Handover in a folder staff **already open every day**, e.g. the office's BIM standards or Revit library folder:

```
\\server\BIM\Handover\                 <- shared folder (path goes in tools\share.txt)
├─ Install Handover.bat                <- what users double-click, once
├─ install_handover.ps1
├─ installers\pyRevit_<ver>_signed.exe <- you put the pyRevit installer here, once
├─ Handover.extension\                 <- the plugin everyone loads
└─ _previous\                          <- automatic backups, for rollback
```

The only condition: **only you** (or the BIM team) can change files there. Staff only need to open them. Most BIM/standards folders are already set up that way.

### Users: one double-click, once

`Install Handover.bat`:
1. Installs pyRevit for that user if it's missing. pyRevit's per-user installer needs **no admin rights**.
2. Attaches pyRevit to their Revit 2024+ versions.
3. Points pyRevit at the shared folder.

Then they reopen Revit and the Handover tab is there. From then on they never do anything again: updates arrive by themselves.

### You: develop locally, release with a double-click

```
 Desktop\software\revit\plugin  (your copy, only your Revit loads it)
     │  edit → pyRevit ▸ Reload → test in Revit → bump __version__
     ▼
 tools\Release Handover.bat ──► backs up the old version to _previous\, copies the new one to the shared folder
     ▼
 Everyone gets it the next time they open Revit
```

- Your Revit loads **your Desktop copy**, so you can break things without affecting anyone.
- Colleagues load **the shared folder**, which only changes when you release.
- To roll back: copy the folder from `_previous\` back over `Handover.extension`.

---

## What's actually required now

| Requirement | Who | New work? |
|---|---|---|
| Revit 2024 or later | Already in place | No |
| A shared folder staff can open and only you can change | Use an existing BIM/standards folder | **Probably none.** Confirm with IT in one email. |
| pyRevit | Installed automatically by `Install Handover.bat` | No (unless IT blocks it, see below) |
| Double-click `Install Handover.bat` once | Each user | 30 seconds |

**Removed from rev 1:**
- IT installing pyRevit on every PC
- IT creating a new folder with special permissions
- Users typing PowerShell commands

**Not requirements, just normal conditions:**
- Being able to save to the output folder
- Enough temp space and RAM for a second copy of the model
- Autodesk sign-in for ACC models

All of these already apply for anyone who works on those models.

### The one thing that might need IT

Some offices block unknown programs or scripts (AppLocker / Defender policies). If `Install Handover.bat` is blocked, ask IT to either:
- allow the pyRevit installer and the setup script, or
- install pyRevit themselves, and let users run the .bat for the remaining steps.

Test on one colleague's PC first to find out.

---

## Options Considered

| Option | User effort | Your effort to update | Requirements | Verdict |
|---|---|---|---|---|
| **A. Existing shared folder + double-click setup** | One double-click | Double-click release | A folder people can already open | **Chosen** |
| B. Git repo + `pyrevit extend` | Type a command; click Update for each release | Commit and push | Repo hosting; login tokens on every PC (private repo) | Too much for non-technical users |
| C. SharePoint/OneDrive synced folder | Sync the library | Copy files | OneDrive "online-only" files break pyRevit loading | Rejected |
| D. Copy the plugin to each PC | Nothing | Visit every PC for every update | None | Rejected: updates don't scale |
| E. Rewrite as a compiled C# add-in (no pyRevit) | Run an installer | Build in Visual Studio; installer per release | Admin rights to install | Rejected: much harder to develop and update |

**Why A:** it's the only option where both users and you do nothing more than a double-click, and it adds no new accounts, tools or permissions.

**Optional for you, invisible to users:** run `git init` in the plugin folder and commit before each release. That gives you a full history of every change, so you can see what changed between versions or undo a bad edit. Users never see Git.

---

## Trade-off Analysis

- **Automatic updates vs control:** everyone gets a release at once, including any bugs. That's why you test on your own copy first, release outside busy hours, and can roll back from `_previous\`.
- **The installer brings in pyRevit:** convenient, but pyRevit then becomes part of what you support. Pin one tested pyRevit version in `installers\` and only update it after testing.
- **The shared folder path is saved on each PC:** if IT ever moves it, everyone double-clicks the setup again from the new location.

---

## Consequences

**Easier:** onboarding is one double-click; updates are one double-click for you and nothing for users; no IT tickets in the normal case.
**Harder:** people off the office network need a VPN to load Handover. Its files live on the shared folder, so without network access Revit opens without the Handover tab.
**Revisit:** if many people work remotely without VPN, look at option B (Git) for them.

---

## Action Items

1. [ ] Pick the shared folder (an existing BIM/standards folder) and put its path in `tools\share.txt`. The current value `\\server\BIM\Handover` is a placeholder.
2. [ ] Download the **per-user** pyRevit installer (the same version you have, 6.4) from github.com/pyrevitlabs/pyRevit/releases into `<shared folder>\installers\`.
3. [ ] Test a full export yourself on Revit 2024, 2025 and 2026.
4. [ ] Double-click `tools\Release Handover.bat`.
5. [ ] Pilot: 3–5 colleagues double-click `Install Handover.bat`. Watch one person do it, to catch blocked scripts.
6. [ ] Collect their transmittal logs for 2–3 weeks; fix, bump `__version__`, release.
7. [ ] Release `1.0.0` and send the office a short note: "Double-click `\\server\BIM\Handover\Install Handover.bat`, then reopen Revit."
