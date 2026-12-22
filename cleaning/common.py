"""Shared helpers: file locations, the change log, and name keys."""
from __future__ import annotations

import csv
import functools
import re
import subprocess
import unicodedata
from pathlib import Path


class ChangeLog:
    """Every edited field, so that any correction can be traced and undone."""

    def __init__(self):
        self.rows = []

    def add(self, table, row_id, competition_id, field, old, new, reason):
        self.rows.append(dict(change_id=len(self.rows) + 1, table=table, row_id=row_id, competition_id=competition_id,
                              field=field, old_value=old, new_value=new, reason=reason))

    def set(self, row, field, value, reason, table="bouts", key="bout_id"):
        value = "" if value is None else str(value)
        if str(row[field]) != value:
            self.add(table, row[key], row["competition_id"], field, row[field], value, reason)
            row[field] = value


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns or list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def sheet_text(pdf: Path, cache: Path) -> str:
    """Text of a result book with its column layout kept."""
    out = cache / (pdf.stem + ".txt")
    if not out.exists():
        cache.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdftotext", "-layout", str(pdf), str(out)], check=True)
    return out.read_text(encoding="utf-8", errors="replace")


def ascii_upper(text: str) -> str:
    text = (text or "").translate(str.maketrans({"Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "ı": "i", "Ø": "O", "ø": "o"}))
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()


@functools.lru_cache(maxsize=None)
def name_key(name: str) -> str:
    """Order-free key: 'HOODA Minakshi' and 'Minakshi Hooda' give the same one."""
    tokens = re.sub(r"[^A-Z ]", " ", ascii_upper(name).replace("'", "").replace("`", "")).split()
    half = len(tokens) // 2
    if half and tokens[:half] == tokens[half:]:  # "SACHIN Sachin", "POOJA RANI Pooja Rani": name printed twice
        tokens = tokens[:half]
    return " ".join(sorted(tokens))


def weight_number(weight_class: str) -> float | None:
    """'80kg' -> 80, '80+kg' -> 85 (somewhere above the limit), '' -> None."""
    m = re.match(r"^(\d+(?:\.\d+)?)(\+?)kg$", weight_class or "")
    return float(m.group(1)) + (5 if m.group(2) else 0) if m else None
