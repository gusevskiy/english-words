# =============================================================================
# main.py  —  главный файл приложения
# =============================================================================

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager, Screen, NoTransition
from kivy.uix.popup import Popup
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.utils import platform
from kivy.clock import Clock

from database import DB

if platform != 'android':
    Window.size = (400, 700)

# Цвета
BG        = (0.10, 0.12, 0.15, 1)
ROW_EVEN  = (0.13, 0.16, 0.20, 1)
ROW_ODD   = (0.11, 0.13, 0.17, 1)
ROW_SEL   = (0.15, 0.35, 0.60, 1)
HEADER_BG = (0.08, 0.10, 0.13, 1)
TAB_BG    = (0.08, 0.10, 0.13, 1)
TEXT_MAIN = (0.90, 0.93, 0.97, 1)
TEXT_DIM  = (0.55, 0.62, 0.72, 1)
ACCENT    = (0.20, 0.60, 1.00, 1)
BTN_ADD   = (0.15, 0.55, 0.30, 1)
BTN_DEL   = (0.60, 0.15, 0.15, 1)
BTN_CLR   = (0.22, 0.26, 0.32, 1)
BTN_SAVE  = (0.15, 0.45, 0.70, 1)

ANDROID_REQ_OPEN_DB = 4101
ANDROID_REQ_CREATE_DB = 4102


def set_bg(widget, color):
    """Нарисовать сплошной фон у любого Kivy-виджета."""
    with widget.canvas.before:
        from kivy.graphics import Color, Rectangle
        Color(*color)
        r = Rectangle(pos=widget.pos, size=widget.size)
    widget.bind(pos=lambda *a: setattr(r, 'pos', widget.pos),
                size=lambda *a: setattr(r, 'size', widget.size))


# =============================================================================
# POPUP ДЛЯ ВЫБОРА ФАЙЛА
# =============================================================================
class FilePickerPopup(Popup):
    """Модальное окно для импорта внешнего .db во внутреннюю words.db."""
    
    def __init__(self, db, on_file_loaded, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.on_file_loaded = on_file_loaded
        self.title = 'Выбор файла базы данных'
        self.size_hint = (0.9, 0.7)
        self.auto_dismiss = False
        
        self._build()
    
    def _build(self):
        """Собрать содержимое попапа выбора файла."""
        root = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(15))
        set_bg(root, BG)
        
        # Описание
        desc = Label(
            text='Приложение всегда работает со своей локальной базой words.db.\n'
                 'Если выбрать файл .db, он будет скопирован внутрь приложения.',
            font_size=dp(13),
            color=TEXT_DIM,
            size_hint_y=None,
            height=dp(60),
            halign='center'
        )
        desc.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(desc)
        
        # Кнопка выбора файла
        btn_pick = Button(
            text='📂 ВЫБРАТЬ ФАЙЛ',
            font_size=dp(14),
            bold=True,
            size_hint_y=None,
            height=dp(45),
            background_normal='',
            background_color=ACCENT
        )
        btn_pick.bind(on_release=self._pick_file)
        root.add_widget(btn_pick)
        
        # Статус
        self.lbl_status = Label(
            text='',
            font_size=dp(11),
            color=TEXT_DIM,
            size_hint_y=None,
            height=dp(35),
            halign='center'
        )
        self.lbl_status.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(self.lbl_status)
        
        # Кнопка отмены
        btn_cancel = Button(
            text='ОТМЕНА',
            font_size=dp(13),
            size_hint_y=None,
            height=dp(40),
            background_normal='',
            background_color=BTN_CLR
        )
        btn_cancel.bind(on_release=self.dismiss)
        root.add_widget(btn_cancel)
        
        self.content = root
    
    def _pick_file(self, *args):
        """Открыть системный выбор файла: Android picker или desktop file chooser."""
        if platform == 'android':
            try:
                app = App.get_running_app()
                app.open_android_document_picker(
                    self._on_file_selected,
                    self._on_android_picker_error
                )
            except Exception as e:
                self.lbl_status.text = f'✗ Не удалось открыть выбор файла: {e}'
                self.lbl_status.color = BTN_DEL
        else:
            # На ПК используем простой диалог
            from kivy.uix.filechooser import FileChooserListView
            
            content = BoxLayout(orientation='vertical')
            fc = FileChooserListView(filters=['*.db'])
            btn_ok = Button(text='Выбрать', size_hint_y=None, height=dp(40))
            btn_cancel = Button(text='Отмена', size_hint_y=None, height=dp(40))
            
            btn_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(5))
            btn_row.add_widget(btn_ok)
            btn_row.add_widget(btn_cancel)
            
            content.add_widget(fc)
            content.add_widget(btn_row)
            
            popup = Popup(title='Выберите файл .db', content=content, size_hint=(0.9, 0.9))
            
            def on_ok(*args):
                if fc.selection:
                    self._on_file_selected(fc.selection[0])
                popup.dismiss()
            
            btn_ok.bind(on_release=on_ok)
            btn_cancel.bind(on_release=lambda *a: popup.dismiss())
            popup.open()
    
    def _on_file_selected(self, uri):
        """Импортировать выбранный файл в локальную БД и показать результат."""
        if uri:
            self.lbl_status.text = 'Загрузка файла...'
            self.lbl_status.color = ACCENT
            
            if self.db.load_from_uri(uri):
                self.lbl_status.text = '✓ Файл загружен в локальную words.db'
                self.lbl_status.color = (0.3, 0.8, 0.3, 1)
                
                # Закрываем попап и вызываем колбэк
                Clock.schedule_once(lambda dt: self._close_and_notify(), 1)
            else:
                details = self.db.last_error or 'неизвестная ошибка'
                self.lbl_status.text = f'✗ Ошибка загрузки: {details}'
                self.lbl_status.color = BTN_DEL

    def _on_android_picker_error(self, message):
        """Показать ошибку открытия Android picker прямо в окне."""
        self.lbl_status.text = f'✗ {message}'
        self.lbl_status.color = BTN_DEL
    
    def _close_and_notify(self):
        """Закрыть попап и уведомить приложение"""
        self.dismiss()
        if self.on_file_loaded:
            self.on_file_loaded()


