"""Валидация пользовательского ввода с помощью регулярных выражений."""
from __future__ import annotations

import re
from datetime import date, datetime, time

NAME_RE = re.compile(r"^[A-Za-zА-Яа-яЁё][A-Za-zА-Яа-яЁё\s'-]{0,49}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PASSWORD_RE = re.compile(r"^(?=.*[A-Za-zА-Яа-яЁё])(?=.*\d).{6,}$")
DATE_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def validate_name(value: str) -> tuple[bool, str]:
    """Проверяет имя пользователя.

    Returns:
        Кортеж (успех, код ошибки).
    """
    if not NAME_RE.match((value or "").strip()):
        return False, "error.name"
    return True, ""


def validate_email(value: str) -> tuple[bool, str]:
    """Проверяет email пользователя."""
    if not EMAIL_RE.match((value or "").strip()):
        return False, "error.email"
    return True, ""


def validate_password(value: str) -> tuple[bool, str]:
    """Проверяет пароль: не менее 6 символов, буква и цифра."""
    if not PASSWORD_RE.match(value or ""):
        return False, "error.password"
    return True, ""


def parse_date(value: str) -> date | None:
    """Разбирает дату в формате ДД.ММ.ГГГГ. Возвращает None при ошибке."""
    text = (value or "").strip()
    if not DATE_RE.match(text):
        return None
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        return None


def parse_time(value: str) -> time | None:
    """Разбирает время в формате ЧЧ:ММ. Возвращает None при ошибке."""
    text = (value or "").strip()
    if not TIME_RE.match(text):
        return None
    hours, minutes = map(int, text.split(":"))
    return time(hours, minutes)


def parse_duration(value: str) -> float | None:
    """Разбирает длительность в часах (допускается запятая)."""
    try:
        hours = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None
    if hours <= 0 or hours > 12:
        return None
    return hours
