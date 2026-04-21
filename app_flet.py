"""Flet-версия приложения English Words.

Пока это первый этап миграции с Kivy:
- экран слов и заметок уже работают с текущей SQLite-базой;
- вкладка "База" умеет импортировать .db и выгружать копию через FilePicker;
- текущий main.py на Kivy не трогаем, чтобы было с чем сравнивать.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, cast

import flet as ft

from database import DB


BG = "#10151c"
SURFACE = "#171d26"
SURFACE_ALT = "#1c2430"
SURFACE_ACTIVE = "#244e8f"
TEXT = "#e6edf5"
TEXT_DIM = "#93a1b3"
ACCENT = "#3b82f6"
SUCCESS = "#2e9f5d"
ERROR = "#c24141"


class EnglishWordsFletApp:
    """Новый интерфейс приложения на Flet поверх существующего слоя БД."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.db = DB()

        self.selected_word_id: int | None = None
        self.current_note_id: int | None = None

        self.word_input: ft.TextField | None = None
        self.translate_input: ft.TextField | None = None
        self.word_search_input: ft.TextField | None = None
        self.words_list: ft.ListView | None = None
        self.words_status: ft.Text | None = None

        self.note_title_input: ft.TextField | None = None
        self.note_body_input: ft.TextField | None = None
        self.note_search_input: ft.TextField | None = None
        self.notes_list: ft.ListView | None = None
        self.notes_status: ft.Text | None = None

        self.db_file_info: ft.Text | None = None
        self.db_status: ft.Text | None = None
        self.file_picker = ft.FilePicker()
        self.share = ft.Share()
        self.main_stack: ft.Stack | None = None
        self.current_tab_index = 0
        self.views: list[ft.Container] = []

    def build(self) -> None:
        """Собрать страницу Flet и первично заполнить данными из SQLite."""
        self.page.title = "English Words"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.bgcolor = BG
        self.page.padding = 0
        self.page.spacing = 0

        if self.page.platform and self.page.platform.is_desktop():
            self.page.window.width = 430
            self.page.window.height = 820

        self.views = [
            ft.Container(expand=True, visible=True, content=self._build_words_tab()),
            ft.Container(expand=True, visible=False, content=self._build_notes_tab()),
            ft.Container(expand=True, visible=False, content=self._build_database_tab()),
        ]
        self.main_stack = ft.Stack(expand=True, controls=cast(list[ft.Control], self.views))

        self.page.navigation_bar = ft.NavigationBar(
            selected_index=self.current_tab_index,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.MENU_BOOK_OUTLINED, selected_icon=ft.Icons.MENU_BOOK, label="Слова"),
                ft.NavigationBarDestination(icon=ft.Icons.EDIT_NOTE_OUTLINED, selected_icon=ft.Icons.EDIT_NOTE, label="Заметки"),
                ft.NavigationBarDestination(icon=ft.Icons.STORAGE_OUTLINED, selected_icon=ft.Icons.STORAGE, label="База"),
            ],
            on_change=self.change_tab,
            bgcolor=SURFACE,
            indicator_color=SURFACE_ACTIVE,
        )

        self.page.add(ft.SafeArea(expand=True, content=self.main_stack))
        self.refresh_words()
        self.refresh_notes()
        self.refresh_database_info()

    def change_tab(self, e: ft.ControlEvent) -> None:
        """Переключить содержимое страницы по нажатию на нижнюю навигацию."""
        self.current_tab_index = e.control.selected_index
        for index, view in enumerate(self.views):
            view.visible = index == self.current_tab_index
        self.page.update()

    def _build_words_tab(self) -> ft.Control:
        """Собрать вкладку слов."""
        word_input = ft.TextField(
            label="Слово / фраза",
            border_radius=12,
            filled=True,
            autofocus=True,
        )
        translate_input = ft.TextField(
            label="Перевод",
            border_radius=12,
            filled=True,
        )
        word_search_input = ft.TextField(
            label="Поиск",
            hint_text="текст",
            border_radius=12,
            filled=True,
            on_change=lambda _: self.refresh_words(),
        )
        words_list = ft.ListView(expand=True, spacing=6, padding=0)
        words_status = ft.Text(color=TEXT_DIM, size=12)

        self.word_input = word_input
        self.translate_input = translate_input
        self.word_search_input = word_search_input
        self.words_list = words_list
        self.words_status = words_status

        search_controls = cast(
            list[ft.Control],
            [
                ft.Container(expand=True, content=word_search_input),
                ft.IconButton(
                    icon=ft.Icons.CLEAR,
                    tooltip="Очистить поиск",
                    on_click=self.clear_word_search,
                    visual_density=ft.VisualDensity.COMPACT,
                ),
                ft.FilledButton(
                    "Удалить",
                    on_click=self.delete_word,
                    style=ft.ButtonStyle(padding=8),
                ),
            ],
        )

        word_controls = cast(
            list[ft.Control],
            [
                word_input,
                translate_input,
                ft.FilledButton(
                    "Добавить",
                    on_click=self.add_word,
                    style=ft.ButtonStyle(padding=10),
                ),
                ft.Row(spacing=6, controls=search_controls),
                ft.Container(
                    expand=True,
                    border_radius=16,
                    bgcolor=SURFACE,
                    padding=8,
                    content=words_list,
                ),
                words_status,
            ],
        )

        return ft.Container(
            expand=True,
            padding=12,
            content=ft.Column(
                expand=True,
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=word_controls,
            ),
        )

    def _build_notes_tab(self) -> ft.Control:
        """Собрать вкладку заметок."""
        note_title_input = ft.TextField(
            label="Заголовок",
            border_radius=12,
            filled=True,
        )
        note_body_input = ft.TextField(
            label="Текст заметки",
            multiline=True,
            min_lines=7,
            max_lines=12,
            border_radius=12,
            filled=True,
        )
        note_search_input = ft.TextField(
            label="Поиск по заголовку",
            border_radius=12,
            filled=True,
            on_change=lambda _: self.refresh_notes(),
        )
        notes_list = ft.ListView(expand=True, spacing=6, padding=0)
        notes_status = ft.Text(color=TEXT_DIM, size=12)

        self.note_title_input = note_title_input
        self.note_body_input = note_body_input
        self.note_search_input = note_search_input
        self.notes_list = notes_list
        self.notes_status = notes_status

        note_action_controls: list[ft.Control] = [
            ft.Container(
                expand=True,
                content=ft.FilledButton(
                    "Сохранить",
                    on_click=self.save_note,
                    expand=True,
                    style=ft.ButtonStyle(padding=8),
                ),
            ),
            ft.Container(
                expand=True,
                content=ft.OutlinedButton(
                    "Новая",
                    on_click=self.new_note,
                    expand=True,
                    style=ft.ButtonStyle(padding=8),
                ),
            ),
            ft.Container(
                expand=True,
                content=ft.OutlinedButton(
                    "Удалить",
                    on_click=self.delete_note,
                    expand=True,
                    style=ft.ButtonStyle(padding=8),
                ),
            ),
        ]

        note_search_controls = cast(
            list[ft.Control],
            [
                ft.Container(expand=True, content=note_search_input),
                ft.IconButton(
                    icon=ft.Icons.CLEAR,
                    tooltip="Очистить поиск",
                    on_click=self.clear_note_search,
                    visual_density=ft.VisualDensity.COMPACT,
                ),
            ],
        )

        note_controls = cast(
            list[ft.Control],
            [
                note_title_input,
                note_body_input,
                ft.Row(spacing=6, controls=note_action_controls),
                ft.Row(spacing=6, controls=note_search_controls),
                ft.Container(
                    expand=True,
                    border_radius=16,
                    bgcolor=SURFACE,
                    padding=8,
                    content=notes_list,
                ),
                notes_status,
            ],
        )

        return ft.Container(
            expand=True,
            padding=12,
            content=ft.Column(
                expand=True,
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=note_controls,
            ),
        )

    def _build_database_tab(self) -> ft.Control:
        """Собрать вкладку обслуживания базы данных."""
        db_file_info = ft.Text(color=TEXT, selectable=True)
        db_status = ft.Text(color=TEXT_DIM, size=12)
        self.db_file_info = db_file_info
        self.db_status = db_status

        database_controls = cast(
            list[ft.Control],
            [
                ft.Text("Файл базы данных", size=22, weight=ft.FontWeight.BOLD),
                ft.Text(
                    "Приложение всегда работает с локальной words.db. "
                    "Старую базу можно импортировать, а текущую выгружать наружу.",
                    color=TEXT_DIM,
                ),
                ft.Container(
                    bgcolor=SURFACE,
                    border_radius=16,
                    padding=12,
                    content=db_file_info,
                ),
                ft.FilledTonalButton(
                    "Выбрать файл БД",
                    icon=ft.Icons.FILE_OPEN,
                    on_click=self.pick_database,
                ),
                ft.FilledButton(
                    "Выгрузить / Поделиться",
                    icon=ft.Icons.SAVE_ALT,
                    on_click=self.export_database,
                ),
                db_status,
            ],
        )

        return ft.Container(
            expand=True,
            padding=12,
            content=ft.Column(
                expand=True,
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=database_controls,
            ),
        )

    def refresh_words(self) -> None:
        """Перечитать слова из БД и заново собрать список."""
        assert self.word_search_input is not None
        assert self.words_list is not None
        assert self.words_status is not None
        query = (self.word_search_input.value or "").strip()
        rows = self.db.search(query)

        items: list[ft.Control] = []
        for row in rows:
            selected = row["id"] == self.selected_word_id
            items.append(
                ft.Container(
                    bgcolor=SURFACE_ACTIVE if selected else SURFACE_ALT,
                    border_radius=12,
                    padding=10,
                    ink=True,
                    on_click=lambda e, row_id=row["id"]: self.select_word(row_id),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(row["word"], color=TEXT, expand=1),
                            ft.Text(row["translate"], color=TEXT_DIM, expand=1),
                        ],
                    ),
                )
            )

        self.words_list.controls = items
        count = len(rows)
        if count == 0:
            self.words_status.value = "Ничего не найдено"
        elif count >= self.db.LIST_LIMIT:
            self.words_status.value = f"Показаны первые {count} записей"
        else:
            self.words_status.value = f"{count} записей"
        self.page.update()

    def refresh_notes(self) -> None:
        """Перечитать заметки из БД и заново собрать список."""
        assert self.note_search_input is not None
        assert self.notes_list is not None
        assert self.notes_status is not None
        query = (self.note_search_input.value or "").strip()
        notes = self.db.notes_search(query)

        items: list[ft.Control] = []
        for note in notes:
            selected = note["id"] == self.current_note_id
            items.append(
                ft.Container(
                    bgcolor=SURFACE_ACTIVE if selected else SURFACE_ALT,
                    border_radius=12,
                    padding=10,
                    ink=True,
                    on_click=lambda e, note_data=note: self.open_note(note_data),
                    content=ft.Column(
                        spacing=4,
                        controls=[
                            ft.Text(note["title"], color=TEXT, weight=ft.FontWeight.W_600),
                            ft.Text(
                                note["body"][:120] if note["body"] else "",
                                color=TEXT_DIM,
                                size=12,
                            ),
                        ],
                    ),
                )
            )

        self.notes_list.controls = items
        count = len(notes)
        if count == 0:
            self.notes_status.value = "Заметок нет"
        elif count >= self.db.LIST_LIMIT:
            self.notes_status.value = f"Показаны первые {count} заметок"
        else:
            self.notes_status.value = f"{count} заметок"
        self.page.update()

    def refresh_database_info(self) -> None:
        """Обновить текст во вкладке с БД."""
        assert self.db_file_info is not None
        original = self.db.get_original_filename() or "файл из хранилища пока не выбирался"
        self.db_file_info.value = (
            f"Локальная база:\n{self.db.local_path}\n\n"
            f"Последний внешний файл:\n{original}"
        )
        self.page.update()

    def set_words_status(self, text: str, color: str = TEXT_DIM) -> None:
        assert self.words_status is not None
        self.words_status.value = text
        self.words_status.color = color
        self.page.update()

    def set_notes_status(self, text: str, color: str = TEXT_DIM) -> None:
        assert self.notes_status is not None
        self.notes_status.value = text
        self.notes_status.color = color
        self.page.update()

    def set_db_status(self, text: str, color: str = TEXT_DIM) -> None:
        assert self.db_status is not None
        self.db_status.value = text
        self.db_status.color = color
        self.page.update()

    def select_word(self, row_id: int) -> None:
        """Выделить слово для удаления."""
        self.selected_word_id = None if self.selected_word_id == row_id else row_id
        self.refresh_words()

    def add_word(self, e: ft.ControlEvent) -> None:
        """Добавить новое слово из полей ввода."""
        assert self.word_input is not None
        assert self.translate_input is not None
        word = (self.word_input.value or "").strip()
        translate = (self.translate_input.value or "").strip()
        if not word or not translate:
            self.set_words_status("Заполни оба поля", ERROR)
            return

        self.db.add(word, translate)
        self.word_input.value = ""
        self.translate_input.value = ""
        self.selected_word_id = None
        self.refresh_words()
        self.set_words_status("Слово добавлено", SUCCESS)

    def delete_word(self, e: ft.ControlEvent) -> None:
        """Удалить выбранное слово."""
        if self.selected_word_id is None:
            self.set_words_status("Сначала выбери строку", ERROR)
            return

        self.db.delete(self.selected_word_id)
        self.selected_word_id = None
        self.refresh_words()
        self.set_words_status("Слово удалено", SUCCESS)

    def clear_word_search(self, e: ft.ControlEvent) -> None:
        """Очистить строку поиска по словам."""
        assert self.word_search_input is not None
        self.word_search_input.value = ""
        self.refresh_words()

    def open_note(self, note: dict[str, Any]) -> None:
        """Открыть заметку в редакторе."""
        assert self.note_title_input is not None
        assert self.note_body_input is not None
        self.current_note_id = note["id"]
        self.note_title_input.value = note["title"]
        self.note_body_input.value = note["body"]
        self.refresh_notes()
        self.set_notes_status(f"Редактируется: {note['title']}")

    def new_note(self, e: ft.ControlEvent) -> None:
        """Очистить форму заметки."""
        assert self.note_title_input is not None
        assert self.note_body_input is not None
        self.current_note_id = None
        self.note_title_input.value = ""
        self.note_body_input.value = ""
        self.refresh_notes()
        self.set_notes_status("Новая заметка")

    def save_note(self, e: ft.ControlEvent) -> None:
        """Создать или обновить заметку."""
        assert self.note_title_input is not None
        assert self.note_body_input is not None
        title = (self.note_title_input.value or "").strip()
        body = (self.note_body_input.value or "").strip()
        if not title:
            self.set_notes_status("Заголовок не может быть пустым", ERROR)
            return

        if self.current_note_id is None:
            self.current_note_id = self.db.note_add(title, body)
            self.set_notes_status(f"Создана: {title}", SUCCESS)
        else:
            self.db.note_save(self.current_note_id, title, body)
            self.set_notes_status(f"Сохранено: {title}", SUCCESS)

        self.refresh_notes()

    def delete_note(self, e: ft.ControlEvent) -> None:
        """Удалить открытую заметку."""
        assert self.note_title_input is not None
        assert self.note_body_input is not None
        if self.current_note_id is None:
            self.set_notes_status("Сначала открой заметку из списка", ERROR)
            return

        self.db.note_delete(self.current_note_id)
        self.current_note_id = None
        self.note_title_input.value = ""
        self.note_body_input.value = ""
        self.refresh_notes()
        self.set_notes_status("Заметка удалена", SUCCESS)

    def clear_note_search(self, e: ft.ControlEvent) -> None:
        """Очистить поиск по заметкам."""
        assert self.note_search_input is not None
        self.note_search_input.value = ""
        self.refresh_notes()

    async def pick_database(self, e: ft.ControlEvent) -> None:
        """Выбрать внешний .db и загрузить его во внутреннюю words.db."""
        files = await ft.FilePicker().pick_files(
            dialog_title="Выбери файл базы данных",
            allow_multiple=False,
            with_data=True,
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["db"],
        )

        if not files:
            self.set_db_status("Выбор файла отменен")
            return

        selected = files[0]
        loaded = False

        if selected.path:
            loaded = self.db.load_from_uri(selected.path)
        elif selected.bytes:
            temp_dir = Path(tempfile.gettempdir()) / "english-words"
            temp_dir.mkdir(parents=True, exist_ok=True)
            temp_path = temp_dir / selected.name
            temp_path.write_bytes(selected.bytes)
            loaded = self.db.load_from_uri(str(temp_path))
        else:
            self.db.last_error = "Flet не вернул ни путь, ни bytes выбранного файла"

        if not loaded:
            self.set_db_status(
                f"Ошибка загрузки: {self.db.last_error or 'неизвестная ошибка'}",
                ERROR,
            )
            return

        self.selected_word_id = None
        self.current_note_id = None
        self.refresh_words()
        self.refresh_notes()
        self.refresh_database_info()
        self.set_db_status("База загружена в локальную words.db", SUCCESS)

    async def export_database(self, e: ft.ControlEvent) -> None:
        """На телефоне открыть системное 'Поделиться', на ПК сохранить через FilePicker."""
        db_bytes = Path(self.db.local_path).read_bytes()
        default_name = self.db.get_original_filename() or "words.db"
        is_mobile = bool(self.page.platform and self.page.platform.is_mobile())

        if is_mobile:
            result = await self.share.share_files(
                [
                    ft.ShareFile.from_bytes(
                        db_bytes,
                        mime_type="application/octet-stream",
                        name=default_name,
                    )
                ],
                title="Поделиться базой данных",
                text="Выберите Яндекс Диск или другое приложение",
                subject="words.db",
            )
            self.set_db_status(
                f"Открыто меню 'Поделиться': {result.status}",
                SUCCESS if str(result.status).lower() != "unavailable" else ERROR,
            )
            return

        target = await ft.FilePicker().save_file(
            dialog_title="Куда сохранить базу",
            file_name=default_name,
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["db"],
            src_bytes=None,
        )

        if not target:
            self.set_db_status("Сохранение отменено")
            return

        if not is_mobile:
            Path(target).write_bytes(db_bytes)

        self.db.original_path = target
        self.db.original_kind = "file"
        self.db.original_name = Path(target).name
        self.refresh_database_info()
        self.set_db_status(f"База выгружена: {target}", SUCCESS)


def main(page: ft.Page) -> None:
    """Точка входа Flet-приложения."""
    app = EnglishWordsFletApp(page)
    app.build()


if __name__ == "__main__":
    ft.run(main)
