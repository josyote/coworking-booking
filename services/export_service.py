"""Экспорт данных: Excel-отчёт, Word-квитанция, PDF-билет и печать."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter

from coworking_core.models import Booking, User, Workspace
from .i18n import format_date, format_price, translate

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    RESOURCE_DIR = BASE_DIR

FONTS_DIR = RESOURCE_DIR / "assets" / "fonts"


def _type_label(workspace: Workspace | None, lang: str) -> str:
    if workspace is None:
        return "—"
    return translate(lang, "catalog.meeting_room" if workspace.get_type() == "meeting_room" else "catalog.desk")


def export_financial_report(storage, path: str | Path | None = None, lang: str = "ru") -> Path:
    """Экспортирует глобальный финансовый отчёт в Excel.

    В отчёт попадают активные бронирования. Заголовки выделены жирным,
    все ячейки имеют границы, итоговая сумма считается формулой ``=SUM(...)``.
    """
    path = Path(path) if path else storage.data_dir / "report.xlsx"

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Report" if lang == "en" else "Отчёт"

    if lang == "en":
        headers = ["ID", "Client", "Workspace", "Type", "Date", "Start", "Hours", "Amount (BYN)"]
        total_label = "TOTAL"
    else:
        headers = ["ID", "Клиент", "Пространство", "Тип", "Дата", "Начало", "Часы", "Сумма (BYN)"]
        total_label = "ИТОГО"

    sheet.append(headers)
    thin = Side(style="thin", color="999999")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.border = border
        cell.alignment = Alignment(horizontal="center")

    active = [b for b in storage.get_all_bookings() if b.status == "active"]
    for booking in active:
        user = next((u for u in storage.users if u.id == booking.user_id), None)
        workspace = storage.get_workspace(booking.workspace_id)
        sheet.append([
            booking.id,
            user.name if user else "—",
            workspace.name if workspace else "—",
            _type_label(workspace, lang),
            format_date(booking.date, lang),
            booking.start_time.strftime("%H:%M"),
            booking.duration_hours,
            float(booking.total_price),
        ])
        for cell in sheet[sheet.max_row]:
            cell.border = border

    last_row = sheet.max_row
    total_row = last_row + 1
    sheet.cell(row=total_row, column=7, value=total_label).font = Font(bold=True)
    total_cell = sheet.cell(row=total_row, column=8)
    total_cell.value = f"=SUM(H2:H{last_row})" if active else 0
    total_cell.font = Font(bold=True)
    for column in range(1, 9):
        cell = sheet.cell(row=total_row, column=column)
        cell.border = border

    widths = [10, 24, 26, 16, 14, 10, 10, 16]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    storage.logger.info("Экспортирован Excel-отчёт: %s", path)
    return path


def export_receipt_docx(
    booking: Booking,
    user: User,
    workspace: Workspace | None,
    path: str | Path | None = None,
    lang: str = "ru",
) -> Path:
    """Формирует персонализированную Word-квитанцию о бронировании."""
    path = Path(path) if path else BASE_DIR / "data" / "receipts" / f"receipt_{booking.id}.docx"
    path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    title = "Квитанция о бронировании" if lang == "ru" else "Booking receipt"
    doc.add_heading(title, level=1)
    doc.add_paragraph(f"ID: {booking.id}")
    doc.add_paragraph(
        (f"Клиент: {user.name} ({user.email})" if lang == "ru"
         else f"Client: {user.name} ({user.email})")
    )

    rows = [
        ("Пространство" if lang == "ru" else "Workspace", workspace.name if workspace else "—"),
        ("Дата" if lang == "ru" else "Date", format_date(booking.date, lang)),
        ("Время начала" if lang == "ru" else "Start time", booking.start_time.strftime("%H:%M")),
        ("Длительность, ч" if lang == "ru" else "Duration, h", f"{booking.duration_hours:g}"),
        ("Сумма" if lang == "ru" else "Total", format_price(booking.total_price, lang)),
        ("Статус" if lang == "ru" else "Status", booking.status),
    ]

    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for label, value in rows:
        cells = table.add_row().cells
        cells[0].text = label
        cells[1].text = str(value)

    doc.add_paragraph()
    doc.add_paragraph(
        ("Дата формирования: " if lang == "ru" else "Generated: ")
        + datetime.now().strftime("%d.%m.%Y %H:%M")
    )

    doc.save(path)
    return path


def export_ticket_pdf(
    booking: Booking,
    user: User,
    workspace: Workspace | None,
    path: str | Path | None = None,
    lang: str = "ru",
) -> Path:
    """Формирует PDF-билет бронирования с кириллическим шрифтом DejaVu."""
    path = Path(path) if path else BASE_DIR / "data" / "tickets" / f"ticket_{booking.id}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)

    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("DejaVu", "", str(FONTS_DIR / "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", str(FONTS_DIR / "DejaVuSans-Bold.ttf"))

    pdf.set_font("DejaVu", "B", 18)
    pdf.cell(0, 12, "Билет на бронирование" if lang == "ru" else "Booking ticket", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font("DejaVu", "", 12)
    lines = [
        f"ID: {booking.id}",
        (f"Клиент: {user.name}" if lang == "ru" else f"Client: {user.name}"),
        (f"Пространство: {workspace.name}" if lang == "ru" and workspace else
         (f"Workspace: {workspace.name}" if workspace else "Workspace: —")),
        (f"Дата: {format_date(booking.date, lang)}" if lang == "ru" else f"Date: {format_date(booking.date, lang)}"),
        (f"Начало: {booking.start_time.strftime('%H:%M')}" if lang == "ru" else f"Start: {booking.start_time.strftime('%H:%M')}"),
        (f"Длительность: {booking.duration_hours:g} ч" if lang == "ru" else f"Duration: {booking.duration_hours:g} h"),
        (f"Сумма: {format_price(booking.total_price, lang)}" if lang == "ru" else f"Total: {format_price(booking.total_price, lang)}"),
    ]
    for line in lines:
        pdf.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("DejaVu", "", 9)
    pdf.multi_cell(0, 5, "Покажите билет на стойке регистрации." if lang == "ru" else "Please show this ticket at the front desk.")
    pdf.output(str(path))
    return path


def open_file(path: str | Path) -> None:
    """Открывает файл в системной программе просмотра (для печати билета)."""
    file_path = str(path)
    if sys.platform.startswith("win"):
        os.startfile(file_path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", file_path])
    else:
        subprocess.Popen(["xdg-open", file_path])
