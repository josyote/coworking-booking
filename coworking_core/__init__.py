"""Ядро приложения Coworking Booking.

Содержит модели предметной области, валидаторы, хранилище и журналирование.
"""
from .logger import get_logger
from .models import (
    Booking,
    Desk,
    MeetingRoom,
    User,
    Workspace,
    WorkspaceFactory,
)
from .storage import StorageManager
from .validators import (
    validate_email,
    validate_name,
    validate_password,
)

__all__ = [
    "Booking",
    "Desk",
    "MeetingRoom",
    "StorageManager",
    "User",
    "Workspace",
    "WorkspaceFactory",
    "get_logger",
    "validate_email",
    "validate_name",
    "validate_password",
]
