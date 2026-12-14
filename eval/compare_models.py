"""CLI voor de modelvergelijking op de antwoord-stresstest.

    uv run python eval/compare_models.py --dataset eval/data/answer-stress-v0.jsonl \
        --models zai-glm-5-3-flash,deepseek-v4-1-flash-1017
"""

from __future__ import annotations

from wetvia_eval.model_compare import main

if __name__ == "__main__":
    raise SystemExit(main())
