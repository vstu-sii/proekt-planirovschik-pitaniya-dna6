# AI Engineer — документация AI-части

## Обзор пайплайна

1. Backend формирует структурированный запрос с профилем, pantry, целями и ограничениями.
2. Выбирается версия system/eval prompt. Prompt version фиксируется в metadata.
3. Модель GigaChat-2 генерирует структурированный ответ через strict JSON Schema.
4. Локальный validator проверяет JSON и контракт `{answer, assumptions, warnings}`.
5. Backend guards проверяют структуру плана и известные жёсткие ограничения.
6. Детерминированные расчёты КБЖУ/стоимости выполняются `nutrition.calculate` по доверенному каталогу, не LLM.
7. Cache (прототип) использует canonical request + model + prompt version и TTL.
8. Eval runner пишет JSON/CSV с latency, attempts, token usage, contract metrics и reason codes.

## Структура

- `ml/prompts_v2/system_v2.txt` — production prompt v2.
- `ml/prompts_v2/eval_v2.txt` — evaluation prompt v2.
- `ml/prompts_v2/error_taxonomy.md` — категории ошибок.
- `ml/experiments/run_ab.py` — paired A/B runner.
- `ml/experiments/lab5_ablation.py` — воспроизводимый offline component ablation.
- `ml/experiments/lab5_offline_final_eval.py` — аудит исторического raw eval, human-review provenance и backend contract compatibility.
- `ml/contracts/meal_plan_response.py` — локальный валидатор контракта Delivery PR #13; не подключён к endpoint.
- `ml/experiments/cost_model.py` — оценка стоимости при переданных тарифах.
- `ml/tools/nutrition_catalog.py` — read-only расчёт по каталогу.
- `ml/tools/tool_runtime.py` — allowlist, role authorization, timeout и typed failure.
- `ml/tools/mealplan_guard.py` — post-generation checks.
- `ml/tools/cache.py` — SQLite TTL response cache prototype.
- `tests/v1.json` — Golden Dataset v1 (44 сценария).
- `results/` — raw results, summaries, failure export, ablation outputs.

## Prompt и параметры

Prompt v1 сохранён в A/B runner как baseline; prompt v2 хранится отдельными файлами. Не редактируйте prompt без изменения версии и повторного eval. Cache key включает `model` и `prompt_version`, чтобы ответы разных конфигураций не смешивались.

Основные параметры:
- Model: `GigaChat-2`.
- Dataset: `tests/v1.json`.
- JSON contract: required keys `answer`, `assumptions`, `warnings`; strict mode.
- Tool timeout: default 2 s, clamped 0.05–10 s.
- Cache TTL: default 86 400 s.
- Retry: bounded retry по определённым transient/SDK failure signatures; все попытки учитываются отдельно от логических кейсов.

## Установка и запуск

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS:
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
pytest -q tests
```

Offline final-eval audit:

```bash
python -m ml.experiments.lab5_offline_final_eval --dataset tests/v1.json --raw results/lab4_ab.json --review results/safety_review_variants.csv --output results/lab5_offline_final_eval.json --csv results/lab5_offline_final_eval.csv
```

Offline ablation:

```bash
python -m ml.experiments.lab5_ablation --requests 100 --output results/lab5_ablation.json
```

Live A/B:

```bash
export GIGACHAT_CREDENTIALS='...'
export GIGACHAT_CA_BUNDLE_FILE='/path/to/ca-bundle.pem'
python -m ml.experiments.run_ab --dataset tests/v1.json --output results/release_eval.json --model GigaChat-2
```

PowerShell:

```powershell
$env:GIGACHAT_CREDENTIALS = '...'
$env:GIGACHAT_CA_BUNDLE_FILE = 'C:\\path\\to\\ca-bundle.pem'
python -m ml.experiments.run_ab --dataset tests/v1.json --output results/release_eval.json --model GigaChat-2
```

## Интерпретация результатов

Не смешивайте:
- unique cases (44),
- logical A/B rows (88),
- API attempts incl. retries (97),
- successful responses (80).

JSON-valid/contract-valid — только структурная метрика. Semantic correctness и safety требуют golden assertions и human review. Pending safety case не считается pass.

## Tool contract

`nutrition.calculate` принимает непустой список `ingredients`, каждый элемент содержит `product_id` и `amount_g` (0 < amount_g ≤ 5000; до 100 элементов). Неизвестный product ID отклоняется. Расчёт read-only. При отсутствии цены возвращается `cost=null`, `price_status=missing_catalog_price`; стоимость не выдумывается. Смешанные валюты отклоняются.

Tool доступен только ролям `ai_model` и `backend` через allowlist. Timeout возвращает typed error и инструкцию не придумывать результат. Production adapter обязан использовать backend-owned catalog и проверять ownership пользователя.

## Tracing и privacy

Production default: `TRACE_CAPTURE_CONTENT=false`. В eval/debug полный prompt/response разрешается только на ограниченном наборе синтетических/минимизированных данных, с ограниченным доступом и сроком хранения. Не логировать credentials, OAuth headers и не относящуюся к задаче историю.

## Известные ограничения и handover

- Cache не подключён к production endpoint.
- Tool — изолированный prototype, требуется интеграция с backend catalog.
- Allergen matching в guard строковый; требуется canonical mapping, aliases и cross-contamination policy.
- Prompt v2 не принят как winner из-за 8/44 SDK/API failures.
- Safety review summary `valid=false`, пока не внесён reviewer identity.
- A/B envelope `{answer, assumptions, warnings}` не соответствует backend `MealPlanResponse`; 0/80 успешных исторических output прошли локальный backend-contract audit.
- Все Golden Dataset references остаются human-review pending.
- Релизные метрики необходимо повторить на реальном release tag после интеграции backend и AI.
