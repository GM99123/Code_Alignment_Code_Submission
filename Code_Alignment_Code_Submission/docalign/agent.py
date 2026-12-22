"""mini-SWE-agent 2.4.6 adapter: evidence-only DocCtl environment + text-based model class.

Why text-based: the default LitellmModel requires native tool calls; local Ollama/Qwen models
produced unreliable tool calls in the earlier diagnostic. LitellmTextbasedModel parses one
```mswea_bash_command``` block per response, which Qwen-class models follow well.
The environment executes NO shell: every action is routed to DocCtl (Python) inside the sandbox.
"""
from __future__ import annotations
import json, os, platform, sys, time
from pathlib import Path
from typing import Any
from .sandbox import DocCtl, HELP

SYSTEM_TEMPLATE = """You are a documentation alignment agent. Implementation code in a repository has changed and some documentation may now be stale. You will inspect a bounded evidence bundle (selected code and documentation files) and correct ONLY documentation files, using a restricted command interface called docctl. Ordinary shell commands do not exist here.

Rules:
- Every response must contain exactly ONE command inside a ```mswea_bash_command``` block.
- Use only docctl commands (run `docctl help` to list them).
- Make the smallest factually justified edits. Preserve valid existing statements, formatting (Markdown/reStructuredText tables, headings, code blocks) and surrounding text.
- Do not invent behaviour that the code evidence does not show. If no documentation in the evidence is affected, make no edit.
- When done, run `docctl submit 'RATIONALE citing the code file and lines that justify your edit'` and then `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`."""

INSTANCE_TEMPLATE = """{{task}}

Changed implementation files (hints): {{changed_code}}
Editable documentation files in your evidence: {{editable_docs}}

=== EVIDENCE BUNDLE (selected code and documentation; also readable with `docctl evidence PAGE`) ===
{{evidence}}
=== END OF EVIDENCE BUNDLE ===

Workflow:
1. Read the evidence bundle above: compare what the changed code does with what each documentation file says; look for options, arguments, configuration keys or behaviour present in the code but missing or wrong in the documentation.
2. Use `docctl lines FILE START END` to get exact line numbers of the passage to change (do not repeat the same search).
3. Edit with `docctl replace FILE 'OLD' 'NEW'` (OLD must be a unique passage), or, when the passage is not unique or you are adding new lines, `docctl replace_lines FILE START END 'NEW'` or `docctl insert_after FILE LINE 'NEW'` using the line numbers shown by `docctl lines` (write newlines as \\n inside the quotes). Never repeat a command that failed; read the error and change approach.
4. `docctl diff` to check, then `docctl submit 'rationale'`, then `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`.

{{docctl_help}}

Respond with ONE command in a ```mswea_bash_command``` block."""

TASK_TEXT = ("Documentation alignment task: the implementation files listed below were changed in this repository. "
             "Using only the evidence bundle, identify documentation statements that are now inaccurate or incomplete "
             "because of these changes and correct them with minimal, factual edits.")

class DocCtlEnvironment:
    """Implements the mini-SWE-agent Environment protocol without any shell."""
    def __init__(self, *, cwd: str, **kwargs):
        self.cwd = cwd
        self.ctl = DocCtl(Path(cwd))
        self.config = {"cwd": cwd, "environment_class": "docalign.agent.DocCtlEnvironment", **kwargs}

    def execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict[str, Any]:
        from minisweagent.exceptions import Submitted
        out, rc = self.ctl.run(action.get("command", ""))
        result = {"output": out, "returncode": rc, "exception_info": ""}
        lines = out.lstrip().splitlines(keepends=True)
        if lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" and rc == 0:
            raise Submitted({"role": "exit", "content": "".join(lines[1:]), "extra": {"exit_status": "Submitted", "submission": "".join(lines[1:])}})
        return result

    def get_template_vars(self, **kwargs) -> dict[str, Any]:
        return {**self.config, **platform.uname()._asdict(), **kwargs}

    def serialize(self) -> dict:
        return {"info": {"config": {"environment": self.config, "environment_type": "docalign.agent.DocCtlEnvironment"}}}


