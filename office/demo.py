"""Synthetic demo scene (OFFICE_DEMO=1, empty database): one task of each state the panel must show."""
import json


def seed(mem) -> None:
    if mem.tasks(1):
        return
    s = mem.step
    # parallel specialists, still at work
    t = mem.new_task("Compare five agent-office repos with ours and list what we lack")
    s(t, "secretary", "plan", "github_scout and code_comparator in parallel")
    s(t, "github_scout", "start", "find five similar agent-office repos")
    s(t, "code_comparator", "start", "compare their features with ours")
    # a tool failed: the task is not done
    t = mem.new_task("Post the launch caption on Instagram")
    s(t, "content_creator", "tool", "ig_draft_post({...}) → error: OSError: disk is read-only")
    mem.finish_task(t, "partial", "Tool failed: ig_draft_post. This step is not done.")
    # a ready draft
    t = mem.new_task("Find tomorrow's meeting clash and draft a note to Emma")
    s(t, "time_manager", "tool", "cal_events(tomorrow) → 'Design review' 14:00-15:00 overlaps 'Lab' 14:30-16:00")
    s(t, "gmail", "output", json.dumps({"type": "draft", "id": "demo-1", "to": "emma.carter@example.com",
                                         "subject": "Moving our 14:00 design review", "path": "data/demo-out/drafts/demo-1.json"}))
    mem.finish_task(t, "done", "Clash found (Design review vs Lab, 14:30). Draft to Emma is ready; nothing was sent.")
    # waits for the user's approval
    t = mem.new_task("Send Emma the meeting change")
    aid = mem.request_approval(t, "gmail", "mail_send", {"to": "emma.carter@example.com",
                                                          "subject": "Moving our 14:00 design review",
                                                          "body": "Hi Emma, can we move the design review to 16:30 tomorrow? Alfred"})
    s(t, "gmail", "approval", f"approval #{aid} requested: mail_send")
    mem.finish_task(t, "waiting_approval", "Waiting for your approval to send.")
