# Burndown. Сводка

> [!ИНФОРМАЦИЯ]
> Сроки сжаты.
>
> 23.11 - 11.12 (15 рабочих дней = 3 календарные недели).
>
> Вместо полноценных «Недель» принята концепция «**Гейтов**»:
>
> - **G1**: 23.11 - 27.11
> - **G2**: 30.11 - 04.12
> - **G3**: 07.12 - 11.12
>
> Все таблицы считаются **по гейтам**, а не по неделям.
>
> Сводка: [burndown.md](burndown.md)
> План: [burndown-plan.md](burndown-plan.md)
> Факт: [burndown-fact.md](burndown-fact.md)
> Приемка: [acceptance.md](acceptance.md)

## 1. Обзор

| Поле                           | Значение                         |
| ------------------------------ | -------------------------------- |
| Спринт                         | Спринт 4 (Лабораторная работа 4) |
| Период                         | 23.11 - 11.12                    |
| Владелец                       | PRODUCT / VO                     |
| Единица измерения              | SP (1 SP = 2 ч)                  |
| Дата планирования              | 23.11.2026                       |
| План-линия (остаток по гейтам) | 82 --> 65 --> 33 --> 0 SP        |
| План                           | burndown-plan.md, п. 1 - 3       |
| Факт                           | [Финальный срез 11.12](burndown-fact.md#финальный-срез-1112) |
| Приемка по гейтам              | acceptance.md, п. 1 - 3          |

### 1.1. Расшифровка ID и источники истины

| Префикс | Расшифровка                                                | Примеры                        | Источник истины                                                                                                                                                                                                                                                                                                                                                 |
| ------- | ---------------------------------------------------------- | ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `G`     | Гейт - контрольная точка спринта, а не календарная неделя  | G1, G2, G3                     | Даты и границы burndown.md; приемка [acceptance.md](acceptance.md) §1-3; скоуп по гейтам [mvp-scope.md](mvp-scope.md)                                                                                                                                                                                                                                           |
| `DOC`   | Документ / артефакт от Product VO                          | DOC-01 - DOC-04                | [iteration-notes.md](iteration-notes.md) §5, [quality-safety-answers.md](../use-cases/validation-report/quality-safety-answers.md) и [delivery-answers.md](../use-cases/validation-report/delivery-answers.md) - DOC-01; [roadmap.md](../roadmap.md) Веха 3/4 и [use-cases-list.md](../use-cases/description/01-in-scope/use-cases-list.md) - DOC-02/DOC-04; [prd.md](../prd.md) / [business-rules.md](../business-rules.md) - North Star для DOC-03 |
| `BUG`   | Баг/разрыв прототипа; `BUG-E*` - модельные находки Quality | BUG-001-BUG-050, BUG-E1-BUG-E8 | [bug-list.md](../use-cases/validation-report/bug-list.md) главный реестр `BUG-001…050`; [quality-sync-report.md](../use-cases/validation-report/quality-sync-report.md) `BUG-E1…E8`; доказательства [lab3-eval-report.md](../quality/lab3-eval-report.md), [eval-report-1.md](../quality/eval-report-1.md), [delivery-answers.md](../use-cases/validation-report/delivery-answers.md) - уточнения по BUG-014/020/021/022/024/025 и BUG-E4 |
| `INFRA` | Инфраструктурная задача Спринта 4                          | INFRA-01 - INFRA-05            | [roadmap.md](../roadmap.md) Веха 3 (CI/CD, staging, observability, лимиты); [delivery-answers.md](../use-cases/validation-report/delivery-answers.md) - INFRA-04 (проверка публикации) и INFRA-05 (CI smoke test); [adr-02-model-selection.md](../adr/adr-02-model-selection.md), [adr-03-security-boundaries.md](../adr/adr-03-security-boundaries.md) - INFRA-03 |
| `SEC`   | Безопасность и атаки по Threat Model                       | SEC-01                         | [adr-03-security-boundaries.md](../adr/adr-03-security-boundaries.md); Threat model и атаки - [roadmap.md](../roadmap.md) Веха 1 и 3; [delivery-answers.md](../use-cases/validation-report/delivery-answers.md) - safe-refusal и причины отказов; факт - [burndown-fact.md](burndown-fact.md) §3 |
| `CH`    | Change / правка Use Case по итогам валидации прототипа     | CH-01 - CH-46                  | [05-changes.md](../use-cases/validation-report/05-changes.md) - реестр правок; связанные баги - [bug-list.md](../use-cases/validation-report/bug-list.md); актуальные UC - [use-cases-list.md](../use-cases/description/01-in-scope/use-cases-list.md)                                                                                                             |
| `UC`    | Use Case. Пользовательский сценарий продукта               | UC-1 - UC-9                    | [use-cases-list.md](../use-cases/description/01-in-scope/use-cases-list.md) (v2), [01-summary.md](../use-cases/validation-report/01-summary.md) - статус после прототипа; [mvp-scope.md](mvp-scope.md) - IN/CONDITIONAL/CUT Спринта 4                                                                                                                              |
| `Q`     | Открытый вопрос по итогам валидации                        | Q-01 - Q-09                    | [iteration-notes.md](iteration-notes.md) §5 - реестр вопросов и статусов; ответы - [ai-engineer-answers.md](../use-cases/validation-report/ai-engineer-answers.md), [quality-safety-answers.md](../use-cases/validation-report/quality-safety-answers.md), [delivery-answers.md](../use-cases/validation-report/delivery-answers.md) |
| `NS` | North Star - кейс замера основной продуктовой метрики | NS-01 - NS-10 | [Матрица North Star, §3](../north-star.md#3-сквозные-кейсы-north-star) |
| `AC` | Acceptance Cases - дополнительные кейсы приемки. Критичные AC учитываются при решении о приемке | AC-01 - AC-08 | [Матрица North Star, §4](../north-star.md#4-дополнительные-кейсы-приемки) |

## 2. План и факт

| Точка | Плановый остаток, SP | Фактический остаток, SP | Разница, SP | Доказательство |
| --- | ---: | ---: | ---: | --- |
| Старт 23.11 | 82 | 82 | 0 | Исходный план |
| G1, срез 24.11 | 65 | 79 | +14 | DOC-01 и DOC-02, 3 SP |
| G2, факт от 26.11 | 33 | 67 | +34 | AI-артефакты, 12 SP |
| G3, срез 10.12 | 0 | 53 | +53 | BUG-010, BUG-011, BUG-018, BUG-023, BUG-026, DOC-04, 14 SP |
| G3, финальный срез 11.12 | 0 | 29 | +29 | Принято на финальном срезе: 24 SP |

План привязан к окончанию гейтов 27.11, 04.12 и 11.12. Факт привязан к датам доступных срезов. На 11.12 принято **53 из 82 SP**. Фактический остаток составляет **29 SP** при плановом остатке 0 SP. [Расчет и доказательства](burndown-fact.md).

![Burndown спринта 4, версия 5](burndown-chart/burndown-chart-v5.png)

### Списание на 11.12 по исходному скоупу

| Гейт | Остаток на 10.12, SP | Принято на 11.12, SP | Остаток на 11.12, SP | Решение Product / VO |
| --- | ---: | ---: | ---: | --- |
| G1 | 5 | 5 | 0 | BUG-001 и BUG-006 |
| G2 | 20 | 13 | 7 | BUG-021, INFRA-04, QA-E1/E3/E4 (0 SP), BUG-012 и BUG-014 |
| G3 | 28 | 6 | 22 | INFRA-01 и DOC-03 |
| **Итого** | **53** | **24** | **29** | BUG-018 и BUG-023 приняты и учтены на 10.12 |

## 3. Анализ отклонений

- G1: 9 SP за BUG-010, BUG-011, BUG-018 и BUG-023 учтены на 10.12. После приемки BUG-001 и BUG-006 на 11.12 остаток исходного скоупа G1 равен 0 SP.
- G2: на раннем срезе приняты AI-артефакты на 12 SP. На 11.12 закрыты еще 13 SP по решению Product / VO. На публичном staging Delivery получено 44/44 успешных генераций с GigaChat. Полный веб-сценарий на проде остается открытым.
- G3: на 10.12 принято 5 SP по исходному скоупу G3 и 9 SP по переносу G1. На 11.12 в исходном скоупе G3 приняты INFRA-01 и DOC-03 на 6 SP. Rollback, прод-деплой и полноценный замер North Star отдельно не подтверждены.
- Quality & Safety: QA-E1/E3/E4 принято по решению Product / VO с оценкой 0 SP. Релизный quality gate остается неподтвержденным.
- Product: в прогоне 11 на Delivery 4230e17 локально подтверждены регистрация, вход, выход и изоляция плана. North Star: 0 из 10 подтвержденных успехов (0%), 3 кейса провалены, 7 заблокированы. Полная приемка не подтверждена. Покрытие 3/10. [Приемка и приоритеты](acceptance.md#5-итоговая-приемка-продукта---лр-5).
