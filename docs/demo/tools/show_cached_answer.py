#!/usr/bin/env python3
"""Show a pre-recorded AI demo answer by Golden Dataset case ID.

This is an operator-side offline fallback, not a runtime integration with the API.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

DEFAULT_CACHE = Path(__file__).resolve().parents[1] / "attachments" / "cached-demo-answers.json"

def main() -> int:
    parser = argparse.ArgumentParser(description="Показать сохранённый ответ AI-кейса для ручного fallback.")
    parser.add_argument("case_id", help="Например GD-0.2-024")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE, help="Путь к JSON-кэшу")
    parser.add_argument("--json", action="store_true", help="Вывести полную запись JSON")
    args = parser.parse_args()
    try:
        data = json.loads(args.cache.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"Кэш не найден: {args.cache}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"Кэш содержит некорректный JSON: {exc}", file=sys.stderr)
        return 2
    entry = next((item for item in data.get("entries", []) if item.get("case_id") == args.case_id), None)
    if entry is None:
        print(f"Кейс {args.case_id} отсутствует в кэше. Не подставляйте похожий ответ для другого запроса.", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(entry, ensure_ascii=False, indent=2))
        return 0
    print(f"[{entry['case_id']}] {entry['title']}")
    print("\nЗапрос:")
    print(entry['user_prompt'])
    print("\nСохранённый ответ (offline fallback):")
    print(entry['cached_answer'])
    print("\nПримечание оператору:")
    print(entry['operator_note'])
    print("\nВажно: это заранее сохранённый ответ; live-вызов модели не выполнялся.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
