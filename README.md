# English Words — словарь на Python + Kivy для Android

Простое приложение для хранения слов и фраз с переводом.
Перевоплощение [старого проекта](https://github.com/gusevskiy/WTB) написаного во времена когда не было LLM с помощью claude    

### Я преследовал идею записи и ее перевода в понятную мне. Да есть похожий функционал в любых переводчиках, но они переводят на разных уровнях плюс часто по разному и нельзя сохранить в избранное именно свой вариант если предложенный перевод не нравится. Я же хотел сохранять именно как мне надо чтоб быть уверенным в том что я скажу, да пусть это будет членораздельное предложение, но максимально понятное.

Три вкладки:
- **Слова** — пары слово/перевод
- **Заметки** — правила, грамматика, что угодно
- **База** — импорт старой БД и выгрузка текущей базы

<img src="app.png">

## Структура проекта

```
english-words/
├── main.py          — интерфейс, точка входа
├── database.py      — работа с SQLite
├── buildozer.spec   — конфиг сборки APK
├── icon.png         — иконка приложения (512×512, добавить самому)
└── words.db         — локальная база данных приложения
```

---

## Запуск на ПК (для разработки)

```bash
uv init
# WARNING uv creates a venv without pip. But it is needed for buildozer.
uv venv --seed  # creates a venv with pip
uv add buildozer cython kivy androidstorage4kivy

python3 main.py
```

---

## Сборка APK через Google Colab (рекомендуется)

Colab — бесплатный облачный Linux с уже настроенным окружением.  
Ничего не нужно устанавливать локально.

### Шаг 1 — Открыть Colab

Перейти на [colab.research.google.com](https://colab.research.google.com) → **New notebook**

### Шаг 2 — Установить зависимости

Создать ячейку и запустить:

```python
%%bash
pip install buildozer cython virtualenv
apt-get install -y \
    python3-pip \
    default-jdk \
    libffi-dev \
    libssl-dev \
    automake \
    autoconf \
    libtool \
    unzip \
    zip
```

### Шаг 3 — Загрузить файлы проекта

```python
from google.colab import files
uploaded = files.upload()
# Загрузить: main.py, database.py, buildozer.spec, README.md
# Если есть иконка — загрузить icon.png тоже
# Для release-сборки также загрузить my-release-key.jks
```

### Шаг 4 — Настроить release-подпись

```python
import os
os.environ["P4A_RELEASE_KEYSTORE"] = "/content/my-release-key.jks"
os.environ["P4A_RELEASE_KEYALIAS"] = "englishwords"
os.environ["P4A_RELEASE_KEYSTORE_PASSWD"] = "YOUR_KEYSTORE_PASSWORD"
os.environ["P4A_RELEASE_KEYALIAS_PASSWD"] = "YOUR_ALIAS_PASSWORD"
```

### Шаг 5 — Собрать APK

```python
%%bash
yes | buildozer android release 2>&1 | tail -50
```

`yes |` автоматически принимает все лицензии Android SDK.  
Первая сборка занимает **15–25 минут** — скачивает Android SDK, NDK, компилирует Python под ARM. Это нормально, просто ждать.

### Шаг 6 — Скачать APK

```python
from google.colab import files
import glob
apk = glob.glob('bin/*.apk')[0]
print('Скачиваем:', apk)
files.download(apk)
```

APK появится в папке загрузок на компьютере.

---

## Установка на телефон

### Способ 1 — через Telegram (самый простой)

1. Отправить APK файл себе в Telegram (в «Избранное»)
2. Открыть на телефоне
3. Нажать на файл → **Установить**
4. Разрешить установку из неизвестных источников если спросит

### Способ 2 — через USB кабель

```bash
# Установить adb
sudo apt install android-tools-adb

# Включить на телефоне:
# Настройки → О телефоне → Номер сборки (нажать 7 раз)
# Настройки → Для разработчиков → Отладка по USB → Включить

# Подключить телефон, разрешить отладку на экране телефона
adb devices                              # убедиться что телефон виден
adb install bin/*-release.apk
```

### Способ 3 — через release APK

Собрать `release` APK одним и тем же ключом и устанавливать поверх старой версии.

---

## Обновление приложения

**Важно: не удалять приложение** — иначе база данных удалится вместе с ним.

Обновлять нужно поверх установленного приложения и обязательно:
- использовать тот же `package.name` и `package.domain`
- использовать тот же `keystore`
- увеличивать `android.numeric_version`

Через `adb`:

```bash
# Флаг -r заменяет приложение, данные остаются
adb install -r bin/*-release.apk
```

Или скинуть новый APK через Telegram → установить → Android спросит «обновить?» → согласиться.  
База данных при этом **не удаляется**.

---

## Где хранится база данных

На Android рабочая база лежит во внутренней папке приложения:
```
/data/data/org.englishwords/files/words.db
```

Эта папка:
- ✅ Сохраняется при обновлении приложения
- ✅ Бэкапится Google если включен Google Backup
- ❌ Удаляется при полном удалении приложения

## Как работает база

Сценарий сейчас такой:

1. При первом запуске приложение создает свою локальную `words.db`
2. Если у тебя уже есть старая база, во вкладке **База** можно нажать `Выбрать файл БД`
3. Выбранный `.db` копируется внутрь приложения и становится текущей рабочей базой
4. На Android кнопка `Выгрузить в удаленное хранилище` открывает `Поделиться`, где можно выбрать Яндекс Диск

Важно:
- приложение работает с локальной копией базы
- выгрузка в Яндекс Диск сейчас идет через Android share sheet
- при такой схеме Android может создавать временные копии в `Documents/English Words`

## Импорт с ПК из txt

Чтобы не набивать стартовую базу на телефоне вручную, можно подготовить txt-файлы на ПК и импортировать их в `words.db`.

Файлы:
- `data/words.txt`
- `data/notes.txt`
- `data/import_txt_to_db.py`

Формат `data/words.txt`:

```txt
hello | привет
take off | взлетать
mistake | ошибка
```

Формат `data/notes.txt`:

```txt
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

Если нужно сначала очистить таблицы `words` и `notes`, а потом загрузить все заново:

```bash
python3 data/import_txt_to_db.py --replace
```

По умолчанию скрипт пишет в локальный файл проекта `words.db`.

---

## Поиск

Поиск работает по вхождению в любом месте строки:

| Ввод | Где ищет | Пример |
|------|----------|--------|
| латиница | в колонке «слово» | `take` найдёт `mistake`, `take off`, `undertake` |
| кириллица | в колонке «перевод» | `ошиб` найдёт `ошибка`, `ошибиться` |
| пусто | везде | показать все записи |

---

## Иконка приложения

Положить файл `icon.png` (512×512 пикселей, квадратный) рядом с `main.py`.

В `buildozer.spec` раскомментировать строку:
```ini
icon.filename = %(source.dir)s/icon.png
```

Buildozer сам нарежет нужные размеры для всех плотностей экрана.

---

## Release-сборка

Для обновлений поверх старой версии нужен один и тот же ключ подписи.

Создать ключ один раз:

```bash
keytool -genkey -v \
  -keystore my-release-key.jks \
  -keyalg RSA \
  -keysize 2048 \
  -validity 10000 \
  -alias englishwords
```

Дальше:
- хранить `my-release-key.jks`
- не менять `alias`
- не терять пароли
- всегда собирать release этим же ключом
- перед каждым релизом увеличивать `android.numeric_version` в `buildozer.spec`

---

## Известные проблемы и решения

**Приложение занимает четверть экрана**  
В `main.py` должна быть строка:
```python
from kivy.utils import platform
if platform != 'android':
    Window.size = (400, 700)
```
Без проверки `platform` на Android окно рисуется неправильно.

**buildozer: No module named distutils**  
```bash
pip install setuptools
```

**buildozer: No module named pip**  
```bash
# Пересоздать venv с pip внутри
uv venv --seed
source .venv/bin/activate
uv pip install buildozer cython setuptools
```

**Colab: buildozer запущен от root**  
Использовать `yes |` перед командой — он автоматически отвечает на все вопросы:
```bash
yes | buildozer android release
```

**Новая версия не ставится поверх старой**
- проверить, что `package.name` и `package.domain` не менялись
- использовать тот же `my-release-key.jks`
- увеличить `android.numeric_version`

**Выгрузка на Android**
- база выгружается через системное меню `Поделиться`
- для отправки в облако выбрать Яндекс Диск в списке приложений
