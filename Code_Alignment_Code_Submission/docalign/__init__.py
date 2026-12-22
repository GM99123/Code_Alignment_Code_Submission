"""docalign: Code Understanding and Documentation Alignment Agent (research harness).

Modules
  safety     - path/archive safety primitives
  restore    - safe restoration of benchmark input archives into disposable workspaces
  context    - the three context-selection strategies with ranked traces
  sandbox    - evidence-only sandbox and the restricted `docctl` editing interface
  agent      - mini-SWE-agent (2.4.6) adapter using the programmatic API
  evaluate   - evaluator-only scoring against gold (never visible to the agent)
  protocol   - frozen experiment protocol runner (cases x strategies x repetitions)
  audit      - structural + isolation audit of the benchmark
  stats      - small-n paired statistics with case-clustered bootstrap
"""
__version__ = "1.0.0"