# =============================================================================
# КЛАСС Row — одна строка в таблице результатов
# =============================================================================
class Row(BoxLayout):
    """Одна строка списка слов: слово, перевод и состояние выделения."""

    def __init__(self, row_data, index, on_select, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = dp(38)
        self.row_id = row_data['id']
        self.index = index
        self._on_select = on_select
        self._selected = False
        
        self._draw_bg(ROW_EVEN if index % 2 == 0 else ROW_ODD)
        
        self.lbl_word = Label(
            text=row_data['word'],
            color=TEXT_MAIN,
            font_size=dp(14),
            halign='left',
            valign='middle',
            padding=[dp(8), 0]
        )
        self.lbl_word.bind(size=lambda w, s: setattr(w, 'text_size', s))
        
        self.lbl_tr = Label(
            text=row_data['translate'],
            color=TEXT_DIM,
            font_size=dp(14),
            halign='left',
            valign='middle',
            padding=[dp(8), 0]
        )
        self.lbl_tr.bind(size=lambda w, s: setattr(w, 'text_size', s))
        
        self.add_widget(self.lbl_word)
        self.add_widget(self.lbl_tr)
        self.bind(on_touch_down=self._touch)
    
    def _touch(self, widget, touch):
        """Передать клик по строке экрану со словами."""
        if self.collide_point(*touch.pos):
            self._on_select(self)
    
    def set_selected(self, val):
        """Подсветить строку как выбранную или снять выделение."""
        self._selected = val
        if val:
            self._draw_bg(ROW_SEL)
            self.lbl_word.color = (1, 1, 1, 1)
            self.lbl_tr.color = (1, 1, 1, 1)
        else:
            self._draw_bg(ROW_EVEN if self.index % 2 == 0 else ROW_ODD)
            self.lbl_word.color = TEXT_MAIN
            self.lbl_tr.color = TEXT_DIM
    
    def _draw_bg(self, color):
        """Перерисовать фон строки под обычное/выделенное состояние."""
        self.canvas.before.clear()
        with self.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*color)
            r = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *a: setattr(r, 'pos', self.pos),
                  size=lambda *a: setattr(r, 'size', self.size))


