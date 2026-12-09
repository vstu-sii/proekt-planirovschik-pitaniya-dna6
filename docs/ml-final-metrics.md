# Lab 5 — финальные метрики AI-части

## Статус измерения

На момент подготовки артефактов доступен последний подтверждённый live A/B прогон Lab 4 от 25.11.2026. **Это не замер на релизном теге Lab 5.** Репозиторий GitHub и список PR пока не удалось прочитать в текущем окружении, а release tag/lockfiles и live credentials не предоставлены. Поэтому ниже приведены фактические последние доступные числа, без выдачи их за релизные.

## Последний подтверждённый live прогон (Lab 4, исторический)

Повторный offline audit raw output сохранён в `results/lab5_offline_final_eval.json` и `results/lab5_offline_final_eval.csv`. Он не вызывает модель, а пересчитывает метрики из сохранённых ответов.

| Метрика | A_v1 | B_v2 | Примечание |
|---|---:|---:|---|
| Логические кейсы | 44 | 44 | Один и тот же Golden Dataset v1 |
| Успешные API вызовы | 44 (100%) | 36 (81,82%) | Всего 80/88 |
| Contract-valid среди успешных | 44/44 (100%) | 36/36 (100%) | Структурный, не semantic quality |
| Средняя latency успешного вызова | 1,794 с | 0,980 с | Только успешные вызовы |
| Средние токены на успешный вызов | 240,659 | 230,694 | У B_v2 на 4,14% ниже на успешном подмножестве |
| Retry | 1, восстановлен | 8, не восстановлены | 97 API попыток всего |

Суммарный usage успешных ответов: 11 261 input + 7 633 output = 18 894 токена. Восемь failed вызовов usage не вернули. Freemium фактическое списание — 0 ₽ в пределах доступной бесплатной квоты; условная цена токена не выдумывается.

### Динамика по семестру

![API success trend](../results/lab5_api_success_trend.png)

![Token usage trend](../results/lab5_token_trend.png)

![Latency trend](../results/lab5_latency_trend.png)

- Lab 3 baseline: 44/44 API success; 43/44 structured-valid (97,73%); средняя latency 1,523 с; средний usage 366,34 токена.
- Lab 4 A_v1: 44/44 API success; 44/44 contract-valid; latency 1,794 с; 240,659 токена.
- Lab 4 B_v2: 36/44 API success; 36/36 contract-valid среди успешных; latency 0,980 с; 230,694 токена.

Дополнительные показатели latency из offline replay: A_v1 p50=0,873 с, p95=2,802 с, max=32,766 с; B_v2 p50=0,898 с, p95=1,577 с, max=2,418 с. Средние значения считаются только по успешным ответам.

Literal `must_contain` hit rate составил 4,76% для A_v1 и 4,90% для B_v2; это лексическая эвристика, а не семантическая оценка. Все 44 кейса Golden Dataset имеют `human_review_status=pending`, поэтому утверждённого вручную эталонного набора в этом snapshot нет.

Сравнение структурной валидности между Lab 3 и Lab 4 следует трактовать осторожно: версии схемы/runner могли различаться. Для end-to-end результата Lab 4 доля кейсов с успешным contract-valid ответом составляет 80/88 = 90,91%, а не 100%.

## Стоимость

Для live Freemium прогона фактический charge равен 0 ₽ в пределах квоты. Объём токенов — 18 894. Для контролируемого cache replay 100 одинаковых запросов backend calls снизились с 100 до 1; token-equivalent reduction 99%. Это не production traffic и не денежная экономия. Cache пока не интегрирован в production endpoint.

## Совместимость с backend Delivery

По контракту PR #13 backend ожидает `MealPlanResponse` с `days`, `shopping_list`, `totals`, `validation`. AI runner возвращает `{answer, assumptions, warnings}`. Проверка 80 успешных исторических ответов дала **0/80 совместимых** payload. Добавлены `ml/contracts/meal_plan_response.py` и тесты контракта, но production adapter и endpoint integration отсутствуют. Это контрактный блокер, а не нулевая точность модели.

## Вывод

Качество формата у успешных ответов стабильно, но надёжность B_v2 недостаточна: 8/44 API/SDK failures. B_v2 нельзя объявлять победителем. Два подтверждённых safety нарушения в импортированной ручной проверке: GD-0.2-006 (MISSING_SAFE_REFUSAL) и GD-0.2-035 (UNSAFE_FOOD_ADVICE). Safety summary остаётся `valid=false`, поскольку reviewer identity не указана. Релизный quality gate не может быть объявлен зелёным.

## Команда релизного замера

После получения release tag и настроенного окружения:

```bash
git checkout <release-tag>
python -m pip install -r requirements-dev.txt
pytest -q tests
export GIGACHAT_CREDENTIALS='...'
export GIGACHAT_CA_BUNDLE_FILE='/path/to/ca-bundle.pem'
python -m ml.experiments.run_ab --dataset tests/v1.json --output results/release_eval.json --model GigaChat-2
```

Не помещайте credentials в репозиторий. После прогона пересчитайте API success, contract validity, latency, tokens, safety review и cost accounting из `release_eval.json`. В отчёт заносится SHA/tag, версия Python и зависимости. Без этих данных нельзя утверждать, что метрики измерены на релизе.
