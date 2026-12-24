# db.py — tables. SQLite by default, any SQLAlchemy URL otherwise.
#
# The important idea is Evidence: a part is never simply "in" a model. Each
# claim records who or what says so (engineer, photo, manual, image model),
# and the part's status is computed from the claims (app/bom.py).
import secrets
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, create_engine)
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app import config

config.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False}
                       if config.DATABASE_URL.startswith("sqlite") else {})
Session = sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(timezone.utc)


def new_id():
    return secrets.token_hex(8)


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    """One connected organisation (or platform). Owns its sessions and photos."""
    __tablename__ = "workspaces"
    id = Column(String(16), primary_key=True, default=new_id)
    name = Column(Text, nullable=False)
    key_hash = Column(String(64), nullable=False, unique=True)
    ifixit_key_enc = Column(Text)
    created_at = Column(DateTime(timezone=True), default=now)


class DeviceModel(Base):
    """A brand + model. Its parts are shared by every workspace."""
    __tablename__ = "device_models"
    __table_args__ = (UniqueConstraint("brand_key", "model_key", "type_slug"),)
    id = Column(String(16), primary_key=True, default=new_id)
    brand = Column(Text, nullable=False)
    model = Column(Text, nullable=False)
    brand_key = Column(Text, nullable=False)
    model_key = Column(Text, nullable=False)
    type_slug = Column(Text, nullable=False)


class Part(Base):
    """One line of a specific bill of materials. Belongs to a model, or to a
    single session when the model is unknown."""
    __tablename__ = "parts"
    id = Column(String(16), primary_key=True, default=new_id)
    model_id = Column(ForeignKey("device_models.id"), index=True)
    session_id = Column(ForeignKey("sessions.id"), index=True)
    class_slug = Column(Text, index=True)
    name = Column(Text, nullable=False)
    manufacturer = Column(Text)
    mpn = Column(Text, index=True)
    oem_part_number = Column(Text)
    specs = Column(Text)
    quantity = Column(Integer, default=1)
    harvestable = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=now)


class Evidence(Base):
    __tablename__ = "evidence"
    id = Column(String(16), primary_key=True, default=new_id)
    part_id = Column(ForeignKey("parts.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(ForeignKey("workspaces.id"), nullable=False)
    method = Column(String(16), nullable=False)    # engineer | manual | vision
    verdict = Column(String(8), nullable=False)    # present | absent
    session_id = Column(ForeignKey("sessions.id"))
    photo_id = Column(ForeignKey("photos.id"))
    manual_id = Column(ForeignKey("manuals.id"))
    page = Column(Text)
    who = Column(Text)
    created_at = Column(DateTime(timezone=True), default=now)


class TeardownSession(Base):
    __tablename__ = "sessions"
    id = Column(String(16), primary_key=True, default=new_id)
    # The link an engineer opens: whoever holds it can work on this session only.
    token = Column(String(48), nullable=False, unique=True, default=lambda: secrets.token_urlsafe(32))
    workspace_id = Column(ForeignKey("workspaces.id"), nullable=False, index=True)
    model_id = Column(ForeignKey("device_models.id"))
    type_slug = Column(Text, nullable=False)
    purpose = Column(String(16), nullable=False, default="repair")
    engineer = Column(Text)
    serial_number = Column(Text)
    external_ref = Column(Text)     # the caller's own id, e.g. the platform's device id
    return_url = Column(Text)
    lang = Column(String(2), default="en")
    fault = Column(Text)
    outcome = Column(Text)
    created_at = Column(DateTime(timezone=True), default=now)
    closed_at = Column(DateTime(timezone=True))


class Step(Base):
    __tablename__ = "steps"
    __table_args__ = (UniqueConstraint("session_id", "key"),)
    id = Column(Integer, primary_key=True)
    session_id = Column(ForeignKey("sessions.id"), nullable=False)
    key = Column(String(24), nullable=False)
    note = Column(Text)
    skipped_reason = Column(Text)
    share_note = Column(Boolean, default=False)
    done_at = Column(DateTime(timezone=True))


class Photo(Base):
    __tablename__ = "photos"
    id = Column(String(16), primary_key=True, default=new_id)
    session_id = Column(ForeignKey("sessions.id"), nullable=False, index=True)
    step_key = Column(String(24), nullable=False)
    width = Column(Integer)
    height = Column(Integer)
    shared = Column(Boolean, default=False)   # visible to others working on the same model
    created_at = Column(DateTime(timezone=True), default=now)


class Detection(Base):
    """What an image model saw. A suggestion until a person accepts it."""
    __tablename__ = "detections"
    id = Column(String(16), primary_key=True, default=new_id)
    photo_id = Column(ForeignKey("photos.id", ondelete="CASCADE"), nullable=False, index=True)
    x = Column(Float); y = Column(Float); w = Column(Float); h = Column(Float)   # 0..1
    class_slug = Column(Text)
    text = Column(Text)            # markings read on the part
    confidence = Column(Float)
    provider = Column(Text)
    status = Column(String(10), default="pending")   # pending | accepted | rejected


class Manual(Base):
    __tablename__ = "manuals"
    id = Column(String(16), primary_key=True, default=new_id)
    workspace_id = Column(ForeignKey("workspaces.id"), nullable=False)
    model_id = Column(ForeignKey("device_models.id"), nullable=False, index=True)
    title = Column(Text, nullable=False)
    url = Column(Text)
    extracted_count = Column(Integer)
    created_at = Column(DateTime(timezone=True), default=now)


def init_db():
    Base.metadata.create_all(engine)
