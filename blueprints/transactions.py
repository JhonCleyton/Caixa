from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from sqlalchemy import or_

from extensions import db
from models import Transaction, CostCenter
from timezone_utils import now_br, today_br
from permissions import editor_required
import audit as audit_helper

bp = Blueprint("transactions", __name__, url_prefix="/lancamentos")


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_decimal(s):
    if s is None or s == "":
        return Decimal("0")
    s = str(s).replace(".", "").replace(",", ".") if "," in str(s) else str(s)
    try:
        return Decimal(s)
    except InvalidOperation:
        return Decimal("0")


@bp.route("/")
@login_required
def index():
    q = Transaction.query
    # filtros
    start = parse_date(request.args.get("start"))
    end = parse_date(request.args.get("end"))
    cc_id = request.args.get("cost_center_id", type=int)
    ttype = request.args.get("type")
    search = (request.args.get("q") or "").strip()
    pending_only = request.args.get("pending") == "1"

    if start:
        q = q.filter(Transaction.date >= start)
    if end:
        q = q.filter(Transaction.date <= end)
    if cc_id:
        q = q.filter(Transaction.cost_center_id == cc_id)
    if ttype in ("in", "out"):
        q = q.filter(Transaction.type == ttype)
    if pending_only:
        q = q.filter(Transaction.type == "out", Transaction.needs_settlement == True, Transaction.settled == False)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Transaction.description.ilike(like),
                         Transaction.nf.ilike(like),
                         Transaction.purchase_order.ilike(like),
                         Transaction.notes.ilike(like)))

    items = q.order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    cost_centers = CostCenter.query.order_by(CostCenter.name).all()

    audit_helper.log("VIEW", entity="Transaction",
                     details={"page": "list", "filters": dict(request.args)})

    total_in = sum((Decimal(t.effective_amount) for t in items if t.type == "in"), Decimal("0"))
    total_out = sum((Decimal(t.effective_amount) for t in items if t.type == "out"), Decimal("0"))

    return render_template("transactions/list.html",
                           items=items,
                           cost_centers=cost_centers,
                           total_in=total_in,
                           total_out=total_out,
                           filters=request.args)


@bp.route("/novo", methods=["GET", "POST"])
@login_required
@editor_required
def create():
    cost_centers = CostCenter.query.filter_by(active=True).order_by(CostCenter.name).all()
    if request.method == "POST":
        ttype = request.form.get("type")
        if ttype not in ("in", "out"):
            flash("Tipo inválido.", "danger")
            return redirect(url_for("transactions.create"))
        try:
            t = Transaction(
                date=parse_date(request.form.get("date")) or today_br(),
                description=(request.form.get("description") or "").strip(),
                cost_center_id=int(request.form.get("cost_center_id")),
                issue_date=parse_date(request.form.get("issue_date")),
                nf=(request.form.get("nf") or "").strip() or None,
                purchase_order=(request.form.get("purchase_order") or "").strip() or None,
                type=ttype,
                amount=parse_decimal(request.form.get("amount")),
                notes=(request.form.get("notes") or "").strip() or None,
                needs_settlement=(ttype == "out" and bool(request.form.get("needs_settlement"))),
                created_by_id=current_user.id,
            )
        except Exception as e:
            flash(f"Erro ao criar lançamento: {e}", "danger")
            return render_template("transactions/form.html", item=None, cost_centers=cost_centers)
        if not t.description:
            flash("Descrição é obrigatória.", "danger")
            return render_template("transactions/form.html", item=None, cost_centers=cost_centers)
        db.session.add(t)
        db.session.commit()
        audit_helper.log("CREATE", entity="Transaction", entity_id=t.id,
                         details=audit_helper.model_to_dict(t))
        flash("Lançamento criado.", "success")
        return redirect(url_for("transactions.index"))
    return render_template("transactions/form.html", item=None, cost_centers=cost_centers)


