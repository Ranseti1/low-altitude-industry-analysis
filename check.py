"""One-command demo runner: generates outputs and checks boundary cases.

Usage: python check.py
Only Python 3.8+ standard library is required; all input data is fictional.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src import demo_pipeline  # noqa: E402


def main() -> None:
    demo_pipeline.run()
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"), pattern="test_*.py", top_level_dir=str(ROOT)
    )
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print("\n输出目录：outputs/（entity_cleaning.csv、scope_candidates.csv、")
    print("semantic_review.csv、patent_review.csv、anomalies.csv、summary.md）")
    print("注意：以上均为独立构造的模拟案例结果，不代表真实研究数据。")
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()
