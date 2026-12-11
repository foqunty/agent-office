"""The secretary: single entry point. Plans → routes to agents (sequential / parallel) → merges → answers.

Routing is done by the secretary's model (JSON plan). If no model answers or the JSON is broken,
a deterministic keyword router takes over, so the office never stops.
"""
from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from .agent import Agent, AgentResult
from .llm import AllModelsFailed

RISKY = re.compile(
    r"\b(bütün|tüm|hepsini|all|every)(\s+\S+){0,3}?\s+(sil|delete|kaldır|remove)\b|"
    r"\b(delete|remove|erase|wipe)\s+(all|every)\b|hepsini sil|delete everything|kartımla öde|kart(ım)? ile öde|"
    r"para gönder|send money|havale|eft yap|pay with my card|şifremi|password",
    re.I,
)
STATUS = re.compile(r"^\s*(ofis(in)? durumu|ofis durumu nedir|office status|status of the office)\s*[?.!]*\s*$", re.I)
GREETING = re.compile(r"^\s*(merhaba|selam|selamlar|günaydın|iyi akşamlar|iyi günler|hey|hi|hello|good morning)"
                      r"(\s+(ekip|millet|team|there|everyone))?\s*[.!?]*\s*$", re.I)
TR_CHARS = re.compile("[çğıöşüÇĞİÖŞÜ]")  # no re.I: it would fold İ and ı onto plain i and I
TR_HINT = re.compile(r"\b(merhaba|selam|ve|bir|bu|şu|ne|nasıl|lütfen|yap|bak|için|mı|mi|mu|mü|var|yok|"
                     r"ertele|gönder|hazırla|bul|kontrol|ofis|durum|durumu)\b", re.I)


def is_tr(text: str) -> bool:
    """A continued task carries "My answer: ..." last; the user's latest words decide the language."""
    last = (text or "").rsplit("My answer: ", 1)[-1]
    return bool(TR_CHARS.search(last) or TR_HINT.search(last))


def say(text: str, tr: str, en: str) -> str:
    """Answer in the user's language: Turkish request gets Turkish, otherwise English."""
    return tr if is_tr(text) else en


