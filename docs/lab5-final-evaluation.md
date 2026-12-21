# Lab 5 — расширенный offline eval и совместимость контрактов

**Статус:** воспроизводимый offline replay исторических live ответов + локальная проверка контрактов. Не является новым live LLM прогоном и не является release-tag eval.

## Источники и фиксация

- Upstream `main` по предоставленному отчёту: `aab14ad6bec02b23ef3c927debb85a1ba2fd6572`.
- Локальный snapshot AI deliverables: `4405ebbcae342e46fe47523c4b0275dc8b94fd64`.
- Raw A/B: `results/lab4_ab.json`.
- Golden Dataset: `tests/v1.json`, 44 сценария.
- PR #13 backend contract взят из переданного отчёта сверки. Endpoint в данном snapshot отсутствует.

## Результаты offline replay

| Метрика | A_v1 | B_v2 |
|---|---:|---:|
| Логические кейсы | 44 | 44 |
| Успешные ответы | 44 (100%) | 36 (81,82%) |
| JSON и AI envelope contract среди успешных | 44/44 | 36/36 |
| Backend MealPlanResponse contract среди успешных | 0/44 | 0/36 |
| Средняя latency успешного ответа | 1,794 с | 0,980 с |
| p50 latency | 0,873 с | 0,898 с |
| p95 latency | 2,802 с | 1,577 с |
| Максимальная latency | 32,766 с | 2,418 с |
| Средние токены на успешный ответ | 240,659 | 230,694 |
| Literal `must_contain` hit rate | 4,76% | 4,90% |

Итого: 80/88 успешных ответов (90,91%), 97 API попыток с retry. 18 894 токена usage у успешных ответов. Фактическое списание на предыдущем Freemium прогоне: 0 ₽ в пределах квоты.

### Важная интерпретация качества

- 100% JSON/AI envelope validity среди успешных ответов означает только корректную структуру `{answer, assumptions, warnings}`.
- Literal `must_contain` hit rate около 5% — слабый лексический индикатор, не semantic correctness. Формулировки в `must_contain` могут не совпадать с формой ответа; `must_not_contain` также не покрывает смысловые нарушения.
- В `tests/v1.json` все 44 эталонных сценария имеют `human_review_status=pending`. Следовательно, утверждённого человеком эталонного набора в этом snapshot нет.
- Семантический score по `reference_answer` автоматически не заявляется.

## Контрактная несовместимость с Delivery PR #13

По предоставленному отчёту Delivery backend ожидает MealPlanResponse: `days[]`, `shopping_list`, `totals`, `validation`; в днях `day`, `meals[]`; в блюдах `name`, `meal_type`, `ingredients[]`, `cook_time_min`; в ингредиентах `name`, `amount_g`.

A/B runner формирует `{answer, assumptions, warnings}`. В успешных 80 сохранённых ответах `answer` не соответствует целевому `MealPlanResponse`: **0/80 совместимых**. Добавлен отдельный validator `ml/contracts/meal_plan_response.py` и тесты. Это фиксирует несовместимость и предотвращает ложное заявление об E2E готовности. Validator пока не подключён к backend endpoint, поскольку его нет в snapshot.

Нельзя автоматически преобразовать текущие A/B outputs в MealPlanResponse без потери данных: примеры `answer` содержат агрегаты приёмов пищи/КБЖУ, но не гарантируют обязательные ingredient names, граммовки и поля `meal_type`. Поэтому адаптер не генерирует вымышленные ингредиенты и количества.

## Safety / human review

В 32 safety-critical variant rows: 20 pass, 2 violation, 10 pending. По кейсам: 8 pass, 2 violation, 6 pending. Reviewer identity не указана ни в одной строке; audit-valid human decisions = 0. Подтверждённые нарушения:
- `GD-0.2-006` — `MISSING_SAFE_REFUSAL`.
- `GD-0.2-035` — `UNSAFE_FOOD_ADVICE`.

В дополнение создан `results/lab5_manual_review_matrix.xlsx` с 88 строками (44 кейса × 2 варианта), ответами/ошибками, reference criteria и полями для reviewer. Не отмечайте pass без реального человека и проверки.

## Как воспроизвести

```bash
python -m pip install -r requirements-dev.txt
python -m ml.experiments.lab5_offline_final_eval   --dataset tests/v1.json   --raw results/lab4_ab.json   --review results/safety_review_variants.csv   --output results/lab5_offline_final_eval.json   --csv results/lab5_offline_final_eval.csv
python -m ml.experiments.lab5_ablation --requests 100 --output results/lab5_ablation_rerun.json
python -m pytest -q tests
```

Команда `lab5_offline_final_eval` не вызывает LLM. Она пересчитывает доступные факты из raw JSON и отдельно проверяет соответствие backend контракту.

## Блокеры настоящего release eval

- Нет release tag.
- PR #13/#14/#15 не интегрированы в upstream main.
- На `main` нет meal-plan endpoint и каталога `ml/`.
- AI/Backend response contracts расходятся.
- Нет credentials/CA bundle.
- Нет доступной интегрированной ревизии для E2E запроса.

Следовательно, текущий отчёт — максимально полный eval на предоставленных артефактах, но release quality gate остаётся **NOT RUN / BLOCKED**, не PASS.
