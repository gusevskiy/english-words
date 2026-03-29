# main.py
# Шаг 2: интерфейс на Kivy

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
#
# Экран:
#   [  поле ввода слова  ] [ поле перевода ] [кнопка Добавить]
#   [  строка поиска                       ] [кнопка Удалить ]
#   ┌──────────────────┬──────────────────┐
#   │ СЛОВО            │ ПЕРЕВОД          │  ← заголовки
#   ├──────────────────┼──────────────────┤
#   │ apple            │ яблоко           │  ← строки, кликабельны
#   │ cat              │ кот              │
#   │ ...              │ ...              │
#   └──────────────────┴──────────────────┘
#
# Логика поиска:
#   Кириллица → ищем в колонке "перевод"
#   Латиница  → ищем в колонке "слово"
#   Пусто     → показать всё

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.clock import Clock

from utils.database import DB

# На ПК задаём размер окна похожий на телефон
Window.size = (400, 700)


# ── Цвета ─────────────────────────────────────────────────────────────
BG          = (0.10, 0.12, 0.15, 1)
ROW_EVEN    = (0.13, 0.16, 0.20, 1)
ROW_ODD     = (0.11, 0.13, 0.17, 1)
ROW_SEL     = (0.15, 0.35, 0.60, 1)   # выделенная строка
HEADER_BG   = (0.08, 0.10, 0.13, 1)
TEXT_MAIN   = (0.90, 0.93, 0.97, 1)
TEXT_DIM    = (0.55, 0.62, 0.72, 1)
ACCENT      = (0.20, 0.60, 1.00, 1)
BTN_ADD     = (0.15, 0.55, 0.30, 1)
BTN_DEL     = (0.60, 0.15, 0.15, 1)
BTN_CLEAR   = (0.22, 0.26, 0.32, 1)


class Row(BoxLayout):
    """Одна строка таблицы — два лейбла рядом."""

    def __init__(self, row_data, index, on_select, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = dp(38)
        self.row_id = row_data['id']
        self.index  = index
        self._on_select = on_select
        self._selected  = False

        bg = ROW_EVEN if index % 2 == 0 else ROW_ODD
        self._set_bg(bg)

        # Левая колонка — слово
        self.lbl_word = Label(
            text=row_data['word'],
            color=TEXT_MAIN,
            font_size=dp(14),
            halign='left',
            valign='middle',
            padding_x=dp(8),
        )
        self.lbl_word.bind(size=lambda w, s: setattr(w, 'text_size', s))

        # Правая колонка — перевод
        self.lbl_tr = Label(
            text=row_data['translate'],
            color=TEXT_DIM,
            font_size=dp(14),
            halign='left',
            valign='middle',
            padding_x=dp(8),
        )
        self.lbl_tr.bind(size=lambda w, s: setattr(w, 'text_size', s))

        self.add_widget(self.lbl_word)
        self.add_widget(self.lbl_tr)

        # Клик по строке
        self.bind(on_touch_down=self._touch)

    def _touch(self, widget, touch):
        if self.collide_point(*touch.pos):
            self._on_select(self)

    def set_selected(self, val):
        self._selected = val
        if val:
            self._set_bg(ROW_SEL)
            self.lbl_word.color = (1, 1, 1, 1)
            self.lbl_tr.color   = (1, 1, 1, 1)
        else:
            bg = ROW_EVEN if self.index % 2 == 0 else ROW_ODD
            self._set_bg(bg)
            self.lbl_word.color = TEXT_MAIN
            self.lbl_tr.color   = TEXT_DIM

    def _set_bg(self, color):
        self.canvas.before.clear()
        with self.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*color)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(
            pos =lambda *a: setattr(self._rect, 'pos',  self.pos),
            size=lambda *a: setattr(self._rect, 'size', self.size),
        )


