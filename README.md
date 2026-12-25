# GameStore API & DB Automated Tests

Набор автоматизированных API и интеграционных (PostgreSQL) тестов для учебного веб-приложения [GameStore](https://github.com/MaksimKuznetcov/game-store-app).

## Стек

* Python 3.13, Pytest
* Requests — HTTP-клиенты с логированием запросов/ответов в Allure
* Pydantic v2 — проверка схем ответов и ошибок
* Psycopg 3 — прямые SQL-проверки таблиц `users`, `games`, `orders` в PostgreSQL
* Allure Report + GitHub Actions

## Что внутри

* `clients/` — обертки над эндпоинтами API (`/auth`, `/games`, `/wallet`, `/orders`)
* `models/` — Pydantic-схемы ответов и ошибок FastAPI
* `db/` — подключение к PostgreSQL и хелперы для проверки/очистки тестовых данных
* `tests/` — тесты (позитивные, негативные, DDT через `parametrize`, E2E-сценарии)
* `TEST_CASES.md` — список тест-кейсов

## Локальный запуск

1. Запустите приложение и PostgreSQL из репозитория `game-store-app`:
   ```bash
   docker compose up -d --build
   ```

2. Склонируйте этот репозиторий и установите зависимости:
   ```bash
   git clone https://github.com/MaksimKuznetcov/game-store-api-tests.git
   cd game-store-api-tests
   py -3.13 -m venv .venv
   source .venv/Scripts/activate
   pip install -r requirements.txt
   cp .env.example .env
   ```

3. Запустите тесты:
   ```bash
   pytest
   ```

   Запуск по маркерам (`smoke`, `auth`, `games`, `wallet`, `orders`, `e2e`):
   ```bash
   pytest -m smoke
   ```

## Отчетность (CI/CD)

Актуальный отчет: [Allure Report (GitHub Pages)](https://maksimkuznetcov.github.io/game-store-api-tests/)

>Пайплайн в GitHub Actions запускается автоматически при каждом пуше в репозиторий приложения `game-store-app` (через `repository_dispatch`), а также при изменениях в самих тестах.