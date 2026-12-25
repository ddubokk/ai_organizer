# AI Organizer — локальный ИИ-органайзер файлов

Python-проект для безопасной сортировки и переименования локальных файлов с помощью локальных правил и Google Gemini API через консольный интерфейс и веб-дашборд.

## Содержание
- [Технологии](#технологии)
- [Установка и запуск](#установка-и-запуск)
- [Описание модулей](#описание-модулей)
- [Тестирование](#тестирование)
- [Что выполнено](#что-выполнено)
- [Автор](#автор)

## Технологии
- Python 3.13+
- Poetry
- Google GenAI (`gemini-3.5-flash-lite` с автоматическим fallback на `gemini-3.1-flash-lite`)
- Pydantic v2
- FastAPI + Uvicorn + Jinja2
- Rich + Watchdog
- PyPDF / python-docx / openpyxl / python-pptx
- Pytest + Pytest-cov
- Flake8 / Mypy / Black / Isort

## Установка и запуск
1. `git clone https://github.com/ddubokk/ai_organizer`
2. `cd ai_organizer`
3. `poetry install`
4. Настройте `.env` по образцу `.env.example` (`GEMINI_API_KEY`, опционально `HTTP_PROXY` / `HTTPS_PROXY`).
5. **Запуск:**
   - Консольный интерфейс и страж папок: `poetry run ai-organizer`
   - Локальный веб-дашборд (`http://127.0.0.1:8000` без автооткрытия вкладки): `poetry run ai-organizer-web`

## Описание модулей
1. `src/ai_organizer/extractor.py` — извлечение текстового и мета-содержания из документов различных форматов (PDF, Docx, Excel, PPTX).
2. `src/ai_organizer/rules.py` — определение логики обработки и правил категоризации файлов.
3. `src/ai_organizer/planner.py` — анализ контекста файлов и формирование плана действий с использованием ИИ.
4. `src/ai_organizer/executor.py` — безопасное выполнение операций файловой системы (перемещение, переименование) с проверкой прав.
5. `src/ai_organizer/logger.py` — централизованное логирование всех операций и ошибок для аудита.
6. `src/ai_organizer/cli.py` — консольный интерфейс для взаимодействия с пользователем и управления фоновыми процессами.
7. `src/ai_organizer/web.py` — FastAPI-сервер для визуального управления процессом, использующий `templates/index.html`, `static/style.css` и `static/app.js` для фронтенда.

## Тестирование
Все модули покрыты тестами в директории `tests/` (`test_cli.py`, `test_executor.py`, `test_extractor.py`, `test_logger.py`, `test_planner.py`, `test_rules.py`, `test_web.py`).
Тесты используют изолированную фикстуру `tmp_path` для операций с ФС и моки для API.
- Запуск всех тестов: `poetry run pytest`
- Запуск с покрытием: `poetry run pytest --cov=src`

## Что выполнено
- [x] Реализованы все основные модули системы.
- [x] Внедрена защита от Path Traversal и Prompt Injection.
- [x] Настроена fallback-цепочка моделей (gemini-3.5-flash-lite -> gemini-3.1-flash-lite).
- [x] Разработан и интегрирован локальный веб-дашборд.

## Автор
- [Alex Bakal (ddubokk)](https://github.com/ddubokk)


Инструмент командной строки для автоматической организации файлов и документов с использованием ИИ.

## Архитектура
Система представляет собой многоуровневое приложение для классификации и перемещения файлов:
- **Core Engine**: Модуль планирования задач и анализа файлов.
- **AI Integration**: Цепочка моделей Gemini (основная: `gemini-3.5-flash-lite`, fallback: `gemini-3.1-flash-lite`).
- **Safety Layer**: Встроенная защита от Path Traversal (валидация путей) и Prompt Injection (фильтрация пользовательского ввода).

## Установка
```bash
poetry install
```

## Запуск
Приложение предоставляет две точки входа:
1. **CLI**:
   ```bash
   poetry run ai-organizer
   ```
2. **Web API**:
   ```bash
   poetry run ai-organizer-web
   ```

## Тестирование и качество
Проект покрыт автоматическими тестами.

Запуск всего набора тестов с анализом покрытия:
```bash
poetry run pytest --cov=src
```

Запуск линтеров и статической типизации:
```bash
poetry run isort .
poetry run black .
poetry run flake8
poetry run mypy src tests
```

