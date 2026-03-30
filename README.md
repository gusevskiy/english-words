# English Words — словарь на Python + Kivy для Android

Простое приложение для хранения слов и фраз с переводом.  
Перевоплощение [старого проекта](https://github.com/gusevskiy/WTB) написаного во времена когда не было LLM с помощью claude    

### Я преследовал идею записи и ее перевода в понятную мне. Да есть похожий функционал в любых переводчиках, но они переводят на разных уровнях плюс часто по разному и нельзя сохранить в избранное именно свой вариант если предложенный перевод не нравится. Я же хотел сохранять именно как мне надо чтоб быть уверенным в том что я скажу, да пусть это будет членораздельное предложение, но максимально понятное.

Две вкладки: **Слова** (пары слово/перевод) и **Заметки** (правила, грамматика, что угодно).

<img src="app.png">

## Структура проекта

```
english-words/
├── main.py          — интерфейс, точка входа
├── database.py      — работа с SQLite
├── buildozer.spec   — конфиг сборки APK
├── icon.png         — иконка приложения (512×512, добавить самому)
└── words.db         — база данных (создаётся автоматически при первом запуске)
```

---

## Запуск на ПК (для разработки)

```bash
uv init
# WARNING uv creates a venv without pip. But it is needed for buildozer.
uv venv --seed  # creates a venv with pip
uv add buildozer cython kivy

python main.py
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
# Загрузить: main.py, database.py, buildozer.spec
# Если есть иконка — загрузить icon.png тоже
```

### Шаг 4 — Собрать APK

```python
%%bash
yes | buildozer android debug 2>&1 | tail -50
```

`yes |` автоматически принимает все лицензии Android SDK.  
Первая сборка занимает **15–25 минут** — скачивает Android SDK, NDK, компилирует Python под ARM. Это нормально, просто ждать.

### Шаг 5 — Скачать APK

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
adb install bin/englishwords-0.1-debug.apk
```

### Способ 3 (мой вариант)

#### через yandex dick

---

## Обновление приложения

**Важно: не удалять приложение** — иначе база данных удалится вместе с ним.

Обновлять нужно поверх установленного:

```bash
# Через adb — флаг -r заменяет приложение, данные остаются
adb install -r bin/englishwords-0.1-debug.apk
```

Или скинуть новый APK через Telegram → установить → Android спросит «обновить?» → согласиться.  
База данных при этом **не удаляется**.

---

## Где хранится база данных

На Android база лежит во внутренней папке приложения:
```
/data/data/org.englishwords/files/words.db
```

Эта папка:
- ✅ Сохраняется при обновлении приложения
- ✅ Бэкапится Google если включен Google Backup
- ❌ Удаляется при полном удалении приложения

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
yes | buildozer android debug
```