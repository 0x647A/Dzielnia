import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Date, Enum as SAEnum, CheckConstraint
from sqlalchemy.orm import relationship
from database import Base


class UserRole(str, enum.Enum):
    user = "user"
    superuser = "superuser"


class ReservationStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole, native_enum=False), default=UserRole.user, nullable=False)
    session_token = Column(String(64), nullable=True)

    reservations = relationship("Reservation", back_populates="user", cascade="all, delete-orphan")


class Item(Base):
    __tablename__ = "items"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)           # primary (Polish)
    name_en = Column(String(200), nullable=True)         # optional English name
    description = Column(String(1000), nullable=True)    # primary (Polish)
    description_en = Column(String(1000), nullable=True) # optional English description
    category = Column(String(100), nullable=True)
    image_url = Column(String(500), nullable=True)
    available = Column(Boolean, default=True, nullable=False)

    reservations = relationship("Reservation", back_populates="item", cascade="all, delete-orphan")


class Reservation(Base):
    __tablename__ = "reservations"
    # The database itself makes sure a reservation can't end before it starts.
    # Overlapping reservations are checked in the code, because SQLite has no
    # constraint for that (PostgreSQL would need an EXCLUDE constraint).
    __table_args__ = (
        CheckConstraint("date_from <= date_to", name="ck_reservation_dates"),
    )

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("items.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date_from = Column(Date, nullable=False)
    date_to = Column(Date, nullable=False)
    status = Column(SAEnum(ReservationStatus, native_enum=False), default=ReservationStatus.pending, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    item = relationship("Item", back_populates="reservations")
    user = relationship("User", back_populates="reservations")
