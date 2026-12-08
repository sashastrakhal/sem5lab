# Changelog

## [0.6.0] - 2026-12-08
### Added
- Formal EBNF grammar specification (`grammar/sipl.ebnf`) (`CORE-01`).
- Lexer and recursive-descent parser producing typed AST with `SourceSpan` (`CORE-02`).
- State-based SIPL interpreter with infinite loop step guard (`CORE-03`).
- Structured event trace engine (`BeforeStatement`, `AfterStatement`, `VarChanged`, `ConditionEvaluated`, `Finished`) (`CORE-04`).
- CLI (`parse`, `check`, `run`, `trace`) with `--json` output mode (`CORE-05`).
- Debug Adapter Protocol (DAP) server (`sipl-dap`) supporting breakpoints, stepping, variable inspection, and expression evaluation (`IDE-03`).
- GitHub Actions CI, PyPI packaging config, and release workflow (`REL-01`, `REL-02`, `REL-03`).
