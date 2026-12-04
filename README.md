# TaskHolder — платформа командной работы

Веб-платформа для управления проектами и задачами: создание проектов, постановка задач,
назначение исполнителей, отслеживание дедлайнов, обмен файлами и уведомления внутри задач.
Целевая аудитория: IT-команды, маркетинговые отделы и любые рабочие группы, которым нужна
централизованная работа с задачами.

## Минимальный пользовательский сценарий

1. **Менеджер** открывает проект и создаёт задачу: название, описание, дедлайн, исполнитель.
2. **Исполнитель** получает уведомление, переводит задачу в статус «В работе».
3. Исполнитель прикрепляет файл и переводит задачу в статус «На проверке».
4. **Менеджер** получает уведомление, проверяет результат и переводит задачу в «Готово».

## Сервисы

| Сервис | Порт | Ответственность | БД |
|---|---|---|---|
| user-service | 8001 | пользователи и роли (manager/developer) | users_db |
| task-service | 8002 | проекты, задачи, статусы, вложения | tasks_db |
| notification-service | 8003 | уведомления | notifications_db |
| web | 8080 | простой веб-интерфейс (nginx) | — |

Все сервисы — FastAPI. task-service синхронно (HTTP) обращается к user-service
(проверка исполнителя перед назначением) и к notification-service (уведомления,
best-effort: недоступность соседа не ломает сценарий). Все сервисы работают с одной
СУБД PostgreSQL (healthcheck + volume `db_data`), каждая — со своей базой.
Вложения хранятся в volume `files_data` на стороне task-service.

## Запуск

    docker compose up --build

Первая сборка занимает пару минут (скачиваются образы python и postgres).

## Проверка

1. Веб-интерфейс: <http://localhost:8080> — пользователи, проекты, задачи, статусы, файлы, уведомления.
2. Документация API: <http://localhost:8001/docs>, <http://localhost:8002/docs>, <http://localhost:8003/docs>.
3. Быстрая проверка:
       curl http://localhost:8001/health
       curl http://localhost:8002/health
       curl http://localhost:8003/health
       curl http://localhost:8002/projects
4. Полный сценарий:
   - Linux/macOS/Git Bash: `bash scripts/demo.sh`
   - Windows PowerShell: `powershell -ExecutionPolicy Bypass -File scripts/demo.ps1`

Ожидаемый вывод — в `scripts/demo_output.txt`.

## Структура проекта

    taskholder/
    ├── docker-compose.yml      # все сервисы + PostgreSQL, volume db_data
    ├── db/init.sql             # создание users_db / tasks_db / notifications_db и таблиц
    ├── user-service/           # пользователи и роли
    ├── task-service/           # проекты, задачи, статусы, вложения
    ├── notification-service/   # уведомления
    ├── web/                    # простой веб-интерфейс (nginx + статика)
    ├── scripts/demo.sh         # демо-сценарий (bash)
    ├── scripts/demo.ps1        # демо-сценарий (PowerShell)
    ├── scripts/demo_output.txt # ожидаемый вывод для защиты
    └── docs/                   # C4-схемы: Context, Container, Component

## API (кратко)

- user-service: `GET /users`, `GET /users/{id}`, `POST /users`, `GET /health`
- task-service: `GET/POST /projects`, `GET /tasks`, `GET /tasks/{id}`, `POST /tasks`,
  `PATCH /tasks/{id}/status`, `POST /tasks/{id}/attachment` (multipart),
  `GET /tasks/{id}/attachments/{id}` (скачивание), `GET /health`
- notification-service: `GET /notifications[?user_id=]`, `GET /notifications/user/{id}`,
  `POST /notifications`, `GET /health`

## Проверка сохранности данных (volume db_data)

    docker compose down
    docker compose up -d
    curl http://localhost:8002/tasks   # задачи на месте — данные сохранились

## Архитектура

C4-схемы лежат в `docs/`: c4_context.png, c4_container.png, c4_component.png.

## Что можно добавить дальше

- API-шлюз с JWT-аутентификацией (сейчас сервисы открыты — учебный вариант);
- RabbitMQ/Kafka вместо синхронных вызовов для уведомлений;
- роли и права на уровне проектов.
