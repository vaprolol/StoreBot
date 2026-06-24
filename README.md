<p align="center">
  <img src="https://img.icons8.com/fluency/96/shop.png" width="72"/>
</p>

<h1 align="center">🛍 Store Bot</h1>

<p align="center">
  <b>Telegram-магазин на Python · Aiogram 3.x · SQLite / JSON</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.13-blue?style=flat&logo=python"/>
  <img src="https://img.shields.io/badge/aiogram-3.13-2ba3e6?style=flat&logo=telegram"/>
  <img src="https://img.shields.io/badge/license-MIT-green?style=flat"/>
</p>

---

**Store Bot** — готовый шаблон Telegram-магазина для продажи любых товаров.  
Каталог, корзина, промокоды, отзывы, админ-панель и статистика.

## ✨ Возможности

- **🛍 Каталог** — категории, товары с фото и ценой
- **🛒 Корзина** — добавление, удаление, промокоды
- **⭐️ Отзывы** — оценка 1–5 после покупки
- **💳 Промокоды** — фиксированная / процентная скидка
- **👑 Админ-панель** — CRUD товаров, промокодов, просмотр заказов
- **📊 Статистика** — выручка, средний чек, топ товаров
- **💾 SQLite / JSON** — переключение через `STORAGE_TYPE`

## 🚀 Быстрый старт

```bash
git clone <repo> && cd telegram-store-bot
pip install -r requirements.txt
cp .env.example .env  # → BOT_TOKEN + ADMIN_IDS
python bot.py
```

## 🏗 Архитектура

```
telegram-store-bot/
├── bot.py                 # Точка входа + Storage Factory
├── config.py              # Конфигурация из .env
├── app/
│   ├── handlers/          # start · catalog · cart · order
│   │                     # admin · stats · reviews · promos
│   ├── keyboards/         # Inline + Reply клавиатуры
│   ├── database/          # SQLite / JSON хранилище
│   ├── filters/           # IsAdminFilter
│   ├── middlewares/       # Throttling (anti-flood)
│   ├── states/            # FSM для админ-панели
│   └── utils/             # Пагинация, форматирование
└── data/                  # products.json, categories.json
```

## Поток пользователя

```
/start → Каталог → Товар → + в корзину → Оформить → Отзыв
                            ↑ промокод
         Админ → Статистика · Промокоды · Отзывы · Управление
```

## Команды

| Команда | Действие |
|---------|----------|
| `/start` | Главное меню |
| `/admin` | Панель администратора |

> Для использования админ-панели укажите `ADMIN_IDS` в `.env`.

## Переключение хранилища

```env
STORAGE_TYPE=sqlite   # Продакшен — SQLite (по умолчанию)
STORAGE_TYPE=json     # Портативный — JSON-файлы
```
