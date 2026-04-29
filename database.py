# =============================================================================
# database.py  —  вся работа с SQLite базой данных
# =============================================================================

import sqlite3
import os
import shutil
import sys

try:
    from kivy.utils import platform as kivy_platform
except ImportError:
    platform = 'android' if sys.platform == 'android' else sys.platform
else:
    platform = kivy_platform


def _lower(s):
    """
    Unicode-aware lower для SQLite.
    Встроенный LOWER() знает только ASCII — кириллица остаётся без изменений.
    Регистрируется как пользовательская функция ulow() в каждом соединении.
    """
    if s is None:
        return None
    return s.lower()


class DB:
    """Обертка над SQLite и сценариями импорта/экспорта файла БД."""

    # Имя локальной копии БД
    LOCAL_DB_NAME = 'words.db'
    LIST_LIMIT = 200
    
    def __init__(self):
        """Подготовить путь к локальной БД и создать схему при первом запуске."""
        self.local_path = self._get_local_path()
        self.original_path = None
        self.original_kind = None
        self.original_name = None
        self.last_error = ''
        self.path = self.local_path  # текущий рабочий путь
        self._init()
    
    def _get_local_path(self):
        """Получить путь к локальной копии БД"""
        if platform == 'android':
            try:
                from android.storage import app_storage_path
                return os.path.join(app_storage_path(), self.LOCAL_DB_NAME)
            except ImportError:
                pass
        
        # Для ПК или если не удалось получить storage path
        here = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(here, self.LOCAL_DB_NAME)

    def _copy_android_uri_to_local(self, uri):
        """Скопировать выбранный Android document URI во внутреннюю words.db."""
        from jnius import autoclass

        Uri = autoclass('android.net.Uri')
        PythonActivity = autoclass('org.kivy.android.PythonActivity')

        resolver = PythonActivity.mActivity.getContentResolver()
        input_stream = resolver.openInputStream(Uri.parse(uri))
        if input_stream is None:
            raise RuntimeError('openInputStream вернул None')

        try:
            with open(self.local_path, 'wb') as dst:
                buf = bytearray(8192)
                while True:
                    n = input_stream.read(buf, 0, len(buf))
                    if n == -1:
                        break
                    dst.write(bytes(buf[:n]))
        finally:
            input_stream.close()

    def _copy_local_to_android_uri(self, uri):
        """Записать текущую локальную БД обратно в Android document URI."""
        from jnius import autoclass

        Uri = autoclass('android.net.Uri')
        PythonActivity = autoclass('org.kivy.android.PythonActivity')

        resolver = PythonActivity.mActivity.getContentResolver()
        output_stream = resolver.openOutputStream(Uri.parse(uri), 'wt')
        if output_stream is None:
            raise RuntimeError('openOutputStream вернул None')

        try:
            with open(self.local_path, 'rb') as src:
                while True:
                    chunk = src.read(8192)
                    if not chunk:
                        break
                    output_stream.write(chunk, 0, len(chunk))
            output_stream.flush()
        finally:
            output_stream.close()

    def _connect(self):
        """
        Открыть новое SQLite-соединение с текущей рабочей базой.
        Регистрирует функцию ulow() для регистронезависимого поиска по Unicode.
        """
        con = sqlite3.connect(self.path)
        con.create_function('ulow', 1, _lower)
        return con

    def load_from_uri(self, uri):
        """
        Импортировать выбранный файл БД во внутреннюю локальную words.db.
        Возвращает True при успехе и False, если импорт не удался.
        """
        self.last_error = ''
        try:
            if isinstance(uri, str) and os.path.exists(uri):
                if os.path.abspath(uri) == os.path.abspath(self.local_path):
                    self.original_path = self.local_path
                    self.original_kind = 'file'
                    self.original_name = os.path.basename(self.local_path)
                    self.path = self.local_path
                    self._init()
                    return True

                shutil.copy2(uri, self.local_path)
                self.original_path = uri
                self.original_kind = 'file'
                self.original_name = os.path.basename(uri)
                self.path = self.local_path
                self._init()
                return True

            if platform == 'android':
                self._copy_android_uri_to_local(uri)
                self.original_path = uri
                self.original_kind = 'document'
                try:
                    from android.storage import get_display_name
                    self.original_name = get_display_name(uri)
                except Exception:
                    self.original_name = self.LOCAL_DB_NAME
                self.path = self.local_path
                
                # Переинициализируем соединение с новой БД
                self._init()
                return True
                
            else:
                # На ПК - просто копируем файл
                # uri на ПК может быть просто путем к файлу
                if uri.startswith('file://'):
                    uri = uri[7:]
                if os.path.abspath(uri) == os.path.abspath(self.local_path):
                    self.original_path = self.local_path
                    self.original_kind = 'file'
                    self.original_name = os.path.basename(self.local_path)
                    self.path = self.local_path
                    self._init()
                    return True
                
                shutil.copy2(uri, self.local_path)
                self.original_path = uri
                self.original_kind = 'file'
                self.original_name = os.path.basename(uri)
                self.path = self.local_path
                self._init()
                return True
                
        except Exception as e:
            self.last_error = str(e)
            print(f"Ошибка загрузки файла: {e}")
            return False

    def reset_local_database(self):
        """Пересоздать локальную базу с нуля и отвязать внешний файл."""
        try:
            if os.path.exists(self.local_path):
                os.remove(self.local_path)
        except Exception as e:
            print(f"Ошибка удаления локальной БД: {e}")
            return False

        self.original_path = None
        self.original_kind = None
        self.original_name = None
        self.path = self.local_path
        self._init()
        return True

    def has_original_file(self):
        """Есть ли у приложения ссылка на последний внешний файл/URI."""
        return self.original_path is not None

    def get_original_filename(self):
        """Получить человекочитаемое имя последнего внешнего файла."""
        if self.original_name:
            return self.original_name
        if not self.original_path:
            return None
        if platform == 'android':
            try:
                from android.storage import get_display_name
                return get_display_name(self.original_path)
            except Exception:
                return 'подключенный файл'
        return os.path.basename(self.original_path)

    def save_to_original(self):
        """Сохранить локальную БД обратно в подключенный файл."""
        if not self.original_path:
            return False

        try:
            if platform == 'android':
                self._copy_local_to_android_uri(self.original_path)
            else:
                if os.path.abspath(self.original_path) != os.path.abspath(self.local_path):
                    shutil.copy2(self.local_path, self.original_path)
            return True
        except Exception as e:
            print(f"Ошибка сохранения файла: {e}")
            self.last_error = str(e)
            return False

    def save_to_path(self, target_path):
        """Сохранить копию локальной БД в новый путь и запомнить его как внешний файл."""
        if not target_path:
            return False
        try:
            if os.path.abspath(target_path) == os.path.abspath(self.local_path):
                return None
            shutil.copy2(self.local_path, target_path)
            self.original_path = target_path
            self.original_kind = 'file'
            self.original_name = os.path.basename(target_path)
            return True
        except Exception as e:
            print(f"Ошибка сохранения копии БД: {e}")
            return False

    def _init(self):
        """
        Инициализировать схему БД.
        Создает таблицы words/notes и индексы, если база новая.
        """
        con = self._connect()
        
        # Проверяем, существует ли таблица words
        cursor = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='words'"
        )
        if not cursor.fetchone():
            # Создаем таблицу только если её нет
            con.execute('''
                CREATE TABLE words (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    word      TEXT NOT NULL,
                    translate TEXT NOT NULL
                )
            ''')
        
        # Проверяем таблицу notes
        cursor = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='notes'"
        )
        if not cursor.fetchone():
            con.execute('''
                CREATE TABLE notes (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    title      TEXT NOT NULL,
                    body       TEXT NOT NULL DEFAULT '',
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')

        # Индексы для ускорения поиска и сортировки
        con.execute(
            'CREATE INDEX IF NOT EXISTS idx_words_word ON words(word)'
        )
        con.execute(
            'CREATE INDEX IF NOT EXISTS idx_words_translate ON words(translate)'
        )
        con.execute(
            'CREATE INDEX IF NOT EXISTS idx_notes_title ON notes(title)'
        )
        
        con.commit()
        con.close()

    def add(self, word, translate):
        """Добавить пару слово-перевод в таблицу words."""
        word = word.strip()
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
    
    def delete(self, row_id):
        """Удалить слово по id."""
        con = self._connect()
        con.execute('DELETE FROM words WHERE id = ?', (row_id,))
        con.commit()
        con.close()
    
    def search(self, text):
        """
        Искать слова по word или translate в зависимости от типа запроса.
        Регистронезависимо для любых Unicode-символов (кириллица, латиница и др.)
        благодаря пользовательской функции ulow().
        """
        text = text.strip()
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        
        if text == '':
            cur.execute(
                'SELECT id, word, translate FROM words ORDER BY ulow(word), word LIMIT ?',
                (self.LIST_LIMIT,)
            )
        elif self._is_cyrillic(text):
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE ulow(translate) LIKE ulow(?)'
                ' ORDER BY ulow(translate), translate LIMIT ?',
                ('%' + text + '%', self.LIST_LIMIT)
            )
        else:
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE ulow(word) LIKE ulow(?)'
                ' ORDER BY ulow(word), word LIMIT ?',
                ('%' + text + '%', self.LIST_LIMIT)
            )
        
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    
    def note_add(self, title, body=''):
        """Создать новую заметку и вернуть ее id."""
        title = title.strip()
        if not title:
            return None
        con = self._connect()
        cur = con.cursor()
        cur.execute(
            'INSERT INTO notes (title, body) VALUES (?, ?)',
            (title, body.strip())
        )
        con.commit()
        new_id = cur.lastrowid
        con.close()
        return new_id
    
    def note_save(self, note_id, title, body):
        """Сохранить изменения в существующей заметке."""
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
        """Вернуть первые заметки в алфавитном порядке."""
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute(
            'SELECT id, title, body, created_at FROM notes ORDER BY ulow(title), title LIMIT ?',
            (self.LIST_LIMIT,)
        )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    
    def notes_search(self, text):
        """
        Искать заметки по заголовку.
        Регистронезависимо для любых Unicode-символов благодаря ulow().
        """
        text = text.strip()
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        if text == '':
            cur.execute(
                'SELECT id, title, body, created_at FROM notes ORDER BY ulow(title), title LIMIT ?',
                (self.LIST_LIMIT,)
            )
        else:
            cur.execute(
                'SELECT id, title, body, created_at FROM notes'
                ' WHERE ulow(title) LIKE ulow(?)'
                ' ORDER BY ulow(title), title LIMIT ?',
                ('%' + text + '%', self.LIST_LIMIT)
            )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    
    @staticmethod
    def _is_cyrillic(text):
        """True, если первый символ строки попадает в диапазон кириллицы Unicode."""
        return text and ord(text[0]) in range(0x0400, 0x04FF + 1)