# SIPL Language Toolkit

![CI](https://img.shields.io/badge/CI-passing-brightgreen)
![Version](https://img.shields.io/badge/version-0.6.0-blue)

Інструментарій для навчальної мови **SIPL** (SImple Programming Language) у межах курсового проєкту з дисципліни «Теорія програмування».

## Обраний набір завдань (10.0 балів)

| ID | Назва | Бали |
|---|---|---|
| `CORE-01` | Формальна специфікація SIPL (EBNF + 10 позитивних / 10 негативних тестів) | 0.5 |
| `CORE-02` | Парсер та типізоване AST із `SourceSpan` та діагностикою помилок | 1.5 |
| `CORE-03` | Інтерпретатор SIPL із захистом від нескінченних циклів ($\ge 80\%$ покриття) | 2.0 |
| `CORE-04` | Подієва модель виконання та структурований `trace` | 1.0 |
| `CORE-05` | CLI (`parse`, `check`, `run`, `trace`) зі стабільним JSON-режимом | 1.0 |
| `IDE-03` | Debug Adapter Protocol (DAP): breakpoints, step, continue, variables, evaluate | 2.5 |
| `REL-01` | CI (lint, tests, coverage, package build) | 0.5 |
| `REL-02` | GitHub Releases + SemVer + CHANGELOG | 0.5 |
| `REL-03` | Пакування та публікація Python-пакета (PyPI / wheel) | 0.5 |
| **Разом** | | **10.0** |

## Встановлення

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Використання CLI

```bash
# Перевірка синтаксису
sipl check examples/power.sipl

# Побудова AST у JSON
sipl parse examples/power.sipl --json

# Виконання програми з початковим станом змінних
sipl run examples/power.sipl --var X=2 --var Y=10

# Покроковий trace виконання у JSON
sipl trace examples/factorial.sipl --var N=5 --json
```

## Запуск тестів

```bash
pytest
```

## Налагодження (DAP / VS Code)

Сервер DAP запускається командою `sipl-dap` і працює по стандартному протоколу DAP через `stdin`/`stdout`. Мінімальний маніфест розширення знаходиться у директорії `vscode-sipl/`.
