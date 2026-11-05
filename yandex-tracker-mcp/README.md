# yandex-tracker-mcp: скачивание вложений

Upstream-образ `ghcr.io/aikts/yandex-tracker-mcp` отдаёт по вложениям только метаданные и ссылку,
а ссылка требует токен сервера (без него `401`). Здесь образ дополняется инструментом
`issue_download_attachment(issue_id, attachment_id)`:

- скачивает файл тем же клиентом и с той же авторизацией, что остальные инструменты (токен остаётся в контейнере);
- сохраняет в каталог хоста `TRACKER_ATTACHMENTS_HOST_DIR` (`<каталог>/<задача>/<id вложения>/<имя>`) и возвращает путь;
- картинки до 5 МБ дополнительно возвращает прямо в ответе;
- лимит размера — `TRACKER_ATTACHMENTS_MAX_BYTES` (по умолчанию 50 МБ).

## Установка на другой машине

1. `git pull` в этом репозитории.
2. В `.env` добавить `TRACKER_ATTACHMENTS_HOST_DIR` — абсолютный путь на хосте (пример в `.env.example`).
3. `docker compose -f docker-compose-yandex.yml build yandex-tracker-mcp`
4. `docker compose -f docker-compose-yandex.yml up -d --no-deps yandex-tracker-mcp`
5. Перезапустить MCP-клиент (инструмент появится в списке).

## Обновление upstream

`docker compose -f docker-compose-yandex.yml build --pull yandex-tracker-mcp`, затем `up -d --no-deps`.
Если сборка падает на `patch_register.py` — upstream изменил `mcp_tracker/mcp/tools/__init__.py`,
нужно поправить якоря в патче. Если инструмент скачивания появится в upstream, этот каталог
и блок `build:` в compose можно удалить.

## Файлы

- `attachment_download.py` — сам инструмент (копируется в образ);
- `patch_register.py` — регистрирует его при сборке, падает при изменении структуры upstream;
- `Dockerfile` — `FROM` upstream-образа.
