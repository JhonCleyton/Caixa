from datetime import datetime, date, timedelta
from decimal import Decimal
from flask import Blueprint, render_template
from flask_login import login_required
from sqlalchemy import func

from extensions import db
from models import Transaction, CostCenter

bp = Blueprint("main", __name__)


@bp.route("/")
def landing():
    return render_template("landing.html")


def compute_balance():
    txs = Transaction.query.all()
    return sum((t.signed_amount for t in txs), Decimal("0"))


@bp.route("/dashboard")
@login_required
def dashboard():
    balance = compute_balance()
    today = date.today()
    start_month = today.replace(day=1)

    month_txs = Transaction.query.filter(Transaction.date >= start_month).all()
    month_in = sum((Decimal(t.effective_amount) for t in month_txs if t.type == "in"), Decimal("0"))
    month_out = sum((Decimal(t.effective_amount) for t in month_txs if t.type == "out"), Decimal("0"))

    pending = Transaction.query.filter_by(type="out", needs_settlement=True, settled=False).order_by(Transaction.date.desc()).all()
    last = Transaction.query.order_by(Transaction.date.desc(), Transaction.id.desc()).limit(10).all()

    # Gráfico últimos 30 dias
    days = [today - timedelta(days=i) for i in range(29, -1, -1)]
    daily_in = []
    daily_out = []
    for d in days:
        day_txs = [t for t in Transaction.query.filter(Transaction.date == d).all()]
        daily_in.append(float(sum((Decimal(t.effective_amount) for t in day_txs if t.type == "in"), Decimal("0"))))
        daily_out.append(float(sum((Decimal(t.effective_amount) for t in day_txs if t.type == "out"), Decimal("0"))))

    # Por centro de custo (mês)
    cc_data = {}
    for t in month_txs:
        key = t.cost_center.name if t.cost_center else "—"
        cc_data.setdefault(key, {"in": Decimal("0"), "out": Decimal("0")})
        if t.type == "in":
            cc_data[key]["in"] += Decimal(t.effective_amount)
        else:
            cc_data[key]["out"] += Decimal(t.effective_amount)

    return render_template(
        "dashboard.html",
        balance=balance,
        month_in=month_in,
        month_out=month_out,
        pending=pending,
        last=last,
        chart_labels=[d.strftime("%d/%m") for d in days],
        chart_in=daily_in,
        chart_out=daily_out,
        cc_data=cc_data,
    )