# =============================================================================
# КЛАСС WordsScreen — экран со словами
# =============================================================================
class WordsScreen(Screen):
    """Экран добавления, поиска и удаления слов из таблицы words."""

    def __init__(self, db, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.selected_row = None
        self._search_evt = None
        self._build()
    
    def _build(self):
        """Собрать интерфейс вкладки со словами."""
        root = BoxLayout(orientation='vertical', spacing=dp(4), padding=dp(4))
        set_bg(root, BG)
        
        self.inp_word = TextInput(hint_text='слово / фраза', multiline=False,
            font_size=dp(15), size_hint_y=None, height=dp(42),
            background_color=(0.13, 0.16, 0.20, 1), foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM, cursor_color=ACCENT, padding=[dp(8), dp(11)])
        
        self.inp_tr = TextInput(hint_text='перевод', multiline=False,
            font_size=dp(15), size_hint_y=None, height=dp(42),
            background_color=(0.13, 0.16, 0.20, 1), foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM, cursor_color=ACCENT, padding=[dp(8), dp(11)])
        
        self.inp_word.next = self.inp_tr
        
        btn_add = Button(text='Добавить', size_hint_y=None, height=dp(38),
            font_size=dp(14), bold=True, background_normal='', background_color=BTN_ADD)
        btn_add.bind(on_release=self._add_word)
        
        root.add_widget(self.inp_word)
        root.add_widget(self.inp_tr)
        root.add_widget(btn_add)
        
        search_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(4))
        self.inp_search = TextInput(
            hint_text='поиск...  (кириллица → перевод,  латиница → слово)',
            multiline=False, font_size=dp(13), background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN, hint_text_color=TEXT_DIM,
            cursor_color=ACCENT, padding=[dp(8), dp(10)])
        self.inp_search.bind(text=self._on_search_text)
        self.inp_tr.next = self.inp_search
        
        btn_clr = Button(text='✕', size_hint_x=None, width=dp(38), font_size=dp(16),
            background_normal='', background_color=BTN_CLR)
        btn_clr.bind(on_release=lambda *a: setattr(self.inp_search, 'text', ''))
        
        btn_del = Button(text='Удалить', size_hint_x=None, width=dp(82),
            font_size=dp(13), bold=True, background_normal='', background_color=BTN_DEL)
        btn_del.bind(on_release=self._delete_selected)
        
        search_row.add_widget(self.inp_search)
        search_row.add_widget(btn_clr)
        search_row.add_widget(btn_del)
        root.add_widget(search_row)
        
        header = BoxLayout(size_hint_y=None, height=dp(28))
        set_bg(header, HEADER_BG)
        for title in ('СЛОВО / ФРАЗА', 'ПЕРЕВОД'):
            lbl = Label(text=title, color=ACCENT, font_size=dp(11), bold=True,
                        halign='left', valign='middle', padding=[dp(8), 0])
            lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
            header.add_widget(lbl)
        root.add_widget(header)
        
        scroll = ScrollView(bar_width=dp(4))
        self.list_layout = GridLayout(cols=1, size_hint_y=None, spacing=0)
        self.list_layout.bind(minimum_height=self.list_layout.setter('height'))
        scroll.add_widget(self.list_layout)
        root.add_widget(scroll)
        
        self.lbl_status = Label(text='', color=TEXT_DIM, font_size=dp(12),
            size_hint_y=None, height=dp(22), halign='left', padding=[dp(6), 0])
        self.lbl_status.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(self.lbl_status)
        
        self.add_widget(root)
    
    def on_enter(self):
        """При входе на вкладку показать актуальный список слов."""
        self._refresh()
    
    def _on_search_text(self, widget, text):
        """Немного отложить поиск, чтобы не обновлять список на каждую букву мгновенно."""
        if self._search_evt:
            self._search_evt.cancel()
        self._search_evt = Clock.schedule_once(lambda dt: self._refresh(text), 0.25)
    
    def _refresh(self, query=''):
        """Перечитать список слов из БД и перерисовать видимые строки."""
        self.selected_row = None
        rows = self.db.search(query)
        self.list_layout.clear_widgets()
        for i, r in enumerate(rows):
            self.list_layout.add_widget(Row(r, i, on_select=self._select_row))
        n = len(rows)
        if n == 0:
            self.lbl_status.text = 'ничего не найдено'
        elif n >= self.db.LIST_LIMIT:
            self.lbl_status.text = f'показаны первые {n} записей'
        else:
            self.lbl_status.text = f'{n} записей'
    
    def _select_row(self, row):
        """Запомнить выбранную строку для удаления без подстановки в поля ввода."""
        if self.selected_row:
            self.selected_row.set_selected(False)
        if self.selected_row is row:
            self.selected_row = None
        else:
            row.set_selected(True)
            self.selected_row = row
    
    def _add_word(self, *a):
        """Добавить новую пару слово-перевод из полей ввода."""
        w = self.inp_word.text.strip()
        t = self.inp_tr.text.strip()
        if not w or not t:
            self.lbl_status.text = '⚠  заполните оба поля'
            return
        self.db.add(w, t)
        self.inp_word.text = ''
        self.inp_tr.text = ''
        self.inp_word.focus = True
        self._refresh(self.inp_search.text)
    
    def _delete_selected(self, *a):
        """Удалить выбранную строку из таблицы words."""
        if not self.selected_row:
            self.lbl_status.text = '⚠  сначала выберите строку'
            return
        self.db.delete(self.selected_row.row_id)
        self.selected_row = None
        self.inp_word.text = ''
        self.inp_tr.text = ''
        self._refresh(self.inp_search.text)


