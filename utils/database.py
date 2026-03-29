# database.py — вся работа с SQLite базой данных

import sqlite3
import os


def get_db_path():
    """
    На Android база лежит в папке приложения.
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
        return sqlite3.connect(self.path)

    def _init(self):
        con = self._connect()
        con.execute('''
            CREATE TABLE IF NOT EXISTS words (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                word      TEXT NOT NULL,
                translate TEXT NOT NULL
            )
        ''')
        con.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT NOT NULL,
                body       TEXT NOT NULL DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)
        con.commit()
        con.close()

    # ---------- добавить ----------

    def add(self, word, translate):
        """Добавить пару слово-перевод."""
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
        """Удалить по id."""
        con = self._connect()
        con.execute('DELETE FROM words WHERE id = ?', (row_id,))
        con.commit()
        con.close()

    # ---------- поиск ----------

    def search(self, text):
        """
        Поиск по первым буквам.
        Если текст на кириллице — ищем в колонке translate.
        Если на латинице          — ищем в колонке word.
        Пустая строка             — вернуть все слова (сортировка A-Z).
        """
        text = text.strip()

        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()

        if text == '':
            cur.execute(
                'SELECT id, word, translate FROM words ORDER BY word'
            )
        elif self._is_cyrillic(text):
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE translate LIKE ? ORDER BY translate',
                (text + '%',)
            )
        else:
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE word LIKE ? ORDER BY word',
                (text + '%',)
            )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows

    def note_add(self, title, body=''):
        title = title.strip()
        if not title:
            return None
        con = self._connect()
        cur = con.cursor()
        cur.execute('INSERT INTO notes (title, body) VALUES (?, ?)', (title, body.strip()))
        con.commit()
        new_id = cur.lastrowid
        con.close()
        return new_id

    def note_save(self, note_id, title, body):
        con = self._connect()
        con.execute('UPDATE notes SET title = ?, body = ? WHERE id = ?',
                    (title.strip(), body.strip(), note_id))
        con.commit()
        con.close()

    def note_delete(self, note_id):
        con = self._connect()
        con.execute('DELETE FROM notes WHERE id = ?', (note_id,))
        con.commit()
        con.close()

    def notes_all(self):
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute('SELECT id, title, body, created_at FROM notes ORDER BY title')
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows

    def notes_search(self, text):
        text = text.strip()
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        if text == '':
            cur.execute('SELECT id, title, body, created_at FROM notes ORDER BY title')
        else:
            cur.execute(
                'SELECT id, title, body, created_at FROM notes WHERE title LIKE ? ORDER BY title',
                (text + '%',)
            )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows

    @staticmethod
    def _is_cyrillic(text):
        """True если первый символ кириллица."""
        return text and ord(text[0]) in range(0x0400, 0x04FF + 1)


# ---------- быстрый тест ----------
if __name__ == '__main__':
    import os
    # удалим старую базу чтобы начать чисто
    db = DB()
    print('База:', db.path)

    db.add('cat',   'кот')
    db.add('dog',   'собака')
    db.add('apple', 'яблоко')
    db.add('car',   'машина')
    db.add('house', 'дом')

    print('\nВсе слова:')
    for r in db.search(''):
        print(f"  {r['id']:3}  {r['word']:<15} {r['translate']}")

    print('\nПоиск "ca" (латиница → ищем word):')
    for r in db.search('ca'):
        print(f"  {r['word']:<15} {r['translate']}")

    print('\nПоиск "ко" (кириллица → ищем translate):')
    for r in db.search('ко'):
        print(f"  {r['word']:<15} {r['translate']}")