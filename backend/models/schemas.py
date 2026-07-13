"""SQLAlchemy ORM models for LIFELINE.

Tables represent the raw financial artifacts of an MSME plus a persistent record
of every agent run so orchestrator results can be served from cache.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import relationship

from .db import Base


class MSME(Base):
    """A Micro/Small/Medium Enterprise entity as seen across GST/PAN/Udyam."""

    __tablename__ = "msmes"

    id = Column(Integer, primary_key=True)
    slug = Column(String, unique=True, nullable=False)
    legal_name = Column(String, nullable=False)
    pan_name = Column(String, nullable=False)
    gst_name = Column(String, nullable=False)
    udyam_name = Column(String, nullable=False)
    pan = Column(String, nullable=False)
    gstin = Column(String, nullable=True)
    udyam_id = Column(String, nullable=True)
    sector = Column(String, nullable=False)
    location = Column(String, nullable=False)
    opening_balance = Column(Float, nullable=False, default=0.0)
    thin_file = Column(Integer, nullable=False, default=0)
    persona_tag = Column(String, nullable=False)
    borrower_profile = Column(String, nullable=False, default="trader")

    transactions = relationship("Transaction", back_populates="msme", cascade="all, delete-orphan")
    gst_filings = relationship("GSTFiling", back_populates="msme", cascade="all, delete-orphan")
    invoices = relationship("Invoice", back_populates="msme", cascade="all, delete-orphan")
    epfo_records = relationship("EPFORecord", back_populates="msme", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="msme", cascade="all, delete-orphan")


class Transaction(Base):
    """A bank transaction on the MSME's operating account."""

    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    msme_id = Column(Integer, ForeignKey("msmes.id"), nullable=False)
    date = Column(Date, nullable=False)
    amount = Column(Float, nullable=False)
    direction = Column(String, nullable=False)
    counterparty = Column(String, nullable=False)
    counterparty_account = Column(String, nullable=True)
    channel = Column(String, nullable=False)
    is_bounce = Column(Integer, nullable=False, default=0)

    msme = relationship("MSME", back_populates="transactions")


class GSTFiling(Base):
    """A monthly GSTR-3B style filing record."""

    __tablename__ = "gst_filings"

    id = Column(Integer, primary_key=True)
    msme_id = Column(Integer, ForeignKey("msmes.id"), nullable=False)
    period = Column(String, nullable=False)
    turnover_declared = Column(Float, nullable=False)
    due_date = Column(Date, nullable=False)
    filing_date = Column(Date, nullable=True)

    msme = relationship("MSME", back_populates="gst_filings")


class Invoice(Base):
    """An invoice raised by the MSME on a buyer."""

    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True)
    msme_id = Column(Integer, ForeignKey("msmes.id"), nullable=False)
    buyer = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    issue_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    paid_date = Column(Date, nullable=True)

    msme = relationship("MSME", back_populates="invoices")


class EPFORecord(Base):
    """A monthly EPFO / payroll contribution record."""

    __tablename__ = "epfo_records"

    id = Column(Integer, primary_key=True)
    msme_id = Column(Integer, ForeignKey("msmes.id"), nullable=False)
    period = Column(String, nullable=False)
    headcount = Column(Integer, nullable=False)
    total_wages = Column(Float, nullable=False)
    contribution = Column(Float, nullable=False)
    filing_date = Column(Date, nullable=True)

    msme = relationship("MSME", back_populates="epfo_records")


class AgentRun(Base):
    """Persisted output of a single agent invocation."""

    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True)
    msme_id = Column(Integer, ForeignKey("msmes.id"), nullable=False)
    agent = Column(String, nullable=False)
    status = Column(String, nullable=False)
    duration_ms = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    result = Column(JSON, nullable=False, default=dict)

    msme = relationship("MSME", back_populates="agent_runs")