# =============================================================================
# КЛАСС NotesScreen — экран с заметками
# =============================================================================
class NotesScreen(Screen):
    """Экран заметок: создание, редактирование, поиск и удаление правил/примеров."""

    def __init__(self, db, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.current_id = None
        self._search_evt = None
        self._build()
    
    def _build(self):
        """Собрать редактор заметок и список сохраненных записей."""
        root = BoxLayout(orientation='vertical', spacing=dp(4), padding=dp(4))
        set_bg(root, BG)
        
        editor = BoxLayout(orientation='vertical', size_hint_y=None,
                           height=dp(230), spacing=dp(4))
        self.inp_title = TextInput(
            hint_text='заголовок  (например: Past Simple, Артикли...)',
            multiline=False, font_size=dp(14), size_hint_y=None, height=dp(42),
            background_color=(0.13, 0.16, 0.20, 1), foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM, cursor_color=ACCENT, padding=[dp(8), dp(11)])
        
        self.inp_body = TextInput(
            hint_text='текст заметки, правило, примеры...',
            multiline=True, font_size=dp(13),
            background_color=(0.13, 0.16, 0.20, 1), foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM, cursor_color=ACCENT, padding=[dp(8), dp(8)])
        
        self.inp_title.next = self.inp_body
        
        btn_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(4))
        btn_save = Button(text='Сохранить', font_size=dp(13), bold=True,
                          background_normal='', background_color=BTN_SAVE)
        btn_save.bind(on_release=self._save_note)
        
        btn_new = Button(text='+ Новая', font_size=dp(13), bold=True,
                         size_hint_x=None, width=dp(80),
                         background_normal='', background_color=BTN_ADD)
        btn_new.bind(on_release=self._new_note)
        
        btn_del = Button(text='Удалить', font_size=dp(13), bold=True,
                         size_hint_x=None, width=dp(80),
                         background_normal='', background_color=BTN_DEL)
        btn_del.bind(on_release=self._delete_note)
        
        btn_row.add_widget(btn_save)
        btn_row.add_widget(btn_new)
        btn_row.add_widget(btn_del)
        
        editor.add_widget(self.inp_title)
        editor.add_widget(self.inp_body)
        editor.add_widget(btn_row)
        root.add_widget(editor)
        
        sep = BoxLayout(size_hint_y=None, height=dp(1))
        set_bg(sep, HEADER_BG)
        root.add_widget(sep)
        
        search_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(4))
        self.inp_search = TextInput(hint_text='поиск по заголовку...',
            multiline=False, font_size=dp(13), background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN, hint_text_color=TEXT_DIM,
            cursor_color=ACCENT, padding=[dp(8), dp(9)])
        self.inp_search.bind(text=self._on_search_text)
        
        btn_clr = Button(text='✕', size_hint_x=None, width=dp(36), font_size=dp(15),
                         background_normal='', background_color=BTN_CLR)
        btn_clr.bind(on_release=lambda *a: setattr(self.inp_search, 'text', ''))
        
        search_row.add_widget(self.inp_search)
        search_row.add_widget(btn_clr)
        root.add_widget(search_row)
        
        list_header = BoxLayout(size_hint_y=None, height=dp(26))
        set_bg(list_header, HEADER_BG)
        lbl_h = Label(text='ЗАМЕТКИ', color=ACCENT, font_size=dp(11), bold=True,
                      halign='left', valign='middle', padding=[dp(8), 0])
        lbl_h.bind(size=lambda w, s: setattr(w, 'text_size', s))
        list_header.add_widget(lbl_h)
        root.add_widget(list_header)
        
        scroll = ScrollView(bar_width=dp(4))
        self.list_layout = GridLayout(cols=1, size_hint_y=None, spacing=dp(1))
        self.list_layout.bind(minimum_height=self.list_layout.setter('height'))
        scroll.add_widget(self.list_layout)
        root.add_widget(scroll)
        
        self.lbl_status = Label(text='', color=TEXT_DIM, font_size=dp(12),
            size_hint_y=None, height=dp(22), halign='left', padding=[dp(6), 0])
        self.lbl_status.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(self.lbl_status)
        
        self.add_widget(root)
    
    def on_enter(self):
        """При входе на вкладку обновить список заметок."""
        self._refresh()
    
    def _on_search_text(self, widget, text):
        """Запускать поиск по заголовкам с короткой задержкой."""
        if self._search_evt:
            self._search_evt.cancel()
        self._search_evt = Clock.schedule_once(lambda dt: self._refresh(text), 0.25)
    
    def _refresh(self, query=''):
        """Перезагрузить список заметок из БД."""
        notes = self.db.notes_search(query)
        self.list_layout.clear_widgets()
        for i, note in enumerate(notes):
            btn = Button(text=note['title'], size_hint_y=None, height=dp(40),
                font_size=dp(13), halign='left', valign='middle', background_normal='',
                background_color=ROW_EVEN if i % 2 == 0 else ROW_ODD,
                color=TEXT_MAIN, padding=[dp(10), 0])
            btn.bind(size=lambda w, s: setattr(w, 'text_size', s))
            btn._note = note
            btn.bind(on_release=self._open_note)
            self.list_layout.add_widget(btn)
        n = len(notes)
        if n == 0:
            self.lbl_status.text = 'заметок нет'
        elif n >= self.db.LIST_LIMIT:
            self.lbl_status.text = f'показаны первые {n} заметок'
        else:
            self.lbl_status.text = f'{n} заметок'
    
    def _open_note(self, btn):
        """Открыть выбранную заметку в редакторе."""
        note = btn._note
        self.current_id = note['id']
        self.inp_title.text = note['title']
        self.inp_body.text = note['body']
        self.lbl_status.text = f'редактируется: {note["title"]}'
    
    def _new_note(self, *a):
        """Очистить редактор и перейти в режим создания новой заметки."""
        self.current_id = None
        self.inp_title.text = ''
        self.inp_body.text = ''
        self.inp_title.focus = True
        self.lbl_status.text = 'новая заметка'
    
    def _save_note(self, *a):
        """Создать новую заметку или сохранить изменения в текущей."""
        title = self.inp_title.text.strip()
        body = self.inp_body.text.strip()
        if not title:
            self.lbl_status.text = '⚠  заголовок не может быть пустым'
            return
        if self.current_id is None:
            self.current_id = self.db.note_add(title, body)
            self.lbl_status.text = f'создана: {title}'
        else:
            self.db.note_save(self.current_id, title, body)
            self.lbl_status.text = f'сохранено: {title}'
        self._refresh(self.inp_search.text)
    
    def _delete_note(self, *a):
        """Удалить текущую открытую заметку."""
        if self.current_id is None:
            self.lbl_status.text = '⚠  выберите заметку из списка'
            return
        self.db.note_delete(self.current_id)
        self.current_id = None
        self.inp_title.text = ''
        self.inp_body.text = ''
        self.lbl_status.text = 'удалено'
        self._refresh(self.inp_search.text)


