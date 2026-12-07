# Развертывание на Cloudflare Workers

## Требования

- Node.js
- uv
- Аккаунт Cloudflare
- wrangler / pywrangler

## Локальный запуск

```bash
uv run pywrangler dev
```

Сервис будет доступен на порту 8787. Для локального webhook используйте туннель (cloudflared/ngrok).

## Создание D1 и применение схемы

```bash
uv run pywrangler d1 create insomnia-bot-db
# Скопировать database_id в wrangler.toml
uv run pywrangler d1 execute insomnia-bot-db --file=schema.sql --remote
```

## Перенос боевой БД

```bash
python scripts/migrate_sqlite_to_d1.py /path/to/db.sqlite
uv run pywrangler d1 execute insomnia-bot-db --file=dump.sql --remote
```

## Деплой

```bash
uv run pywrangler deploy
```

## Установка webhook

```bash
API_KEY=... BOT_NAME=... WORKER_URL=https://<worker>.workers.dev bash scripts/set_webhook.sh
```

## Регистрация бота

Отправьте боту команду `/register` в личном чате. Затем добавьте бота в группу и выполните `/attach`.