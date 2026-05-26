from datetime import datetime
from flask import Blueprint, render_template, request
from flask_login import login_required
from sqlalchemy import or_

from extensions import db
from models import AuditLog, User
from permissions import admin_required
import audit as audit_helper

bp = Blueprint("audit", __name__, url_prefix="/auditoria")


def parse_dt(s, end=False):
    if not s:
        return None
    try:
        d = datetime.strptime(s, "%Y-%m-%d")
        if end:
            d = d.replace(hour=23, minute=59, second=59)
        return d
    except ValueError:
        return None


@bp.route("/")
@login_required
@admin_required
def index():
    q = AuditLog.query
    start = parse_dt(request.args.get("start"))
    end = parse_dt(request.args.get("end"), end=True)
    user = (request.args.get("user") or "").strip()
    action = (request.args.get("action") or "").strip()
    entity = (request.args.get("entity") or "").strip()
    entity_id = (request.args.get("entity_id") or "").strip()
    ip = (request.args.get("ip") or "").strip()
    text = (request.args.get("q") or "").strip()

    if start:
        q = q.filter(AuditLog.timestamp >= start)
    if end:
        q = q.filter(AuditLog.timestamp <= end)
    if user:
        q = q.filter(AuditLog.username.ilike(f"%{user}%"))
    if action:
        q = q.filter(AuditLog.action == action)
    if entity:
        q = q.filter(AuditLog.entity == entity)
    if entity_id:
        q = q.filter(AuditLog.entity_id == entity_id)
    if ip:
        q = q.filter(AuditLog.ip.ilike(f"%{ip}%"))
    if text:
        like = f"%{text}%"
        q = q.filter(or_(AuditLog.details.ilike(like),
                         AuditLog.snapshot.ilike(like),
                         AuditLog.path.ilike(like)))

    page = request.args.get("page", 1, type=int)
    per = 50
    pagination = q.order_by(AuditLog.timestamp.desc()).paginate(page=page, per_page=per, error_out=False)

    actions = [r[0] for r in db.session.query(AuditLog.action).distinct().all() if r[0]]
    entities = [r[0] for r in db.session.query(AuditLog.entity).distinct().all() if r[0]]

    audit_helper.log("VIEW", entity="Audit",
                     details={"filters": dict(request.args)})
    return render_template("audit/index.html",
                           pagination=pagination,
                           items=pagination.items,
                           actions=actions,
                           entities=entities,
                           filters=request.args)


@bp.route("/<int:log_id>")
@login_required
@admin_required
def detail(log_id):
    item = AuditLog.query.get_or_404(log_id)
    audit_helper.log("VIEW", entity="Audit", entity_id=log_id)
    return render_template("audit/detail.html", item=item)
