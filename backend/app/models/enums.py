from enum import Enum


class UserRole(str, Enum):
    GUEST = "guest"
    USER = "user"
    MODERATOR = "moderator"
    ADMIN = "admin"


class EventType(str, Enum):
    VIEW = "view"
    CLICK = "click"
    SAVE = "save"
    SHARE = "share"


class ModerationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ModerationEntityType(str, Enum):
    REVIEW = "review"
    PLACE = "place"
    USER = "user"

