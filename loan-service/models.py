"""Tabelele din PostgreSQL (sectiunea 6 din M1), mapate cu SQLAlchemy (ORM - cerinta 3).

Pentru M2 se foloseste doar User. Restul sunt definite acum ca tabelele sa existe
si se folosesc in M3.
"""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    # id-ul vine din Keycloak (campul "sub" din token), nu il generam noi
    id = db.Column(db.String(36), primary_key=True)
    username = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255))
    # neverificat | activ | marcat | blocat
    status = db.Column(db.String(20), nullable=False, default="neverificat")
    wallet_address = db.Column(db.String(42), unique=True)
    verification_requested = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "status": self.status,
            "wallet_address": self.wallet_address,
            "verification_requested": self.verification_requested,
            "created_at": self.created_at.isoformat(),
        }


class LoanRequest(db.Model):
    __tablename__ = "loan_requests"

    id = db.Column(db.Integer, primary_key=True)
    offer_id = db.Column(db.Integer, nullable=False)  # id-ul ofertei din contract
    borrower_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    amount = db.Column(db.Numeric(20, 2), nullable=False)
    duration_months = db.Column(db.Integer, nullable=False)
    # in_asteptare | aprobata | finantata | respinsa | esuata
    status = db.Column(db.String(20), nullable=False, default="in_asteptare")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)


class ChainTransaction(db.Model):
    __tablename__ = "chain_transactions"

    # id unic al cererii, trimis si contractului (protectia la executari duble)
    request_id = db.Column(db.String(66), primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"))
    type = db.Column(db.String(30), nullable=False)
    tx_hash = db.Column(db.String(66), unique=True)
    # trimisa | confirmata | esuata
    status = db.Column(db.String(20), nullable=False, default="trimisa")
    block_number = db.Column(db.BigInteger)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)


class ChainEvent(db.Model):
    __tablename__ = "chain_events"
    # un eveniment e identificat de (hash tranzactie, pozitie) -> procesat o singura data
    __table_args__ = (db.UniqueConstraint("tx_hash", "log_index"),)

    id = db.Column(db.Integer, primary_key=True)
    tx_hash = db.Column(db.String(66), nullable=False)
    log_index = db.Column(db.Integer, nullable=False)
    block_number = db.Column(db.BigInteger, nullable=False)
    type = db.Column(db.String(50), nullable=False)
    data = db.Column(db.JSON, nullable=False)


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
    read = db.Column(db.Boolean, nullable=False, default=False)


class Dispute(db.Model):
    __tablename__ = "disputes"

    id = db.Column(db.Integer, primary_key=True)
    loan_id = db.Column(db.Integer, nullable=False)  # id-ul imprumutului din contract
    opened_by = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    # deschis | rezolvat | respins
    status = db.Column(db.String(20), nullable=False, default="deschis")
    resolution = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
