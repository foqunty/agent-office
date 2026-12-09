"""The secretary: single entry point. Plans → routes to agents (sequential / parallel) → merges → answers.

Routing is done by the secretary's model (JSON plan). If no model answers or the JSON is broken,
a deterministic keyword router takes over, so the office never stops.
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from .agent import Agent, AgentResult
from .llm import AllModelsFailed

RISKY = re.compile(
    r"(bütün|tüm|hepsini|all|every)\s*\w*\s*(mailleri|maili|dosyaları|postları|emails|files|posts)?\s*"
    r"(sil|delete|kaldır|remove)|hepsini sil|delete everything|kartımla öde|kart(ım)? ile öde|"
    r"para gönder|send money|havale|eft yap|pay with my card|şifremi|password",
    re.I,
)
VAGUE = re.compile(r"^\s*(şu|bu|o|onu|bunu|şunu)\s+\w+(ı|i|u|ü|yı|yi|yu|yü)?\s+\w+\s*[.!?]?\s*$", re.I)


@dataclass
class Plan:
    steps: list[dict] = field(default_factory=list)
    clarify: str | None = None
    refuse: str | None = None
    source: str = "model"


@dataclass
class OfficeAnswer:
    task_id: int
    text: str
    status: str
    plan: Plan
    results: list[AgentResult] = field(default_factory=list)

    @property
    def agents(self) -> list[str]:
        return [s["agent"] for s in self.plan.steps]


class Secretary:
    def __init__(self, office):
        self.office = office
        self.spec = office.cfg.agents["secretary"]

    # ---- directory shown to the planner ------------------------------------
    def directory(self) -> str:
        lines = []
        for a in self.office.workers():
            lines.append(f"- {a.name} ({a.title}, {a.department}): {a.role}")
        return "\n".join(lines)

    # ---- planning ----------------------------------------------------------
    def plan(self, text: str, task_id: int) -> Plan:
        if RISKY.search(text):
            return Plan(refuse="risky", source="guard")
        system = (f"SECRETARY_PLANNER\n{self.spec.prompt}\n\n# Agents\n{self.directory()}\n\n"
                  "Return ONLY JSON: {\"clarify\": null or \"one question\", \"steps\": [{\"id\": 1, "
                  "\"agent\": \"<name>\", \"task\": \"<precise sub-task>\", \"after\": [ids it depends on]}]}. "
                  "Use the fewest agents that fully solve the task. Independent steps get after: [] (parallel). "
                  "Write every sub-task in the SAME language as the user's request.")
        try:
            res = self.office.router.complete(self.spec.chain, [
                {"role": "system", "content": system}, {"role": "user", "content": text}], json_mode=True)
            self.office.memory.step(task_id, "secretary", "llm", f"plan: {res.text[:400]}", res.model,
                                    res.tokens_in, res.tokens_out, res.cost, res.latency)
            for note in res.tried:
                self.office.memory.step(task_id, "secretary", "fallback", note, res.model)
            plan = self._parse(res.text)
            if plan:
                return plan
            self.office.memory.step(task_id, "secretary", "fallback", "plan JSON invalid → keyword router")
        except AllModelsFailed as exc:
            self.office.memory.step(task_id, "secretary", "fallback", f"no planner model → keyword router: {exc}"[:500])
        return self.keyword_plan(text)

    def _parse(self, raw: str) -> Plan | None:
        match = re.search(r"\{.*\}", raw or "", re.S)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
        valid = {a.name for a in self.office.workers()}
        steps = []
        for i, s in enumerate(data.get("steps") or [], 1):
            if s.get("agent") in valid and s.get("task"):
                steps.append({"id": s.get("id", i), "agent": s["agent"], "task": s["task"],
                              "after": [x for x in s.get("after") or [] if isinstance(x, int)]})
        if data.get("clarify") and not steps:
            return Plan(clarify=str(data["clarify"]))
        return Plan(steps=steps) if steps else None

    def keyword_plan(self, text: str) -> Plan:
        if VAGUE.match(text):
            return Plan(clarify="Which one do you mean? Can you add a detail (date, person, file)?",
                        source="keywords")
        low = text.lower()
        scored = []
        for a in self.office.workers():
            score = sum(1 for kw in a.keywords if kw.lower() in low)
            if score:
                scored.append((score, a.name))
        scored.sort(key=lambda x: -x[0])
        if not scored:
            return Plan(clarify="Which team should handle this? Can you say a bit more (software, marketing, mail, calendar, budget...)?",
                        source="keywords")
        steps = [{"id": i, "agent": name, "task": text, "after": []} for i, (_, name) in enumerate(scored[:4], 1)]
        return Plan(steps=steps, source="keywords")

    # ---- execution ---------------------------------------------------------
    def execute(self, plan: Plan, task_id: int, original: str = "") -> list[AgentResult]:
        done: dict[int, AgentResult] = {}
        pending = list(plan.steps)
        while pending:
            wave = [s for s in pending if all(d in done for d in s["after"])] or pending[:1]
            pending = [s for s in pending if s not in wave]

            def run(step):
                ctx = "\n\n".join(f"## {done[d].agent}\n{done[d].text}" for d in step["after"] if d in done)
                agent = Agent(self.office.cfg.agents[step["agent"]], self.office)
                task = step["task"] if step["task"] == original else \
                    f"{step['task']}\n\n(User's original request, answer in its language: {original})"
                upstream = [done[d] for d in step["after"] if d in done]
                private = any(r.private for r in upstream)
                tainted = any(r.tainted for r in upstream)  # earlier agents' outside content travels with ctx
                try:
                    return step["id"], agent.run(task, task_id, ctx, private=private, tainted=tainted)
                except AllModelsFailed as exc:
                    self.office.memory.step(task_id, step["agent"], "error", str(exc)[:1000])
                    return step["id"], AgentResult(step["agent"], f"(no model available: {exc})", ok=False)

            with ThreadPoolExecutor(max_workers=min(4, len(wave))) as pool:
                for sid, result in pool.map(run, wave):
                    done[sid] = result
        return [done[s["id"]] for s in plan.steps if s["id"] in done]

    def merge(self, text: str, results: list[AgentResult], task_id: int) -> str:
        approvals = [a for r in results for a in r.approvals]
        if len(results) == 1:
            body = results[0].text
        else:
            joined = "\n\n".join(f"## {r.agent}\n{r.text}" for r in results)
            try:
                res = self.office.router.complete(self.spec.chain, [
                    {"role": "system", "content": "SECRETARY_MERGE\nCombine the agents' results into ONE clear answer "
                                                  "for the user, in the user's language. Keep facts exactly, no new numbers. Mention who did what briefly."},
                    {"role": "user", "content": f"User task: {text}\n\n{joined}"}],
                    private=any(r.private for r in results))
                self.office.memory.step(task_id, "secretary", "llm", f"merge: {res.text[:300]}", res.model,
                                        res.tokens_in, res.tokens_out, res.cost, res.latency)
                for note in res.tried:
                    self.office.memory.step(task_id, "secretary", "fallback", note, res.model)
                body = res.text.strip() or joined
            except AllModelsFailed:
                body = joined
        if approvals:
            body += "\n\nOnay bekleyenler: " + ", ".join(f"#{a}" for a in approvals) + \
                    " → `office approve <id>` ya da paneldeki Onayla butonu."
        return body

    # ---- entry point -------------------------------------------------------
    def handle(self, text: str, source: str = "user") -> OfficeAnswer:
        mem = self.office.memory
        task_id = mem.new_task(text, source)
        plan = self.plan(text, task_id)
        mem.step(task_id, "secretary", "plan", json.dumps(
            {"source": plan.source, "steps": plan.steps, "clarify": plan.clarify, "refuse": plan.refuse},
            ensure_ascii=False))
        if plan.refuse:
            msg = ("This request is irreversible or sensitive (bulk delete, payment, password). The office does not do it on "
                   "its own. If you really want it, write exactly what should happen; every step will ask for your approval.")
            mem.finish_task(task_id, "needs_confirmation", msg, plan.__dict__)
            return OfficeAnswer(task_id, msg, "needs_confirmation", plan)
        if plan.clarify:
            mem.finish_task(task_id, "needs_info", plan.clarify, plan.__dict__)
            return OfficeAnswer(task_id, plan.clarify, "needs_info", plan)
        results = self.execute(plan, task_id, text)
        answer = self.merge(text, results, task_id)
        status = "waiting_approval" if any(r.approvals for r in results) else \
            ("done" if all(r.ok for r in results) else "partial")
        mem.finish_task(task_id, status, answer, plan.__dict__)
        return OfficeAnswer(task_id, answer, status, plan, results)
