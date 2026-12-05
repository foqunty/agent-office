---
name: haftalik-rapor
description: Format and checklist for the 3-hourly status report and the weekly 1-page CEO briefing.
---
# Weekly / status report skill

Use for the General Manager's 3-hour status report and the Monday CEO briefing.

## Steps
1. `office_status` → recent tasks, statuses, pending approvals.
2. `read_reports` (limit 20) → what every department reported since the last report.
3. `budget_status` + `spend_breakdown(by=agent)` → exact money and tokens. Copy numbers, never round them yourself.
4. `list_reminders` → open promises and deadlines.

## Output format (max 1 page)
```
# Status — <date time>
## Done            (department · item)
## In progress     (department · item · ETA)
## Blocked         (item · why · who can unblock)
## Spend           (since last report · month total · remaining · top agent)
## Next 3 priorities
## Risks / missed promises
```
Rules: one line per item; if a department reported nothing, write "no report". Flag any agent with failed tasks.
