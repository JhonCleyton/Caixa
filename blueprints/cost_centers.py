from flask import Blueprint, render_template, redirect, url_for, request, flash, abort
from flask_login import login_required, current_user

from extensions import db
from models import CostCenter, Transaction
from permissions import editor_required
import audit as audit_helper

bp = Blueprint("cost_centers", __name__, url_prefix="/centros-de-custo")


@bp.route("/")
@login_required
def index():
    items = CostCenter.query.order_by(CostCenter.name).all()
    audit_helper.log("VIEW", entity="CostCenter", details={"page": "list"})
    return render_template("cost_centers/list.html", items=items)


@bp.route("/novo", methods=["GET", "POST"])
@login_required
@editor_required
def create():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        description = (request.form.get("description") or "").strip()
        active = bool(request.form.get("active"))
        if not name:
            flash("Nome é obrigatório.", "danger")
            return render_template("cost_centers/form.html", item=None)
        if CostCenter.query.filter(db.func.lower(CostCenter.name) == name.lower()).first():
            flash("Já existe um centro de custo com este nome.", "danger")
            return render_template("cost_centers/form.html", item=None)
        cc = CostCenter(name=name, description=description, active=active)
        db.session.add(cc)
        db.session.commit()
        audit_helper.log("CREATE", entity="CostCenter", entity_id=cc.id,
                         details=audit_helper.model_to_dict(cc))
        flash("Centro de custo criado.", "success")
        return redirect(url_for("cost_centers.index"))
    return render_template("cost_centers/form.html", item=None)


@bp.route("/<int:cc_id>/editar", methods=["GET", "POST"])
@login_required
@editor_required
def edit(cc_id):
    cc = CostCenter.query.get_or_404(cc_id)
    if request.method == "POST":
        before = audit_helper.model_to_dict(cc)
        cc.name = (request.form.get("name") or cc.name).strip()
        cc.description = (request.form.get("description") or "").strip()
        cc.active = bool(request.form.get("active"))
        db.session.commit()
        after = audit_helper.model_to_dict(cc)
        audit_helper.log("UPDATE", entity="CostCenter", entity_id=cc.id,
                         details={"changes": audit_helper.diff_dicts(before, after)})
        flash("Centro de custo atualizado.", "success")
        return redirect(url_for("cost_centers.index"))
    return render_template("cost_centers/form.html", item=cc)


@bp.route("/<int:cc_id>/excluir", methods=["POST"])
@login_required
@editor_required
def delete(cc_id):
    cc = CostCenter.query.get_or_404(cc_id)
    if Transaction.query.filter_by(cost_center_id=cc.id).count() > 0:
        flash("Não é possível excluir: existem lançamentos vinculados. Desative-o.", "warning")
        return redirect(url_for("cost_centers.index"))
    snap = audit_helper.model_to_dict(cc)
    db.session.delete(cc)
    db.session.commit()
    audit_helper.log("DELETE", entity="CostCenter", entity_id=cc_id, snapshot=snap)
    flash("Centro de custo excluído.", "success")
    return redirect(url_for("cost_centers.index"))