def build_model(model_name: str, temperature: float, max_tokens: int, api_base: str | None, deterministic_outputs: list[str] | None = None):
    if deterministic_outputs is not None:
        import re as _re
        from minisweagent.models.test_models import DeterministicModel, make_output
        outs = []
        for o in deterministic_outputs:
            if isinstance(o, str):
                m = _re.search(r"```mswea_bash_command\s*\n(.*?)\n```", o, _re.DOTALL)
                outs.append(make_output(o, [{"command": m.group(1).strip()}] if m else [], cost=0.0))
            else:
                outs.append(o)
        return DeterministicModel(outputs=outs, cost_per_call=0.0)
    from minisweagent.models.litellm_textbased_model import LitellmTextbasedModel
    kwargs: dict[str, Any] = {"temperature": temperature, "max_tokens": max_tokens}
    if model_name.startswith("ollama"):
        kwargs["num_ctx"] = 12288   # Ollama's default 4096-token window would silently truncate the prompt
    if api_base:
        kwargs["api_base"] = api_base
    return LitellmTextbasedModel(model_name=model_name, model_kwargs=kwargs, cost_tracking="ignore_errors")


def run_agent_in_sandbox(sandbox: Path, *, model_name: str, temperature: float, max_tokens: int, step_limit: int,
                         wall_time_limit: int, changed_code: list[str], editable_docs: list[str], trajectory_path: Path,
                         api_base: str | None = None, deterministic_outputs: list[str] | None = None) -> dict:
    from minisweagent.agents.default import DefaultAgent
    model = build_model(model_name, temperature, max_tokens, api_base, deterministic_outputs)
    env = DocCtlEnvironment(cwd=str(sandbox))
    agent = DefaultAgent(model, env, system_template=SYSTEM_TEMPLATE, instance_template=INSTANCE_TEMPLATE,
                         step_limit=step_limit, cost_limit=0, wall_time_limit_seconds=wall_time_limit,
                         max_consecutive_format_errors=3, output_path=trajectory_path)
    t0 = time.perf_counter()
    try:
        evidence = (sandbox / "evidence.txt").read_text(encoding="utf-8", errors="replace")
        exit_info = agent.run(TASK_TEXT, changed_code=", ".join(changed_code), editable_docs=", ".join(editable_docs) or "(none)", docctl_help=HELP, evidence=evidence)
        error = None
    except Exception as e:  # uncaught exception already recorded in messages by DefaultAgent
        exit_info = {"exit_status": type(e).__name__, "submission": ""}; error = str(e)[:2000]
    elapsed = time.perf_counter() - t0
    agent.save(trajectory_path)
    prompt_tokens = completion_tokens = 0; usage_found = False
    for m in agent.messages:
        resp = (m.get("extra") or {}).get("response") or {}
        usage = resp.get("usage") if isinstance(resp, dict) else None
        if usage:
            usage_found = True
            prompt_tokens += int(usage.get("prompt_tokens") or 0); completion_tokens += int(usage.get("completion_tokens") or 0)
    return {"exit_status": exit_info.get("exit_status", ""), "error": error, "runtime_seconds": round(elapsed, 3),
            "model_calls": agent.n_calls, "agent_steps": len([m for m in agent.messages if m.get("role") == "assistant"]),
            "model_prompt_tokens": prompt_tokens if usage_found else None, "model_completion_tokens": completion_tokens if usage_found else None,
            "format_errors": sum(1 for m in agent.messages if (m.get("extra") or {}).get("interrupt_type") == "FormatError"),
            "docctl_commands": env.ctl.log, "docctl_edit_attempts": env.ctl.edit_attempts, "docctl_edit_failures": env.ctl.edit_failures,
            "submitted": env.ctl.submitted, "rationale": env.ctl.rationale, "mini_version": __import__("minisweagent").__version__}


def main():  # worker entry point: python -m docalign.agent <config.json>
    cfg = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    res = run_agent_in_sandbox(Path(cfg["sandbox"]), model_name=cfg["model_name"], temperature=cfg["temperature"], max_tokens=cfg["max_tokens"],
                               step_limit=cfg["step_limit"], wall_time_limit=cfg["wall_time_limit"], changed_code=cfg["changed_code"],
                               editable_docs=cfg["editable_docs"], trajectory_path=Path(cfg["trajectory_path"]), api_base=cfg.get("api_base"),
                               deterministic_outputs=cfg.get("deterministic_outputs"))
    Path(cfg["result_path"]).write_text(json.dumps(res, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
