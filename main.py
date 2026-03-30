# =============================================================================
# main.py  —  главный файл приложения, запускать отсюда: python main.py
# =============================================================================

# Эти две строки говорят Python искать модули в той же папке где лежит
# этот файл. Без них "from database import DB" даст ModuleNotFoundError.
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# -----------------------------------------------------------------------------
# Импорты из Kivy — фреймворк для GUI на Python (работает на Android и ПК)
# -----------------------------------------------------------------------------
from kivy.app import App          # базовый класс любого Kivy-приложения
from kivy.uix.boxlayout import BoxLayout    # контейнер: кладёт виджеты в ряд
                                             # или в столбик (orientation=)
from kivy.uix.gridlayout import GridLayout  # контейнер: сетка, мы используем
                                             # cols=1 — один столбец для списка
from kivy.uix.scrollview import ScrollView  # делает содержимое прокручиваемым
from kivy.uix.textinput import TextInput    # поле ввода текста
from kivy.uix.button import Button          # кнопка
from kivy.uix.label import Label            # текстовый лейбл (нельзя редактировать)
from kivy.uix.screenmanager import ScreenManager, Screen, NoTransition
from kivy.core.window import Window         # окно приложения
from kivy.metrics import dp                 # dp (density-independent pixels) —
from kivy.utils import platform
                                             # размеры в dp одинаковы на всех
                                             # экранах независимо от плотности
from kivy.clock import Clock                # таймер: запустить что-то через N секунд

from database import DB   # наш модуль работы с базой данных


# -----------------------------------------------------------------------------
# Размер окна на ПК — имитируем экран телефона.
# На Android эта строка не имеет эффекта, там окно всегда на весь экран.
# -----------------------------------------------------------------------------
if platform != 'android':
    Window.size = (400, 700)  # только на ПК)


# =============================================================================
# ЦВЕТА
# Kivy использует кортежи (R, G, B, A) где каждый канал от 0.0 до 1.0
# (не 0–255 как в обычном RGB)
# =============================================================================
BG        = (0.10, 0.12, 0.15, 1)   # фон всего экрана — почти чёрный
ROW_EVEN  = (0.13, 0.16, 0.20, 1)   # чётные строки списка — чуть светлее
ROW_ODD   = (0.11, 0.13, 0.17, 1)   # нечётные строки — чуть темнее
ROW_SEL   = (0.15, 0.35, 0.60, 1)   # выделенная (кликнутая) строка — синяя
HEADER_BG = (0.08, 0.10, 0.13, 1)   # фон заголовков таблицы — самый тёмный
TAB_BG    = (0.08, 0.10, 0.13, 1)   # фон табов внизу — такой же как у заголовков
TEXT_MAIN = (0.90, 0.93, 0.97, 1)   # основной текст — светло-серый
TEXT_DIM  = (0.55, 0.62, 0.72, 1)   # приглушённый текст — для перевода
ACCENT    = (0.20, 0.60, 1.00, 1)   # акцентный цвет — синий (заголовки, курсор)
BTN_ADD   = (0.15, 0.55, 0.30, 1)   # кнопка «Добавить» — зелёная
BTN_DEL   = (0.60, 0.15, 0.15, 1)   # кнопка «Удалить» — красная
BTN_CLR   = (0.22, 0.26, 0.32, 1)   # кнопка «✕ очистить поиск» — серая
BTN_SAVE  = (0.15, 0.45, 0.70, 1)


def set_bg(widget, color):
    with widget.canvas.before:
        from kivy.graphics import Color, Rectangle
        Color(*color)
        r = Rectangle(pos=widget.pos, size=widget.size)
    widget.bind(pos=lambda *a: setattr(r, 'pos', widget.pos),
                size=lambda *a: setattr(r, 'size', widget.size))


