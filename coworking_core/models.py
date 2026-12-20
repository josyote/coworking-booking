"""Модели предметной области: пользователи, пространства и бронирования."""
from __future__ import annotations

import hashlib
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any


def new_id() -> str:
    """Возвращает короткий уникальный идентификатор."""
    return uuid.uuid4().hex[:8]


def hash_password(password: str) -> str:
    """Возвращает SHA-256 хеш пароля."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


@dataclass
class User:
    """Пользователь приложения (клиент или администратор)."""

    name: str
    email: str
    password_hash: str
    role: str = "client"
    id: str = field(default_factory=new_id)

    @classmethod
    def create(cls, name: str, email: str, password: str, role: str = "client") -> "User":
        """Создаёт пользователя с хешированным паролем."""
        return cls(name=name, email=email.lower(), password_hash=hash_password(password), role=role)

    def check_password(self, password: str) -> bool:
        """Проверяет пароль пользователя."""
        return self.password_hash == hash_password(password)

    @property
    def is_admin(self) -> bool:
        """Является ли пользователь администратором."""
        return self.role == "admin"

    def to_dict(self) -> dict[str, Any]:
        """Сериализует пользователя в словарь."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "password_hash": self.password_hash,
            "role": self.role,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "User":
        """Восстанавливает пользователя из словаря."""
        return cls(
            id=data.get("id") or new_id(),
            name=data.get("name", ""),
            email=data.get("email", ""),
            password_hash=data.get("password_hash", ""),
            role=data.get("role", "client"),
        )


@dataclass
class Workspace(ABC):
    """Абстрактный класс бронируемого пространства коворкинга."""

    name: str
    price_per_hour: float
    id: str = field(default_factory=new_id)
    description: str = ""

    @abstractmethod
    def get_type(self) -> str:
        """Возвращает тип пространства."""

    @abstractmethod
    def calculate_price(self, hours: float) -> float:
        """Рассчитывает стоимость бронирования за указанное число часов."""

    def to_dict(self) -> dict[str, Any]:
        """Сериализует пространство в словарь."""
        return {
            "id": self.id,
            "type": self.get_type(),
            "name": self.name,
            "price_per_hour": self.price_per_hour,
            "description": self.description,
        }


@dataclass
class MeetingRoom(Workspace):
    """Переговорная комната."""

    capacity: int = 4
    equipment: str = ""

    def get_type(self) -> str:
        """Возвращает тип пространства."""
        return "meeting_room"

    def calculate_price(self, hours: float) -> float:
        """Стоимость переговорной: цена за час умножается на часы."""
        return round(self.price_per_hour * hours, 2)

    def to_dict(self) -> dict[str, Any]:
        """Сериализует переговорную в словарь."""
        data = super().to_dict()
        data.update({"capacity": self.capacity, "equipment": self.equipment})
        return data


@dataclass
class Desk(Workspace):
    """Рабочее место в коворкинге."""

    zone: str = "A"
    has_monitor: bool = False

    def get_type(self) -> str:
        """Возвращает тип пространства."""
        return "desk"

    def calculate_price(self, hours: float) -> float:
        """Стоимость рабочего места: скидка 10% при бронировании от 4 часов."""
        total = self.price_per_hour * hours
        if hours >= 4:
            total *= 0.9
        return round(total, 2)

    def to_dict(self) -> dict[str, Any]:
        """Сериализует рабочее место в словарь."""
        data = super().to_dict()
        data.update({"zone": self.zone, "has_monitor": self.has_monitor})
        return data


class WorkspaceFactory:
    """Фабрика создания пространств по типу."""

    @staticmethod
    def create(kind: str, **kwargs: Any) -> Workspace:
        """Создаёт переговорную или рабочее место по строковому типу."""
        if kind == "meeting_room":
            return MeetingRoom(**kwargs)
        if kind == "desk":
            return Desk(**kwargs)
        raise ValueError(f"Неизвестный тип пространства: {kind}")

    @staticmethod
    def from_dict(data: dict[str, Any]) -> Workspace:
        """Восстанавливает пространство из словаря (с полем type)."""
        payload = dict(data)
        kind = payload.pop("type", "")
        return WorkspaceFactory.create(kind, **payload)


@dataclass
class Booking:
    """Бронирование пространства клиентом."""

    user_id: str
    workspace_id: str
    date: date
    start_time: time
    duration_hours: float
    total_price: float
    status: str = "active"
    id: str = field(default_factory=new_id)
    created_at: datetime = field(default_factory=datetime.now)

    def start_datetime(self) -> datetime:
        """Возвращает дату и время начала бронирования."""
        return datetime.combine(self.date, self.start_time)

    def end_datetime(self) -> datetime:
        """Возвращает дату и время окончания бронирования."""
        return self.start_datetime() + timedelta(hours=self.duration_hours)

    def overlaps(self, other: "Booking") -> bool:
        """Проверяет пересечение временных интервалов двух бронирований."""
        return self.start_datetime() < other.end_datetime() and other.start_datetime() < self.end_datetime()

    @property
    def is_future(self) -> bool:
        """Бронирование относится к будущему времени."""
        return self.start_datetime() > datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """Сериализует бронирование в словарь."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "workspace_id": self.workspace_id,
            "date": self.date.isoformat(),
            "start_time": self.start_time.strftime("%H:%M"),
            "duration_hours": self.duration_hours,
            "total_price": self.total_price,
            "status": self.status,
            "created_at": self.created_at.isoformat(timespec="seconds"),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Booking":
        """Восстанавливает бронирование из словаря."""
        created = data.get("created_at")
        return cls(
            id=data.get("id") or new_id(),
            user_id=data["user_id"],
            workspace_id=data["workspace_id"],
            date=date.fromisoformat(data["date"]),
            start_time=time.fromisoformat(data["start_time"]),
            duration_hours=float(data["duration_hours"]),
            total_price=float(data["total_price"]),
            status=data.get("status", "active"),
            created_at=datetime.fromisoformat(created) if created else datetime.now(),
        )
