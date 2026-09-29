# Atlas Nightly Scheduling

**Status:** GitHub Actions `schedule` triggers abandoned as primary scheduler due to unreliable execution. External trigger via `workflow_dispatch` is now the working path.

## Why GitHub Schedule Was Abandoned

GitHub Actions scheduled workflows have no SLA and operate on a "best-effort" basis. During diagnosis on 2026-09-29:

1. **Workflow state:** `active` ✓
2. **Configuration:** Valid cron syntax on default branch ✓
3. **Observed behavior:**
   - 6 schedule-triggered runs recorded (Sep 23-28)
   - All runs delayed 4-7.5 hours past scheduled time
   - Sep 29 11:00 UTC run missing (3+ hours overdue at time of diagnosis)

**Example delays:**
```
Expected: Mon Sep 28, 11:00 UTC
Actual:   Mon Sep 28, 18:31 UTC  (7.5 hours late)

Expected: Mon Sep 28, 02:00 UTC
Actual:   Mon Sep 28, 08:31 UTC  (6.5 hours late)
```

GitHub's documentation acknowledges scheduled workflows can be delayed "during periods of high loads of GitHub Actions workflow runs" with no guaranteed execution time.

**Verdict:** This is not a fixable issue on our side. GitHub schedule will remain as fallback, but an external scheduler firing `workflow_dispatch` is required for reliable daily execution.

## External Trigger Specification

### API Request

**Method:** `POST`

**URL:**
```
https://api.github.com/repos/noahdavis1019-ship-it/atlas/actions/workflows/nightly.yml/dispatches
```

**Headers:**
```
Accept: application/vnd.github+json
Authorization: Bearer GITHUB_TOKEN_PLACEHOLDER
X-GitHub-Api-Version: 2022-11-28
```

**JSON Body (weekday nightly mode):**
```json
{
  "ref": "main",
  "inputs": {
    "mode": "nightly",
    "force_fail": "false"
  }
}
```

**JSON Body (weekend scan mode):**
```json
{
  "ref": "main",
  "inputs": {
    "mode": "scan",
    "force_fail": "false"
  }
}
```

**JSON Body (dry-run for testing):**
```json
{
  "ref": "main",
  "inputs": {
    "mode": "dry-run",
    "force_fail": "false"
  }
}
```

### Token Requirements

**Type:** Fine-grained personal access token

**Scope:**
- **Repository:** `noahdavis1019-ship-it/atlas` only
- **Permissions:** `actions: write` (nothing else)

**Security rules:**
1. **Never commit the token to this repository**
2. **Never print, echo, or log the token value**
3. **Never paste the token into a Claude Code session or any chat**
4. Store in external scheduler config only (e.g., `launchd` plist, cron environment)

### Verification

Workflow dispatch was successfully tested on 2026-09-29 at 14:22:46 UTC:

```bash
$ gh workflow run nightly.yml -f mode=dry-run -f force_fail=false
https://github.com/noahdavis1019-ship-it/atlas/actions/runs/36582227741

$ gh run view 36582227741 --json status,conclusion,event
{
  "conclusion": "",
  "event": "workflow_dispatch",
  "status": "in_progress"
}
```

Mode chosen: `dry-run` (safe during market hours - evaluates universe, submits nothing).

## Current Working Path

**launchd** (macOS) remains configured and active as the external scheduler. Do NOT unload or disable it until:
1. An external trigger has fired a real `nightly` or `scan` run successfully (not dry-run)
2. The run completed without errors
3. Candidates were committed to the repository

This ensures continuity while GitHub Actions schedule remains unreliable.

## Schedule Requirements

**Weekdays (Mon-Fri):**
- **Mode:** `nightly`
- **Time:** 07:00 ET (11:00 UTC during EST, 12:00 UTC during EDT)
- **Purpose:** Full candidate evaluation and order submission

**Weekends (Sat-Sun):**
- **Mode:** `scan`
- **Time:** 22:00 ET previous day (02:00 UTC)
- **Purpose:** Universe scan only, no order submission

## Diagnosis Commands

For future troubleshooting:

```bash
# Check workflow state
gh api repos/noahdavis1019-ship-it/atlas/actions/workflows \
  --jq '.workflows[] | select(.name == "Atlas Nightly") | {id, name, state}'

# List all runs with event types
gh api repos/noahdavis1019-ship-it/atlas/actions/workflows/364511526/runs \
  --paginate --jq '.workflow_runs[] | {created_at, event, conclusion}'

# Count runs by event type
gh api repos/noahdavis1019-ship-it/atlas/actions/workflows/364511526/runs \
  --paginate --jq '.workflow_runs[] | .event' | sort | uniq -c
```

---

**Last updated:** 2026-09-29
**Diagnosis session:** Q-6b
