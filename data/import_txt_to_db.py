#!/usr/bin/env python3
"""Импорт слов и заметок из txt в words.db.

Формат words.txt:
    hello | привет
    take off | взлетать

Формат notes.txt:
    Past Simple
    Used for finished actions in the past.
    Example: I worked yesterday.
    ---
    Articles
    a/an - for something non-specific
    the  - for something specific
    
Запустить так:
    python3 data/import_txt_to_db.py

Полная перезагрузка базы происходит только если запустить:
    python3 data/import_txt_to_db.py --replace
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path


DEFAULT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = DEFAULT_ROOT / "words.db"
DEFAULT_WORDS = Path(__file__).resolve().parent / "words.txt"
DEFAULT_NOTES = Path(__file__).resolve().parent / "notes.txt"


def ensure_schema(db_path: Path) -> None:
    """Создать таблицы и индексы, чтобы txt можно было импортировать в любую БД."""
    con = sqlite3.connect(db_path)
    try:
        # Создать таблицы если нет
        con.execute("""
            CREATE TABLE IF NOT EXISTS words (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                word      TEXT NOT NULL,
                translate TEXT NOT NULL
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT NOT NULL,
                body       TEXT NOT NULL DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # Удалить дубли в words — оставить запись с минимальным id
        con.execute("""
            DELETE FROM words
            WHERE id NOT IN (
                SELECT MIN(id) FROM words GROUP BY word, translate
            )
        """)

        # Удалить дубли в notes — оставить запись с минимальным id
        con.execute("""
            DELETE FROM notes
            WHERE id NOT IN (
                SELECT MIN(id) FROM notes GROUP BY title
            )
        """)

        con.commit()

        # Теперь можно безопасно создать уникальные индексы
        con.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_words_unique ON words(word, translate)"
        )
        con.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_notes_title ON notes(title)"
        )
        con.commit()
    finally:
        con.close()


def parse_words(path: Path) -> list[tuple[str, str]]:
    """Прочитать words.txt и превратить его в пары (word, translate)."""
    rows: list[tuple[str, str]] = []
    if not path.exists():
        return rows

    for lineno, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if "|" in line:
            word, translate = line.split("|", 1)
        elif ";" in line:
            word, translate = line.split(";", 1)
        else:
            raise ValueError(f"{path.name}:{lineno} — нет разделителя '|' или ';'")

        word = word.strip()
        translate = translate.strip()
        if not word or not translate:
            raise ValueError(f"{path.name}:{lineno} — пустое слово или перевод")

        rows.append((word, translate))
    return rows


def parse_notes(path: Path) -> list[tuple[str, str]]:
    """Прочитать notes.txt и собрать блоки заметок в пары (title, body)."""
    rows: list[tuple[str, str]] = []
    if not path.exists():
        return rows

    text = path.read_text(encoding="utf-8")

    # Поддерживаем разделитель --- в любом окружении (с пробелами, без пустых строк)
    import re
    chunks = re.split(r'\n\s*---\s*\n', text)

    for index, chunk in enumerate(chunks, start=1):
        lines = [line.rstrip() for line in chunk.splitlines()]
        lines = [line for line in lines if line.strip()]
        if not lines:
            continue

        title = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        if not title:
            raise ValueError(f"{path.name}: блок {index} — пустой заголовок")

        rows.append((title, body))

    return rows


def import_words(db_path: Path, words: list[tuple[str, str]], replace: bool) -> int:
    """Импортировать слова в БД; в обычном режиме добавлять только новые."""
    if not words:
        return 0

    con = sqlite3.connect(db_path)
    try:
        if replace:
            con.execute("DELETE FROM words")
            con.executemany(
                "INSERT INTO words (word, translate) VALUES (?, ?)",
                words,
            )
        else:
            # INSERT OR IGNORE — пропускает если такая пара уже есть
            con.executemany(
                "INSERT OR IGNORE INTO words (word, translate) VALUES (?, ?)",
                words,
            )
        con.commit()
        # Посчитать сколько реально добавилось
        return con.execute("SELECT changes()").fetchone()[0]
    finally:
        con.close()

def import_notes(db_path: Path, notes: list[tuple[str, str]], replace: bool) -> int:
    """Импортировать заметки; в обычном режиме не дублировать заголовки."""
    if not notes:
        return 0

    con = sqlite3.connect(db_path)
    try:
        if replace:
            con.execute("DELETE FROM notes")
            con.executemany(
                "INSERT INTO notes (title, body) VALUES (?, ?)",
                notes,
            )
        else:
            for title, body in notes:
                # Проверяем по title — если есть, обновляем body
                # если нет — добавляем
                existing = con.execute(
                    "SELECT id FROM notes WHERE title = ?",
                    (title,)
                ).fetchone()
                if existing:
                    # Уже есть — пропускаем
                    continue
                con.execute(
                    "INSERT INTO notes (title, body) VALUES (?, ?)",
                    (title, body)
                )
        con.commit()
        return con.execute("SELECT changes()").fetchone()[0]
    finally:
        con.close()


def build_parser() -> argparse.ArgumentParser:
    """Описать аргументы командной строки для запуска скрипта импорта."""
    parser = argparse.ArgumentParser(description="Импорт words.txt и notes.txt в words.db")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Путь к words.db")
    parser.add_argument("--words", type=Path, default=DEFAULT_WORDS, help="Путь к words.txt")
    parser.add_argument("--notes", type=Path, default=DEFAULT_NOTES, help="Путь к notes.txt")
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Очистить таблицы words/notes перед импортом",
    )
    return parser


def main() -> int:
    """Точка входа: прочитать txt, подготовить схему и записать данные в words.db."""
    args = build_parser().parse_args()

    args.db.parent.mkdir(parents=True, exist_ok=True)
    ensure_schema(args.db)

    words = parse_words(args.words)
    notes = parse_notes(args.notes)

    # Отладка — посмотреть что реально парсится
    print("=== NOTES ===")
    for i, (title, body) in enumerate(notes):
        print(f"[{i}] title={repr(title)}")
        print(f"[{i}] body={repr(body)}")
        print()

    imported_words = import_words(args.db, words, replace=args.replace)
    imported_notes = import_notes(args.db, notes, replace=args.replace)

    skipped_words = len(words) - imported_words
    skipped_notes = len(notes) - imported_notes

    print(f"DB: {args.db}")
    print(f"Words:  найдено {len(words)}, добавлено {imported_words}, пропущено дублей {skipped_words}")
    print(f"Notes:  найдено {len(notes)}, добавлено {imported_notes}, пропущено дублей {skipped_notes}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
