<div align="center">

<img src="static/logo.png" alt="Galinhas Qdelícia" width="220">

# Caixinha · Galinhas Qdelícia

**Sistema oficial de gestão do caixa físico**
_"Gostoso até no nome!"_

</div>

---

Sistema web em Flask para gerenciar o caixinha físico da **Galinhas Qdelícia** (Teixeira de Freitas — BA):
lançamentos de entrada e saída, centros de custo, acerto de contas (devolução/reembolso),
relatórios, gráficos, planilhas, perfis de usuário e auditoria total.

## Stack

- Python 3.10+
- Flask 3 + Flask-Login + Flask-SQLAlchemy
- SQLite (default) — basta trocar `DATABASE_URL` para Postgres/MySQL
- Bootstrap 5 + Bootstrap Icons + Chart.js + Poppins
- openpyxl (exportar planilhas)
- Timezone: `America/Sao_Paulo` (horário de Brasília)

## Como rodar

```powershell
# 1. (opcional) crie um virtualenv
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. instale as dependências
pip install -r requirements.txt

# 3. (opcional) defina uma SECRET_KEY
$env:SECRET_KEY = "uma-chave-bem-secreta"

# 4. rode o servidor
python app.py
```

Acesse <http://localhost:5000>

**Login inicial:** `Jhon Cleyton` / `159422` (admin) — altere depois!

## Perfis de usuário

| Perfil | Acesso |
|---|---|
| **Administrador** | Tudo: lançamentos, centros de custo, relatórios, **usuários**, **auditoria** |
| **Financeiro** | Lança/edita/exclui lançamentos e centros de custo, gera relatórios. Não vê usuários nem auditoria |
| **Visualizador** | Somente leitura: dashboard, lançamentos, relatórios, planilhas, impressão e filtros |

Gestão de usuários em `/usuarios` (apenas admin).

## Identidade visual

| Elemento | Valor |
|---|---|
| Vermelho principal | `#C8102E` |
| Vermelho profundo | `#8B0000` |
| Amarelo / Dourado | `#F9A825` |
| Amarelo claro | `#FFD54F` |
| Creme de fundo | `#FFF8E7` |
| Fonte | Poppins |

A logomarca em `static/logo.png` é usada como favicon, na navbar, login, landing e footer.

## Funcionalidades principais

- **Lançamentos**: data, descrição, centro de custo, emissão, NF, OC, entrada/saída, valor e observações.
- **Acerto de contas**: devolução (sobrou dinheiro) ou reembolso (gastou mais que recebeu) — o saldo e o valor efetivo da saída são recalculados automaticamente.
- **OVOS em destaque**: centro de custo `OVOS` aparece destacado em listas, dashboard, relatórios, **seção dedicada na impressão** e **aba própria na planilha**.
- **Relatórios**: cards de totais, gráficos por CC e composição de entradas (OVOS vs outros), tabela resumo. Exporta para PDF (impressão) e Excel.
- **Auditoria total**: cada login, logout, criação, edição, exclusão, acerto, visualização, filtro, exportação e impressão é registrado com usuário, data, hora, IP, user-agent, método HTTP, path, payload e diff completos (snapshot no caso de exclusão).
- **Timezone Brasília**: todos os carimbos de data/hora gravados em `America/Sao_Paulo`.

## Estrutura

```
caixinha/
├── app.py                    # factory, filtros Jinja, seed, migrações leves
├── config.py
├── extensions.py             # db, login_manager
├── models.py                 # User, CostCenter, Transaction, AuditLog
├── audit.py                  # helper para gravar logs
├── permissions.py            # papéis e decoradores
├── timezone_utils.py         # now_br, today_br
├── blueprints/
│   ├── auth.py
│   ├── main.py
│   ├── cost_centers.py
│   ├── transactions.py
│   ├── reports.py
│   ├── audit_bp.py
│   └── users.py
├── templates/
└── static/
    ├── logo.png              # logomarca / favicon
    ├── css/style.css
    └── js/app.js
```

## Próximos passos sugeridos

- Recuperação de senha por e-mail
- 2FA / política de senha
- Conciliação por período (fechamento mensal)
- Backup automático

---

<div align="center">

### Desenvolvido por [**JC Byte**](https://jhoncleyton.dev)

[![GitHub](https://img.shields.io/badge/-GitHub-181717?style=flat-square&logo=github)](https://github.com/JhonCleyton)
[![LinkedIn](https://img.shields.io/badge/-LinkedIn-0A66C2?style=flat-square&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/jhon-freire)
[![Instagram](https://img.shields.io/badge/-Instagram-E4405F?style=flat-square&logo=instagram&logoColor=white)](https://www.instagram.com/jhoncleyton.dev)
[![WhatsApp](https://img.shields.io/badge/-WhatsApp-25D366?style=flat-square&logo=whatsapp&logoColor=white)](https://wa.me/5573998547885)
[![Portfólio](https://img.shields.io/badge/-jhoncleyton.dev-F9A825?style=flat-square&logo=googlechrome&logoColor=white)](https://jhoncleyton.dev)

_Jhon Cleyton Freire — Desenvolvimento de sistemas sob medida._

</div>
