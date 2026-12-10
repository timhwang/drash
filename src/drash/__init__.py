"""An AI-driven exegesis generator for the Torah.

    from drash import Claude, Settings, generate, report

    run = generate("Genesis 1:1-5", Claude(), Settings(candidates=6, rounds=1))
    print(report.markdown(run))

Claude proposes theorems about a passage, a judge refines them, and
remez proves one and explains the proof.  See pipeline.py.
"""
from . import report
from .llm import Claude
from .pipeline import Settings, generate

__all__ = ["Claude", "Settings", "generate", "report"]
