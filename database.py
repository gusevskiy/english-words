
# =============================================================================
# database.py  —  вся работа с SQLite базой данных
#
# Таблицы:
#   words  — пары слово / перевод
#   notes  — заметки и правила (заголовок + текст)
# =============================================================================

import sqlite3
import os


def get_db_path():
    """
    На Android база лежит в папке приложения (app_storage_path).
    На ПК (для разработки) — рядом с этим файлом.
    """
    try:
        from android.storage import app_storage_path
        return os.path.join(app_storage_path(), 'words.db')
    except ImportError:
        here = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(here, 'words.db')


class DB:

    def __init__(self):
        self.path = get_db_path()
        self._init()

    def _connect(self):
        """Открыть соединение с базой."""
        return sqlite3.connect(self.path)

    def _init(self):
        """
        Создать таблицы при первом запуске.
        IF NOT EXISTS — безопасно: если таблица уже есть, ничего не сломается.
        """
        con = self._connect()

        # Таблица слов — не меняем, она уже была
        con.execute('''
            CREATE TABLE IF NOT EXISTS words (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                word      TEXT NOT NULL,
                translate TEXT NOT NULL
            )
        ''')

        # Таблица заметок — новая.
        # title — короткий заголовок: "Past Simple", "Артикли", и т.д.
        # body  — произвольный текст любой длины
        # created_at — дата создания, заполняется автоматически базой
        con.execute('''
            CREATE TABLE IF NOT EXISTS notes (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT NOT NULL,
                body       TEXT NOT NULL DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        ''')

        con.commit()
        con.close()

    # =========================================================================
    # СЛОВА
    # =========================================================================

    def add(self, word, translate):
        """Добавить пару слово-перевод. Возвращает True если успешно."""
        word      = word.strip()
        translate = translate.strip()
        if not word or not translate:
            return False
        con = self._connect()
        con.execute(
            'INSERT INTO words (word, translate) VALUES (?, ?)',
            (word, translate)
        )
        con.commit()
        con.close()
        return True

    # ---------- удалить ----------

    def delete(self, row_id):
        """Удалить слово по id."""
        con = self._connect()
        con.execute('DELETE FROM words WHERE id = ?', (row_id,))
        con.commit()
        con.close()

    # ---------- поиск ----------

    def search(self, text):
        """
        Поиск слов по вхождению в любом месте строки.
        Кириллица → ищем в translate.
        Латиница  → ищем в word.
        Пусто     → все слова, сортировка A-Z.

        LIKE '%текст%' — находит слово в любом месте фразы:
            'take' найдёт 'take off', 'mistake', 'undertake'
        """
        text = text.strip()
        con  = self._connect()
        con.row_factory = sqlite3.Row   # результат как словарь, не кортеж
        cur  = con.cursor()

        if text == '':
            cur.execute('SELECT id, word, translate FROM words ORDER BY word')
        elif self._is_cyrillic(text):
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE translate LIKE ? ORDER BY translate',
                ('%' + text + '%',)   # % с обеих сторон — ищем в любом месте
            )
        else:
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE word LIKE ? ORDER BY word',
                ('%' + text + '%',)   # % с обеих сторон — ищем в любом месте
            )

        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows

    # =========================================================================
    # ЗАМЕТКИ
    # =========================================================================

    def note_add(self, title, body=''):
        """
        Добавить заметку.
        Возвращает id новой записи — он понадобится чтобы потом её обновить.
        """
        title = title.strip()
        if not title:
            return None                 # заголовок обязателен
        con = self._connect()
        cur = con.cursor()
        cur.execute(
            'INSERT INTO notes (title, body) VALUES (?, ?)',
            (title, body.strip())
        )
        con.commit()
        new_id = cur.lastrowid          # id только что вставленной строки
        con.close()
        return new_id

    def note_save(self, note_id, title, body):
        """
        Сохранить изменения в существующей заметке.
        UPDATE ... WHERE id = ? — меняем только нужную строку.
        """
        con = self._connect()
        con.execute(
            'UPDATE notes SET title = ?, body = ? WHERE id = ?',
            (title.strip(), body.strip(), note_id)
        )
        con.commit()
        con.close()

    def note_delete(self, note_id):
        """Удалить заметку по id."""
        con = self._connect()
        con.execute('DELETE FROM notes WHERE id = ?', (note_id,))
        con.commit()
        con.close()

    def notes_all(self):
        """
        Вернуть все заметки, сортировка по заголовку A-Z.
        Каждая запись — словарь {'id': ..., 'title': ..., 'body': ...}
        """
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute(
            'SELECT id, title, body, created_at FROM notes ORDER BY title'
        )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows

    def notes_search(self, text):
        """
        Поиск заметок по заголовку (без учёта регистра, начало слова).
        Пусто → все заметки.
        """
        text = text.strip()
        con  = self._connect()
        con.row_factory = sqlite3.Row
        cur  = con.cursor()
        if text == '':
            cur.execute(
                'SELECT id, title, body, created_at FROM notes ORDER BY title'
            )
        else:
            cur.execute(
                'SELECT id, title, body, created_at FROM notes'
                ' WHERE title LIKE ? ORDER BY title',
                ('%' + text + '%',)   # % с обеих сторон — ищем в любом месте
            )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows

    # =========================================================================
    # ВСПОМОГАТЕЛЬНОЕ
    # =========================================================================

    @staticmethod
    def _is_cyrillic(text):
        """True если первый символ строки — кириллица."""
        return text and ord(text[0]) in range(0x0400, 0x04FF + 1)


# =============================================================================
# Быстрый тест — запустить напрямую: python database.py
# =============================================================================
if __name__ == '__main__':
    db = DB()
    print('База:', db.path)

    # тест слов
    db.add('cat',   'кот')
    db.add('dog',   'собака')

    print('\nСлова:', [r['word'] for r in db.search('')])

    # тест заметок
    nid = db.note_add('Past Simple', 'Используется для завершённых действий в прошлом.\nОбразование: V2 или V+ed')
    db.note_add('Артикли', 'a/an — неопределённый\nthe — определённый')
    db.note_save(nid, 'Past Simple ✓', 'Используется для завершённых действий в прошлом.\nОбразование: V2 или V+ed\nПример: I walked, She went')

    print('\nЗаметки:')
    for n in db.notes_all():
        print(f"  [{n['id']}] {n['title']}")
        print(f"       {n['body'][:50]}...")