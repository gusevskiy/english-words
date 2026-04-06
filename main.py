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


def set_bg(widget, color):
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
    """Всплывающее окно для выбора файла базы данных"""
    
    def __init__(self, db, on_file_loaded, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.on_file_loaded = on_file_loaded
        self.title = 'Выбор файла базы данных'
        self.size_hint = (0.9, 0.7)
        self.auto_dismiss = False
        
        self._build()
    
    def _build(self):
        root = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(15))
        set_bg(root, BG)
        
        # Описание
        desc = Label(
            text='Выберите файл .db из памяти устройства\n'
                 '(Яндекс Диск, Google Drive, Downloads и т.д.)',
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
        
        # Кнопка создания новой БД
        btn_new = Button(
            text='✨ СОЗДАТЬ НОВУЮ БАЗУ',
            font_size=dp(13),
            size_hint_y=None,
            height=dp(40),
            background_normal='',
            background_color=BTN_ADD
        )
        btn_new.bind(on_release=self._create_new)
        root.add_widget(btn_new)
        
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
        """Открыть системный диалог выбора файла"""
        if platform == 'android':
            try:
                from android.storage import choose_document
                choose_document('application/x-sqlite3', callback=self._on_file_selected)
            except:
                self.lbl_status.text = 'Функция выбора файла доступна только на Android'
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
        """Обработчик выбора файла"""
        if uri:
            self.lbl_status.text = 'Загрузка файла...'
            self.lbl_status.color = ACCENT
            
            if self.db.load_from_uri(uri):
                filename = self.db.get_original_filename()
                self.lbl_status.text = f'✓ Загружено: {filename}'
                self.lbl_status.color = (0.3, 0.8, 0.3, 1)
                
                # Закрываем попап и вызываем колбэк
                Clock.schedule_once(lambda dt: self._close_and_notify(), 1)
            else:
                self.lbl_status.text = '✗ Ошибка загрузки файла'
                self.lbl_status.color = BTN_DEL
    
    def _create_new(self, *args):
        """Создать новую пустую базу данных"""
        self.lbl_status.text = 'Создание новой базы...'
        
        self.db.original_path = None
        self.db._init()
        
        self.lbl_status.text = '✓ Создана новая база'
        self.lbl_status.color = (0.3, 0.8, 0.3, 1)
        
        Clock.schedule_once(lambda dt: self._close_and_notify(), 1)
    
    def _close_and_notify(self):
        """Закрыть попап и уведомить приложение"""
        self.dismiss()
        if self.on_file_loaded:
            self.on_file_loaded()


# =============================================================================
# КЛАСС Row — одна строка в таблице результатов
# =============================================================================
class Row(BoxLayout):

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
        if self.collide_point(*touch.pos):
            self._on_select(self)
    
    def set_selected(self, val):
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
    def __init__(self, db, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.selected_row = None
        self._search_evt = None
        self._build()
    
    def _build(self):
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
        self._refresh()
    
    def _on_search_text(self, widget, text):
        if self._search_evt:
            self._search_evt.cancel()
        self._search_evt = Clock.schedule_once(lambda dt: self._refresh(text), 0.25)
    
    def _refresh(self, query=''):
        self.selected_row = None
        rows = self.db.search(query)
        self.list_layout.clear_widgets()
        for i, r in enumerate(rows):
            self.list_layout.add_widget(Row(r, i, on_select=self._select_row))
        n = len(rows)
        self.lbl_status.text = f'{n} записей' if n else 'ничего не найдено'
    
    def _select_row(self, row):
        if self.selected_row:
            self.selected_row.set_selected(False)
        if self.selected_row is row:
            self.selected_row = None
        else:
            row.set_selected(True)
            self.selected_row = row
            self.inp_word.text = row.lbl_word.text
            self.inp_tr.text = row.lbl_tr.text
    
    def _add_word(self, *a):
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
    def __init__(self, db, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.current_id = None
        self._search_evt = None
        self._build()
    
    def _build(self):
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
        self._refresh()
    
    def _on_search_text(self, widget, text):
        if self._search_evt:
            self._search_evt.cancel()
        self._search_evt = Clock.schedule_once(lambda dt: self._refresh(text), 0.25)
    
    def _refresh(self, query=''):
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
        self.lbl_status.text = f'{n} заметок' if n else 'заметок нет'
    
    def _open_note(self, btn):
        note = btn._note
        self.current_id = note['id']
        self.inp_title.text = note['title']
        self.inp_body.text = note['body']
        self.lbl_status.text = f'редактируется: {note["title"]}'
    
    def _new_note(self, *a):
        self.current_id = None
        self.inp_title.text = ''
        self.inp_body.text = ''
        self.inp_title.focus = True
        self.lbl_status.text = 'новая заметка'
    
    def _save_note(self, *a):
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
    def __init__(self, db, on_pick_file, on_save, **kwargs):
        super().__init__(**kwargs)
        self.db = db
        self.on_pick_file = on_pick_file
        self.on_save = on_save
        self._build()

    def _build(self):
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
            text='Здесь можно выбрать файл .db из памяти устройства или сохранить текущие изменения обратно в исходный файл.',
            color=TEXT_DIM,
            font_size=dp(13),
            size_hint_y=None,
            height=dp(56),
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

        btn_save = Button(
            text='СОХРАНИТЬ В ИСХОДНЫЙ ФАЙЛ',
            size_hint_y=None,
            height=dp(44),
            font_size=dp(14),
            bold=True,
            background_normal='',
            background_color=BTN_SAVE,
            color=(1, 1, 1, 1)
        )
        btn_save.bind(on_release=self.on_save)
        root.add_widget(btn_save)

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
        if self.db.has_original_file():
            filename = self.db.get_original_filename()
            self.lbl_file_status.text = f'{filename}\nФайл подключен и готов к сохранению изменений.'
            self.lbl_file_status.color = TEXT_MAIN
        else:
            self.lbl_file_status.text = 'Файл еще не выбран.\nМожно создать новую базу или загрузить существующий .db.'
            self.lbl_file_status.color = TEXT_DIM

    def set_action_status(self, text, color):
        self.lbl_action_status.text = text
        self.lbl_action_status.color = color


# =============================================================================
# КЛАСС DictApp — главное приложение
# =============================================================================
class DictApp(App):
    
    def build(self):
        self.db = DB()
        
        # Создаем экраны для главного таб-бара (отдельные экземпляры)
        self.words_screen_main = WordsScreen(self.db, name='words')
        self.notes_screen_main = NotesScreen(self.db, name='notes')
        self.database_screen_main = DatabaseScreen(
            self.db,
            on_pick_file=self.show_file_picker,
            on_save=self._save_to_original,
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
        
        # Если нет файла, показываем попап
        if not self.db.has_original_file():
            Clock.schedule_once(lambda dt: self.show_file_picker(), 0.5)
        
        return self.sm
    
    def _create_main_widget(self):
        """Создать главный интерфейс с табами"""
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
        """Показать окно выбора файла"""
        popup = FilePickerPopup(self.db, self._on_file_loaded)
        popup.open()
    
    def _on_file_loaded(self):
        """Колбэк после загрузки файла"""
        self.update_save_status()
        # Обновляем данные на экранах (используем главные экраны)
        self.words_screen_main._refresh()
        self.notes_screen_main._refresh()
    
    def _save_to_original(self, *args):
        """Сохранить изменения в исходный файл"""
        if not self.db.has_original_file():
            self.database_screen_main.set_action_status('Сначала выберите файл', BTN_DEL)
            Clock.schedule_once(lambda dt: self.update_save_status(), 2)
            return
        
        self.database_screen_main.set_action_status('Сохранение...', ACCENT)
        
        if self.db.save_to_original():
            self.database_screen_main.set_action_status('✓ Сохранено', (0.3, 0.8, 0.3, 1))
            Clock.schedule_once(lambda dt: self.update_save_status(), 2)
        else:
            self.database_screen_main.set_action_status('✗ Ошибка сохранения', BTN_DEL)
    
    def update_save_status(self, *args):
        """Обновить статус сохранения"""
        self.database_screen_main.update_file_info()
        if not self.database_screen_main.lbl_action_status.text.startswith('✗'):
            self.database_screen_main.set_action_status('', TEXT_DIM)
    
    def _switch_tab(self, screen_name):
        """Переключение между табами"""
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
