# EngSpeech Bot

Telegram-бот для изучения английского языка с AI-репетитором.

## Рабочий процесс

**Локально ничего не запускается.** Бот живёт на сервере `144.31.165.104`.

```
Редактируешь код на Mac → git push → пулишь на сервере → перезапускаешь бота
```

---

## Работа с кодом на Mac

```bash
# Клонировать
git clone https://github.com/kworloff/EngSpeech.git
cd EngSpeech

# Внести изменения, затем запушить
git add .
git commit -m "описание изменений"
git push
```

---

## Применить изменения на сервере

```bash
ssh root@144.31.165.104

cd /root/engspeech
git pull
systemctl restart engspeak
```

Или одной командой с Mac:
```bash
ssh root@144.31.165.104 "cd /root/engspeech && git pull && systemctl restart engspeak"
```

---

## Посмотреть логи бота

```bash
ssh root@144.31.165.104 "journalctl -u engspeak -f"
```

---

## Структура проекта

```
bot/
  handlers/      — хэндлеры (start, chat, test, admin)
  keyboards/     — клавиатуры и кнопки
  middlewares/   — user middleware, limits middleware
  filters/       — фильтр IsAdmin
  states/        — FSM состояния
  data/          — банк вопросов для теста
core/
  config.py      — настройки из .env
db/
  models.py      — SQLAlchemy модели (User, Word, Subscription, ...)
  session.py     — async engine
services/
  ai_service.py  — OpenRouter API (GPT-4o/mini)
  user_service.py — работа с пользователями
alembic/         — миграции БД
```

---

## .env на сервере

Файл `/root/engspeech/.env` уже заполнен. При изменении переменных — редактировать напрямую на сервере, в репозиторий не коммитить.

---

## Сервер

| | |
|---|---|
| IP | 144.31.165.104 |
| OS | Ubuntu 22.04 |
| Bot | systemd service `engspeak` |
| DB | PostgreSQL 16 (Docker) |
| Cache | Redis 7 (Docker) |