@bp.route("/<int:tx_id>/editar", methods=["GET", "POST"])
@login_required
@editor_required
def edit(tx_id):
    t = Transaction.query.get_or_404(tx_id)
    cost_centers = CostCenter.query.filter_by(active=True).order_by(CostCenter.name).all()
    if request.method == "POST":
        before = audit_helper.model_to_dict(t)
        t.date = parse_date(request.form.get("date")) or t.date
        t.description = (request.form.get("description") or t.description).strip()
        t.cost_center_id = int(request.form.get("cost_center_id"))
        t.issue_date = parse_date(request.form.get("issue_date"))
        t.nf = (request.form.get("nf") or "").strip() or None
        t.purchase_order = (request.form.get("purchase_order") or "").strip() or None
        t.amount = parse_decimal(request.form.get("amount"))
        t.notes = (request.form.get("notes") or "").strip() or None
        if t.type == "out":
            t.needs_settlement = bool(request.form.get("needs_settlement"))
        db.session.commit()
        after = audit_helper.model_to_dict(t)
        audit_helper.log("UPDATE", entity="Transaction", entity_id=t.id,
                         details={"changes": audit_helper.diff_dicts(before, after)})
        flash("Lançamento atualizado.", "success")
        return redirect(url_for("transactions.index"))
    return render_template("transactions/form.html", item=t, cost_centers=cost_centers)


@bp.route("/<int:tx_id>/excluir", methods=["POST"])
@login_required
@editor_required
def delete(tx_id):
    t = Transaction.query.get_or_404(tx_id)
    snap = audit_helper.model_to_dict(t)
    db.session.delete(t)
    db.session.commit()
    audit_helper.log("DELETE", entity="Transaction", entity_id=tx_id, snapshot=snap)
    flash("Lançamento excluído.", "success")
    return redirect(url_for("transactions.index"))


@bp.route("/<int:tx_id>/acerto", methods=["GET", "POST"])
@login_required
@editor_required
def settle(tx_id):
    t = Transaction.query.get_or_404(tx_id)
    if t.type != "out":
        flash("Apenas saídas podem ter acerto de contas.", "warning")
        return redirect(url_for("transactions.index"))
    if request.method == "POST":
        kind = request.form.get("kind")  # 'devolucao' ou 'reembolso'
        value = parse_decimal(request.form.get("value"))
        notes = (request.form.get("settlement_notes") or "").strip() or None
        if value < 0:
            flash("Valor inválido.", "danger")
            return render_template("transactions/settle.html", item=t)
        before = audit_helper.model_to_dict(t)
        if kind == "devolucao":
            t.settlement_adjustment = value  # positivo: reduz saída
        elif kind == "reembolso":
            t.settlement_adjustment = -value  # negativo: aumenta saída
        else:
            t.settlement_adjustment = Decimal("0")
        t.settled = True
        t.settled_at = now_br()
        t.settlement_notes = notes
        t.needs_settlement = True
        db.session.commit()
        after = audit_helper.model_to_dict(t)
        audit_helper.log("SETTLE", entity="Transaction", entity_id=t.id,
                         details={"kind": kind, "value": str(value),
                                  "changes": audit_helper.diff_dicts(before, after)})
        flash("Acerto de contas registrado.", "success")
        return redirect(url_for("transactions.index"))
    return render_template("transactions/settle.html", item=t)


@bp.route("/<int:tx_id>/desfazer-acerto", methods=["POST"])
@login_required
@editor_required
def unsettle(tx_id):
    t = Transaction.query.get_or_404(tx_id)
    before = audit_helper.model_to_dict(t)
    t.settled = False
    t.settled_at = None
    t.settlement_adjustment = None
    t.settlement_notes = None
    db.session.commit()
    after = audit_helper.model_to_dict(t)
    audit_helper.log("UNSETTLE", entity="Transaction", entity_id=t.id,
                     details={"changes": audit_helper.diff_dicts(before, after)})
    flash("Acerto desfeito.", "info")
    return redirect(url_for("transactions.index"))
