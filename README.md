# Coworking Booking

Приложение для бронирования переговорных комнат и рабочих мест в коворкинге.
Курсовой проект по дисциплине «Конструирование программного обеспечения» (БНТУ, ФИТР).

## Возможности

- Регистрация и вход клиента, предустановленный администратор.
- Каталог переговорных комнат и рабочих мест.
- Бронирование с проверкой формата даты/времени, рабочих часов (08:00–22:00)
  и пересечений по времени.
- Расчёт стоимости: переговорные — по цене за час, рабочие места — скидка 10%
  при бронировании от 4 часов.
- Личный кабинет клиента: список бронирований, отмена будущих бронирований,
  экспорт Word-квитанции и PDF-билета.
- Панель администратора: управление пространствами (добавление, изменение,
  удаление), просмотр всех бронирований, отмена, экспорт финансового отчёта
  в Excel, резервное копирование и восстановление, просмотр журнала.
- Локализация интерфейса RU / EN, форматирование цены в BYN и даты.
- Журналирование в `data/app.log` с ротацией файлов.
- Автономная сборка `CoworkingApp.exe` и запуск в Docker (веб-режим).

## Стек

- Python 3.11+
- Flet 1.0+ (десктопный и веб-интерфейс)
- openpyxl (Excel), python-docx (Word), fpdf2 (PDF)
- PyInstaller / `flet pack` (сборка .exe)
- unittest (тесты)

## Структура проекта

```text
coworking_project/
├── coworking_core/       # ядро: модели, валидаторы, хранилище, журналирование
│   ├── models.py         # User, Workspace (ABC), MeetingRoom, Desk, Booking
│   ├── validators.py     # RegEx-проверки имени, email, пароля, даты и времени
│   ├── storage.py        # Singleton, JSON-хранилище, pickle-резервные копии
│   └── logger.py         # RotatingFileHandler -> data/app.log
├── services/
│   ├── export_service.py # Excel, Word, PDF, открытие файла для печати
│   └── i18n.py           # словари RU / EN, форматирование цены и даты
├── ui/
│   ├── login_view.py     # вход и регистрация
│   ├── client_view.py    # вкладки клиента
│   └── admin_view.py     # вкладки администратора
├── tests/
│   └── test_core.py      # unittest: цены, конфликты, RegEx, JSON/Pickle, экспорт
├── docs/
│   └── index.html        # документация, сгенерированная pydoc
├── data/                 # создаётся автоматически: JSON, backup.pkl, app.log
├── assets/fonts/         # DejaVuSans для кириллицы в PDF
├── main.py               # точка входа Flet
├── build_exe.py          # сборка CoworkingApp.exe
├── pyproject.toml        # конфигурация пакета
├── Dockerfile
├── .dockerignore
├── requirements.txt
└── README.md
```

## Установка и запуск

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

При первом запуске автоматически создаётся каталог `data/` с файлами
`users.json`, `workspaces.json`, `bookings.json` и `app.log`.

### Учётная запись администратора

- Email: `admin@coworking.by`
- Пароль: `admin123`

Клиент регистрируется самостоятельно на экране входа.

## Запуск в веб-режиме

```bash
COWORKING_WEB=1 python main.py
```

По умолчанию сервер слушает `127.0.0.1:8550`. Адрес и порт можно задать
переменными `COWORKING_HOST` и `COWORKING_PORT`.

## Docker

```bash
docker build -t coworking-booking .
docker run --rm -p 8550:8550 coworking-booking
```

После запуска откройте `http://localhost:8550`.

## Тесты

```bash
python -m unittest discover -s tests -v
```

Покрыты расчёт стоимости, скидка для рабочих мест, конфликты бронирований,
рабочие часы, права отмены, регулярные выражения, сохранение JSON,
резервное копирование Pickle, журналирование и экспорт Excel / Word / PDF.

## Документация

HTML-документация API находится в `docs/index.html` и сгенерирована модулем
`pydoc` из исходного кода.

## Сборка исполняемого файла

```bash
python build_exe.py
```

Скрипт вызывает `flet pack` (PyInstaller) и создаёт `dist/CoworkingApp.exe`
(на Windows) — один автономный файл. Каталог `data/` при этом создаётся рядом
с исполняемым файлом.

## Соответствие лабораторным работам

| Требование | Где реализовано |
|---|---|
| Сериализация JSON и бинарная Pickle, Singleton | `coworking_core/storage.py` |
| Экспорт Excel с формулой `=SUM(...)` | `services/export_service.py`, `export_financial_report` |
| Экспорт Word (персональная квитанция) | `services/export_service.py`, `export_receipt_docx` |
| PDF-билет и печать | `services/export_service.py`, `export_ticket_pdf`, `open_file` |
| Журналирование с ротацией | `coworking_core/logger.py` |
| Локализация RU / EN, валюта и дата | `services/i18n.py` |
| RegEx-валидация | `coworking_core/validators.py` |
| Документация pydoc | `docs/index.html` |
| Модульные тесты unittest | `tests/test_core.py` |
| Docker | `Dockerfile`, `.dockerignore` |
| Сборка .exe | `build_exe.py` |

## Данные приложения

- `data/users.json` — пользователи (пароль хранится в виде SHA-256 хеша).
- `data/workspaces.json` — переговорные и рабочие места.
- `data/bookings.json` — бронирования.
- `data/backup.pkl` — резервная копия (создаётся кнопкой администратора).
- `data/app.log` — журнал приложения.
- `data/report.xlsx`, `data/receipts/`, `data/tickets/` — результаты экспорта.
