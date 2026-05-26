from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user

from extensions import db
from models import User
from permissions import admin_required, ALL_ROLES, ROLE_LABELS, ROLE_ADMIN, ROLE_VIEWER
import audit as audit_helper

bp = Blueprint("users", __name__, url_prefix="/usuarios")


@bp.route("/perfil", methods=["GET", "POST"])
@login_required
def profile():
    """Qualquer usuário logado pode editar seus próprios dados e senha."""
    u = current_user
    if request.method == "POST":
        before = audit_helper.model_to_dict(u)
        before.pop("password_hash", None)

        u.name = (request.form.get("name") or u.name).strip()
        new_email = (request.form.get("email") or "").strip() or None
        # checa duplicidade de e-mail
        if new_email and new_email != u.email:
            if User.query.filter(User.email == new_email, User.id != u.id).first():
                flash("Já existe outro usuário com este e-mail.", "danger")
                return redirect(url_for("users.profile"))
        u.email = new_email

        # troca de senha — exige senha atual + confirmação
        current_pw = request.form.get("current_password") or ""
        new_pw = request.form.get("new_password") or ""
        confirm_pw = request.form.get("confirm_password") or ""
        password_changed = False

        if new_pw or confirm_pw or current_pw:
            if not u.check_password(current_pw):
                flash("Senha atual incorreta.", "danger")
                return redirect(url_for("users.profile"))
            if len(new_pw) < 4:
                flash("A nova senha deve ter pelo menos 4 caracteres.", "warning")
                return redirect(url_for("users.profile"))
            if new_pw != confirm_pw:
                flash("A confirmação não confere com a nova senha.", "warning")
                return redirect(url_for("users.profile"))
            u.set_password(new_pw)
            password_changed = True

        db.session.commit()
        after = audit_helper.model_to_dict(u)
        after.pop("password_hash", None)
        details = {"changes": audit_helper.diff_dicts(before, after), "self_edit": True}
        if password_changed:
            details["password_changed"] = True
        audit_helper.log("UPDATE", entity="User", entity_id=u.id, details=details)
        flash("Perfil atualizado com sucesso.", "success")
        return redirect(url_for("users.profile"))

    return render_template("users/profile.html", user=u)


@bp.route("/")
@login_required
@admin_required
def index():
    items = User.query.order_by(User.name).all()
    audit_helper.log("VIEW", entity="User", details={"page": "list"})
    return render_template("users/list.html", items=items, role_labels=ROLE_LABELS)


@bp.route("/novo", methods=["GET", "POST"])
@login_required
@admin_required
def create():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip() or None
        role = request.form.get("role") or ROLE_VIEWER
        password = request.form.get("password") or ""
        active = bool(request.form.get("active"))

        if not username or not name or not password:
            flash("Usuário, nome e senha são obrigatórios.", "danger")
            return render_template("users/form.html", item=None, roles=ALL_ROLES, role_labels=ROLE_LABELS)
        if role not in ALL_ROLES:
            role = ROLE_VIEWER
        if User.query.filter_by(username=username).first():
            flash("Já existe um usuário com este login.", "danger")
            return render_template("users/form.html", item=None, roles=ALL_ROLES, role_labels=ROLE_LABELS)

        u = User(username=username, name=name, email=email, role=role,
                 is_admin=(role == ROLE_ADMIN), is_active_flag=active)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        snap = audit_helper.model_to_dict(u)
        snap.pop("password_hash", None)
        audit_helper.log("CREATE", entity="User", entity_id=u.id, details=snap)
        flash("Usuário criado.", "success")
        return redirect(url_for("users.index"))
    return render_template("users/form.html", item=None, roles=ALL_ROLES, role_labels=ROLE_LABELS)


@bp.route("/<int:user_id>/editar", methods=["GET", "POST"])
@login_required
@admin_required
def edit(user_id):
    u = User.query.get_or_404(user_id)
    if request.method == "POST":
        before = audit_helper.model_to_dict(u)
        before.pop("password_hash", None)

        u.name = (request.form.get("name") or u.name).strip()
        u.email = (request.form.get("email") or "").strip() or None
        new_role = request.form.get("role") or u.role
        if new_role in ALL_ROLES:
            # Não permite o admin se rebaixar e ficar sem nenhum admin no sistema
            if u.id == current_user.id and u.role == ROLE_ADMIN and new_role != ROLE_ADMIN:
                others = User.query.filter(User.role == ROLE_ADMIN, User.id != u.id, User.is_active_flag == True).count()
                if others == 0:
                    flash("Você é o único administrador ativo. Crie outro admin antes de rebaixar este.", "warning")
                    return redirect(url_for("users.edit", user_id=u.id))
            u.role = new_role
            u.is_admin = (new_role == ROLE_ADMIN)
        u.is_active_flag = bool(request.form.get("active"))

        new_password = request.form.get("password") or ""
        if new_password:
            u.set_password(new_password)

        db.session.commit()
        after = audit_helper.model_to_dict(u)
        after.pop("password_hash", None)
        details = {"changes": audit_helper.diff_dicts(before, after)}
        if new_password:
            details["password_changed"] = True
        audit_helper.log("UPDATE", entity="User", entity_id=u.id, details=details)
        flash("Usuário atualizado.", "success")
        return redirect(url_for("users.index"))
    return render_template("users/form.html", item=u, roles=ALL_ROLES, role_labels=ROLE_LABELS)


@bp.route("/<int:user_id>/excluir", methods=["POST"])
@login_required
@admin_required
def delete(user_id):
    u = User.query.get_or_404(user_id)
    if u.id == current_user.id:
        flash("Você não pode excluir a si mesmo.", "warning")
        return redirect(url_for("users.index"))
    if u.role == ROLE_ADMIN:
        others = User.query.filter(User.role == ROLE_ADMIN, User.id != u.id, User.is_active_flag == True).count()
        if others == 0:
            flash("Não é possível excluir o último administrador ativo.", "warning")
            return redirect(url_for("users.index"))
    snap = audit_helper.model_to_dict(u)
    snap.pop("password_hash", None)
    db.session.delete(u)
    db.session.commit()
    audit_helper.log("DELETE", entity="User", entity_id=user_id, snapshot=snap)
    flash("Usuário excluído.", "success")
    return redirect(url_for("users.index"))
