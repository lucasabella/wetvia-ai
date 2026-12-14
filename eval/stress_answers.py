"""CLI voor de antwoord-stresstest. Draai vanuit de repo-root.

    uv run python eval/stress_answers.py --dataset eval/data/answer-stress-v0.jsonl \
        --base-url http://127.0.0.1:8011 --model-label ministral-3b-latest
"""

from __future__ import annotations

from wetvia_eval.answer_stress import main

if __name__ == "__main__":
    raise SystemExit(main())