# =============================================================================
# КЛАСС Row — одна строка в таблице результатов
#
# Наследуется от BoxLayout (горизонтальный контейнер).
# Содержит два лейбла рядом: [слово]  [перевод]
# Умеет: выделяться при клике, менять цвет фона.
# =============================================================================
class Row(BoxLayout):

    def __init__(self, row_data, index, on_select, **kwargs):
        """
        row_data  — словарь из базы: {'id': 1, 'word': 'cat', 'translate': 'кот'}
        index     — порядковый номер строки (0, 1, 2...) — нужен для чередования цветов
        on_select — функция которую вызвать когда пользователь кликнет по строке
        """
        super().__init__(**kwargs)

        # Горизонтальное расположение: [слово] [перевод] рядом
        self.orientation = 'horizontal'

        # Фиксированная высота строки.
        # size_hint_y=None отключает автоматическое масштабирование по Y,
        # после чего height=dp(38) начинает работать как абсолютное значение.
        self.size_hint_y = None
        self.height      = dp(38)

        # Сохраняем данные которые понадобятся позже
        self.row_id     = row_data['id']   # id из базы — чтобы знать что удалять
        self.index      = index            # номер строки — для цвета фона
        self._on_select = on_select        # колбэк клика
        self._selected  = False            # текущее состояние: выделена или нет

        # Рисуем фон: чётные/нечётные строки разного цвета
        self._draw_bg(ROW_EVEN if index % 2 == 0 else ROW_ODD)

        # ── Левый лейбл: слово ────────────────────────────────────────
        self.lbl_word = Label(
            text=row_data['word'],
            color=TEXT_MAIN,
            font_size=dp(14),
            halign='left',    # выравнивание текста внутри лейбла
            valign='middle',
            padding_x=dp(8),  # отступ слева
        )
        # text_size контролирует область в которой текст переносится.
        # Привязываем к размеру самого лейбла — чтобы текст не вылезал за края.
        self.lbl_word.bind(size=lambda w, s: setattr(w, 'text_size', s))

        # ── Правый лейбл: перевод ─────────────────────────────────────
        self.lbl_tr = Label(
            text=row_data['translate'],
            color=TEXT_DIM,   # приглушённый цвет — визуально отличается от слова
            font_size=dp(14),
            halign='left',
            valign='middle',
            padding_x=dp(8),
        )
        self.lbl_tr.bind(size=lambda w, s: setattr(w, 'text_size', s))

        # Добавляем оба лейбла в контейнер (они займут по 50% ширины)
        self.add_widget(self.lbl_word)
        self.add_widget(self.lbl_tr)

        # Подписываемся на событие касания — on_touch_down срабатывает
        # при любом нажатии на экран, мы проверяем попало ли оно в эту строку
        self.bind(on_touch_down=self._touch)

    def _touch(self, widget, touch):
        """Вызывается при каждом касании экрана.
        collide_point проверяет: координаты touch.pos внутри этого виджета?
        """
        if self.collide_point(*touch.pos):
            self._on_select(self)   # передаём саму строку в колбэк

    def set_selected(self, val):
        """Включить (True) или снять (False) выделение строки."""
        self._selected = val
        if val:
            # Выделена — синий фон, белый текст
            self._draw_bg(ROW_SEL)
            self.lbl_word.color = (1, 1, 1, 1)
            self.lbl_tr.color   = (1, 1, 1, 1)
        else:
            # Снято — вернуть исходный чередующийся цвет
            self._draw_bg(ROW_EVEN if self.index % 2 == 0 else ROW_ODD)
            self.lbl_word.color = TEXT_MAIN
            self.lbl_tr.color   = TEXT_DIM

    def _draw_bg(self, color):
        """Нарисовать прямоугольник нужного цвета под всем содержимым строки.
        canvas.before — слой рисования который отображается ЗА виджетами.
        Сначала очищаем его (clear), потом рисуем заново.
        bind на pos и size нужен чтобы прямоугольник двигался вместе
        со строкой при прокрутке списка.
        """
        self.canvas.before.clear()
        with self.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*color)                              # установить цвет
            r = Rectangle(pos=self.pos, size=self.size)  # нарисовать прямоугольник
        self.bind(pos=lambda *a: setattr(r, 'pos', self.pos),
                  size=lambda *a: setattr(r, 'size', self.size))