# =============================================================================
# КЛАСС DatabaseScreen — экран управления файлом базы данных
# =============================================================================
class DatabaseScreen(Screen):
    """Вкладка обслуживания БД: импорт старого файла и выгрузка наружу."""

    def __init__(self, db, on_pick_file, on_export, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.on_pick_file = on_pick_file
        self.on_export = on_export
        self._build()

    def _build(self):
        """Собрать интерфейс вкладки 'База'."""
        root = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(10))
        set_bg(root, BG)

        title = Label(
            text='Файл базы данных',
            color=TEXT_MAIN,
            font_size=dp(18),
            bold=True,
            size_hint_y=None,
            height=dp(36),
            halign='left',
            valign='middle'
        )
        title.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(title)

        desc = Label(
            text='У приложения всегда есть своя локальная words.db. Можно подключить старую базу из хранилища или периодически выгружать текущую базу наружу.',
            color=TEXT_DIM,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(78),
            halign='left',
            valign='middle'
        )
        desc.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(desc)

        info_box = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(130), padding=dp(10))
        set_bg(info_box, ROW_ODD)

        self.lbl_file_title = Label(
            text='Текущий файл',
            color=ACCENT,
            font_size=dp(12),
            bold=True,
            size_hint_y=None,
            height=dp(24),
            halign='left',
            valign='middle'
        )
        self.lbl_file_title.bind(size=lambda w, s: setattr(w, 'text_size', s))
        info_box.add_widget(self.lbl_file_title)

        self.lbl_file_status = Label(
            text='',
            color=TEXT_MAIN,
            font_size=dp(14),
            halign='left',
            valign='top'
        )
        self.lbl_file_status.bind(size=lambda w, s: setattr(w, 'text_size', s))
        info_box.add_widget(self.lbl_file_status)
        root.add_widget(info_box)

        btn_pick = Button(
            text='ВЫБРАТЬ ФАЙЛ БД',
            size_hint_y=None,
            height=dp(44),
            font_size=dp(14),
            bold=True,
            background_normal='',
            background_color=BTN_CLR,
            color=TEXT_MAIN
        )
        btn_pick.bind(on_release=lambda *a: self.on_pick_file())
        root.add_widget(btn_pick)

        btn_export = Button(
            text='ВЫГРУЗИТЬ В УДАЛЕННОЕ ХРАНИЛИЩЕ',
            size_hint_y=None,
            height=dp(44),
            font_size=dp(14),
            bold=True,
            background_normal='',
            background_color=ACCENT,
            color=(1, 1, 1, 1)
        )
        btn_export.bind(on_release=lambda *a: self.on_export())
        root.add_widget(btn_export)

        self.lbl_action_status = Label(
            text='',
            color=TEXT_DIM,
            font_size=dp(12),
            size_hint_y=None,
            height=dp(24),
            halign='left',
            valign='middle'
        )
        self.lbl_action_status.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(self.lbl_action_status)

        filler = BoxLayout()
        root.add_widget(filler)

        self.add_widget(root)

    def update_file_info(self):
        """Показать путь локальной БД и имя последнего выбранного внешнего файла."""
        if self.db.has_original_file():
            original_name = self.db.get_original_filename()
            self.lbl_file_status.text = (
                f'Локальная база приложения:\n{self.db.local_path}\n\n'
                f'Последний выбранный файл:\n{original_name}'
            )
        else:
            self.lbl_file_status.text = (
                f'Локальная база приложения:\n{self.db.local_path}\n\n'
                'Файл из хранилища пока не выбирался'
            )
        self.lbl_file_status.color = TEXT_MAIN

    def set_action_status(self, text, color):
        """Показать результат последнего действия пользователя на вкладке."""
        self.lbl_action_status.text = text
        self.lbl_action_status.color = color

    def clear_action_status(self):
        """Очистить нижнюю строку статуса."""
        self.lbl_action_status.text = ''
        self.lbl_action_status.color = TEXT_DIM


