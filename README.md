# English Words

Приложение-словарь на Python + Flet для Android.

Идея простая: сохранять слова, фразы и заметки с переводом именно в том виде, который понятен мне. Не выбирать из чужих вариантов перевода, а хранить свой рабочий вариант.

В приложении три вкладки:
- **Слова** - пары слово/перевод
- **Заметки** - правила, грамматика, любые записи
- **База** - импорт и выгрузка SQLite-базы

<img src="app.png">

## Структура проекта

```text
english-words/
├── main.py                    # Flet-интерфейс, точка входа приложения
├── database.py                # работа с SQLite
├── pyproject.toml             # настройки Flet-сборки
├── icon_android.png           # исходная иконка 512x512
├── data/
│   ├── words.txt
│   ├── notes.txt
│   └── import_txt_to_db.py
└── words.db                   # локальная база для разработки
```

Главные настройки сборки находятся в `pyproject.toml`:

```toml
[tool.flet]
product = "English Words"
artifact = "english-words"
bundle_id = "org.englishwords.englishwords"
build_number = 2

[tool.flet.android]
adaptive_icon_background = "#10151c"

[tool.flet.app]
module = "main"
```

Важно:
- `module = "main"` означает, что Flet запускает `main.py`
- `artifact = "english-words"` дает файл `english-words.apk`
- `bundle_id` нельзя менять между релизами, если нужно обновление поверх старой установки
- `build_number` должен увеличиваться при каждой новой сборке для телефона

## Запуск на ПК

```bash
uv venv --seed
source .venv/bin/activate
uv pip install -r <(uv pip compile pyproject.toml)
python3 main.py
```

Если зависимости уже стоят:

```bash
source .venv/bin/activate
python3 main.py
```

## Сборка APK в Google Colab

Это основной способ сборки APK.

### 1. Открыть Colab

