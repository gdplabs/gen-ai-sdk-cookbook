# Weekly report deep agent: pytest evals

`wr_agent/` is the agent ([AGENT.md](AGENT.md)). `tests/evals/` scores the end state it leaves in Drive, Docs and
Gmail ([tests/evals/README.md](tests/evals/README.md): cases, metrics, outcomes and side effects).

## Run

```bash
make install
cp .env.example .env                        # fill it in
uv run pytest tests/evals -k test_assignment   # no target call
uv run pytest tests/evals -rxX -v
```

> **Warning:** a row without a saved answer in `tests/evals/results/answers.jsonl` runs the agent on the live Google
> environment: it creates docs, edits Master Reports and sends real emails.
