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
from kivy.core.window import Window         # окно приложения
from kivy.metrics import dp                 # dp (density-independent pixels) —
                                             # размеры в dp одинаковы на всех
                                             # экранах независимо от плотности
from kivy.clock import Clock                # таймер: запустить что-то через N секунд

from utils.database import DB   # наш модуль работы с базой данных


# -----------------------------------------------------------------------------
# Размер окна на ПК — имитируем экран телефона.
# На Android эта строка не имеет эффекта, там окно всегда на весь экран.
# -----------------------------------------------------------------------------
Window.size = (400, 700)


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
TEXT_MAIN = (0.90, 0.93, 0.97, 1)   # основной текст — светло-серый
TEXT_DIM  = (0.55, 0.62, 0.72, 1)   # приглушённый текст — для перевода
ACCENT    = (0.20, 0.60, 1.00, 1)   # акцентный цвет — синий (заголовки, курсор)
BTN_ADD   = (0.15, 0.55, 0.30, 1)   # кнопка «Добавить» — зелёная
BTN_DEL   = (0.60, 0.15, 0.15, 1)   # кнопка «Удалить» — красная
BTN_CLR   = (0.22, 0.26, 0.32, 1)   # кнопка «✕ очистить поиск» — серая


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
class DictApp(App):

    def build(self):
        # Открываем базу данных (создаётся автоматически если нет)
        self.db = DB()

        # Ссылка на строку которую сейчас выделил пользователь.
        # None — ничего не выделено.
        self.selected_row = None

        # Ссылка на отложенное событие поиска (используется в _on_search_text).
        # None — нет запланированного поиска.
        self._search_evt = None

        # ── КОРНЕВОЙ КОНТЕЙНЕР ────────────────────────────────────────────
        # BoxLayout(orientation='vertical') — складывает дочерние виджеты
        # сверху вниз, один под другим.
        # spacing — отступ между виджетами внутри
        # padding — отступ от краёв контейнера
        root = BoxLayout(orientation='vertical', spacing=dp(4), padding=dp(4))
        self._bg(root, BG)   # закрасить фон тёмным цветом

        # ── ПОЛЕ ВВОДА: СЛОВО ─────────────────────────────────────────────
        # TextInput — редактируемое поле.
        # multiline=False — только одна строка, Enter не создаёт новую строку.
        # size_hint_y=None + height= — фиксированная высота (иначе растянется).
        # hint_text — серый текст-подсказка когда поле пустое.
        self.inp_word = TextInput(
            hint_text='слово / фраза',
            multiline=False,
            font_size=dp(15),
            size_hint_y=None,
            height=dp(42),
            background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM,
            cursor_color=ACCENT,
            padding=[dp(8), dp(11)],
        )

        # ── ПОЛЕ ВВОДА: ПЕРЕВОД ───────────────────────────────────────────
        self.inp_tr = TextInput(
            hint_text='перевод',
            multiline=False,
            font_size=dp(15),
            size_hint_y=None,
            height=dp(42),
            background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM,
            cursor_color=ACCENT,
            padding=[dp(8), dp(11)],
        )

        # .next — свойство Kivy: куда переместить фокус при нажатии Tab.
        # Цепочка: [слово] -Tab-> [перевод] -Tab-> [поиск] (поиск назначим ниже)
        self.inp_word.next = self.inp_tr

        # ── КНОПКА «ДОБАВИТЬ» ─────────────────────────────────────────────
        # background_normal='' — убираем стандартную текстуру кнопки Kivy,
        # чтобы background_color работал как сплошной цвет.
        # on_release — событие: палец/мышь отпущены (не on_press, чтобы не
        # срабатывало при случайном касании).
        btn_add = Button(
            text='Добавить',
            size_hint_y=None,
            height=dp(38),
            font_size=dp(14),
            bold=True,
            background_normal='',
            background_color=BTN_ADD,
        )
        btn_add.bind(on_release=self._add_word)

        # Добавляем три виджета в корневой контейнер (сверху вниз)
        root.add_widget(self.inp_word)
        root.add_widget(self.inp_tr)
        root.add_widget(btn_add)

        # ── СТРОКА ПОИСКА ─────────────────────────────────────────────────
        # BoxLayout горизонтальный: [поле поиска] [✕] [Удалить]
        search_row = BoxLayout(
            size_hint_y=None,
            height=dp(40),
            spacing=dp(4),
        )

        self.inp_search = TextInput(
            hint_text='поиск...  (кириллица → перевод,  латиница → слово)',
            multiline=False,
            font_size=dp(13),
            background_color=(0.13, 0.16, 0.20, 1),
            foreground_color=TEXT_MAIN,
            hint_text_color=TEXT_DIM,
            cursor_color=ACCENT,
            padding=[dp(8), dp(10)],
        )
        # bind(text=...) — вызывать _on_search_text каждый раз когда текст меняется
        self.inp_search.bind(text=self._on_search_text)

        # Замыкаем цепочку Tab: перевод → поиск
        self.inp_tr.next = self.inp_search

        # Кнопка ✕ — очищает поле поиска.
        # lambda *a: ... — анонимная функция, *a поглощает аргументы события
        # которые нам не нужны. setattr(obj, 'prop', val) = obj.prop = val
        btn_clr = Button(
            text='✕',
            size_hint_x=None,   # фиксированная ширина (иначе растянется)
            width=dp(38),
            font_size=dp(16),
            background_normal='',
            background_color=BTN_CLR,
        )
        btn_clr.bind(on_release=lambda *a: setattr(self.inp_search, 'text', ''))

        # Кнопка «Удалить» — удаляет выделенную строку из базы
        btn_del = Button(
            text='Удалить',
            size_hint_x=None,
            width=dp(82),
            font_size=dp(13),
            bold=True,
            background_normal='',
            background_color=BTN_DEL,
        )
        btn_del.bind(on_release=self._delete_selected)

        search_row.add_widget(self.inp_search)
        search_row.add_widget(btn_clr)
        search_row.add_widget(btn_del)
        root.add_widget(search_row)

        # ── ЗАГОЛОВКИ ТАБЛИЦЫ ─────────────────────────────────────────────
        # Статичная строка с текстом «СЛОВО / ФРАЗА» и «ПЕРЕВОД».
        # Цикл for создаёт два лейбла с одинаковыми настройками.
        header = BoxLayout(size_hint_y=None, height=dp(28))
        self._bg(header, HEADER_BG)
        for title in ('СЛОВО / ФРАЗА', 'ПЕРЕВОД'):
            lbl = Label(
                text=title,
                color=ACCENT,
                font_size=dp(11),
                bold=True,
                halign='left',
                valign='middle',
                padding_x=dp(8),
            )
            lbl.bind(size=lambda w, s: setattr(w, 'text_size', s))
            header.add_widget(lbl)
        root.add_widget(header)

        # ── ПРОКРУЧИВАЕМЫЙ СПИСОК ─────────────────────────────────────────
        # ScrollView — контейнер с прокруткой. Сам по себе не раскладывает
        # виджеты — внутрь кладём GridLayout который этим занимается.
        #
        # GridLayout(cols=1) — сетка из одного столбца = вертикальный список.
        # size_hint_y=None — отключаем автовысоту.
        # minimum_height — GridLayout сам считает нужную высоту по содержимому,
        # bind(...setter('height')) — автоматически присваивает это значение
        # в height, что позволяет ScrollView понять сколько можно прокрутить.
        scroll = ScrollView(bar_width=dp(4))
        self.list_layout = GridLayout(cols=1, size_hint_y=None, spacing=0)
        self.list_layout.bind(minimum_height=self.list_layout.setter('height'))
        scroll.add_widget(self.list_layout)
        root.add_widget(scroll)   # scroll растянется на всё оставшееся место

        # ── СТАТУС-СТРОКА ─────────────────────────────────────────────────
        # Маленький лейбл внизу экрана: «15 записей» или «ничего не найдено».
        # Обновляется в методе _refresh().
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

        # Загрузить все слова из базы при старте приложения
        self._refresh()

        # build() должен вернуть корневой виджет — Kivy отобразит его
        return root

    # =========================================================================
    # МЕТОД _on_search_text — вызывается автоматически при каждом изменении
    # текста в поле поиска (даже при вводе одной буквы).
    #
    # Проблема: если запускать поиск на каждую букву — при быстром вводе
    # база будет опрашиваться 10+ раз в секунду.
    # Решение: «дебаунс» — откладываем поиск на 0.25 сек.
    # Если за это время пришла новая буква — отменяем предыдущий таймер
    # и ставим новый. Итого поиск запускается только когда пользователь
    # перестал печатать.
    # =========================================================================
    def _on_search_text(self, widget, text):
        if self._search_evt:
            self._search_evt.cancel()          # отменить предыдущий таймер
        self._search_evt = Clock.schedule_once(
            lambda dt: self._refresh(text),    # запустить через 0.25 сек
            0.25
        )

    # =========================================================================
    # МЕТОД _refresh — перерисовать список.
    # Вызывается: при старте, после добавления/удаления, при поиске.
    # query='' — пустой запрос означает «показать все».
    # =========================================================================
    def _refresh(self, query=''):
        self.selected_row = None              # сброс выделения

        rows = self.db.search(query)          # получить список из базы

        self.list_layout.clear_widgets()      # очистить список на экране

        # Создать виджет Row для каждой записи и добавить в список
        for i, r in enumerate(rows):
            self.list_layout.add_widget(
                Row(r, i, on_select=self._select_row)
            )

        n = len(rows)
        self.lbl_status.text = f'{n} записей' if n else 'ничего не найдено'

    # =========================================================================
    # МЕТОД _select_row — обработчик клика по строке.
    # Логика: клик по невыделенной строке — выделить её.
    #         клик по уже выделенной строке — снять выделение.
    # =========================================================================
    def _select_row(self, row):
        # Снять выделение с предыдущей строки (если была)
        if self.selected_row:
            self.selected_row.set_selected(False)

        if self.selected_row is row:
            # Кликнули повторно по той же строке — просто снимаем выделение
            self.selected_row = None
        else:
            # Новая строка — выделить и показать её текст в полях ввода
            row.set_selected(True)
            self.selected_row = row
            self.inp_word.text = row.lbl_word.text   # подставить слово
            self.inp_tr.text   = row.lbl_tr.text     # подставить перевод

    # =========================================================================
    # МЕТОД _add_word — добавить новое слово в базу.
    # Срабатывает при нажатии кнопки «Добавить».
    # *a — поглощает аргументы события (объект кнопки) которые нам не нужны.
    # =========================================================================
    def _add_word(self, *a):
        w = self.inp_word.text.strip()   # .strip() убирает пробелы по краям
        t = self.inp_tr.text.strip()

        if not w or not t:
            # Одно из полей пустое — показать предупреждение и не добавлять
            self.lbl_status.text = '⚠  заполните оба поля'
            return

        self.db.add(w, t)           # записать в базу
        self.inp_word.text = ''     # очистить поля
        self.inp_tr.text   = ''
        self.inp_word.focus = True  # вернуть фокус на первое поле — готовы
                                    # вводить следующее слово без лишних кликов
        self._refresh(self.inp_search.text)  # обновить список с текущим фильтром

    # =========================================================================
    # МЕТОД _delete_selected — удалить выделенную строку из базы.
    # Срабатывает при нажатии кнопки «Удалить».
    # =========================================================================
    def _delete_selected(self, *a):
        if not self.selected_row:
            # Ничего не выделено — нечего удалять
            self.lbl_status.text = '⚠  сначала выберите строку'
            return

        self.db.delete(self.selected_row.row_id)  # удалить из базы по id
        self.selected_row = None
        self.inp_word.text = ''    # очистить поля
        self.inp_tr.text   = ''
        self._refresh(self.inp_search.text)

    # =========================================================================
    # МЕТОД _bg — вспомогательный: закрасить фон виджета одним цветом.
    # @staticmethod — метод не использует self, можно вызывать без экземпляра.
    #
    # canvas.before — слой рисования Kivy который выводится ПОД содержимым.
    # Используем Rectangle (закрашенный прямоугольник) на весь размер виджета.
    # bind на pos и size нужен чтобы прямоугольник перерисовывался
    # при изменении позиции или размера виджета.
    # =========================================================================
    @staticmethod
    def _bg(widget, color):
        with widget.canvas.before:
            from kivy.graphics import Color, Rectangle
            Color(*color)
            r = Rectangle(pos=widget.pos, size=widget.size)
        widget.bind(pos=lambda *a: setattr(r, 'pos', widget.pos),
                    size=lambda *a: setattr(r, 'size', widget.size))


# =============================================================================
# Точка входа: запускаем только если файл запущен напрямую (не импортирован).
# DictApp().run() — создать экземпляр приложения и запустить главный цикл Kivy.
# =============================================================================
if __name__ == '__main__':
    DictApp().run()