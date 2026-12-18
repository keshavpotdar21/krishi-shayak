from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from backend.app.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Farmer(Base):
    __tablename__ = "farmers"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(32), unique=True, index=True, nullable=False)
    phone_masked = Column(String(32), nullable=False)
    language = Column(String(8), default="kn", nullable=False)
    name = Column(String(120), default="")
    village = Column(String(120), default="")
    hobli = Column(String(120), default="")
    taluk = Column(String(120), default="")
    district = Column(String(120), default="")
    consent_at = Column(DateTime(timezone=True), nullable=True)
    consent_scope = Column(String(120), default="")
    status = Column(String(32), default="active")
    dialogue_state = Column(String(32), default="LANGUAGE")
    dialogue_context_json = Column(Text, default="{}")
    created_at = Column(DateTime(timezone=True), default=utc_now)

    profile = relationship("FarmerProfile", back_populates="farmer", uselist=False, cascade="all, delete-orphan")


class FarmerProfile(Base):
    __tablename__ = "farmer_profiles"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), unique=True, nullable=False)
    land_acres = Column(Float, nullable=True)
    crops_json = Column(Text, default="[]")
    category = Column(String(32), default="General")
    gender = Column(String(16), default="")
    age = Column(Integer, nullable=True)
    irrigation = Column(String(32), nullable=True)
    has_bank_account = Column(Boolean, nullable=True)
    has_enterprise = Column(Boolean, default=False)
    is_govt_employee = Column(Boolean, default=False)
    source = Column(String(32), default="self_declared")
    trust_levels_json = Column(Text, default="{}")
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    farmer = relationship("Farmer", back_populates="profile")


class SchemeRecord(Base):
    __tablename__ = "schemes"

    id = Column(String(64), primary_key=True)
    name_en = Column(String(200), nullable=False)
    name_kn = Column(String(200), nullable=False)
    department = Column(String(200), default="")
    source_url = Column(String(300), default="")
    last_verified = Column(String(32), default="")
    verify = Column(Boolean, default=True)
    yaml_content = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class MatchRecord(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), index=True, nullable=False)
    scheme_id = Column(String(64), index=True, nullable=False)
    status = Column(String(32), nullable=False)
    reasons_json = Column(Text, default="[]")
    missing_json = Column(Text, default="[]")
    confidence = Column(Float, default=1.0)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class MessageLog(Base):
    __tablename__ = "message_logs"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), index=True, nullable=False)
    channel = Column(String(32), nullable=False)
    direction = Column(String(16), nullable=False)
    template_id = Column(String(64), default="")
    body = Column(Text, nullable=False)
    delivery_status = Column(String(32), default="sent")
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class NotificationJob(Base):
    __tablename__ = "notification_jobs"

    id = Column(Integer, primary_key=True, index=True)
    scheme_id = Column(String(64), index=True, nullable=False)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), index=True, nullable=False)
    step = Column(String(32), default="whatsapp")
    state = Column(String(32), default="pending")
    attempts = Column(Integer, default=0)
    next_run_at = Column(DateTime(timezone=True), default=utc_now)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ContentItem(Base):
    __tablename__ = "content_items"

    id = Column(Integer, primary_key=True, index=True)
    scheme_id = Column(String(64), index=True, nullable=False)
    type = Column(String(32), default="script")
    lang = Column(String(8), default="kn")
    draft = Column(Text, nullable=False)
    status = Column(String(32), default="draft")
    approved_by = Column(String(64), default="")
    media_path = Column(String(300), default="")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ApplicationRecord(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), index=True, nullable=False)
    scheme_id = Column(String(64), index=True, nullable=False)
    status = Column(String(32), default="not_started")
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class SupportCase(Base):
    __tablename__ = "cases"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), index=True, nullable=False)
    transcript_json = Column(Text, default="[]")
    assigned_officer = Column(String(64), default="officer")
    status = Column(String(32), default="open")
    resolution = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ConsentLog(Base):
    __tablename__ = "consent_logs"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, index=True, nullable=False)
    action = Column(String(32), nullable=False)
    scope = Column(String(120), default="")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String(64), default="system")
    action = Column(String(64), nullable=False)
    entity_type = Column(String(64), default="")
    entity_id = Column(String(64), default="")
    details_json = Column(Text, default="{}")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class CallSession(Base):
    __tablename__ = "call_sessions"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, nullable=True)
    phone = Column(String(32), nullable=False)
    direction = Column(String(16), default="inbound")
    language = Column(String(8), default="kn")
    state = Column(String(32), default="GREET")
    transcript_json = Column(Text, default="[]")
    status = Column(String(32), default="active")
    created_at = Column(DateTime(timezone=True), default=utc_now)