VAGUE = re.compile(r"^\s*(şu|bu|o|onu|bunu|şunu|it|this|that)(\s+\w+){1,2}\s*[.!?]?\s*$", re.I)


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
    @staticmethod
    def plan_errors(steps: list[dict]) -> str:
        """Why a plan cannot run as given: duplicate ids, a missing dependency or a cycle. Empty when valid."""
        ids = [s["id"] for s in steps]
        if len(ids) != len(set(ids)):
            return f"duplicate step ids {ids}"
        missing = sorted({d for s in steps for d in s["after"] if d not in ids})
        if missing:
            return f"steps depend on unknown ids {missing}"
        left, ready = {s["id"]: set(s["after"]) for s in steps}, set()
        while left:
            free = [i for i, deps in left.items() if deps <= ready]
            if not free:
                return f"dependency cycle between steps {sorted(left)}"
            for i in free:
                ready.add(i); left.pop(i)
        return ""

    def plan(self, text: str, task_id: int) -> Plan:
        if RISKY.search(text):
            return Plan(refuse="risky", source="guard")
        system = (f"SECRETARY_PLANNER\n{self.spec.prompt}\n\n# Agents\n{self.directory()}\n\n"
                  "Return ONLY JSON: {\"clarify\": null or \"one question\", \"steps\": [{\"id\": 1, "
                  "\"agent\": \"<name>\", \"task\": \"<precise sub-task>\", \"after\": [ids it depends on]}]}. "
                  "Use the fewest agents that fully solve the task. Independent steps get after: [] (parallel). "
                  "Write every sub-task in the SAME language as the user's request.\n"
                  # without the date the planner asks "which year?" for every weekday or date in a request
                  f"Today is {time.strftime('%A %Y-%m-%d')}; resolve dates like \"Thursday\" or \"10 December\" from it, never ask for the year.")
        try:
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": text}]
            res = self.office.router.complete(self.spec.chain, msgs, json_mode=True, purpose="route",
                                              task_id=task_id, agent="secretary")
            self.office.memory.step(task_id, "secretary", "llm", f"plan: {res.text[:400]}", res.model,
                                    res.tokens_in, res.tokens_out, res.cost, res.latency)
            for note in res.tried:
                self.office.memory.step(task_id, "secretary", "fallback", note, res.model)
            plan = self._parse(res.text)
            err = self.plan_errors(plan.steps) if plan else "plan JSON invalid"
            if err and res.model.startswith(("ollama/", "mock/ollama/")):  # the local model tried first; one retry without it
                self.office.memory.step(task_id, "secretary", "fallback", f"local planner: {err} → lightest subscription model")
                res = self.office.router.complete(self.spec.chain, msgs, json_mode=True, purpose="route",
                                                  task_id=task_id, agent="secretary", skip_local=True)
                plan = self._parse(res.text)
                err = self.plan_errors(plan.steps) if plan else "plan JSON invalid"
            if not err:
                return plan
            self.office.memory.step(task_id, "secretary", "fallback", f"{err} → keyword router")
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
            return Plan(clarify=say(text, "Hangisini kastediyorsun? Bir ayrıntı ekler misin (tarih, kişi, dosya)?",
                                    "Which one do you mean? Can you add a detail (date, person, file)?"),
                        source="keywords")
        low = text.lower()
        scored = []
        for a in self.office.workers():
            score = sum(1 for kw in a.keywords if kw.lower() in low)
            if score:
                scored.append((score, a.name))
        scored.sort(key=lambda x: -x[0])
        if not scored:
            return Plan(clarify=say(text, "Bunu hangi ekip yapsın? Biraz daha açar mısın (yazılım, pazarlama, e-posta, takvim, bütçe...)?",
                                    "Which team should handle this? Can you say a bit more (software, marketing, mail, calendar, budget...)?"),
                        source="keywords")
        steps = [{"id": i, "agent": name, "task": text, "after": []} for i, (_, name) in enumerate(scored[:4], 1)]
        return Plan(steps=steps, source="keywords")

    # ---- execution ---------------------------------------------------------
    def execute(self, plan: Plan, task_id: int, original: str = "",
                resume: dict[int, AgentResult] | None = None) -> list[AgentResult]:
        """resume: results of steps that finished before an interruption; they are not run again."""
        done: dict[int, AgentResult] = dict(resume or {})
        pending = [s for s in plan.steps if s["id"] not in done]
        while pending:
            wave = [s for s in pending if all(d in done for d in s["after"])]
            if not wave:  # plans are validated first; never guess an order
                break
            pending = [s for s in pending if s not in wave]
            blocked = [s for s in wave if any(not done[d].ok or done[d].approvals for d in s["after"])]
            for s in blocked:  # a failed or approval-waiting step stops what builds on it; others go on
                why = ", ".join(f"step {d} ({done[d].agent}) {'failed' if not done[d].ok else 'waits for approval'}"
                                for d in s["after"] if not done[d].ok or done[d].approvals)
                self.office.memory.step(task_id, s["agent"], "skipped", why)
                done[s["id"]] = AgentResult(s["agent"], say(original, f"(başlatılmadı: {why})", f"(not started: {why})"), ok=False)
            wave = [s for s in wave if s not in blocked]
            if not wave:
                continue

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
                    return step["id"], AgentResult(step["agent"], say(original, "(şu an yanıt veren model yok; ayrıntı görev kaydında)", f"(no model available: {exc})"), ok=False)

            with ThreadPoolExecutor(max_workers=min(4, len(wave))) as pool:
                for sid, result in pool.map(run, wave):
                    done[sid] = result
                    if result.ok:  # a checkpoint: after a restart this step is kept, not run again
                        self.office.memory.step(task_id, result.agent, "checkpoint", json.dumps(
                            {"id": sid, "text": result.text, "model": result.model, "approvals": result.approvals,
                             "private": result.private, "tainted": result.tainted}, ensure_ascii=False))
        return [done[s["id"]] for s in plan.steps if s["id"] in done]

    def resume(self, task_id: int) -> OfficeAnswer:
        """Continue a task a restart interrupted: finished steps are taken from their checkpoints, the rest run.
        Approvals that were claimed before the restart are never replayed (see Office.approve)."""
        mem = self.office.memory
        t, steps = mem.task(task_id), mem.steps(task_id)
        rec = next((json.loads(s["detail"]) for s in steps if s["kind"] == "plan"), None)
        if not t or not rec or not rec.get("steps"):
            raise ValueError("this task has no plan to resume")
        plan = Plan(steps=rec["steps"], source=rec.get("source", "model"))
        kept = {}
        for s in steps:
            if s["kind"] == "checkpoint":
                c = json.loads(s["detail"])
                kept[c["id"]] = AgentResult(s["agent"], c["text"], c.get("model", ""), c.get("approvals", []),
                                            True, c.get("private", False), c.get("tainted", False))
        text = t["text"]
        mem.reopen_task(task_id, text)
        mem.step(task_id, "secretary", "resume", f"resumed: {len(kept)} of {len(plan.steps)} steps kept from before")
        results = self.execute(plan, task_id, text, resume=kept)
        answer = self.merge(text, results, task_id)
        status = "waiting_approval" if any(r.approvals for r in results) else \
            ("done" if all(r.ok for r in results) else "partial")
        mem.finish_task(task_id, status, answer, plan.__dict__)
        return OfficeAnswer(task_id, answer, status, plan, results)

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
                    private=any(r.private for r in results), purpose="route", task_id=task_id, agent="secretary")
                self.office.memory.step(task_id, "secretary", "llm", f"merge: {res.text[:300]}", res.model,
                                        res.tokens_in, res.tokens_out, res.cost, res.latency)
                for note in res.tried:
                    self.office.memory.step(task_id, "secretary", "fallback", note, res.model)
                body = res.text.strip() or joined
            except AllModelsFailed:
                body = joined
        if approvals:
            ids = ", ".join(f"#{a}" for a in approvals)
            body += say(text, f"\n\nOnay bekleyenler: {ids} → `office approve <id>` ya da paneldeki Onayla düğmesi.",
                        f"\n\nWaiting for your approval: {ids} → `office approve <id>` or the Approve button in the panel.")
        return body

    # ---- entry point -------------------------------------------------------
    def handle(self, text: str, source: str = "user", task_id: int | None = None, to: str | None = None,
               strong: bool = False) -> OfficeAnswer:
        """task_id continues a task that asked a question: the answer joins the original request.
        to: a specialist the user picked; the task skips routing but keeps every approval and history rule."""
        mem = self.office.memory
        prev = mem.task(task_id) if task_id else None
        if prev and GREETING.match(text) and not to:  # a greeting is never an answer to an open question
            prev = task_id = None
        if prev and prev["status"] == "needs_info":
            mem.step(task_id, "user", "reply", text)
            text = f"{prev['text']}\n\n(Your question: {prev['result']} My answer: {text})"
            mem.reopen_task(task_id, text)
        else:
            task_id = mem.new_task(text, source)
        if strong:
            self.office.strong_tasks.add(task_id)
        if to and to != "secretary":
            if to not in {a.name for a in self.office.workers()}:
                raise ValueError(f"agent {to!r} is unknown or disabled")
            plan = Plan(refuse="risky", source="guard") if RISKY.search(text) else \
                Plan(steps=[{"id": 1, "agent": to, "task": text, "after": []}], source="direct")
        elif STATUS.match(text) and not prev:  # the manager's brief comes from the records; no model call
            from .briefing import brief, render
            msg = render(brief(mem, skip=task_id), is_tr(text))
            mem.step(task_id, "general_manager", "brief", msg[:1000])
            mem.finish_task(task_id, "done", msg, {"steps": [{"agent": "general_manager", "task": "office brief"}]})
            return OfficeAnswer(task_id, msg, "done", Plan(source="brief"))
        elif GREETING.match(text) and not prev:
            msg = say(text, "Merhaba! Ben sekreterim. Bir iş yaz, uygun ajanlara dağıtayım; örneğin “yarınki toplantıları özetle”.",
                      "Hello! I'm the secretary. Write a task and I'll hand it to the right agents, e.g. “summarize tomorrow's meetings”.")
            mem.step(task_id, "secretary", "greeting", msg)
            mem.finish_task(task_id, "done", msg, {})
            return OfficeAnswer(task_id, msg, "done", Plan(source="greeting"))
        else:
            plan = self.plan(text, task_id)
        mem.step(task_id, "secretary", "plan", json.dumps(
            {"source": plan.source, "steps": plan.steps, "clarify": plan.clarify, "refuse": plan.refuse},
            ensure_ascii=False))
        if plan.refuse:
            msg = say(text, "Bu istek geri alınamaz ya da hassas (toplu silme, ödeme, şifre). Ofis bunu kendi başına yapmaz. "
                            "Gerçekten istiyorsan tam olarak ne olacağını yaz; her adım senden onay isteyecek.",
                      "This request is irreversible or sensitive (bulk delete, payment, password). The office does not do it on "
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
