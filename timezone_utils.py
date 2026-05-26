"""Utilitários de timezone — todo o sistema usa horário de Brasília (America/Sao_Paulo)."""
from datetime import datetime, date

try:
    from zoneinfo import ZoneInfo  # Python 3.9+
    BR_TZ = ZoneInfo("America/Sao_Paulo")
except Exception:  # fallback
    from datetime import timezone, timedelta
    BR_TZ = timezone(timedelta(hours=-3))


def now_br():
    """Datetime atual em horário de Brasília, naive (sem tzinfo) p/ armazenar no DB."""
    return datetime.now(BR_TZ).replace(tzinfo=None)


def today_br():
    return datetime.now(BR_TZ).date()
