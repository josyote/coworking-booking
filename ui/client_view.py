"""Интерфейс клиента: каталог, мои бронирования и профиль."""
from __future__ import annotations

import flet as ft

from coworking_core.validators import parse_date, parse_duration, parse_time
from services.export_service import export_receipt_docx, export_ticket_pdf, open_file
from ui import build_header


def _workspace_details(workspace, t) -> str:
    """Формирует строку характеристик пространства."""
    if workspace.get_type() == "meeting_room":
        parts = [t("catalog.capacity", n=workspace.capacity)]
        if workspace.equipment:
            parts.append(f"{t('catalog.equipment')}: {workspace.equipment}")
        return " · ".join(parts)
    parts = [t("catalog.zone", zone=workspace.zone)]
    if workspace.has_monitor:
        parts.append(t("catalog.monitor"))
    return " · ".join(parts)


def _catalog_tab(state) -> ft.Control:
    """Вкладка каталога и формы бронирования."""
    page = state.page
    t = state.t
    user = state.user
    workspaces = state.storage.workspaces

    def select(workspace_id: str) -> None:
        state.selected_workspace_id = workspace_id
        state.show_client(0)

    cards: list[ft.Control] = []
    for workspace in workspaces:
        type_label = t(
            "catalog.meeting_room" if workspace.get_type() == "meeting_room" else "catalog.desk"
        )
        cards.append(
            ft.Container(
                width=300,
                padding=16,
                bgcolor=ft.Colors.WHITE,
                border_radius=12,
                border=ft.Border.all(1, ft.Colors.GREY_300),
                content=ft.Column(
                    [
                        ft.Text(workspace.name, size=16, weight=ft.FontWeight.BOLD),
                        ft.Text(type_label, size=13, color=ft.Colors.INDIGO_600),
                        ft.Text(
                            f"{t('catalog.price')}: {state.fmt_price(workspace.price_per_hour)}",
                            size=14,
                        ),
                        ft.Text(_workspace_details(workspace, t), size=12, color=ft.Colors.GREY_600),
                        ft.FilledButton(
                            content=t("catalog.select"),
                            on_click=lambda e, wid=workspace.id: select(wid),
                        ),
                    ],
                    spacing=6,
                ),
            )
        )

    selected_id = getattr(state, "selected_workspace_id", None)
    if selected_id not in {w.id for w in workspaces}:
        selected_id = None

    dropdown = ft.Dropdown(
        label=t("booking.workspace"),
        options=[ft.DropdownOption(key=w.id, text=w.name) for w in workspaces],
        width=420,
        value=selected_id,
    )
    date_field = ft.TextField(label=t("booking.date"), hint_text="01.01.2027", width=190)
    time_field = ft.TextField(label=t("booking.start"), hint_text="10:00", width=190)
    duration_field = ft.TextField(label=t("booking.duration"), hint_text="1.5", width=190)
    message = ft.Text("", size=13)

    def submit(_event=None) -> None:
        if not dropdown.value:
            message.value = t("error.workspace_not_found")
            message.color = ft.Colors.RED_600
            page.update()
            return

        booking_date = parse_date(date_field.value)
        if booking_date is None:
            message.value = t("error.date")
            message.color = ft.Colors.RED_600
            page.update()
            return

        start_time = parse_time(time_field.value)
        if start_time is None:
            message.value = t("error.time")
            message.color = ft.Colors.RED_600
            page.update()
            return

        duration = parse_duration(duration_field.value)
        if duration is None:
            message.value = t("error.duration")
            message.color = ft.Colors.RED_600
            page.update()
            return

        try:
            booking = state.storage.create_booking(
                user, dropdown.value, booking_date, start_time, duration
            )
        except ValueError as exc:
            message.value = t(str(exc))
            message.color = ft.Colors.RED_600
            page.update()
            return

        state.selected_workspace_id = dropdown.value
        state.flash = t("booking.success", price=state.fmt_price(booking.total_price))
        state.show_client(0)

    form = ft.Container(
        padding=20,
        bgcolor=ft.Colors.WHITE,
        border_radius=12,
        border=ft.Border.all(1, ft.Colors.GREY_300),
        content=ft.Column(
            [
                ft.Text(t("booking.form_title"), size=16, weight=ft.FontWeight.BOLD),
                dropdown,
                ft.Row([date_field, time_field, duration_field], spacing=12, wrap=True),
                ft.Text(t("booking.discount_hint"), size=12, color=ft.Colors.GREY_600),
                ft.Row(
                    [
                        ft.FilledButton(content=t("booking.submit"), on_click=submit),
                        message,
                    ],
                    spacing=16,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            ],
            spacing=12,
        ),
    )

    return ft.Column(
        [
            ft.Text(t("catalog.title"), size=20, weight=ft.FontWeight.BOLD),
            ft.Row(cards, wrap=True, spacing=16, run_spacing=16),
            form,
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )


def _my_bookings_tab(state) -> ft.Control:
    """Вкладка бронирований клиента с отменой и экспортом документов."""
    t = state.t
    user = state.user
    bookings = state.storage.get_user_bookings(user.id)

    if not bookings:
        return ft.Container(
            padding=20,
            content=ft.Text(t("my.empty"), size=15, color=ft.Colors.GREY_600),
        )

    def cancel(booking_id: str) -> None:
        try:
            state.storage.cancel_booking(booking_id, user)
            state.flash = t("my.cancelled_ok")
        except (ValueError, PermissionError) as exc:
            state.flash = t(str(exc))
        state.show_client(1)

    def word(booking) -> None:
        workspace = state.storage.get_workspace(booking.workspace_id)
        try:
            path = export_receipt_docx(booking, user, workspace, lang=state.lang)
            state.flash = t("file.saved", path=str(path))
        except Exception as exc:  # noqa: BLE001
            state.flash = t("error.unknown", message=str(exc))
        state.show_client(1)

    def pdf(booking) -> None:
        workspace = state.storage.get_workspace(booking.workspace_id)
        try:
            path = export_ticket_pdf(booking, user, workspace, lang=state.lang)
            state.flash = t("file.saved", path=str(path))
            try:
                open_file(path)
            except Exception:  # noqa: BLE001
                pass
        except Exception as exc:  # noqa: BLE001
            state.flash = t("error.unknown", message=str(exc))
        state.show_client(1)

    rows: list[ft.DataRow] = []
    for booking in bookings:
        workspace = state.storage.get_workspace(booking.workspace_id)
        actions: list[ft.Control] = [
            ft.TextButton(content=t("my.word"), on_click=lambda e, b=booking: word(b)),
            ft.TextButton(content=t("my.pdf"), on_click=lambda e, b=booking: pdf(b)),
        ]
        if booking.status == "active":
            actions.insert(
                0,
                ft.TextButton(content=t("my.cancel"), on_click=lambda e, bid=booking.id: cancel(bid)),
            )

        rows.append(
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(workspace.name if workspace else "—")),
                    ft.DataCell(ft.Text(state.fmt_date(booking.date))),
                    ft.DataCell(ft.Text(booking.start_time.strftime("%H:%M"))),
                    ft.DataCell(ft.Text(f"{booking.duration_hours:g}")),
                    ft.DataCell(ft.Text(state.fmt_price(booking.total_price))),
                    ft.DataCell(
                        ft.Text(
                            t("status.active" if booking.status == "active" else "status.cancelled"),
                            color=ft.Colors.GREEN_600 if booking.status == "active" else ft.Colors.GREY_600,
                        )
                    ),
                    ft.DataCell(ft.Row(actions, spacing=0, wrap=True)),
                ]
            )
        )

    table = ft.DataTable(
        columns=[
            ft.DataColumn(label=ft.Text(t("my.col.workspace"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("my.col.date"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("my.col.time"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("my.col.duration"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("my.col.price"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("my.col.status"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("my.col.actions"), weight=ft.FontWeight.BOLD)),
        ],
        rows=rows,
        border=ft.Border.all(1, ft.Colors.GREY_300),
        border_radius=8,
        heading_row_color=ft.Colors.GREY_100,
    )

    return ft.Column(
        [
            ft.Text(t("my.title"), size=20, weight=ft.FontWeight.BOLD),
            ft.Container(content=table, padding=8, bgcolor=ft.Colors.WHITE),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )


def _profile_tab(state) -> ft.Control:
    """Вкладка профиля: смена имени/пароля и выход."""
    page = state.page
    t = state.t
    user = state.user

    name_field = ft.TextField(label=t("profile.name"), value=user.name, width=340)
    email_field = ft.TextField(label=t("profile.email"), value=user.email, disabled=True, width=340)
    password_field = ft.TextField(
        label=t("profile.new_password"), password=True, can_reveal_password=True, width=340
    )
    message = ft.Text("", size=13)

    def save(_event=None) -> None:
        try:
            state.storage.update_user(user, name=name_field.value, password=password_field.value or None)
        except ValueError as exc:
            message.value = t(str(exc))
            message.color = ft.Colors.RED_600
            page.update()
            return
        state.flash = t("profile.saved")
        state.show_client(2)

    return ft.Column(
        [
            ft.Text(t("profile.title"), size=20, weight=ft.FontWeight.BOLD),
            ft.Container(
                width=520,
                padding=20,
                bgcolor=ft.Colors.WHITE,
                border_radius=12,
                border=ft.Border.all(1, ft.Colors.GREY_300),
                content=ft.Column(
                    [
                        name_field,
                        email_field,
                        password_field,
                        ft.Row(
                            [
                                ft.FilledButton(content=t("profile.save"), on_click=save),
                                message,
                            ],
                            spacing=16,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ],
                    spacing=12,
                ),
            ),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )


def client_view(state, tab_index: int = 0) -> ft.Control:
    """Строит главный экран клиента с тремя вкладками."""
    t = state.t
    flash = getattr(state, "flash", None)
    state.flash = None

    controls: list[ft.Control] = [
        build_header(state, t("client.welcome", name=state.user.name), show_logout=True),
    ]
    if flash:
        controls.append(ft.Text(flash, size=13, color=ft.Colors.GREEN_600))

    tabs = ft.Tabs(
        selected_index=tab_index,
        length=3,
        expand=True,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(
                    tabs=[
                        ft.Tab(label=t("tab.catalog")),
                        ft.Tab(label=t("tab.my_bookings")),
                        ft.Tab(label=t("tab.profile")),
                    ]
                ),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        _catalog_tab(state),
                        _my_bookings_tab(state),
                        _profile_tab(state),
                    ],
                ),
            ],
        ),
    )
    controls.append(tabs)

    return ft.Container(
        expand=True,
        padding=24,
        content=ft.Column(controls, expand=True, spacing=12),
    )
