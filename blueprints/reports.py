from datetime import datetime, date
from decimal import Decimal
from io import BytesIO
from flask import Blueprint, render_template, request, send_file
from flask_login import login_required

from extensions import db
from models import Transaction, CostCenter
from config import Config
import audit as audit_helper

bp = Blueprint("reports", __name__, url_prefix="/relatorios")


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def filter_query(args):
    q = Transaction.query
    start = parse_date(args.get("start"))
    end = parse_date(args.get("end"))
    cc_id = args.get("cost_center_id", type=int)
    ttype = args.get("type")
    if start:
        q = q.filter(Transaction.date >= start)
    if end:
        q = q.filter(Transaction.date <= end)
    if cc_id:
        q = q.filter(Transaction.cost_center_id == cc_id)
    if ttype in ("in", "out"):
        q = q.filter(Transaction.type == ttype)
    return q.order_by(Transaction.date.asc(), Transaction.id.asc())


def is_ovos(cc):
    return cc and cc.name.strip().upper() == Config.OVOS_KEYWORD


@bp.route("/")
@login_required
def index():
    items = filter_query(request.args).all()
    cost_centers = CostCenter.query.order_by(CostCenter.name).all()

    total_in = sum((Decimal(t.effective_amount) for t in items if t.type == "in"), Decimal("0"))
    total_out = sum((Decimal(t.effective_amount) for t in items if t.type == "out"), Decimal("0"))

    # Agrupado por centro de custo
    by_cc = {}
    for t in items:
        key = t.cost_center.name if t.cost_center else "—"
        by_cc.setdefault(key, {"in": Decimal("0"), "out": Decimal("0"), "is_ovos": is_ovos(t.cost_center)})
        if t.type == "in":
            by_cc[key]["in"] += Decimal(t.effective_amount)
        else:
            by_cc[key]["out"] += Decimal(t.effective_amount)

    # Entradas: destacar OVOS
    ovos_in = sum((Decimal(t.effective_amount) for t in items if t.type == "in" and is_ovos(t.cost_center)), Decimal("0"))
    other_in = total_in - ovos_in

    audit_helper.log("VIEW", entity="Report",
                     details={"page": "index", "filters": dict(request.args)})

    chart_cc_labels = list(by_cc.keys())
    chart_cc_in = [float(by_cc[k]["in"]) for k in chart_cc_labels]
    chart_cc_out = [float(by_cc[k]["out"]) for k in chart_cc_labels]

    return render_template("reports/index.html",
                           items=items,
                           cost_centers=cost_centers,
                           total_in=total_in,
                           total_out=total_out,
                           by_cc=by_cc,
                           ovos_in=ovos_in,
                           other_in=other_in,
                           filters=request.args,
                           chart_cc_labels=chart_cc_labels,
                           chart_cc_in=chart_cc_in,
                           chart_cc_out=chart_cc_out)


@bp.route("/imprimir")
@login_required
def print_view():
    items = filter_query(request.args).all()
    ovos_items = [t for t in items if is_ovos(t.cost_center)]
    other_items = [t for t in items if not is_ovos(t.cost_center)]

    total_in = sum((Decimal(t.effective_amount) for t in items if t.type == "in"), Decimal("0"))
    total_out = sum((Decimal(t.effective_amount) for t in items if t.type == "out"), Decimal("0"))
    ovos_in = sum((Decimal(t.effective_amount) for t in ovos_items if t.type == "in"), Decimal("0"))
    ovos_out = sum((Decimal(t.effective_amount) for t in ovos_items if t.type == "out"), Decimal("0"))

    audit_helper.log("PRINT", entity="Report",
                     details={"filters": dict(request.args)})

    return render_template("reports/print.html",
                           ovos_items=ovos_items,
                           other_items=other_items,
                           total_in=total_in,
                           total_out=total_out,
                           ovos_in=ovos_in,
                           ovos_out=ovos_out,
                           filters=request.args,
                           generated_at=datetime.now())


@bp.route("/planilha")
@login_required
def excel():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    items = filter_query(request.args).all()
    wb = Workbook()

    def write_sheet(ws, rows, title):
        headers = ["Data", "Descrição", "Centro de Custo", "Emissão", "NF", "OC",
                   "Tipo", "Valor Original", "Acerto (Dev/Reemb)", "Valor Efetivo", "Observações"]
        ws.append(headers)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2C3E50")
            c.alignment = Alignment(horizontal="center")
        for t in rows:
            adj = ""
            if t.settled and t.settlement_adjustment is not None:
                if t.settlement_adjustment > 0:
                    adj = f"Devolução {t.settlement_adjustment}"
                elif t.settlement_adjustment < 0:
                    adj = f"Reembolso {-t.settlement_adjustment}"
            ws.append([
                t.date.strftime("%d/%m/%Y") if t.date else "",
                t.description,
                t.cost_center.name if t.cost_center else "",
                t.issue_date.strftime("%d/%m/%Y") if t.issue_date else "",
                t.nf or "",
                t.purchase_order or "",
                "Entrada" if t.type == "in" else "Saída",
                float(t.amount or 0),
                adj,
                float(t.effective_amount),
                t.notes or "",
            ])
        for col in ws.columns:
            length = max((len(str(c.value)) for c in col if c.value is not None), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(length + 2, 50)

    ws_general = wb.active
    ws_general.title = "Geral"
    write_sheet(ws_general, [t for t in items if not is_ovos(t.cost_center)], "Geral")

    ws_ovos = wb.create_sheet("OVOS")
    write_sheet(ws_ovos, [t for t in items if is_ovos(t.cost_center)], "OVOS")

    # Resumo
    ws_sum = wb.create_sheet("Resumo")
    ws_sum.append(["Resumo"])
    ws_sum["A1"].font = Font(bold=True, size=14)
    ws_sum.append([])
    ws_sum.append(["Total Entradas", float(sum((Decimal(t.effective_amount) for t in items if t.type == "in"), Decimal("0")))])
    ws_sum.append(["Total Saídas", float(sum((Decimal(t.effective_amount) for t in items if t.type == "out"), Decimal("0")))])
    ws_sum.append(["Entradas OVOS", float(sum((Decimal(t.effective_amount) for t in items if t.type == "in" and is_ovos(t.cost_center)), Decimal("0")))])

    bio = BytesIO()
    wb.save(bio)
    bio.seek(0)
    audit_helper.log("EXPORT", entity="Report",
                     details={"format": "xlsx", "filters": dict(request.args)})
    fname = f"caixinha_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(bio, as_attachment=True, download_name=fname,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
