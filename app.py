from decimal import Decimal
from flask import Flask, render_template
from flask_login import current_user

from sqlalchemy import inspect, text

from config import Config
from extensions import db, login_manager
from models import User, CostCenter
from permissions import ROLE_ADMIN
import audit as audit_helper


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(uid):
        return User.query.get(int(uid))

    # Blueprints
    from blueprints.auth import bp as auth_bp
    from blueprints.main import bp as main_bp, compute_balance
    from blueprints.cost_centers import bp as cc_bp
    from blueprints.transactions import bp as tx_bp
    from blueprints.reports import bp as rp_bp
    from blueprints.audit_bp import bp as au_bp
    from blueprints.users import bp as users_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(cc_bp)
    app.register_blueprint(tx_bp)
    app.register_blueprint(rp_bp)
    app.register_blueprint(au_bp)
    app.register_blueprint(users_bp)

    # Filtros Jinja
    @app.template_filter("brl")
    def brl(value):
        try:
            v = Decimal(value or 0)
        except Exception:
            v = Decimal("0")
        s = f"{v:,.2f}"
        s = s.replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {s}"

    @app.template_filter("br_date")
    def br_date(value):
        if not value:
            return ""
        try:
            return value.strftime("%d/%m/%Y")
        except Exception:
            return str(value)

    @app.template_filter("br_dt")
    def br_dt(value):
        if not value:
            return ""
        try:
            return value.strftime("%d/%m/%Y %H:%M:%S")
        except Exception:
            return str(value)

    @app.context_processor
    def inject_globals():
        from timezone_utils import now_br
        balance = None
        if current_user.is_authenticated:
            try:
                balance = compute_balance()
            except Exception:
                balance = None
        return {"current_balance": balance, "current_year": now_br().year}

    @app.errorhandler(404)
    def not_found(e):
        return render_template("404.html"), 404

    with app.app_context():
        db.create_all()
        run_lightweight_migrations()
        seed_initial_data()

    return app


def run_lightweight_migrations():
    """Adiciona colunas novas em DBs SQLite criados antes do campo `role`."""
    insp = inspect(db.engine)
    if "users" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("users")}
        if "role" not in cols:
            with db.engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'visualizador' NOT NULL"))
            # promove qualquer is_admin=1 a role='admin'
            with db.engine.begin() as conn:
                conn.execute(text("UPDATE users SET role='admin' WHERE is_admin=1"))


def seed_initial_data():
    if not User.query.filter_by(username="Jhon Cleyton").first() and not User.query.filter_by(username="admin").first():
        admin = User(username="Jhon Cleyton", name="Jhon Cleyton", email="jhoncleyton@jhoncleyton.dev",
                     is_admin=True, role=ROLE_ADMIN, is_active_flag=True)
        admin.set_password("159422")
        db.session.add(admin)
    # garante que admins existentes tenham role coerente
    for u in User.query.filter_by(is_admin=True).all():
        if u.role != ROLE_ADMIN:
            u.role = ROLE_ADMIN
    # Centros de custo padrão
    defaults = [
        ("OVOS", "Venda de ovos (entrada principal do caixinha)"),
        ("ADM", "Despesas administrativas"),
        ("Manutenção", "Manutenções gerais"),
        ("Limpeza", "Material de limpeza"),
    ]
    for name, desc in defaults:
        if not CostCenter.query.filter(db.func.lower(CostCenter.name) == name.lower()).first():
            db.session.add(CostCenter(name=name, description=desc, active=True))
    db.session.commit()


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=3557, debug=True)
