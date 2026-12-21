# Lab 5 — ablation: что реально дало эффект

## Цель и метод

Дополнительно выполнен offline replay audit: `ml/experiments/lab5_offline_final_eval.py`. Результаты: `results/lab5_offline_final_eval.json` и `.csv`. Он обнаружил 0/80 совместимых выходов с backend контрактом Delivery PR #13. Это выявленная несовместимость форматов, не новая live оценка модели.

Ablation отделяет вклад отдельных механизмов. Выполнены два слоя анализа:

1. Исторический A/B prompt comparison на одном Golden Dataset v1 (44 кейса на вариант) из последнего live прогона Lab 4.
2. Новый детерминированный component ablation без live LLM вызовов: cache включён/выключен, guard включён/выключен, строгая проверка JSON-контракта включена/выключена.

Важно: второй слой измеряет вклад компонентов на контролируемых fixtures, а не семантическое качество модели. Результат сохранён в `results/lab5_ablation.json`, код — `ml/experiments/lab5_ablation.py`, ноутбук — `notebooks/Lab5_AI_Engineer_Ablation.ipynb`.

## Исторический prompt A/B

| Наблюдение | A_v1 | B_v2 |
|---|---:|---:|
| API success | 44/44 | 36/44 |
| Contract-valid среди успешных | 100% | 100% |
| Mean tokens / successful call | 240,659 | 230,694 |
| Mean latency successful | 1,794 с | 0,980 с |

B_v2 уменьшил среднее число токенов на успешный вызов на 4,14%, но получил 8 SDK/API ошибок после retry. Поэтому уменьшение токенов нельзя считать общим улучшением: end-to-end успешность B_v2 ниже, а winner не объявляется. Причина неполного upstream ответа не установлена.

## Component ablation (локальный повторяемый эксперимент)

| Компонент | Выключен | Включён | Вывод |
|---|---:|---:|---|
| SQLite cache, 100 одинаковых запросов | 100 backend calls | 1 backend call, 99 hits | Даёт измеримый эффект только при повторах идентичного запроса; 99% reduction в этом сценарии |
| Meal-plan guard, fixture с исключённым аллергеном | 0 отклонений | 1 отклонение | Guard блокирует проверенный fixture; это не доказывает полноту аллергенной защиты |
| JSON contract validator, fixture с числом в массиве warnings | 0 отклонений | 1 отклонение | Валидатор ловит структурную ошибку, но не оценивает смысл |

Команда:

```bash
python -m ml.experiments.lab5_ablation --requests 100 --output results/lab5_ablation.json
```

## Что дало прирост / пользу

- **Cache:** 100→1 backend calls на 100 идентичных запросах. Это реальный измеренный механизмный эффект в controlled replay. Для реального трафика эффект зависит от доли повторов; интеграции в endpoint пока нет.
- **Строгий JSON contract:** отсекает malformed outputs до передачи дальше. Повышает контрактную надёжность, но не смысловую точность.
- **Backend guard:** ловит tested excluded-ingredient fixture независимо от слов модели. Это defense-in-depth, не замена каноническому allergen catalog.
- **Prompt v2:** успешные ответы короче на 4,14% и быстрее в этом прогоне, но 8/44 вызовов завершились SDK/API ошибкой. Поэтому нельзя утверждать, что prompt v2 дал общий прирост качества или стоимости.

## Что не сработало / не доказано

- **Prompt v2 как безусловная замена v1:** не принят. API success упал до 81,82%; причина upstream не установлена. Нужен повторный paired run после исправления/диагностики SDK response handling.
- **Повторная попытка для B_v2:** 8 retry не восстановили ответы. Retry без классификации и исправления причины не решает malformed/empty provider response.
- **Cache как production optimization:** не доказан, потому что cache не интегрирован в endpoint и тестировался на намеренно идентичных запросах.
- **Literal safety checks:** не доказывают семантическую безопасность; human review обязателен.
- **String-based allergen matching:** ограничено, пока не подключён canonical allergen mapping из backend catalog.

## Последняя миля

В `ml/tools/mealplan_guard.py` добавлен fail-closed validation для malformed `excluded_products` и некорректного `max_cook_time_min`. Раньше нестроковое значение исключения могло привести к ошибке на `.strip()`. Теперь вход отклоняется типизированным `INVALID_CONSTRAINTS`. Регрессии: `tests/test_lab5_last_mile.py`.

Это hardening входного контракта, а не заявление о приросте качества модели. Подтверждение — локальный pytest.

## Дополнительный вывод по eval

Golden Dataset содержит 44 кейса, и все они помечены `human_review_status=pending`. Поэтому автоматический подсчёт совпадений с `reference_answer` нельзя выдавать за утверждённую семантическую метрику. Literal must_contain составляет около 5% и используется только как слабый диагностический индикатор. Вариантам нужна ручная семантическая проверка.

## Ограничения

Live LLM ablation отключением prompt-компонентов на релизном теге не выполнен: release tag и live credentials недоступны. В этом отчёте явно отделены исторические live результаты от нового deterministic component ablation.
