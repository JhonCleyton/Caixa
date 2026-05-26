from datetime import datetime
from decimal import Decimal
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import Numeric

from extensions import db
from timezone_utils import now_br, today_br
from permissions import ROLE_ADMIN, ROLE_FINANCE, ROLE_VIEWER


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)  # legado
    role = db.Column(db.String(20), default=ROLE_VIEWER, nullable=False)
    is_active_flag = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_br)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)

    @property
    def is_active(self):
        return self.is_active_flag

    @property
    def can_edit(self):
        return self.role in (ROLE_ADMIN, ROLE_FINANCE)

    @property
    def can_admin(self):
        return self.role == ROLE_ADMIN


class CostCenter(db.Model):
    __tablename__ = "cost_centers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.String(255))
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_br)

    transactions = db.relationship("Transaction", back_populates="cost_center")

    @property
    def is_ovos(self):
        return self.name.strip().upper() == "OVOS"


class Transaction(db.Model):
    """Lançamento do caixinha. type='in' (entrada) ou 'out' (saída)."""
    __tablename__ = "transactions"
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=today_br)
    description = db.Column(db.String(255), nullable=False)
    cost_center_id = db.Column(db.Integer, db.ForeignKey("cost_centers.id"), nullable=False)
    issue_date = db.Column(db.Date, nullable=True)  # emissão
    nf = db.Column(db.String(60), nullable=True)
    purchase_order = db.Column(db.String(60), nullable=True)
    type = db.Column(db.String(3), nullable=False)  # 'in' ou 'out'
    amount = db.Column(Numeric(14, 2), nullable=False, default=0)  # valor original (entrada ou saída)
    notes = db.Column(db.Text)

    # Acerto de contas (apenas para saídas)
    needs_settlement = db.Column(db.Boolean, default=False, nullable=False)
    settled = db.Column(db.Boolean, default=False, nullable=False)
    settled_at = db.Column(db.DateTime, nullable=True)
    # ajuste do acerto: positivo = devolução (sobra), negativo = reembolso (gastou a mais)
    settlement_adjustment = db.Column(Numeric(14, 2), nullable=True)
    settlement_notes = db.Column(db.Text)

    created_at = db.Column(db.DateTime, default=now_br)
    updated_at = db.Column(db.DateTime, default=now_br, onupdate=now_br)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    cost_center = db.relationship("CostCenter", back_populates="transactions")
    created_by = db.relationship("User")

    @property
    def effective_amount(self):
        """Valor que realmente impacta o caixa após acerto."""
        amt = Decimal(self.amount or 0)
        if self.type == "out" and self.settled and self.settlement_adjustment is not None:
            # adjustment positivo (devolução) reduz a saída; negativo (reembolso) aumenta.
            return amt - Decimal(self.settlement_adjustment)
        return amt

    @property
    def signed_amount(self):
        eff = self.effective_amount
        return eff if self.type == "in" else -eff


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=now_br, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    username = db.Column(db.String(80))
    action = db.Column(db.String(60), index=True)  # LOGIN, LOGOUT, CREATE, UPDATE, DELETE, SETTLE, VIEW...
    entity = db.Column(db.String(60), index=True)  # Transaction, CostCenter, User, Auth, Filter...
    entity_id = db.Column(db.String(60), index=True)
    ip = db.Column(db.String(64))
    user_agent = db.Column(db.String(255))
    method = db.Column(db.String(10))
    path = db.Column(db.String(255))
    details = db.Column(db.Text)  # JSON com payload/diff
    snapshot = db.Column(db.Text)  # snapshot completo no caso de delete

    user = db.relationship("User")