Перейти на [colab.research.google.com](https://colab.research.google.com) и создать новый notebook.

### 2. Установить Flet

```python
!python -m pip install --upgrade pip setuptools
!pip install flet
!apt-get update
!apt-get install -y ninja-build cmake clang pkg-config
```

### 3. Загрузить файлы проекта

```python
from google.colab import files
uploaded = files.upload()
```

Загрузить минимум:
- `main.py`
- `database.py`
- `pyproject.toml`
- `icon_android.png`
- `my-release-key.jks`

Если нужна стартовая база или импорт:
- `words.db`
- `data/words.txt`
- `data/notes.txt`
- `data/import_txt_to_db.py`

### 4. Подготовить иконки для Flet

Flet ищет иконки в папке `assets`, а не в корне проекта.

```python
!mkdir -p assets
!cp -f icon_android.png assets/icon_android.png
!cp -f icon_android.png assets/icon.png
!find assets -maxdepth 2 -type f -exec file {} \;
```

В выводе должно быть примерно:

```text
assets/icon_android.png: PNG image data, 512 x 512
assets/icon.png: PNG image data, 512 x 512
```

### 5. Настроить подпись APK

```python
%env FLET_ANDROID_SIGNING_KEY_STORE=/content/my-release-key.jks
%env FLET_ANDROID_SIGNING_KEY_ALIAS=englishwords
%env FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD=3190506
%env FLET_ANDROID_SIGNING_KEY_PASSWORD=3190506
```

Для обновлений поверх старой версии нужен тот же `.jks`, тот же alias и тот же `bundle_id`.

### 6. Собрать APK

Перед каждой новой сборкой увеличивать `--build-number`.

Пример для версии `0.2.1` и build number `3`:

```python
!flet build apk --clear-cache -v --build-version 0.2.0 --build-number 2
!git config --global --add safe.directory /root/flutter
!git config --global --add safe.directory /root/flutter/3.41.4
```

В логе должны быть строки:

```text
Found "icon" image at /content/assets/icon.png
Found "icon_android" image at /content/assets/icon_android.png
Customized app icons
Generated app icons
Renamed build output from app-release.apk to english-words.apk
```

Готовый файл будет здесь:

```text
build/apk/english-words.apk
```

### 7. Проверить, что иконки попали в APK

```python
!unzip -l build/apk/english-words.apk | grep -E 'mipmap-.*/ic_launcher|mipmap-anydpi'
```

Если выводит `mipmap-*/ic_launcher.png`, значит иконки внутри APK есть. Если телефон все равно показывает старую иконку, это может быть кэш лаунчера: удалить приложение, поставить заново, при необходимости перезагрузить телефон.

### 8. Скачать APK

```python
from google.colab import files
files.download("build/apk/english-words.apk")
```

## Установка на телефон

#### 1) Самый простой вариант:

1. Скачать `english-words.apk` из Colab
2. Отправить файл себе в Telegram, Яндекс Диск или другое хранилище
3. Открыть APK на телефоне
4. Разрешить установку из неизвестных источников, если Android спросит
5. Нажать **Установить**

#### 2) Через yandex-disk

1. Аналогично как через телеграм

## Обновление приложения

Чтобы APK обновлял приложение поверх старого, должны совпадать:

- `bundle_id` в `pyproject.toml`
- ключ подписи `my-release-key.jks`
- alias ключа `englishwords`

И должен расти номер сборки:

```python
!flet build apk --clear-cache -v --build-version 0.2.2 --build-number 4
```

Если Android ставит приложение как второе, значит `bundle_id` у нового APK отличается от установленного приложения.

Если Android не дает обновить приложение, часто причина в другой подписи или в том, что `build-number` не увеличен.

## Где хранится база данных

На Android рабочая база лежит во внутренней папке приложения:

```text
/data/data/org.englishwords.englishwords/files/words.db
```

Эта папка:
- сохраняется при обновлении приложения
- удаляется при полном удалении приложения
- недоступна обычным файловым менеджером без root

Перед удалением приложения лучше выгрузить базу через вкладку **База**.

## Как работает база

1. При первом запуске приложение создает локальную `words.db`
2. Во вкладке **База** можно выбрать существующий `.db`
3. Выбранная база копируется внутрь приложения и становится рабочей
4. Выгрузка базы идет через системное меню Android **Поделиться**

## Импорт с ПК из txt

Файлы:

- `data/words.txt`
- `data/notes.txt`
- `data/import_txt_to_db.py`

Формат `data/words.txt`:

```text
hello | привет
take off | взлетать
mistake | ошибка
```

Формат `data/notes.txt`:

```text
Past Simple
Used for finished actions in the past.
Example: I worked yesterday.
---
Articles
a/an - for something non-specific
the - for something specific
```

Импорт:

```bash
python3 data/import_txt_to_db.py
```

Полная замена таблиц перед импортом:

```bash
python3 data/import_txt_to_db.py --replace
```

## Поиск

Поиск работает по вхождению в любом месте строки:

| Ввод | Где ищет | Пример |
|------|----------|--------|
| латиница | в колонке "слово" | `take` найдет `mistake`, `take off`, `undertake` |
| кириллица | в колонке "перевод" | `ошиб` найдет `ошибка`, `ошибиться` |
| пусто | везде | показать все записи |

## Частые проблемы

**Flet пишет `app_flet.py not found`**

В `pyproject.toml` должна быть точка входа:

```toml
[tool.flet.app]
module = "main"
```

**Иконка не применяется**

В Colab перед сборкой выполнить:

```python
!mkdir -p assets
!cp -f icon_android.png assets/icon_android.png
!cp -f icon_android.png assets/icon.png
```

Потом собирать с `--clear-cache -v` и проверить лог на строки `Found "icon"`.

**APK называется не `english-words.apk`**

В `pyproject.toml` должно быть:

```toml
[tool.flet]
artifact = "english-words"
```

**Приложение ставится вторым, а не обновляет старое**

Проверить, что `bundle_id` не менялся:

```toml
[tool.flet]
bundle_id = "org.englishwords.englishwords"
```

**Flutter doctor ругается на Chrome или Linux desktop**

Для сборки Android APK это не критично. Важно, чтобы была Android toolchain.
