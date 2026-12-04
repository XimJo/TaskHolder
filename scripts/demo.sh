#!/usr/bin/env bash
# Полный минимальный сценарий TaskHolder. Запускать после `docker compose up --build`.
set -e
API="http://localhost:8002"
USERS="http://localhost:8001"
NOTIFY="http://localhost:8003"

echo "== 0. health =="
curl -s $USERS/health; echo
curl -s $API/health; echo
curl -s $NOTIFY/health; echo

echo "== 1. создаём проект =="
curl -s -X POST $API/projects -H "Content-Type: application/json" \
  -d '{"name":"Сайт компании","description":"Редизайн главной","owner_id":1}'; echo

echo "== 2. создаём задачу, исполнитель bob (id=2) =="
curl -s -X POST $API/tasks -H "Content-Type: application/json" \
  -d '{"project_id":1,"title":"Сделать главную страницу","description":"Вёрстка по макету","deadline":"2026-12-20","assignee_id":2}'; echo

echo "== 3. bob читает уведомление и берёт задачу в работу =="
curl -s "$NOTIFY/notifications?user_id=2"; echo
curl -s -X PATCH $API/tasks/1/status -H "Content-Type: application/json" \
  -d '{"new_status":"in_progress"}'; echo

echo "== 4. перевёл на проверку и приложил файл =="
echo "Отчёт о вёрстке" > /tmp/report.txt
curl -s -X PATCH $API/tasks/1/status -H "Content-Type: application/json" \
  -d '{"new_status":"on_review"}'; echo
curl -s -X POST $API/tasks/1/attachment -F "file=@/tmp/report.txt"; echo

echo "== 5. менеджер alice видит уведомление и задачу с вложением =="
curl -s "$NOTIFY/notifications?user_id=1"; echo
curl -s $API/tasks/1; echo

echo "== 6. менеджер закрывает задачу: статус Готово =="
curl -s -X PATCH $API/tasks/1/status -H "Content-Type: application/json" \
  -d '{"new_status":"done"}'; echo

echo "== Итог: список задач и уведомления исполнителя =="
curl -s $API/tasks; echo
curl -s "$NOTIFY/notifications?user_id=2"; echo
