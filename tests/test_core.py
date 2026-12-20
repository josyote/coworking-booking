"""Модульные тесты ядра: цены, конфликты, RegEx, JSON и Pickle."""
from __future__ import annotations

import tempfile
import unittest
from datetime import date, time
from pathlib import Path

from coworking_core.models import Desk, MeetingRoom, WorkspaceFactory
from coworking_core.storage import StorageManager
from coworking_core.validators import (
    parse_date,
    parse_duration,
    parse_time,
    validate_email,
    validate_name,
    validate_password,
)
from services.export_service import (
    export_financial_report,
    export_receipt_docx,
    export_ticket_pdf,
)


class TestModels(unittest.TestCase):
    """Проверка расчёта стоимости и фабрики пространств."""

    def test_meeting_room_price(self) -> None:
        room = MeetingRoom(name="Альфа", price_per_hour=25.0, capacity=6)
        self.assertEqual(room.calculate_price(2), 50.0)
        self.assertEqual(room.get_type(), "meeting_room")

    def test_desk_discount_from_four_hours(self) -> None:
        desk = Desk(name="A-01", price_per_hour=10.0)
        self.assertEqual(desk.calculate_price(3), 30.0)
        self.assertEqual(desk.calculate_price(4), 36.0)
        self.assertEqual(desk.get_type(), "desk")

    def test_workspace_factory(self) -> None:
        room = WorkspaceFactory.create("meeting_room", name="Бета", price_per_hour=20.0, capacity=4)
        desk = WorkspaceFactory.create("desk", name="B-01", price_per_hour=5.0, zone="B")
        self.assertIsInstance(room, MeetingRoom)
        self.assertIsInstance(desk, Desk)
        with self.assertRaises(ValueError):
            WorkspaceFactory.create("unknown", name="X", price_per_hour=1.0)

    def test_workspace_serialization_roundtrip(self) -> None:
        room = MeetingRoom(name="Гамма", price_per_hour=40.0, capacity=10, equipment="ВКС")
        restored = WorkspaceFactory.from_dict(room.to_dict())
        self.assertIsInstance(restored, MeetingRoom)
        self.assertEqual(restored.name, room.name)
        self.assertEqual(restored.capacity, 10)
        self.assertEqual(restored.equipment, "ВКС")


class TestValidators(unittest.TestCase):
    """Проверка регулярных выражений и разбора даты/времени."""

    def test_name(self) -> None:
        self.assertTrue(validate_name("Иван Петров")[0])
        self.assertTrue(validate_name("Jean-Luc")[0])
        self.assertFalse(validate_name("")[0])
        self.assertFalse(validate_name("12345")[0])

    def test_email(self) -> None:
        self.assertTrue(validate_email("user@example.com")[0])
        self.assertFalse(validate_email("bad-email")[0])
        self.assertFalse(validate_email("user@")[0])

    def test_password(self) -> None:
        self.assertTrue(validate_password("client123")[0])
        self.assertFalse(validate_password("123456")[0])
        self.assertFalse(validate_password("abcdef")[0])
        self.assertFalse(validate_password("ab1")[0])

    def test_parse_date_time_duration(self) -> None:
        self.assertEqual(parse_date("20.01.2027"), date(2027, 1, 20))
        self.assertIsNone(parse_date("2027-01-20"))
        self.assertIsNone(parse_date("31.02.2027"))
        self.assertEqual(parse_time("10:30"), time(10, 30))
        self.assertIsNone(parse_time("25:00"))
        self.assertEqual(parse_duration("1,5"), 1.5)
        self.assertIsNone(parse_duration("0"))
        self.assertIsNone(parse_duration("abc"))