# =============================================================================
# КЛАСС DictApp — главное приложение
# =============================================================================
class DictApp(App):
    """Главный класс приложения: собирает экраны и связывает их с базой."""
    
    def build(self):
        """Создать БД, вкладки и корневой интерфейс приложения."""
        self.db = DB()
        self._android_result_handlers = {}
        
        # Создаем экраны для главного таб-бара (отдельные экземпляры)
        self.words_screen_main = WordsScreen(self.db, name='words')
        self.notes_screen_main = NotesScreen(self.db, name='notes')
        self.database_screen_main = DatabaseScreen(
            self.db,
            on_pick_file=self.show_file_picker,
            on_export=self.export_to_storage,
            name='database'
        )
        
        # Создаем главный интерфейс
        main_widget = self._create_main_widget()
        
        # Создаем главный экран
        self.main_screen = Screen(name='main')
        self.main_screen.add_widget(main_widget)
        
        # Создаем основной ScreenManager
        self.sm = ScreenManager(transition=NoTransition())
        self.sm.add_widget(self.main_screen)
        
        # Показываем главный экран
        self.sm.current = 'main'
        self.update_save_status()
        
        return self.sm

    def _on_export_uri_selected(self, uri):
        """Старый колбэк Android-сохранения по URI; оставлен для совместимости."""
        if not uri:
            self.database_screen_main.set_action_status(
                '✗ Место не выбрано', BTN_DEL
            )
            return
        self.db.original_path = uri
        self.db.original_kind = 'document'
        self.db.original_name = 'words.db'
        self.update_save_status()
        if self.db.save_to_original():
            self.database_screen_main.set_action_status(
                '✓ База выгружена. Повторная выгрузка — в тот же файл', (0.3, 0.8, 0.3, 1)
            )
        else:
            self.db.original_path = None
            self.database_screen_main.set_action_status(
                f'✗ Ошибка: {self.db.last_error}', BTN_DEL
            )

    def _ensure_android_result_binding(self):
        """Один раз подписаться на Android activity result для picker-диалогов."""
        if platform != 'android':
            return
        if getattr(self, '_android_result_bound', False):
            return

        from android import activity
        activity.bind(on_activity_result=self._on_android_activity_result)
        self._android_result_bound = True

    def _on_android_activity_result(self, request_code, result_code, intent):
        """Разобрать результат Android picker и передать URI в нужный обработчик."""
        handler = self._android_result_handlers.pop(request_code, None)
        if not handler:
            return

        uri = None
        if intent is not None:
            try:
                data = intent.getData()
                if data is not None:
                    uri = data.toString()
                    try:
                        from jnius import autoclass
                        Intent = autoclass('android.content.Intent')
                        PythonActivity = autoclass('org.kivy.android.PythonActivity')
                        flags = intent.getFlags() & (
                            Intent.FLAG_GRANT_READ_URI_PERMISSION |
                            Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                        )
                        PythonActivity.mActivity.getContentResolver().takePersistableUriPermission(data, flags)
                    except Exception:
                        pass
            except Exception:
                uri = None

        Clock.schedule_once(lambda dt: handler(uri), 0)

    def open_android_document_picker(self, on_uri, on_error=None):
        """Открыть стандартный Android-диалог выбора файла."""
        try:
            self._ensure_android_result_binding()
            from jnius import autoclass

            Intent = autoclass('android.content.Intent')
            PythonActivity = autoclass('org.kivy.android.PythonActivity')

            self._android_result_handlers[ANDROID_REQ_OPEN_DB] = on_uri

            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType('*/*')
            PythonActivity.mActivity.startActivityForResult(intent, ANDROID_REQ_OPEN_DB)
        except Exception as e:
            if on_error:
                on_error(f'Не удалось открыть выбор файла: {e}')

    def open_android_create_document(self, filename, on_uri, on_error=None):
        """Открыть стандартный Android-диалог 'создать файл'."""
        try:
            self._ensure_android_result_binding()
            from jnius import autoclass

            Intent = autoclass('android.content.Intent')
            PythonActivity = autoclass('org.kivy.android.PythonActivity')

            self._android_result_handlers[ANDROID_REQ_CREATE_DB] = on_uri

            intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType('application/octet-stream')
            intent.putExtra(Intent.EXTRA_TITLE, filename)
            PythonActivity.mActivity.startActivityForResult(intent, ANDROID_REQ_CREATE_DB)
        except Exception as e:
            if on_error:
                on_error(f'Не удалось открыть окно сохранения: {e}')
    
    def _create_main_widget(self):
        """Собрать главный layout приложения и нижний таб-бар."""
        root = BoxLayout(orientation='vertical')
        set_bg(root, BG)
        
        # Создаем ScreenManager для табов (используем отдельные экраны)
        self.sm_tabs = ScreenManager(transition=NoTransition())
        self.sm_tabs.add_widget(self.words_screen_main)
        self.sm_tabs.add_widget(self.notes_screen_main)
        self.sm_tabs.add_widget(self.database_screen_main)
        root.add_widget(self.sm_tabs)
        
        # Таб-бар
        tab_bar = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(2))
        set_bg(tab_bar, TAB_BG)
        
        self.tab_words = Button(
            text='📖  Слова',
            font_size=dp(14),
            bold=True,
            background_normal='',
            background_color=ACCENT,
            color=(1, 1, 1, 1)
        )
        self.tab_words.bind(on_release=lambda *a: self._switch_tab('words'))
        
        self.tab_notes = Button(
            text='📝  Заметки',
            font_size=dp(14),
            bold=True,
            background_normal='',
            background_color=TAB_BG,
            color=TEXT_DIM
        )
        self.tab_notes.bind(on_release=lambda *a: self._switch_tab('notes'))

        self.tab_database = Button(
            text='💾  База',
            font_size=dp(14),
            bold=True,
            background_normal='',
            background_color=TAB_BG,
            color=TEXT_DIM
        )
        self.tab_database.bind(on_release=lambda *a: self._switch_tab('database'))
        
        tab_bar.add_widget(self.tab_words)
        tab_bar.add_widget(self.tab_notes)
        tab_bar.add_widget(self.tab_database)
        root.add_widget(tab_bar)
        
        return root
    
    def show_file_picker(self):
        """Открыть модальное окно выбора внешней базы."""
        popup = FilePickerPopup(self.db, self._on_file_loaded)
        popup.open()
    
    def _on_file_loaded(self):
        """Обновить UI после успешного импорта старой БД."""
        self.update_save_status()
        self.database_screen_main.set_action_status('✓ Старая база загружена в локальную words.db', (0.3, 0.8, 0.3, 1))
        # Обновляем данные на экранах (используем главные экраны)
        self.words_screen_main._refresh()
        self.notes_screen_main._refresh()

    def export_to_storage(self, *args):
        """Выгрузить локальную БД: share sheet на Android или обычный файл на ПК."""

        # На Android не пытаемся перезаписывать облачный файл напрямую.
        # Вместо этого создаем share-копию и отдаем ее в системное меню "Поделиться".
        if platform == 'android':
            try:
                from androidstorage4kivy import SharedStorage, ShareSheet

                shared_storage = SharedStorage()
                shared_file = shared_storage.copy_to_shared(
                    self.db.local_path,
                    collection='Documents',
                    filepath='words.db'
                )

                if not shared_file:
                    raise RuntimeError('copy_to_shared не создал файл для отправки')

                self._android_share_sheet = ShareSheet()
                self._android_share_sheet.share_file(shared_file)
                self.database_screen_main.set_action_status(
                    'Открылось меню Поделиться. Выберите Яндекс Диск.',
                    ACCENT
                )
            except Exception as e:
                self.database_screen_main.set_action_status(
                    f'✗ Не удалось открыть меню Поделиться: {e}',
                    BTN_DEL
                )
            return

        # На ПК можно либо обновить уже связанный файл, либо выбрать новый путь.
        if self.db.has_original_file():
            self.database_screen_main.set_action_status('Выгрузка...', ACCENT)
            if self.db.save_to_original():
                self.database_screen_main.set_action_status('✓ База выгружена', (0.3, 0.8, 0.3, 1))
            else:
                self.database_screen_main.set_action_status(
                    f'✗ Не удалось выгрузить базу: {self.db.last_error or "неизвестная ошибка"}',
                    BTN_DEL
                )
            return

        from kivy.uix.filechooser import FileChooserListView
        content = BoxLayout(orientation='vertical', spacing=dp(6), padding=dp(8))
        fc = FileChooserListView(path=os.path.dirname(self.db.local_path))
        name_input = TextInput(
            text='words.db', multiline=False,
            size_hint_y=None, height=dp(40),
            background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN,
            cursor_color=ACCENT, padding=[dp(8), dp(10)]
        )
        btn_ok = Button(text='Выгрузить', size_hint_y=None, height=dp(40))
        btn_cancel = Button(text='Отмена', size_hint_y=None, height=dp(40))
        btn_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(5))
        btn_row.add_widget(btn_ok)
        btn_row.add_widget(btn_cancel)
        content.add_widget(fc)
        content.add_widget(name_input)
        content.add_widget(btn_row)
        popup = Popup(
            title='Куда выгрузить базу',
            content=content, size_hint=(0.92, 0.92)
        )
        def on_ok(*_):
            filename = name_input.text.strip() or 'words.db'
            target = os.path.join(fc.path, filename)
            self._export_to_path(target)
            popup.dismiss()
        btn_ok.bind(on_release=on_ok)
        btn_cancel.bind(on_release=lambda *a: popup.dismiss())
        popup.open()

    def _export_to_path(self, target_path):
        """Сохранить локальную БД в конкретный путь, выбранный пользователем на ПК."""
        result = self.db.save_to_path(target_path)
        if result is True:
            self.update_save_status()
            self.database_screen_main.set_action_status('✓ База выгружена в выбранный файл', (0.3, 0.8, 0.3, 1))
        elif result is None:
            self.database_screen_main.set_action_status('Выберите другое имя файла или другую папку.', BTN_DEL)
        else:
            self.database_screen_main.set_action_status('✗ Не удалось выгрузить копию', BTN_DEL)
    
    def update_save_status(self, *args):
        """Синхронизировать вкладку 'База' с текущим состоянием DB."""
        self.database_screen_main.update_file_info()
    
    def _switch_tab(self, screen_name):
        """Переключить активную вкладку и подсветить ее кнопку."""
        self.sm_tabs.current = screen_name
        for btn in (self.tab_words, self.tab_notes, self.tab_database):
            btn.background_color = TAB_BG
            btn.color = TEXT_DIM
        active_map = {
            'words': self.tab_words,
            'notes': self.tab_notes,
            'database': self.tab_database,
        }
        active = active_map[screen_name]
        active.background_color = ACCENT
        active.color = (1, 1, 1, 1)


if __name__ == '__main__':
    DictApp().run()