class DictApp(App):

    def build(self):
        self.db           = DB()
        self.selected_row = None          # текущая выбранная строка
        self._search_evt  = None          # отложенный поиск

        # ── Корневой контейнер ────────────────────────────────────────
        root = BoxLayout(orientation='vertical', spacing=dp(4),
                         padding=dp(4))
        self._set_bg(root, BG)

        # ── Панель ввода ──────────────────────────────────────────────
        input_row = BoxLayout(size_hint_y=None, height=dp(44),
                              spacing=dp(4))

        self.inp_word = TextInput(
            hint_text='слово',
            multiline=False,
            font_size=dp(15),
            background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM,
            cursor_color=ACCENT,
            padding=[dp(8), dp(8)],
        )
        self.inp_tr = TextInput(
            hint_text='перевод',
            multiline=False,
            font_size=dp(15),
            background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM,
            cursor_color=ACCENT,
            padding=[dp(8), dp(8)],
        )
        btn_add = Button(
            text='Добавить',
            size_hint_x=None,
            width=dp(95),
            font_size=dp(13),
            bold=True,
            background_normal='',
            background_color=BTN_ADD,
        )
        btn_add.bind(on_release=self._add_word)

        input_row.add_widget(self.inp_word)
        input_row.add_widget(self.inp_tr)
        input_row.add_widget(btn_add)
        root.add_widget(input_row)

        # ── Панель поиска ─────────────────────────────────────────────
        search_row = BoxLayout(size_hint_y=None, height=dp(40),
                               spacing=dp(4))

        self.inp_search = TextInput(
            hint_text='поиск...  (кириллица → перевод, латиница → слово)',
            multiline=False,
            font_size=dp(13),
            background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM,
            cursor_color=ACCENT,
            padding=[dp(8), dp(8)],
        )
        self.inp_search.bind(text=self._on_search_text)

        btn_clear = Button(
            text='✕',
            size_hint_x=None,
            width=dp(40),
            font_size=dp(16),
            background_normal='',
            background_color=BTN_CLEAR,
        )
        btn_clear.bind(on_release=lambda *a: setattr(self.inp_search, 'text', ''))

        btn_del = Button(
            text='Удалить',
            size_hint_x=None,
            width=dp(80),
            font_size=dp(13),
            bold=True,
            background_normal='',
            background_color=BTN_DEL,
        )
        btn_del.bind(on_release=self._delete_selected)

        search_row.add_widget(self.inp_search)
        search_row.add_widget(btn_clear)
        search_row.add_widget(btn_del)
        root.add_widget(search_row)

        # ── Заголовки таблицы ─────────────────────────────────────────
        header = BoxLayout(size_hint_y=None, height=dp(30))
        self._set_bg(header, HEADER_BG)

        for title in ('СЛОВО', 'ПЕРЕВОД'):
            lbl = Label(
                text=title,
                color=ACCENT,
                font_size=dp(12),
                bold=True,
                halign='left',
                valign='middle',
                padding_x=dp(8),
            )
            lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
            header.add_widget(lbl)

        root.add_widget(header)

        # ── Прокручиваемый список ─────────────────────────────────────
        scroll = ScrollView(bar_width=dp(4))
        self.list_layout = GridLayout(
            cols=1,
            size_hint_y=None,
            spacing=0,
        )
        self.list_layout.bind(
            minimum_height=self.list_layout.setter('height')
        )
        scroll.add_widget(self.list_layout)
        root.add_widget(scroll)

        # ── Статус-строка ─────────────────────────────────────────────
        self.lbl_status = Label(
            text='',
            color=TEXT_DIM,
            font_size=dp(12),
            size_hint_y=None,
            height=dp(22),
            halign='left',
            padding_x=dp(6),
        )
        self.lbl_status.bind(size=lambda w, s: setattr(w, 'text_size', s))
        root.add_widget(self.lbl_status)

        # Загрузить список при старте
        self._refresh()

        return root

    # ── Поиск ─────────────────────────────────────────────────────────

    def _on_search_text(self, widget, text):
        """Поиск с небольшой задержкой — не дёргаем базу на каждую букву."""
        if self._search_evt:
            self._search_evt.cancel()
        self._search_evt = Clock.schedule_once(
            lambda dt: self._refresh(text), 0.25
        )

    # ── Обновить список ───────────────────────────────────────────────

    def _refresh(self, query=''):
        self.selected_row = None
        rows = self.db.search(query)

        self.list_layout.clear_widgets()
        for i, r in enumerate(rows):
            row_widget = Row(r, i, on_select=self._select_row)
            self.list_layout.add_widget(row_widget)

        count = len(rows)
        self.lbl_status.text = f'{count} слов' if count else 'ничего не найдено'

    # ── Выбор строки ──────────────────────────────────────────────────

    def _select_row(self, row_widget):
        # Снять выделение с предыдущей
        if self.selected_row:
            self.selected_row.set_selected(False)

        if self.selected_row is row_widget:
            # Повторный клик — снять выделение
            self.selected_row = None
        else:
            row_widget.set_selected(True)
            self.selected_row = row_widget

            # Показать слово в полях ввода для удобного редактирования
            self.inp_word.text = row_widget.lbl_word.text
            self.inp_tr.text   = row_widget.lbl_tr.text

    # ── Добавить слово ────────────────────────────────────────────────

    def _add_word(self, *a):
        word = self.inp_word.text.strip()
        tr   = self.inp_tr.text.strip()

        if not word or not tr:
            self.lbl_status.text = '⚠ Заполните оба поля'
            return

        self.db.add(word, tr)
        self.inp_word.text = ''
        self.inp_tr.text   = ''
        self._refresh(self.inp_search.text)

    # ── Удалить выбранное ─────────────────────────────────────────────

    def _delete_selected(self, *a):
        if not self.selected_row:
            self.lbl_status.text = '⚠ Сначала выберите строку'
            return

        self.db.delete(self.selected_row.row_id)
        self.selected_row = None
        self._refresh(self.inp_search.text)

    # ── Цвет фона виджета ─────────────────────────────────────────────

    @staticmethod
    def _set_bg(widget, color):
        with widget.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*color)
            rect = Rectangle(pos=widget.pos, size=widget.size)
        widget.bind(
            pos =lambda *a: setattr(rect, 'pos',  widget.pos),
            size=lambda *a: setattr(rect, 'size', widget.size),
        )


if __name__ == '__main__':
    DictApp().run()