class TestStorage(unittest.TestCase):
    """Проверка хранилища: JSON, Singleton, бронирования, Pickle."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        StorageManager.reset_instance()
        self.storage = StorageManager(self.tmp.name)
        self.client = self.storage.register_user("Иван Петров", "ivan@example.com", "client123")
        self.room = self.storage.workspaces[0]
        self.future = date(2030, 1, 15)

    def tearDown(self) -> None:
        StorageManager.reset_instance()
        self.tmp.cleanup()

    def test_singleton(self) -> None:
        self.assertIs(StorageManager(self.tmp.name), self.storage)

    def test_seed_admin(self) -> None:
        admin = self.storage.find_user_by_email("admin@coworking.by")
        self.assertIsNotNone(admin)
        self.assertTrue(admin.is_admin)

    def test_register_duplicate_email(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            self.storage.register_user("Другой", "ivan@example.com", "client123")
        self.assertEqual(str(ctx.exception), "error.email_exists")

    def test_create_booking_price(self) -> None:
        booking = self.storage.create_booking(
            self.client, self.room.id, self.future, time(10, 0), 2
        )
        self.assertEqual(booking.total_price, 50.0)
        self.assertEqual(booking.status, "active")
        self.assertEqual(len(self.storage.get_user_bookings(self.client.id)), 1)

    def test_conflict_detection(self) -> None:
        self.storage.create_booking(self.client, self.room.id, self.future, time(10, 0), 2)
        with self.assertRaises(ValueError) as ctx:
            self.storage.create_booking(self.client, self.room.id, self.future, time(11, 0), 2)
        self.assertEqual(str(ctx.exception), "error.conflict")

    def test_adjacent_booking_allowed(self) -> None:
        self.storage.create_booking(self.client, self.room.id, self.future, time(10, 0), 2)
        booking = self.storage.create_booking(self.client, self.room.id, self.future, time(12, 0), 1)
        self.assertEqual(booking.start_time, time(12, 0))

    def test_outside_working_hours(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            self.storage.create_booking(self.client, self.room.id, self.future, time(21, 0), 2)
        self.assertEqual(str(ctx.exception), "error.outside_hours")

    def test_past_date(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            self.storage.create_booking(self.client, self.room.id, date(2020, 1, 1), time(10, 0), 1)
        self.assertEqual(str(ctx.exception), "error.past_date")

    def test_cancel_booking_permissions(self) -> None:
        booking = self.storage.create_booking(self.client, self.room.id, self.future, time(10, 0), 1)
        other = self.storage.register_user("Пётр Иванов", "petr@example.com", "client123")
        with self.assertRaises(PermissionError):
            self.storage.cancel_booking(booking.id, other)

        admin = self.storage.find_user_by_email("admin@coworking.by")
        cancelled = self.storage.cancel_booking(booking.id, admin)
        self.assertEqual(cancelled.status, "cancelled")
        with self.assertRaises(ValueError) as ctx:
            self.storage.cancel_booking(booking.id, admin)
        self.assertEqual(str(ctx.exception), "error.already_cancelled")

    def test_json_persistence(self) -> None:
        booking = self.storage.create_booking(self.client, self.room.id, self.future, time(10, 0), 2)
        StorageManager.reset_instance()
        reloaded = StorageManager(self.tmp.name)
        self.assertEqual(len(reloaded.users), 2)
        self.assertEqual(len(reloaded.bookings), 1)
        self.assertEqual(reloaded.bookings[0].id, booking.id)
        self.assertEqual(reloaded.bookings[0].date, self.future)

    def test_pickle_backup_and_restore(self) -> None:
        self.storage.create_booking(self.client, self.room.id, self.future, time(10, 0), 2)
        backup_path = self.storage.create_backup()
        self.assertTrue(backup_path.exists())
        self.assertTrue(str(backup_path).endswith("backup.pkl"))

        self.storage.bookings.clear()
        self.storage.save()
        self.assertEqual(len(self.storage.bookings), 0)

        self.storage.restore_backup()
        self.assertEqual(len(self.storage.bookings), 1)

    def test_workspace_crud_and_delete_guard(self) -> None:
        desk = WorkspaceFactory.create("desk", name="Новое место", price_per_hour=6.0, zone="C")
        self.storage.add_workspace(desk)
        updated = self.storage.update_workspace(desk.id, price_per_hour=8.0)
        self.assertEqual(updated.price_per_hour, 8.0)

        self.storage.create_booking(self.client, desk.id, self.future, time(10, 0), 1)
        with self.assertRaises(ValueError):
            self.storage.delete_workspace(desk.id)

    def test_log_file_created(self) -> None:
        self.storage.authenticate("ivan@example.com", "client123")
        log_path = Path(self.tmp.name) / "app.log"
        self.assertTrue(log_path.exists())
        self.assertIn("Вход пользователя", log_path.read_text(encoding="utf-8"))
        self.assertGreater(log_path.stat().st_size, 0)


class TestExports(unittest.TestCase):
    """Проверка экспорта в Excel, Word и PDF."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        StorageManager.reset_instance()
        self.storage = StorageManager(self.tmp.name)
        self.client = self.storage.register_user("Иван Петров", "ivan@example.com", "client123")
        self.workspace = self.storage.workspaces[0]
        self.booking = self.storage.create_booking(
            self.client, self.workspace.id, date(2030, 1, 15), time(10, 0), 2
        )

    def tearDown(self) -> None:
        StorageManager.reset_instance()
        self.tmp.cleanup()

    def test_excel_report(self) -> None:
        path = export_financial_report(self.storage, Path(self.tmp.name) / "report.xlsx")
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 1000)

    def test_word_receipt(self) -> None:
        path = export_receipt_docx(
            self.booking, self.client, self.workspace, Path(self.tmp.name) / "receipt.docx"
        )
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 1000)

    def test_pdf_ticket(self) -> None:
        path = export_ticket_pdf(
            self.booking, self.client, self.workspace, Path(self.tmp.name) / "ticket.pdf"
        )
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
