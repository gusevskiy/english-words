# =============================================================================
# database.py  —  вся работа с SQLite базой данных
# =============================================================================

import sqlite3
import os
import shutil
from kivy.utils import platform


class DB:
    # Имя локальной копии БД
    LOCAL_DB_NAME = 'words_local.db'
    
    def __init__(self):
        self.original_path = None  # путь к исходному файлу (на Яндекс Диске)
        self.local_path = self._get_local_path()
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
    
    def load_from_uri(self, uri):
        """
        Загрузить базу данных из URI (выбранного файла)
        Возвращает True если успешно, False если ошибка
        """
        try:
            if platform == 'android':
                # На Android используем ContentResolver для копирования
                from android.storage import open_content_uri
                
                # Открываем URI и читаем содержимое
                with open_content_uri(uri, 'r') as src_file:
                    # Копируем в локальный файл
                    with open(self.local_path, 'wb') as dst_file:
                        dst_file.write(src_file.read())
                
                self.original_path = uri
                self.path = self.local_path
                
                # Переинициализируем соединение с новой БД
                self._init()
                return True
                
            else:
                # На ПК - просто копируем файл
                # uri на ПК может быть просто путем к файлу
                if uri.startswith('file://'):
                    uri = uri[7:]
                
                shutil.copy2(uri, self.local_path)
                self.original_path = uri
                self.path = self.local_path
                self._init()
                return True
                
        except Exception as e:
            print(f"Ошибка загрузки файла: {e}")
            return False
    
    def save_to_original(self):
        """
        Сохранить текущую БД обратно в исходный файл
        Возвращает True если успешно, False если ошибка
        """
        if not self.original_path:
            return False
        
        try:
            # Закрываем все соединения перед копированием
            # (SQLite не любит копирование во время записи)
            
            if platform == 'android':
                from android.storage import open_content_uri
                
                # Читаем локальную БД
                with open(self.local_path, 'rb') as src_file:
                    data = src_file.read()
                
                # Записываем обратно через ContentResolver
                with open_content_uri(self.original_path, 'w') as dst_file:
                    dst_file.write(data)
                    
            else:
                # На ПК просто копируем
                shutil.copy2(self.local_path, self.original_path)
            
            return True
            
        except Exception as e:
            print(f"Ошибка сохранения файла: {e}")
            return False
    
    def has_original_file(self):
        """Проверить, выбран ли исходный файл"""
        return self.original_path is not None
    
    def get_original_filename(self):
        """Получить имя исходного файла"""
        if self.original_path:
            if platform == 'android':
                # На Android URI может быть длинным, пытаемся получить имя
                try:
                    from android.storage import get_display_name
                    return get_display_name(self.original_path)
                except:
                    return "файл из внешнего хранилища"
            else:
                return os.path.basename(self.original_path)
        return None
    
    def _connect(self):
        """Открыть соединение с базой."""
        return sqlite3.connect(self.path)
    
    def _init(self):
        """
        Создать таблицы при первом запуске или если БД новая.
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
        
        con.commit()
        con.close()
    
    # ... остальные методы (add, delete, search, note_add и т.д.) остаются без изменений ...
    
    def add(self, word, translate):
        """Добавить пару слово-перевод."""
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
        """Поиск слов."""
        text = text.strip()
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        
        if text == '':
            cur.execute('SELECT id, word, translate FROM words ORDER BY word')
        elif self._is_cyrillic(text):
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE translate LIKE ? ORDER BY translate',
                ('%' + text + '%',)
            )
        else:
            cur.execute(
                'SELECT id, word, translate FROM words'
                ' WHERE word LIKE ? ORDER BY word',
                ('%' + text + '%',)
            )
        
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    
    def note_add(self, title, body=''):
        """Добавить заметку."""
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
        """Вернуть все заметки."""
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
        """Поиск заметок по заголовку."""
        text = text.strip()
        con = self._connect()
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        if text == '':
            cur.execute(
                'SELECT id, title, body, created_at FROM notes ORDER BY title'
            )
        else:
            cur.execute(
                'SELECT id, title, body, created_at FROM notes'
                ' WHERE title LIKE ? ORDER BY title',
                ('%' + text + '%',)
            )
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows
    
    @staticmethod
    def _is_cyrillic(text):
        """True если первый символ строки — кириллица."""
        return text and ord(text[0]) in range(0x0400, 0x04FF + 1)