"""Eval-suite pytest config: opt-in and env loading. Run with `-rxX` to see the judge's reasons for each XFAIL."""

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # judge credentials

HERE = Path(__file__).parent.resolve()


def pytest_ignore_collect(collection_path, config):
    """Collect the evals only when the command names this folder or a file in it, so a bare `pytest` skips them.

    The evals call real targets and judges, so they run only when asked for by path.
    """
    asked = any(HERE in [p, *p.parents] for p in (Path(a.split("::")[0]).resolve() for a in config.args))
    return None if asked else True
