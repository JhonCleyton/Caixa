"""Decoradores de permissão por papel."""
from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user

ROLE_ADMIN = "admin"
ROLE_FINANCE = "financeiro"
ROLE_VIEWER = "visualizador"

ALL_ROLES = [ROLE_ADMIN, ROLE_FINANCE, ROLE_VIEWER]
ROLE_LABELS = {
    ROLE_ADMIN: "Administrador",
    ROLE_FINANCE: "Financeiro",
    ROLE_VIEWER: "Visualizador",
}


def has_role(*roles):
    return current_user.is_authenticated and getattr(current_user, "role", None) in roles


def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                flash("Você não tem permissão para acessar esta página.", "danger")
                # tenta voltar ao dashboard
                return redirect(url_for("main.dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def admin_required(fn):
    return role_required(ROLE_ADMIN)(fn)


def editor_required(fn):
    """Admin ou Financeiro podem editar."""
    return role_required(ROLE_ADMIN, ROLE_FINANCE)(fn)
