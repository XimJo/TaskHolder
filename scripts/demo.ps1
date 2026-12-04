# Демо-сценарий TaskHolder для PowerShell.
# Запускать после `docker compose up --build`:  .\scripts\demo.ps1
# Тексты в запросах намеренно латиницей: в Windows PowerShell 5.1 аргументы с кириллицей
# передаются в кодировке системы и могут исказиться.

$API    = "http://localhost:8002"
$USERS  = "http://localhost:8001"
$NOTIFY = "http://localhost:8003"

function Section($t) { Write-Host "`n=== $t ===" -ForegroundColor Cyan }

Section "0. health"
curl.exe -s "$USERS/health"
curl.exe -s "$API/health"
curl.exe -s "$NOTIFY/health"

Section "1. create project"
curl.exe -s -X POST "$API/projects" -H "Content-Type: application/json" -d '{"name":"Company website","description":"Redesign of the main page","owner_id":1}'

Section "2. create task, assignee bob (id=2)"
curl.exe -s -X POST "$API/tasks" -H "Content-Type: application/json" -d '{"project_id":1,"title":"Make the main page","description":"Layout by mockup","deadline":"2026-12-20","assignee_id":2}'

Section "3. bob reads notifications and starts the task"
curl.exe -s "$NOTIFY/notifications?user_id=2"
curl.exe -s -X PATCH "$API/tasks/1/status" -H "Content-Type: application/json" -d '{"new_status":"in_progress"}'

Section "4. move to review and attach file"
Set-Content -Path report.txt -Value "Layout report"
curl.exe -s -X PATCH "$API/tasks/1/status" -H "Content-Type: application/json" -d '{"new_status":"on_review"}'
curl.exe -s -X POST "$API/tasks/1/attachment" -F "file=@report.txt"

Section "5. manager alice sees notification and task with attachment"
curl.exe -s "$NOTIFY/notifications?user_id=1"
curl.exe -s "$API/tasks/1"

Section "6. manager closes the task: status done"
curl.exe -s -X PATCH "$API/tasks/1/status" -H "Content-Type: application/json" -d '{"new_status":"done"}'

Section "Final: task list and notifications"
curl.exe -s "$API/tasks"
curl.exe -s "$NOTIFY/notifications?user_id=2"
