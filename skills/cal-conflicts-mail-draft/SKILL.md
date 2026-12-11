---
name: cal-conflicts-mail-draft
description: Workflow that succeeded 3 times: time_manager:cal_conflicts > gmail:mail_draft.
signature: time_manager:cal_conflicts > gmail:mail_draft
status: active
---
# cal-conflicts-mail-draft

Use when a task needs the same steps:

1. time manager calls `cal_conflicts`
2. gmail calls `mail_draft`

Check each result before the next step. Irreversible tools still need approval.
