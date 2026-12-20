"""Хранилище данных: Singleton, JSON-персистентность и pickle-резервные копии."""
from __future__ import annotations

import json
import pickle
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .logger import close_logger,get_logger
from .models import (
    Booking,
    User,
    Workspace,
    WorkspaceFactory,
)
from .validators import (
    parse_date,
    parse_duration,
    parse_time,
    validate_email,
    validate_name,
    validate_password,
)

WORKDAY_START = time(8, 0)
WORKDAY_END = time(22, 0)


class StorageManager:
    """Синглтон-хранилище всех данных приложения.

    Данные сохраняются в три JSON-файла в каталоге ``data``:
    ``users.json``, ``workspaces.json``, ``bookings.json``.
    Резервная копия состояния сохраняется в бинарный ``backup.pkl``.
    """

    _instance: "StorageManager | None" = None

    def __new__(cls, data_dir: str | Path | None = None) -> "StorageManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, data_dir: str | Path | None = None) -> None:
        if getattr(self, "_initialized", False):
            return

        if getattr(sys, "frozen", False):
            base = Path(sys.executable).resolve().parent
        else:
            base = Path(__file__).resolve().parent.parent
        self.data_dir = Path(data_dir) if data_dir else base / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.logger = get_logger(self.data_dir)

        self.users: list[User] = []
        self.workspaces: list[Workspace] = []
        self.bookings: list[Booking] = []

        self.load()
        self._initialized = True

    @classmethod
    def reset_instance(cls) -> None:
        """Сбрасывает синглтон и закрывает файловый логгер."""
        close_logger()
        cls._instance = None
    # ------------------------------------------------------------------
    # JSON-хранилище
    # ------------------------------------------------------------------

    def _read_json(self, filename: str) -> list[dict]:
        path = self.data_dir / filename
        if not path.exists():
            return []
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            self.logger.error("Ошибка чтения %s: %s", filename, exc)
            return []

    def _write_json(self, filename: str, payload: list[dict]) -> None:
        path = self.data_dir / filename
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load(self) -> None:
        """Загружает данные из JSON-файлов; при первом запуске создаёт начальные."""
        self.users = [User.from_dict(item) for item in self._read_json("users.json")]
        self.workspaces = [WorkspaceFactory.from_dict(item) for item in self._read_json("workspaces.json")]
        self.bookings = [Booking.from_dict(item) for item in self._read_json("bookings.json")]

        if not self.users:
            self._seed()

    def save(self) -> None:
        """Сохраняет все данные в JSON-файлы."""
        self._write_json("users.json", [u.to_dict() for u in self.users])
        self._write_json("workspaces.json", [w.to_dict() for w in self.workspaces])
        self._write_json("bookings.json", [b.to_dict() for b in self.bookings])

    def _seed(self) -> None:
        """Создаёт администратора и демонстрационные пространства."""
        admin = User.create("Администратор", "admin@coworking.by", "admin123", role="admin")
        self.users.append(admin)

        self.workspaces = [
            WorkspaceFactory.create(
                "meeting_room", name="Переговорная «Альфа»", price_per_hour=25.0,
                capacity=6, equipment="Проектор, доска",
            ),
            WorkspaceFactory.create(
                "meeting_room", name="Переговорная «Бета»", price_per_hour=18.0,
                capacity=4, equipment="Телевизор, доска",
            ),
            WorkspaceFactory.create(
                "meeting_room", name="Переговорная «Гамма»", price_per_hour=40.0,
                capacity=10, equipment="Проектор, ВКС, флипчарт",
            ),
            WorkspaceFactory.create(
                "desk", name="Рабочее место A-01", price_per_hour=7.0,
                zone="A", has_monitor=True,
            ),
            WorkspaceFactory.create(
                "desk", name="Рабочее место A-02", price_per_hour=7.0,
                zone="A", has_monitor=True,
            ),
            WorkspaceFactory.create(
                "desk", name="Рабочее место B-01", price_per_hour=5.0,
                zone="B", has_monitor=False,
            ),
        ]
        self.save()
        self.logger.info("Созданы начальные данные: администратор и пространства")

    # ------------------------------------------------------------------
    # Резервные копии (pickle)
    # ------------------------------------------------------------------

    def create_backup(self) -> Path:
        """Создаёт бинарную резервную копию состояния в backup.pkl."""
        path = self.data_dir / "backup.pkl"
        payload = {
            "users": [u.to_dict() for u in self.users],
            "workspaces": [w.to_dict() for w in self.workspaces],
            "bookings": [b.to_dict() for b in self.bookings],
        }
        try:
            with path.open("wb") as stream:
                pickle.dump(payload, stream)
        except OSError as exc:
            self.logger.error("Ошибка создания резервной копии: %s", exc)
            raise
        self.logger.info("Создана резервная копия: %s", path)
        return path

    def restore_backup(self) -> None:
        """Восстанавливает состояние из backup.pkl."""
        path = self.data_dir / "backup.pkl"
        if not path.exists():
            raise FileNotFoundError("error.backup_not_found")
        try:
            with path.open("rb") as stream:
                payload = pickle.load(stream)
        except (OSError, pickle.PickleError, EOFError) as exc:
            self.logger.error("Ошибка чтения резервной копии: %s", exc)
            raise

        self.users = [User.from_dict(item) for item in payload.get("users", [])]
        self.workspaces = [WorkspaceFactory.from_dict(item) for item in payload.get("workspaces", [])]
        self.bookings = [Booking.from_dict(item) for item in payload.get("bookings", [])]
        self.save()
        self.logger.info("Состояние восстановлено из резервной копии")

    # ------------------------------------------------------------------
    # Пользователи
    # ------------------------------------------------------------------

    def find_user_by_email(self, email: str) -> User | None:
        """Ищет пользователя по email."""
        email = (email or "").strip().lower()
        for user in self.users:
            if user.email.lower() == email:
                return user
        return None

    def authenticate(self, email: str, password: str) -> User | None:
        """Проверяет email и пароль. Возвращает пользователя или None."""
        user = self.find_user_by_email(email)
        if user and user.check_password(password):
            self.logger.info("Вход пользователя %s (%s)", user.email, user.role)
            return user
        self.logger.warning("Неудачная попытка входа: %s", email)
        return None

    def register_user(self, name: str, email: str, password: str) -> User:
        """Регистрирует нового клиента после проверки полей."""
        for check, value in (
            (validate_name, name),
            (validate_email, email),
            (validate_password, password),
        ):
            ok, error = check(value)
            if not ok:
                raise ValueError(error)

        email = email.strip().lower()
        if self.find_user_by_email(email):
            raise ValueError("error.email_exists")

        user = User.create(name.strip(), email, password, role="client")
        self.users.append(user)
        self.save()
        self.logger.info("Зарегистрирован клиент %s", user.email)
        return user

    def update_user(self, user: User, name: str | None = None, password: str | None = None) -> User:
        """Обновляет имя и/или пароль пользователя."""
        if name is not None:
            ok, error = validate_name(name)
            if not ok:
                raise ValueError(error)
            user.name = name.strip()
        if password:
            ok, error = validate_password(password)
            if not ok:
                raise ValueError(error)
            from .models import hash_password
            user.password_hash = hash_password(password)
        self.save()
        self.logger.info("Обновлён профиль пользователя %s", user.email)
        return user

    # ------------------------------------------------------------------
    # Пространства
    # ------------------------------------------------------------------

    def get_workspace(self, workspace_id: str) -> Workspace | None:
        """Возвращает пространство по id."""
        for workspace in self.workspaces:
            if workspace.id == workspace_id:
                return workspace
        return None

    def add_workspace(self, workspace: Workspace) -> Workspace:
        """Добавляет пространство в хранилище."""
        self.workspaces.append(workspace)
        self.save()
        self.logger.info("Добавлено пространство %s (%s)", workspace.name, workspace.get_type())
        return workspace

    def update_workspace(self, workspace_id: str, **fields) -> Workspace:
        """Изменяет поля пространства."""
        workspace = self.get_workspace(workspace_id)
        if workspace is None:
            raise ValueError("error.workspace_not_found")
        for key, value in fields.items():
            if hasattr(workspace, key):
                setattr(workspace, key, value)
        self.save()
        self.logger.info("Изменено пространство %s", workspace.name)
        return workspace

    def delete_workspace(self, workspace_id: str) -> None:
        """Удаляет пространство, если на него нет активных бронирований."""
        workspace = self.get_workspace(workspace_id)
        if workspace is None:
            raise ValueError("error.workspace_not_found")
        has_active = any(
            b.workspace_id == workspace_id and b.status == "active" for b in self.bookings
        )
        if has_active:
            raise ValueError("error.workspace_has_bookings")
        self.workspaces = [w for w in self.workspaces if w.id != workspace_id]
        self.save()
        self.logger.info("Удалено пространство %s", workspace.name)

    # ------------------------------------------------------------------
    # Бронирования
    # ------------------------------------------------------------------

    def is_slot_free(
        self,
        workspace_id: str,
        booking_date: date,
        start_time: time,
        duration_hours: float,
    ) -> bool:
        """Проверяет отсутствие пересечений с активными бронированиями."""
        candidate = Booking(
            user_id="", workspace_id=workspace_id, date=booking_date,
            start_time=start_time, duration_hours=duration_hours, total_price=0,
        )
        for booking in self.bookings:
            if booking.workspace_id != workspace_id or booking.status != "active":
                continue
            if candidate.overlaps(booking):
                return False
        return True

    def create_booking(
        self,
        user: User,
        workspace_id: str,
        booking_date: date,
        start_time: time,
        duration_hours: float,
    ) -> Booking:
        """Создаёт бронирование после проверки правил и конфликтов."""
        workspace = self.get_workspace(workspace_id)
        if workspace is None:
            raise ValueError("error.workspace_not_found")
        if booking_date < date.today():
            raise ValueError("error.past_date")
        if duration_hours <= 0:
            raise ValueError("error.duration")

        start_dt = datetime.combine(booking_date, start_time)
        end_dt = start_dt + timedelta(hours=duration_hours)
        if start_time < WORKDAY_START or end_dt.date() != booking_date or end_dt.time() > WORKDAY_END:
            raise ValueError("error.outside_hours")

        if not self.is_slot_free(workspace_id, booking_date, start_time, duration_hours):
            raise ValueError("error.conflict")

        booking = Booking(
            user_id=user.id,
            workspace_id=workspace_id,
            date=booking_date,
            start_time=start_time,
            duration_hours=duration_hours,
            total_price=workspace.calculate_price(duration_hours),
        )
        self.bookings.append(booking)
        self.save()
        self.logger.info(
            "Бронирование %s: %s, %s, %s, %.1f ч",
            booking.id, user.email, workspace.name, booking_date, duration_hours,
        )
        return booking

    def cancel_booking(self, booking_id: str, user: User) -> Booking:
        """Отменяет бронирование (клиент — только своё и будущее, админ — любое)."""
        booking = next((b for b in self.bookings if b.id == booking_id), None)
        if booking is None:
            raise ValueError("error.booking_not_found")
        if not user.is_admin and booking.user_id != user.id:
            raise PermissionError("error.forbidden")
        if booking.status != "active":
            raise ValueError("error.already_cancelled")
        if not user.is_admin and not booking.is_future:
            raise ValueError("error.cannot_cancel_past")

        booking.status = "cancelled"
        self.save()
        self.logger.info("Отменено бронирование %s пользователем %s", booking_id, user.email)
        return booking

    def get_user_bookings(self, user_id: str) -> list[Booking]:
        """Возвращает бронирования пользователя."""
        items = [b for b in self.bookings if b.user_id == user_id]
        return sorted(items, key=lambda b: b.start_datetime())

    def get_all_bookings(self) -> list[Booking]:
        """Возвращает все бронирования."""
        return sorted(self.bookings, key=lambda b: b.start_datetime())
