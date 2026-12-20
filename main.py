"""Точка входа приложения Coworking Booking (Flet 1.0+).

Запуск из PyCharm или терминала:
    python main.py

Запуск в веб-режиме (например, в Docker):
    COWORKING_WEB=1 python main.py
"""
from __future__ import annotations

import os

import flet as ft

from coworking_core.storage import StorageManager
from services.i18n import format_date, format_price, translate


class AppState:
    """Состояние сессии: страница, хранилище, язык и текущий пользователь."""

    def __init__(self, page: ft.Page, storage: StorageManager) -> None:
        self.page = page
        self.storage = storage
        self.lang = "ru"
        self.user = None
        self.login_mode = "login"
        self.client_tab = 0
        self.admin_tab = 0
        self.selected_workspace_id: str | None = None
        self.admin_edit_id: str | None = None
        self.flash: str | None = None

    def t(self, key: str, **kwargs) -> str:
        """Переводит строку на текущий язык."""
        return translate(self.lang, key, **kwargs)

    def fmt_price(self, amount: float) -> str:
        """Форматирует цену в BYN."""
        return format_price(amount, self.lang)

    def fmt_date(self, value) -> str:
        """Форматирует дату."""
        return format_date(value, self.lang)

    def set_lang(self, lang: str) -> None:
        """Меняет язык интерфейса и перестраивает текущий экран."""
        self.lang = lang
        self.rebuild()

    def rebuild(self) -> None:
        """Перестраивает текущий экран (после смены языка)."""
        if self.user is None:
            self.show_login(self.login_mode)
        elif self.user.is_admin:
            self.show_admin(self.admin_tab)
        else:
            self.show_client(self.client_tab)

    def show_login(self, mode: str | None = None) -> None:
        """Показывает экран входа или регистрации."""
        if mode is not None:
            self.login_mode = mode
        self.user = None
        from ui.login_view import login_view

        self.page.clean()
        self.page.add(login_view(self, self.login_mode))
        self.page.update()

    def show_client(self, tab_index: int = 0) -> None:
        """Показывает интерфейс клиента."""
        self.client_tab = tab_index
        from ui.client_view import client_view

        self.page.clean()
        self.page.add(client_view(self, tab_index))
        self.page.update()

    def show_admin(self, tab_index: int = 0) -> None:
        """Показывает интерфейс администратора."""
        self.admin_tab = tab_index
        from ui.admin_view import admin_view

        self.page.clean()
        self.page.add(admin_view(self, tab_index))
        self.page.update()

    def logout(self) -> None:
        """Выходит из аккаунта."""
        self.user = None
        self.selected_workspace_id = None
        self.admin_edit_id = None
        self.show_login("login")


def main(page: ft.Page) -> None:
    """Инициализирует страницу Flet и показывает экран входа."""
    page.title = "Coworking Booking"
    page.bgcolor = ft.Colors.GREY_50
    page.padding = 0
    page.theme_mode = ft.ThemeMode.LIGHT
    page.window.width = 1180
    page.window.height = 820
    page.window.min_width = 900
    page.window.min_height = 640

    storage = StorageManager()
    state = AppState(page, storage)
    state.show_login()


if __name__ == "__main__":
    if os.getenv("COWORKING_WEB") == "1":
        ft.run(
            main,
            view=ft.AppView.WEB_BROWSER,
            host=os.getenv("COWORKING_HOST", "127.0.0.1"),
            port=int(os.getenv("COWORKING_PORT", "8550")),
        )
    else:
        ft.run(main)
