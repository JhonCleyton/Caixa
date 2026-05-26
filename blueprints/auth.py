from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user

from extensions import db
from models import User
import audit as audit_helper

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password) and user.is_active:
            login_user(user, remember=remember)
            audit_helper.log("LOGIN", entity="Auth", entity_id=user.id,
                             details={"username": username, "success": True})
            flash(f"Bem-vindo(a), {user.name}!", "success")
            next_url = request.args.get("next") or url_for("main.dashboard")
            return redirect(next_url)
        audit_helper.log("LOGIN_FAIL", entity="Auth", entity_id=None,
                         details={"username": username, "success": False})
        flash("Usuário ou senha inválidos.", "danger")
    return render_template("auth/login.html")


@bp.route("/logout")
@login_required
def logout():
    audit_helper.log("LOGOUT", entity="Auth", entity_id=current_user.id,
                     details={"username": current_user.username})
    logout_user()
    flash("Sessão encerrada.", "info")
    return redirect(url_for("main.landing"))
