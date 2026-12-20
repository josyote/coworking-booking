"""Экран входа и регистрации клиента."""
from __future__ import annotations

import flet as ft

from services.i18n import translate
from ui import build_header


def login_view(state, mode: str = "login") -> ft.Control:
    """Строит экран входа (mode='login') или регистрации (mode='register')."""
    page = state.page

    def t(key: str, **kwargs) -> str:
        return translate(state.lang, key, **kwargs)

    email_field = ft.TextField(label=t("login.email"), width=340)
    password_field = ft.TextField(
        label=t("login.password"), password=True, can_reveal_password=True, width=340
    )
    name_field = ft.TextField(label=t("register.name"), width=340, visible=(mode == "register"))
    error_text = ft.Text("", color=ft.Colors.RED_600, size=13)

    def submit(_event=None) -> None:
        if mode == "login":
            user = state.storage.authenticate(email_field.value, password_field.value)
            if user is None:
                error_text.value = t("error.login")
                page.update()
                return
            state.user = user
            if user.is_admin:
                state.show_admin()
            else:
                state.show_client()
            return

        try:
            user = state.storage.register_user(
                name_field.value, email_field.value, password_field.value
            )
        except ValueError as exc:
            error_text.value = t(str(exc))
            page.update()
            return
        state.user = user
        state.show_client()

    submit_button = ft.FilledButton(
        content=t("login.submit" if mode == "login" else "register.submit"),
        width=340,
        on_click=submit,
    )

    if mode == "login":
        switch_row = ft.Row(
            [
                ft.Text(t("login.no_account"), size=13, color=ft.Colors.GREY_600),
                ft.TextButton(content=t("login.create"), on_click=lambda e: state.show_login("register")),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=0,
        )
    else:
        switch_row = ft.Row(
            [ft.TextButton(content=t("register.back"), on_click=lambda e: state.show_login("login"))],
            alignment=ft.MainAxisAlignment.CENTER,
        )

    form_controls: list[ft.Control] = [
        ft.Text(t("login.title" if mode == "login" else "register.title"), size=24, weight=ft.FontWeight.BOLD),
        ft.Text(t("login.subtitle"), size=13, color=ft.Colors.GREY_600),
    ]
    if mode == "register":
        form_controls.append(name_field)
    form_controls.extend([email_field, password_field, submit_button, error_text, switch_row])

    if mode == "login":
        form_controls.append(
            ft.Text(t("login.admin_hint"), size=11, color=ft.Colors.GREY_600)
        )

    form_column = ft.Column(form_controls, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    card = ft.Container(
        width=420,
        padding=32,
        bgcolor=ft.Colors.WHITE,
        border_radius=16,
        border=ft.Border.all(1, ft.Colors.GREY_200),
        content=form_column,
    )

    return ft.Container(
        expand=True,
        padding=24,
        content=ft.Column(
            expand=True,
            controls=[
                build_header(state),
                ft.Column(
                    controls=[card],
                    expand=True,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
        ),
    )