# =============================================================================
# КЛАСС DictApp — само приложение
#
# build() — главный метод: создаёт весь интерфейс и возвращает корневой виджет.
# Остальные методы — обработчики событий (нажатие кнопок, ввод текста).
# =============================================================================
class WordsScreen(Screen):

    def __init__(self, db, **kwargs):
        super().__init__(**kwargs)
        self.db           = db
        # Ссылка на строку которую сейчас выделил пользователь.
        # None — ничего не выделено.
        self.selected_row = None
        self._search_evt  = None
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
                        halign='left', valign='middle', padding_x=dp(8))
            lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
            header.add_widget(lbl)
        root.add_widget(header)
        scroll = ScrollView(bar_width=dp(4))
        self.list_layout = GridLayout(cols=1, size_hint_y=None, spacing=0)
        self.list_layout.bind(minimum_height=self.list_layout.setter('height'))
        scroll.add_widget(self.list_layout)
        root.add_widget(scroll)
        self.lbl_status = Label(text='', color=TEXT_DIM, font_size=dp(12),
            size_hint_y=None, height=dp(22), halign='left', padding_x=dp(6))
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
            self.inp_tr.text   = row.lbl_tr.text

    def _add_word(self, *a):
        w = self.inp_word.text.strip()
        t = self.inp_tr.text.strip()
        if not w or not t:
            self.lbl_status.text = '⚠  заполните оба поля'
            return
        self.db.add(w, t)
        self.inp_word.text  = ''
        self.inp_tr.text    = ''
        self.inp_word.focus = True
        self._refresh(self.inp_search.text)

    def _delete_selected(self, *a):
        if not self.selected_row:
            self.lbl_status.text = '⚠  сначала выберите строку'
            return
        self.db.delete(self.selected_row.row_id)
        self.selected_row  = None
        self.inp_word.text = ''
        self.inp_tr.text   = ''
        self._refresh(self.inp_search.text)


class NotesScreen(Screen):

    def __init__(self, db, **kwargs):
        super().__init__(**kwargs)
        self.db          = db
        self.current_id  = None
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
                      halign='left', valign='middle', padding_x=dp(8))
        lbl_h.bind(size=lambda w, s: setattr(w, 'text_size', s))
        list_header.add_widget(lbl_h)
        root.add_widget(list_header)
        scroll = ScrollView(bar_width=dp(4))
        self.list_layout = GridLayout(cols=1, size_hint_y=None, spacing=dp(1))
        self.list_layout.bind(minimum_height=self.list_layout.setter('height'))
        scroll.add_widget(self.list_layout)
        root.add_widget(scroll)
        self.lbl_status = Label(text='', color=TEXT_DIM, font_size=dp(12),
            size_hint_y=None, height=dp(22), halign='left', padding_x=dp(6))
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
                color=TEXT_MAIN, padding_x=dp(10))
            btn.bind(size=lambda w, s: setattr(w, 'text_size', s))
            btn._note = note
            btn.bind(on_release=self._open_note)
            self.list_layout.add_widget(btn)
        n = len(notes)
        self.lbl_status.text = f'{n} заметок' if n else 'заметок нет'

    def _open_note(self, btn):
        note = btn._note
        self.current_id      = note['id']
        self.inp_title.text  = note['title']
        self.inp_body.text   = note['body']
        self.lbl_status.text = f'редактируется: {note["title"]}'

    def _new_note(self, *a):
        self.current_id      = None
        self.inp_title.text  = ''
        self.inp_body.text   = ''
        self.inp_title.focus = True
        self.lbl_status.text = 'новая заметка'

    def _save_note(self, *a):
        title = self.inp_title.text.strip()
        body  = self.inp_body.text.strip()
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
        self.current_id      = None
        self.inp_title.text  = ''
        self.inp_body.text   = ''
        self.lbl_status.text = 'удалено'
        self._refresh(self.inp_search.text)


class DictApp(App):

    def build(self):
        db = DB()
        root = BoxLayout(orientation='vertical')
        set_bg(root, BG)
        self.sm = ScreenManager(transition=NoTransition())
        self.sm.add_widget(WordsScreen(db, name='words'))
        self.sm.add_widget(NotesScreen(db, name='notes'))
        root.add_widget(self.sm)
        tab_bar = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(2))
        set_bg(tab_bar, TAB_BG)
        self.tab_words = Button(text='📖  Слова', font_size=dp(14), bold=True,
            background_normal='', background_color=ACCENT, color=(1, 1, 1, 1))
        self.tab_words.bind(on_release=lambda *a: self._switch('words'))
        self.tab_notes = Button(text='📝  Заметки', font_size=dp(14), bold=True,
            background_normal='', background_color=TAB_BG, color=TEXT_DIM)
        self.tab_notes.bind(on_release=lambda *a: self._switch('notes'))
        tab_bar.add_widget(self.tab_words)
        tab_bar.add_widget(self.tab_notes)
        root.add_widget(tab_bar)
        return root

    def _switch(self, screen_name):
        self.sm.current = screen_name
        for btn in (self.tab_words, self.tab_notes):
            btn.background_color = TAB_BG
            btn.color            = TEXT_DIM
        active = self.tab_words if screen_name == 'words' else self.tab_notes
        active.background_color = ACCENT
        active.color            = (1, 1, 1, 1)


if __name__ == '__main__':
    DictApp().run()