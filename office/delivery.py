"""Run, output and delivery are separate records. A task's delivery state comes from its steps only."""
import json

LABEL = {"produced": "Produced", "delivered": "Delivered", "check": "Needs check"}


def state(steps: list[dict]) -> dict | None:
    """steps of one task, any order. None when the task produced nothing."""
    outs = [s for s in steps if s["kind"] == "output"]
    if not outs:
        return None
    dels = sorted((s for s in steps if s["kind"] == "delivery"), key=lambda s: s["ts"])
    if not dels:
        return {"state": "produced", "label": LABEL["produced"], "reason": "Output saved; no delivery recorded yet."}
    try:
        last = json.loads(dels[-1]["detail"])
    except ValueError:
        last = {"status": "unknown", "reason": "unreadable delivery record"}
    if last.get("status") == "delivered":
        return {"state": "delivered", "label": LABEL["delivered"], "reason": f"Delivered via {last.get('channel', '?')}."}
    # failed or unknown: a person checks; nothing is sent a second time on its own
    return {"state": "check", "label": LABEL["check"],
            "reason": f"{last.get('channel', '?')}: {last.get('reason') or last.get('status', 'unknown')}. Not resent automatically."}
