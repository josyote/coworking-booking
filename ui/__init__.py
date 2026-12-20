"""Интерфейс приложения на Flet: общие элементы шапки и переключателя языка."""
from __future__ import annotations

import flet as ft


def language_buttons(state) -> ft.Row:
    """Кнопки переключения языка RU / EN."""
    return ft.Row(
        [
            ft.TextButton(content="RU", on_click=lambda e: state.set_lang("ru")),
            ft.TextButton(content="EN", on_click=lambda e: state.set_lang("en")),
        ],
        spacing=0,
    )


def build_header(state, welcome_text: str | None = None, show_logout: bool = False) -> ft.Control:
    """Строит верхнюю панель: название приложения, приветствие и язык."""
    right_controls: list[ft.Control] = []
    if welcome_text:
        right_controls.append(ft.Text(welcome_text, size=13, color=ft.Colors.GREY_600))
    right_controls.append(ft.Text(state.t("app.language") + ":", size=12, color=ft.Colors.GREY_600))
    right_controls.append(language_buttons(state))
    if show_logout:
        right_controls.append(ft.TextButton(content=state.t("profile.logout"), on_click=lambda e: state.logout()))

    return ft.Row(
        [
            ft.Column(
                [
                    ft.Text(state.t("app.title"), size=22, weight=ft.FontWeight.BOLD),
                    ft.Text(state.t("app.subtitle"), size=12, color=ft.Colors.GREY_600),
                ],
                spacing=0,
            ),
            ft.Row(right_controls, spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
