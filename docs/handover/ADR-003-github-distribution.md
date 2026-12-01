# ADR-003: GitHub as the Home for Handover (Develop Anywhere, Install from a Link)

**Status:** Proposed. **Supersedes ADR-002** (the shared network folder).
**Date:** 2026-11-24
**Deciders:** Plugin owner (you). Check with IT/management whether the code may be **public** on GitHub (see Trade-offs).

---

## Context

Two new requirements change the rollout plan from ADR-002:

1. **You need to develop away from this chat and on different devices.** Your Desktop folder only lives on one PC (synced by OneDrive), and has no proper version history.
2. **Some users have no access to the office shared folder** (other accounts, other devices, remote). They need a **download link**.

A shared network folder can't meet either requirement. Something reachable from anywhere, with history, can.

---

## Decision

**Put Handover in a GitHub repository. GitHub becomes the single source of truth, for you and for every user.**

```
                         GitHub repo  github.com/<you>/Handover
                     ┌───────────────────────────────────────────────┐
                     │  dev  branch  ← work in progress (syncs your devices)
                     │  main branch  ← released versions (what users get)
                     └──────▲───────────────────────────┬────────────┘
             push / pull    │                           │  pyRevit downloads main,
     ┌──────────────────────┴───────┐                   │  then updates it automatically
     │ YOUR DEVICES                 │                   ▼
     │  PC 1: clone + Revit (test)  │        ┌───────────────────────────────┐
     │  PC 2: clone + Revit (test)  │        │ EVERY USER (any account/PC)   │
     │  Browser: small edits        │        │  1. download Install Handover.bat
     │  Claude Code on the web      │        │  2. double-click → done       │
     └──────────────────────────────┘        └───────────────────────────────┘
```

- **The repo is the `Handover.extension` folder itself.** pyRevit installs a GitHub repo as an extension, so the repo's top level has to be the extension contents. Docs and tools sit inside it; pyRevit ignores folders it doesn't recognise.
- **Two branches:**
  - `dev`: your work in progress. Push it freely, from any device.
  - `main`: releases only. Merging `dev` into `main` **is** a release.
- **Users** download `Install Handover.bat` from a link and double-click it. It works on any PC with Revit 2024+ and internet, with no admin rights and no shared folder. It:
  - installs pyRevit if missing
  - attaches pyRevit to Revit
  - installs Handover from `main`
  - turns on pyRevit's update check at Revit startup
- **Updates** reach users through pyRevit's update check at startup (or its **Update** button). Re-running the .bat also updates.

### Ways you can develop

| Where | What you need | Good for |
|---|---|---|
| Any PC with Revit | GitHub Desktop (free app) + pyRevit | Real changes plus testing in Revit |
| Any browser, even a phone | Your GitHub login | Small edits: `naming.json`, text, version number |
| Claude Code on the web (claude.ai/code), connected to the repo | Your GitHub login | Asking Claude for features from any device. It edits the `dev` branch, and you test on a PC with Revit before releasing. |
| This chat | This PC | Same as now |

Testing always needs a PC with Revit. Editing doesn't.

---

## Options Considered

| Option | Develop on other devices | Users without the shared folder | Effort for users | Verdict |
|---|---|---|---|---|
| **A. Public GitHub repo** | Yes | Yes: a download link | Download + double-click | **Chosen** (if public is allowed) |
| B. Private GitHub repo | Yes | Each user needs a GitHub account + access token | High | Only if the code must stay private |
| C. Shared network folder (ADR-002) | No | No | Double-click | Superseded |
| D. Zip on SharePoint/OneDrive link | Partly (no history) | Only staff with access to the link | Download, unzip, manual updates | No automatic updates |
| E. Private repo for dev + zip releases on a public link | Yes | Yes | Download + unzip; updates are manual | Fallback if A is refused |

---

## Trade-off Analysis

- **Public vs private:** a **public** repo is what makes the one-link install and automatic updates work for anyone. pyRevit can download it without a login.
  - **The catch:** anyone on the internet can read the code. Handover contains no passwords, client data or model files (`.gitignore` blocks `.rvt` files), only your naming rule and the tool's logic. **Ask your management before publishing.**
  - If they say no, use option E. You keep a private repo; users download a zip from a company link and update by downloading again.
- **Automatic updates vs control:** `main` reaches users on their next Revit start. You protect them by working only on `dev`, testing in Revit, and only then merging to `main`.
- **Rollback:** in GitHub Desktop, "Revert" the bad merge on `main` and push. Users get the previous version on their next update. Every past version stays in the history, so nothing is ever lost.

---

## Consequences

**Easier**
- Work from any device. Full history of every change. Undoing is one click.
- One install link for everyone, including people outside the office network.
- Claude Code on the web can work on the repo directly, away from this chat.

**Harder**
- One-time setup: a GitHub account and GitHub Desktop.
- Learning three actions: **commit**, **push**, **merge dev into main**. GitHub Desktop has buttons for all three.
- Users need internet access to github.com. Some corporate firewalls block it, so test one PC first.

**Revisit**
- Whether pyRevit's automatic update is on by default in pyRevit 6. The installer turns on the update check, but confirm on a pilot PC. If it isn't, the fallback is telling users to click **pyRevit ▸ Update**, or re-run the .bat.
- Pinning a specific pyRevit version in the installer (it currently installs pyRevit's latest release).

---

## One-time setup (you)

1. **Create a GitHub account** at github.com, if you don't have one. A work email is fine.
2. **Install GitHub Desktop** from desktop.github.com. Sign in with that account.
3. In GitHub Desktop: **File ▸ Add local repository**, then choose
   `Desktop\software\revit\plugin\Handover.extension`.
   It will say this isn't a repository yet; click **create a repository** there.
   - Name: `Handover`
   - Leave "Initialize with README" **unticked** (there's already one)
   - Click **Create repository**
4. Click **Publish repository**.
   - Untick **Keep this code private** only once you've confirmed public is allowed.
5. Note the address, e.g. `https://github.com/your-name/Handover`.
6. Open `tools\Install Handover.bat` and change the `REPO=` line to that address. Commit with the message "Set repo address" and push.
7. Create the `dev` branch: **Branch ▸ New branch ▸** `dev` **▸ Publish branch**.
8. **Your own PC:** keep loading Handover from your Desktop folder, as now. Don't also run the installer on your own PC, or you'll get two Handover tabs.

## Giving it to users

- Send them this link:
  `https://github.com/<you>/Handover/raw/main/tools/Install%20Handover.bat`
- They download the file, double-click it, and reopen Revit.
- If Windows shows "Windows protected your PC", they click **More info ▸ Run anyway**. Windows does this for any downloaded .bat file.

## Working on another device

1. Install GitHub Desktop and pyRevit, then sign in.
2. **File ▸ Clone repository ▸** `Handover`, into e.g. `Documents\software\revit\plugin\Handover.extension`.
3. Point pyRevit at the parent folder (one time):
   ```powershell
   pyrevit extensions paths add "$env:USERPROFILE\Documents\software\revit\plugin"
   ```
4. Switch to the `dev` branch and work as usual. **Before starting**, click **Fetch/Pull**. **When you stop**, commit and **Push**. That's how your devices stay in sync.
