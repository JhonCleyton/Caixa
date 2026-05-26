"""Helpers de auditoria."""
import json
from datetime import datetime, date
from decimal import Decimal
from flask import request
from flask_login import current_user

from extensions import db
from models import AuditLog


def _default(o):
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return str(o)
    return str(o)


def _serialize(data):
    if data is None:
        return None
    try:
        return json.dumps(data, default=_default, ensure_ascii=False)
    except Exception:
        return str(data)


def model_to_dict(obj):
    if obj is None:
        return None
    out = {}
    for c in obj.__table__.columns:
        v = getattr(obj, c.name)
        if isinstance(v, (datetime, date)):
            v = v.isoformat()
        elif isinstance(v, Decimal):
            v = str(v)
        out[c.name] = v
    return out


def log(action, entity=None, entity_id=None, details=None, snapshot=None):
    try:
        ip = request.headers.get("X-Forwarded-For", request.remote_addr) if request else None
        ua = request.headers.get("User-Agent", "")[:255] if request else None
        method = request.method if request else None
        path = request.path if request else None
    except RuntimeError:
        ip = ua = method = path = None

    user_id = None
    username = None
    try:
        if current_user and current_user.is_authenticated:
            user_id = current_user.id
            username = current_user.username
    except Exception:
        pass

    entry = AuditLog(
        user_id=user_id,
        username=username,
        action=action,
        entity=entity,
        entity_id=str(entity_id) if entity_id is not None else None,
        ip=ip,
        user_agent=ua,
        method=method,
        path=path,
        details=_serialize(details),
        snapshot=_serialize(snapshot),
    )
    db.session.add(entry)
    db.session.commit()
    return entry


def diff_dicts(before, after):
    """Retorna dict com chaves alteradas."""
    if not before:
        return after
    changes = {}
    keys = set(before.keys()) | set(after.keys())
    for k in keys:
        if before.get(k) != after.get(k):
            changes[k] = {"from": before.get(k), "to": after.get(k)}
    return changes
