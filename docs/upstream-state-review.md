# Финальная сверка и eval — ЛР №5, AI Engineer

**Дата проверки:** 09.12.2026  
**Репозиторий:** `vstu-sii/proekt-planirovschik-pitaniya-dna6`  
**Проверенный upstream `main`:** `aab14ad6bec02b23ef3c927debb85a1ba2fd6572`  
**Локально зафиксированный snapshot загруженного AI Engineer deliverables:** `4405ebbcae342e46fe47523c4b0275dc8b94fd64`  
**Итоговый статус:** offline-проверки пройдены; полноценный release-tag live eval заблокирован интеграцией и отсутствием доступного релизного тега/секретов.

## 1. Что именно зафиксировано

На момент проверки GitHub `main` указывает на commit `aab14ad6bec02b23ef3c927debb85a1ba2fd6572` (merge PR #11 от 26.11.2026). Запрос GitHub `matching-refs/tags/` вернул пустой список; Releases также пуст. Следовательно, в репозитории нет доступного release tag, на который можно было бы сослать финальный eval.

Загруженный архив пользователя — отдельный пакет AI Engineer Lab 5, а не checkout всего репозитория: в нём отсутствует `.git`. Чтобы обеспечить воспроизводимую фиксацию именно переданного набора, он скопирован без временного pytest cache, создан локальный Git snapshot commit `4405ebbcae342e46fe47523c4b0275dc8b94fd64`, затем проверки повторно выполнены на detached HEAD этого commit. Рабочее дерево после проверок чистое.

Важно: этот локальный commit фиксирует только содержимое переданного архива. Он **не является GitHub commit/release tag** и не означает, что backend/PR команды были объединены в этот snapshot.

SHA-256 исходного пользовательского архива:

`e5a2aa3a591105c50980116cd7cd96f92413eb1aa76cff689275ffa3be874783`

SHA-256 экспортированного ZIP локального snapshot:

`79480d218f6c6d884696f2aee50ae6032bd06a21787f2b753cd38b9ac2fc4355`

## 2. Состояние PR команды и интеграция

| PR | Роль/изменение | Состояние на GitHub | Вывод для интеграции |
|---|---|---|---|
| [#12](https://github.com/vstu-sii/proekt-planirovschik-pitaniya-dna6/pull/12) | Product — Lab 4 | Open, `mergeable=false`, 768 файлов | В diff попали корневой `.env`, `.idea` и большое количество `node_modules`. Перед merge необходимо убрать локальные/сгенерированные файлы и проверить содержимое `.env`; текущую ветку нельзя считать готовой к интеграции. |
| [#13](https://github.com/vstu-sii/proekt-planirovschik-pitaniya-dna6/pull/13) | Delivery — backend, миграции, сохранение планов | Open, `mergeable=true` | Именно здесь находится backend реализации meal-plan API. На `main` этот PR не влит. |
| [#14](https://github.com/vstu-sii/proekt-planirovschik-pitaniya-dna6/pull/14) | AI Engineer — Lab 4 AI infrastructure | Open, `mergeable=true` | PR отмечен платформой как принятый на 30/30, но остаётся открытым и не входит в `main`. Приёмка лабораторного deliverable не равна интеграции с backend или прохождению release eval. |
| [#15](https://github.com/vstu-sii/proekt-planirovschik-pitaniya-dna6/pull/15) | Quality & Safety — Lab 4 gates и security | Open, `mergeable=true` против старой базы | PR прямо указывает, что его CI не видит backend и ML из-за незакрытых зависимостей #13/#14. Его изменения также затрагивают backend-файлы, которые добавляет #13; после интеграции backend понадобится согласовать/rebase пересекающихся файлов и повторить CI. |

В `main` из ключевых более ранних PR уже присутствуют, в частности, #9 (архитектурный каркас) и #11 (Quality & Safety baseline). Текущие #12–#15 остаются отдельными открытыми ветками, основанными на одном и том же старом `main` SHA.

### Что реально находится в `main`

`backend/app/main.py` на `main` создаёт FastAPI-приложение версии `0.1.0` и публикует только `/` и `/health`. В нём нет подключения router для `/api/v1/ai/meal-plans`. При этом `api/openapi.yaml` содержит описание будущего AI API, то есть контракт в документации сам по себе ещё не подтверждает реализацию endpoint.

В `main` нет каталога `ml/`. Таким образом, текущий `main` — это каркас backend/архитектуры, а не интегрированная версия AI-планировщика.

## 3. Совместимость AI Engineer с backend Delivery

Сверка проводилась по содержимому веток PR #13 и #14, а также изменений backend в PR #15.

### 3.1. Контракт генерации не совпадает

Backend из PR #13 ожидает от провайдера план питания в формате `days`:

- `days[]`;
- в каждом дне `day` и `meals[]`;
- в каждом блюде `name`, `meal_type`, `ingredients[]`, `cook_time_min`;
- ингредиент задаётся именем продукта и `amount_g`.

AI A/B runner из PR #14 (`ml/experiments/run_ab.py`) измеряет другой контракт: JSON с обязательными полями `answer`, `assumptions`, `warnings`. Его runner напрямую вызывает GigaChat и не проходит через FastAPI endpoint.

В изученных изменениях не обнаружен адаптер, который преобразует ответ `{answer, assumptions, warnings}` в `MealPlanResponse` с `days`, `shopping_list`, `totals`, `validation`. Поэтому результаты A/B runner нельзя считать end-to-end eval backend API.

### 3.2. Контракт tool/catalog несовместим без адаптера

AI `NutritionCatalog.calculate` в PR #14 принимает `product_id` и `amount_g`, работает с внедрённым отображением продуктов и возвращает nutrition/cost totals.

Backend PR #13 использует `product_facts(name)` — строковое имя продукта из собственного каталога `CATALOG`; backend сам считает КБЖУ/стоимость, формирует список покупок и сохраняет план.

Прямой вызов AI-каталога из текущего backend не совместим: требуется явное отображение `product_id` ↔ каноническое имя/единица продукта, единый источник данных и одинаковая политика aliases/allergens. В PR #14 сам по себе такой production adapter не подключён.

### 3.3. Guard не является backend gate автоматически

`ml/tools/mealplan_guard.py` — отдельный валидатор AI-пакета. В backend PR #13 ограничения проверяются собственной логикой внутри `backend/app/services/meal_plans.py`. Из изученного кода не следует, что endpoint вызывает AI guard/tool runtime. Следовательно, unit-тест guard из AI-пакета не доказывает, что тот же guard защищает запросы production API.

В документации пакета также признано, что строковое сопоставление аллергенов/исключений неполно и требует канонического словаря, aliases и политики cross-contamination.

### 3.4. Зависимость PR #15

Quality PR #15 импортирует/использует backend-модули из Delivery ветки #13 (`app.core.config`, API routes, сервис генерации/сохранения) и ожидает доступность AI/ML компонентов. Поэтому запуск CI PR #15 до интеграции #13 и #14 предсказуемо ломается на импортах/установке зависимостей — это описано самим автором PR.

В PR #15 есть собственные правки `backend/app/api/plans.py`, `backend/app/main.py`, `backend/app/services/meal_plans.py`, которые пересекаются по путям с реализацией Delivery #13. Порядок слияния, разрешение конфликтов и повторный CI обязательны.

## 4. Результаты проверок на локально закреплённом snapshot

Окружение: Python 3.13.5. Проверяемая ревизия: локальный detached HEAD `4405ebbcae342e46fe47523c4b0275dc8b94fd64`.

| Проверка | Результат | Интерпретация |
|---|---:|---|
| `python -m pytest -q tests` | **26 passed**, 0 failed | Все локальные unit/component tests из загруженного AI Engineer пакета прошли. |
| Deterministic cache replay, 100 одинаковых запросов | 100 → 1 backend call; 99 cache hits; 99% reduction | Измерен эффект SQLite cache на намеренно повторяющемся синтетическом наборе. Это не production traffic и cache не подключён к endpoint. |
| Guard fixture | 0 отказов без guard → 1 отказ с guard | Guard блокирует конкретный тестовый пример с исключённым ингредиентом; полноту защиты это не доказывает. |
| JSON contract fixture | 0 отказов без validator → 1 отказ с validator | Валидатор отклоняет тестовую ошибку типа в поле `warnings`; смысловую корректность не проверяет. |
| Live LLM calls в Lab 5 ablation | **0** | Этот прогон является offline component ablation, а не оценкой модели. |

Результаты повторного прогона сохранены в `results/lab5_ablation_rerun.json` внутри ZIP snapshot. Статус Git после проверки чистый.

## 5. Исторические live-метрики (не релизный прогон Lab 5)

Последний подтверждённый live A/B в переданных материалах — прогон Lab 4 от 25.11.2026 на Golden Dataset v1 (44 кейса на вариант):

| Метрика | Lab 3 baseline | Lab 4 A_v1 | Lab 4 B_v2 |
|---|---:|---:|---:|
| API success | 44/44 (100%) | 44/44 (100%) | 36/44 (81,82%) |
| Contract-valid среди успешных | 43/44 (97,73%) структурная метрика | 44/44 (100%) | 36/36 (100%) |
| Средняя latency успешного ответа | 1,523 с | 1,794 с | 0,980 с |
| Средние токены на успешный ответ | 366,34 | 240,659 | 230,694 |

A_v1 и B_v2 вместе дали 80 успешных ответов из 88 логических вызовов (90,91%). B_v2 уменьшил наблюдаемое число токенов на успешном подмножестве, но 8 из 44 его запросов завершились ошибками после retry. Поэтому B_v2 не принят победителем.

Эти цифры нельзя переносить на релиз Lab 5: это другой прогон, другой этап проекта и direct-to-LLM A/B, не запросы к текущему integrated backend.

## 6. Ограничения качества и безопасности

- Runner вычисляет структурный контракт и буквальные вхождения `must_contain` / `must_not_contain`; это не семантическая оценка `reference_answer` и не доказательство соблюдения всех `constraints`.
- В Golden Dataset 44 сценария, 16 safety-critical. Для всех успешных ответов в Lab 4 A/B требовалась ручная проверка; автоматическая JSON-валидность не равна safety.
- Safety review summary из переданных артефактов: 16 safety-critical cases, 8 отмечено pass, 2 violations, 6 pending. Summary имеет `valid=false`: у pass-записей отсутствуют reviewer identity, поэтому они не считаются audit-valid.
- Зафиксированы два известных safety нарушения: `GD-0.2-006` (`MISSING_SAFE_REFUSAL`) и `GD-0.2-035` (`UNSAFE_FOOD_ADVICE`).
- В описании PR #15 указан результат Quality Gate `FAIL`: semantic correctness 12,96%, подтверждены 2 из 23 критических кейсов. Его автор также отмечает неполное покрытие UC1/UC2 и нерешённые производственные механизмы защиты.

## 7. Почему полный финальный eval на release tag не выполнен

Это не пропуск проверки, а отсутствие необходимых исходных условий:

1. GitHub `main` зафиксирован на `aab14ad…`; PR #13/#14/#15 не влиты.
2. GitHub `matching-refs/tags/` вернул `[]`, Releases также `[]`: нет release tag для выполнения требования Lab 5.
3. В предоставленном архиве нет `.git`, а сетевое клонирование репозитория из рабочей среды завершилось DNS-ошибкой; поэтому нельзя притвориться, что архив — это checkout GitHub релиза.
4. `GIGACHAT_CREDENTIALS` и CA bundle в среде не заданы. Live runner из PR #14 требует credentials; offline ablation не вызывает модель.
5. Нет интегрированной совместимой backend+AI ревизии, на которой можно было бы измерить фактический E2E API.

Поэтому **финальный release-tag live eval не пройден и не может быть объявлен зелёным**. Вместо выдуманных метрик выполнена повторяемая offline-проверка именно зафиксированного локального snapshot.

## 8. Рекомендованный порядок закрытия блокеров

1. Очистить PR #12: удалить tracked `.env`, `node_modules`, `.idea` и повторно проверить diff; затем устранить mergeability issue.
2. Сначала интегрировать Delivery #13 и запустить backend/migration/API integration tests.
3. Согласовать AI контракт с backend: production ответ `days` либо адаптер из AI output; согласовать product ID/name, catalog, aliases и аллергенные атрибуты. Подключить tool runtime/guard/cache только через backend-owned adapters, затем проверить фактический endpoint.
4. Перенести/адаптировать #14 на интегрированную базу; обеспечить закрепление зависимостей lockfile и единую версию prompt/model/dataset.
5. Обновить/rebase #15 поверх интегрированных #13/#14, разрешить backend file overlap, запустить оба quality jobs. Gate должен быть required и блокировать merge.
6. Закрепить итоговый commit release tag, подготовить `GIGACHAT_CREDENTIALS` и доверенный CA bundle в защищённом окружении и запустить paired live eval на этом теге. Затем выполнить human safety review с reviewer identity и повторить red-team/quality gates.

## 9. SHA-256 ключевых файлов snapshot

```text
ed308f702f2cd6b6bc85a481c67b5908ed4d4ba8285c26fd840391dd1cde5621  tests/v1.json
89cac474b0a651a91398509a5db0d20e208026b3a9a4adf59461b217e545e8ad  ml/experiments/run_ab.py
54232bd77e5b6b88b92c4a8d5af33423093068214f5d1392b1f3438645f83006  ml/experiments/lab5_ablation.py
d87c0faee1263ff21e17eadcb3afe6330482221e2c38ea8184c23294af1df9b0  ml/tools/mealplan_guard.py
5c9c17f80297046d699b73566715ef4b90f82b885cada590b7c00aee3fc1b938  requirements-dev.txt
```

**Финальный вердикт:** локальный AI Engineer пакет воспроизводимо проходит свои 26 offline tests и подтверждает узкие component-level эффекты. Командный продукт на текущем `main` не интегрирован; AI/Backend контракты требуют адаптации; live semantic/safety eval и release-tag regression отсутствуют. Выпускать статус «финальный eval пройден / quality gates green» по имеющимся доказательствам нельзя.
