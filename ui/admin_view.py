"""Интерфейс администратора: пространства, отчёты и системные функции."""
from __future__ import annotations

from pathlib import Path

import flet as ft

from coworking_core.models import WorkspaceFactory
from services.export_service import export_financial_report
from ui import build_header


def _read_log_tail(path: Path, limit: int = 200) -> str:
    """Читает последние строки журнала приложения."""
    if not path.exists():
        return ""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[-limit:])


def _spaces_tab(state) -> ft.Control:
    """Вкладка управления пространствами (CRUD)."""
    page = state.page
    t = state.t
    storage = state.storage

    edit_id = getattr(state, "admin_edit_id", None)
    edit_ws = storage.get_workspace(edit_id) if edit_id else None

    kind_dd = ft.Dropdown(
        label=t("admin.spaces.kind"),
        options=[
            ft.DropdownOption(key="meeting_room", text=t("catalog.meeting_room")),
            ft.DropdownOption(key="desk", text=t("catalog.desk")),
        ],
        width=200,
        value=edit_ws.get_type() if edit_ws else "meeting_room",
        disabled=edit_ws is not None,
    )
    name_field = ft.TextField(label=t("admin.spaces.name"), width=240, value=edit_ws.name if edit_ws else "")
    price_field = ft.TextField(
        label=t("admin.spaces.price"),
        width=140,
        value=f"{edit_ws.price_per_hour:g}" if edit_ws else "",
    )
    capacity_field = ft.TextField(
        label=t("admin.spaces.capacity"),
        width=180,
        value=str(edit_ws.capacity) if edit_ws and edit_ws.get_type() == "meeting_room" else "",
    )
    equipment_field = ft.TextField(
        label=t("catalog.equipment"),
        width=260,
        value=edit_ws.equipment if edit_ws and edit_ws.get_type() == "meeting_room" else "",
    )
    zone_field = ft.TextField(
        label=t("admin.spaces.zone"),
        width=140,
        value=edit_ws.zone if edit_ws and edit_ws.get_type() == "desk" else "A",
    )
    monitor_switch = ft.Switch(
        label=t("catalog.monitor"),
        value=bool(edit_ws.has_monitor) if edit_ws and edit_ws.get_type() == "desk" else False,
    )
    message = ft.Text("", size=13)

    def apply_visibility() -> None:
        is_room = kind_dd.value == "meeting_room"
        capacity_field.visible = is_room
        equipment_field.visible = is_room
        zone_field.visible = not is_room
        monitor_switch.visible = not is_room

    apply_visibility()
    kind_dd.on_change = lambda e: (apply_visibility(), page.update())

    def reset_form(_event=None) -> None:
        state.admin_edit_id = None
        state.show_admin(0)

    def save(_event=None) -> None:
        name = (name_field.value or "").strip()
        if not name:
            message.value = t("error.name")
            message.color = ft.Colors.RED_600
            page.update()
            return
        try:
            price = float(str(price_field.value).replace(",", "."))
            if price <= 0:
                raise ValueError
        except ValueError:
            message.value = t("admin.spaces.price")
            message.color = ft.Colors.RED_600
            page.update()
            return

        try:
            if edit_ws is not None:
                fields = {"name": name, "price_per_hour": price}
                if kind_dd.value == "meeting_room":
                    fields["capacity"] = int(capacity_field.value or 1)
                    fields["equipment"] = equipment_field.value or ""
                else:
                    fields["zone"] = zone_field.value or "A"
                    fields["has_monitor"] = bool(monitor_switch.value)
                storage.update_workspace(edit_ws.id, **fields)
            else:
                if kind_dd.value == "meeting_room":
                    workspace = WorkspaceFactory.create(
                        "meeting_room",
                        name=name,
                        price_per_hour=price,
                        capacity=int(capacity_field.value or 1),
                        equipment=equipment_field.value or "",
                    )
                else:
                    workspace = WorkspaceFactory.create(
                        "desk",
                        name=name,
                        price_per_hour=price,
                        zone=zone_field.value or "A",
                        has_monitor=bool(monitor_switch.value),
                    )
                storage.add_workspace(workspace)
        except (ValueError, TypeError) as exc:
            message.value = t(str(exc))
            message.color = ft.Colors.RED_600
            page.update()
            return

        state.admin_edit_id = None
        state.flash = t("admin.spaces.saved")
        state.show_admin(0)

    def edit(workspace_id: str) -> None:
        state.admin_edit_id = workspace_id
        state.show_admin(0)

    def delete(workspace_id: str) -> None:
        try:
            storage.delete_workspace(workspace_id)
            state.flash = t("admin.spaces.deleted")
        except ValueError as exc:
            state.flash = t(str(exc))
        state.show_admin(0)

    rows: list[ft.DataRow] = []
    for workspace in storage.workspaces:
        type_label = t(
            "catalog.meeting_room" if workspace.get_type() == "meeting_room" else "catalog.desk"
        )
        if workspace.get_type() == "meeting_room":
            details = f"{t('catalog.capacity', n=workspace.capacity)} · {workspace.equipment}".strip(" ·")
        else:
            details = t("catalog.zone", zone=workspace.zone)
            if workspace.has_monitor:
                details += f" · {t('catalog.monitor')}"

        rows.append(
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(type_label)),
                    ft.DataCell(ft.Text(workspace.name)),
                    ft.DataCell(ft.Text(state.fmt_price(workspace.price_per_hour))),
                    ft.DataCell(ft.Text(details)),
                    ft.DataCell(
                        ft.Row(
                            [
                                ft.TextButton(
                                    content=t("admin.spaces.edit"),
                                    on_click=lambda e, wid=workspace.id: edit(wid),
                                ),
                                ft.TextButton(
                                    content=t("admin.spaces.delete"),
                                    on_click=lambda e, wid=workspace.id: delete(wid),
                                ),
                            ],
                            spacing=0,
                        )
                    ),
                ]
            )
        )

    table = ft.DataTable(
        columns=[
            ft.DataColumn(label=ft.Text(t("catalog.type"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("catalog.name"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("catalog.price"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("catalog.details"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.actions"), weight=ft.FontWeight.BOLD)),
        ],
        rows=rows,
        border=ft.Border.all(1, ft.Colors.GREY_300),
        border_radius=8,
        heading_row_color=ft.Colors.GREY_100,
    )

    form = ft.Container(
        padding=16,
        bgcolor=ft.Colors.WHITE,
        border_radius=12,
        border=ft.Border.all(1, ft.Colors.GREY_300),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(t("admin.spaces.form_title"), size=16, weight=ft.FontWeight.BOLD),
                        ft.TextButton(content=t("admin.spaces.add"), on_click=reset_form),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Row([kind_dd, name_field, price_field], spacing=12, wrap=True),
                ft.Row(
                    [capacity_field, equipment_field, zone_field, monitor_switch],
                    spacing=12,
                    wrap=True,
                ),
                ft.Row(
                    [
                        ft.FilledButton(content=t("admin.spaces.save"), on_click=save),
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
            ft.Text(t("admin.spaces.title"), size=20, weight=ft.FontWeight.BOLD),
            form,
            ft.Container(content=table, padding=8, bgcolor=ft.Colors.WHITE),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )


def _reports_tab(state) -> ft.Control:
    """Вкладка всех бронирований и экспорта Excel."""
    t = state.t
    storage = state.storage

    def cancel(booking_id: str) -> None:
        try:
            storage.cancel_booking(booking_id, state.user)
            state.flash = t("my.cancelled_ok")
        except (ValueError, PermissionError) as exc:
            state.flash = t(str(exc))
        state.show_admin(1)

    def export_excel(_event=None) -> None:
        try:
            path = export_financial_report(storage, lang=state.lang)
            state.flash = t("admin.reports.exported", path=str(path))
        except Exception as exc:  # noqa: BLE001
            state.flash = t("error.unknown", message=str(exc))
        state.show_admin(1)

    bookings = storage.get_all_bookings()
    header = ft.Row(
        [
            ft.Text(t("admin.reports.title"), size=20, weight=ft.FontWeight.BOLD),
            ft.FilledButton(content=t("admin.reports.export"), on_click=export_excel),
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
    )

    if not bookings:
        return ft.Column(
            [header, ft.Text(t("admin.reports.empty"), size=15, color=ft.Colors.GREY_600)],
            spacing=12,
            expand=True,
        )

    rows: list[ft.DataRow] = []
    for booking in bookings:
        client = next((u for u in storage.users if u.id == booking.user_id), None)
        workspace = storage.get_workspace(booking.workspace_id)
        actions: list[ft.Control] = []
        if booking.status == "active":
            actions.append(
                ft.TextButton(
                    content=t("my.cancel"),
                    on_click=lambda e, bid=booking.id: cancel(bid),
                )
            )
        rows.append(
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(booking.id)),
                    ft.DataCell(ft.Text(client.name if client else "—")),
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
                    ft.DataCell(ft.Row(actions, spacing=0)),
                ]
            )
        )

    table = ft.DataTable(
        columns=[
            ft.DataColumn(label=ft.Text(t("admin.col.id"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.client"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.workspace"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.date"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.start"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.hours"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.price"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.status"), weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text(t("admin.col.actions"), weight=ft.FontWeight.BOLD)),
        ],
        rows=rows,
        border=ft.Border.all(1, ft.Colors.GREY_300),
        border_radius=8,
        heading_row_color=ft.Colors.GREY_100,
    )

    return ft.Column(
        [
            header,
            ft.Container(content=table, padding=8, bgcolor=ft.Colors.WHITE),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )


def _system_tab(state) -> ft.Control:
    """Вкладка резервных копий и журнала."""
    t = state.t
    storage = state.storage

    def backup(_event=None) -> None:
        try:
            storage.create_backup()
            state.flash = t("admin.system.backup_created")
        except Exception as exc:  # noqa: BLE001
            state.flash = t("error.unknown", message=str(exc))
        state.show_admin(2)

    def restore(_event=None) -> None:
        try:
            storage.restore_backup()
            state.user = storage.find_user_by_email(state.user.email) or state.user
            state.flash = t("admin.system.restored")
        except FileNotFoundError as exc:
            state.flash = t(str(exc))
        except Exception as exc:  # noqa: BLE001
            state.flash = t("error.unknown", message=str(exc))
        state.show_admin(2)

    log_path = storage.data_dir / "app.log"
    log_text = _read_log_tail(log_path)
    if not log_text:
        log_text = t("admin.system.log_empty")

    log_view = ft.TextField(
        value=log_text,
        multiline=True,
        min_lines=18,
        max_lines=22,
        read_only=True,
        text_size=12,
        width=1000,
    )

    return ft.Column(
        [
            ft.Text(t("admin.system.title"), size=20, weight=ft.FontWeight.BOLD),
            ft.Row(
                [
                    ft.FilledButton(content=t("admin.system.backup"), on_click=backup),
                    ft.OutlinedButton(content=t("admin.system.restore"), on_click=restore),
                    ft.TextButton(content=t("admin.system.refresh"), on_click=lambda e: state.show_admin(2)),
                ],
                spacing=12,
                wrap=True,
            ),
            ft.Text(t("admin.system.log"), size=15, weight=ft.FontWeight.BOLD),
            log_view,
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )


def admin_view(state, tab_index: int = 0) -> ft.Control:
    """Строит главный экран администратора с тремя вкладками."""
    t = state.t
    flash = getattr(state, "flash", None)
    state.flash = None

    controls: list[ft.Control] = [
        build_header(state, t("admin.welcome", name=state.user.name), show_logout=True),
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
                        ft.Tab(label=t("tab.spaces")),
                        ft.Tab(label=t("tab.reports")),
                        ft.Tab(label=t("tab.system")),
                    ]
                ),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        _spaces_tab(state),
                        _reports_tab(state),
                        _system_tab(state),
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
