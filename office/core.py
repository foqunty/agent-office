"""The Office object: config + memory + model router + secretary + approvals."""
from __future__ import annotations

import os

import json

from .agent import Agent
from .config import AgentSpec, OfficeConfig, load_config
from .llm import ModelRouter
from .mcp_client import MCPHub
from .memory import Memory
from .secretary import OfficeAnswer, Secretary
from .tools import REGISTRY, ToolContext, load_all


class Office:
    def __init__(self, cfg: OfficeConfig | None = None, memory: Memory | None = None, mock: bool | None = None):
        self.cfg = cfg or load_config()
        self.memory = memory or Memory()
        self.router = ModelRouter(self.cfg, self.memory, mock=mock)
        load_all()
        self.mcp = MCPHub(self.cfg)
        if not os.environ.get("OFFICE_NO_DOTENV"):  # tests and demos never read the home folder
            from .tools import core as tcore
            tcore.SKILL_SOURCES = self.cfg.raw.get("skill_sources") or {}
        self.secretary = Secretary(self)
        self.strong_tasks: set[int] = set()  # tasks where the user picked the strongest model class
        if self.router.mock:
            from .mock import mock_responder
            self.router.mock_responder = lambda msgs, js: mock_responder(self, msgs, js)

    def workers(self) -> list[AgentSpec]:
        return [a for a in self.cfg.agents.values() if a.enabled and a.name != "secretary"]

    def ask(self, text: str, source: str = "user", task_id: int | None = None, to: str | None = None,
            strong: bool = False) -> OfficeAnswer:
        """to: a specialist the user picked (default: the secretary routes). strong: the user picked the
        strongest model class for this task; the policy still caps effort and counts the calls."""
        return self.secretary.handle(text, source, task_id, to, strong)

    def run_agent(self, name: str, task: str, source: str = "trigger") -> str:
        """Run one agent directly (used by proactive triggers)."""
        spec = self.cfg.agents.get(name)
        if not spec or not spec.enabled:  # checked before a task row exists, so nothing is left 'running'
            raise ValueError(f"agent {name!r} is unknown or disabled")
        task_id = self.memory.new_task(f"[{name}] {task}", source)
        result = Agent(spec, self).run(task, task_id)
        status = "waiting_approval" if result.approvals else ("done" if result.ok else "partial")
        self.memory.finish_task(task_id, status, result.text, {"steps": [{"agent": name, "task": task}]})
        return result.text

    # ---- approvals -----------------------------------------------------------
    def approve(self, approval_id: int) -> str:
        row = self.memory.approval(approval_id)
        # claim first: two clicks or two tabs can never run the tool twice. A crash after the claim leaves
        # "running" on record and is never replayed, because mail/calendar/MCP writes are not idempotent.
        if not row or not self.memory.claim_approval(approval_id, "running"):
            return f"approval #{approval_id} not found or already decided"
        tool = REGISTRY[row["tool"]]
        ctx = ToolContext(memory=self.memory, router=self.router, cfg=self.cfg, agent=row["agent"],
                          task_id=row["task_id"], approved=True)
        try:
            out = tool.run(ctx, json.loads(row["args"]))
            status = "failed" if isinstance(out, str) and out.startswith("error:") else "approved"  # the tool's result, not the click
        except Exception as exc:  # noqa: BLE001
            out, status = f"error: {exc}", "failed"
        self.memory.decide_approval(approval_id, status, out)
        self.memory.step(row["task_id"], row["agent"], "approval", f"#{approval_id} {status} by user → {out[:300]}")
        if row["task_id"]:
            self.memory.settle_task(row["task_id"])
        return out

    def reject(self, approval_id: int) -> str:
        if not self.memory.claim_approval(approval_id, "rejected"):
            return f"approval #{approval_id} not found or already decided"
        row = self.memory.approval(approval_id)
        if row and row["task_id"]:
            self.memory.settle_task(row["task_id"])
        return f"approval #{approval_id} rejected"

    # ---- health ----------------------------------------------------------------
    def model_status(self) -> list[dict]:
        rows = []
        for a in self.cfg.agents.values():
            chain = []
            for ref in self.router.full_chain(a.chain, a.private):
                ok, why = self.router.provider_status(self.router.split(ref)[0])
                chain.append({"model": ref, "ok": ok, "why": why})
            active = next((c["model"] for c in chain if c["ok"]), None)
            rows.append({"agent": a.name, "primary": self.router.split(a.model)[0] + "/" + self.router.split(a.model)[1], "active": active, "chain": chain})
        return rows
