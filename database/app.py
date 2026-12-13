import os
import sqlite3
from pathlib import Path
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "bellecaisse-dev-secret-change-me")

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "bellecaisse.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(seed_demo=True):
    conn = get_db()
    if SCHEMA_PATH.exists():
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    existing_salons = conn.execute("SELECT COUNT(*) AS cnt FROM salons").fetchone()["cnt"]
    if existing_salons == 0:
        conn.execute(
            """
            INSERT INTO salons (name, city, district, currency, plan_code, subscription_status, demo_mode)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Salon & Cosmétiques Angré Chic",
                "Abidjan",
                "Angré 8e Tranche",
                "XOF",
                "pro_equipe",
                "active",
                1 if seed_demo else 0,
            ),
        )
        salon_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

        conn.executemany(
            """
            INSERT INTO users_profiles (salon_id, full_name, phone_or_email, role, day_off)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (None, "Super-Admin BelleCaisse", "admin@bellecaisse.ci", "super_admin", None),
                (salon_id, "Aïcha Koné (Gérante)", "gerante@angrechic.ci", "salon_admin", "Lundi"),
                (salon_id, "Mariam Traoré", "mariam@angrechic.ci", "staff", "Mardi"),
                (salon_id, "Bintou Coulibaly", "bintou@angrechic.ci", "staff", "Mercredi"),
                (salon_id, "Nadège Yao", "nadege@angrechic.ci", "client", None),
            ],
        )

        if seed_demo:
            conn.executemany(
                """
                INSERT INTO services (salon_id, title, category, price_salon, price_home, travel_fee_zone, promo_percent)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (salon_id, "Pose Lace Frontale + Coiffage", "coiffure", 25000, 35000, 3000, 0),
                    (salon_id, "Tresses Knotless Longueur Dos", "coiffure", 18000, 25000, 3000, 10),
                    (salon_id, "Soin Visage Éclat + Pose Vernis", "soins", 15000, 22000, 2000, 0),
                ],
            )
            conn.executemany(
                """
                INSERT INTO products (salon_id, name, category, sale_price, stock_qty, min_stock_alert)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (salon_id, "Mèches Brésiliennes 18 pouces", "meches", 35000, 12, 3),
                    (salon_id, "Lait Corporel Éclaircissant Doux", "soins", 8500, 4, 5),
                    (salon_id, "Perruque Closure 5x5 Ondulée", "perruques", 65000, 2, 2),
                ],
            )
            conn.executemany(
                """
                INSERT INTO transactions (salon_id, register_type, entry_kind, payment_method, amount, label)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (salon_id, "salon_services", "sale", "mobile_money", 25000, "Pose Lace - Cliente Angré"),
                    (salon_id, "boutique_products", "sale", "cash", 35000, "Vente Mèches 18p"),
                ],
            )
            conn.execute(
                """
                INSERT INTO wig_deposits (salon_id, client_name, client_phone, wig_description, deposited_at, due_at, status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    salon_id,
                    "Clarisse Diabaté",
                    "+2250700001122",
                    "Perruque HD noire 22p à customiser",
                    "2026-12-12 10:00",
                    "2026-12-14 10:00",
                    "en_depot",
                ),
            )

    conn.commit()
    conn.close()


def calculate_split_commissions(total_amount, share_1_pct, share_2_pct=0):
    """Répartition réglable (ex. 65% / 35%, pas forcément 50/50)."""
    s1 = int(round(total_amount * (max(0, share_1_pct) / 100.0)))
    s2 = int(round(total_amount * (max(0, share_2_pct) / 100.0)))
    return s1, s2


def calculate_net_pay(base_salary, commissions, bonus, advance_deduction, retention):
    """Salaire net après commissions, primes, avances et retenues."""
    return int(base_salary + commissions + bonus - advance_deduction - retention)


def build_reminder_message(reminder_type, recipient_name, salon_name="BelleCaisse", amount=0, due_info=""):
    if reminder_type == "wig_48h":
        return (
            f"Bonjour {recipient_name}, rappel de {salon_name} : votre dépôt de perruque arrive à échéance "
            f"({due_info}). Merci de passer ou nous confirmer votre retrait. À très vite !"
        )
    if reminder_type == "credit_late":
        return (
            f"Bonjour {recipient_name}, petit rappel de {salon_name} concernant le solde de {amount:,} FCFA "
            f"({due_info}). Merci de nous contacter pour régulariser."
        ).replace(",", " ")
    return (
        f"Bonjour {recipient_name}, {salon_name} vous rappelle votre rendez-vous prévu ({due_info}). "
        f"Merci de confirmer votre présence ou de nous prévenir à l'avance."
    )


init_db(seed_demo=True)


@app.route("/")
def index():
    conn = get_db()
    salon = conn.execute("SELECT * FROM salons LIMIT 1").fetchone()
    services = conn.execute("SELECT * FROM services").fetchall()
    products = conn.execute("SELECT * FROM products").fetchall()
    deposits = conn.execute("SELECT * FROM wig_deposits").fetchall()
    txns = conn.execute("SELECT * FROM transactions ORDER BY id DESC").fetchall()
    conn.close()

    salon_cash = sum(t["amount"] for t in txns if t["register_type"] == "salon_services")
    boutique_cash = sum(t["amount"] for t in txns if t["register_type"] == "boutique_products")

    html = """
    <!doctype html>
    <html lang="fr">
    <head>
      <meta charset="utf-8">
      <title>BelleCaisse — Déploiement Pilote</title>
      <style>
        body { font-family: Arial, sans-serif; margin: 24px; background: #faf7f9; color: #1f1a24; }
        .card { background: #fff; border: 1px solid #e7dce4; border-radius: 10px; padding: 16px; margin-bottom: 16px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
        .kpi { font-size: 20px; font-weight: bold; color: #7c2d6e; }
        .btn { display: inline-block; padding: 8px 12px; border-radius: 6px; background: #7c2d6e; color: #fff; text-decoration: none; border: none; cursor: pointer; }
        .btn-secondary { background: #3b4252; }
        input, select { padding: 6px 8px; margin: 4px 0; border-radius: 6px; border: 1px solid #ccc; }
      </style>
    </head>
    <body>
      <h1>BelleCaisse — Pilote PythonAnywhere</h1>
      <p><strong>Salon actif :</strong> {{ salon['name'] }} ({{ salon['district'] }}, {{ salon['city'] }}) |
         <strong>Mode :</strong> {{ 'Démo pré-remplie' if salon['demo_mode'] else 'Salon vierge' }} |
         <strong>Statut :</strong> {{ salon['subscription_status'] }}</p>

      <div class="grid">
        <div class="card">
          <div>Caisse Prestations Salon</div>
          <div class="kpi">{{ "{:,}".format(salon_cash).replace(",", " ") }} {{ salon['currency'] }}</div>
        </div>
        <div class="card">
          <div>Caisse Boutique Cosmétiques</div>
          <div class="kpi">{{ "{:,}".format(boutique_cash).replace(",", " ") }} {{ salon['currency'] }}</div>
        </div>
        <div class="card">
          <div>Articles en stock</div>
          <div class="kpi">{{ products|length }}</div>
        </div>
        <div class="card">
          <div>Dépôts perruques suivis</div>
          <div class="kpi">{{ deposits|length }}</div>
        </div>
      </div>

      <div class="card">
        <h2>Simulation Partage de Commission Réglable & Fiche de Paie</h2>
        <form id="payrollForm" onsubmit="calcPayroll(event)">
          Prestation / Vente (FCFA): <input type="number" id="totalAmt" value="20000" required>
          Part Travailleuse 1 (%): <input type="number" id="s1Pct" value="65" min="0" max="100" required>
          Part Travailleuse 2 (%): <input type="number" id="s2Pct" value="35" min="0" max="100" required><br>
          Salaire fixe: <input type="number" id="baseSal" value="45000">
          Prime: <input type="number" id="bonusAmt" value="5000">
          Avance sur salaire: <input type="number" id="advAmt" value="10000">
          Retenue: <input type="number" id="retAmt" value="2000"><br><br>
          <button class="btn" type="submit">Calculer commissions & paie</button>
        </form>
        <pre id="payrollResult" style="background:#f4eff3; padding:10px; border-radius:6px; margin-top:10px;"></pre>
      </div>

      <div class="card">
        <h2>Bouton Relance avec Message Pré-Rempli</h2>
        <select id="remType">
          <option value="wig_48h">Dépôt perruque (48h)</option>
          <option value="credit_late">Retard crédit / acompte</option>
          <option value="appointment_reminder">Rappel rendez-vous</option>
        </select>
        <input type="text" id="remName" value="Clarisse Diabaté" placeholder="Nom cliente">
        <input type="text" id="remInfo" value="48h restantes" placeholder="Détail / échéance">
        <input type="number" id="remAmount" value="10000" placeholder="Montant FCFA">
        <button class="btn btn-secondary" type="button" onclick="genReminder()">Générer message pré-rempli</button>
        <p id="remText" style="background:#eef7ee; padding:10px; border-radius:6px;"></p>
      </div>

      <script>
        async function calcPayroll(e) {
          e.preventDefault();
          const payload = {
            total_amount: Number(document.getElementById('totalAmt').value),
            share_1_pct: Number(document.getElementById('s1Pct').value),
            share_2_pct: Number(document.getElementById('s2Pct').value),
            base_salary: Number(document.getElementById('baseSal').value),
            bonus: Number(document.getElementById('bonusAmt').value),
            advance_deduction: Number(document.getElementById('advAmt').value),
            retention: Number(document.getElementById('retAmt').value),
          };
          const res = await fetch('/api/payroll-preview', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          document.getElementById('payrollResult').textContent = JSON.stringify(data, null, 2);
        }

        async function genReminder() {
          const params = new URLSearchParams({
            type: document.getElementById('remType').value,
            name: document.getElementById('remName').value,
            info: document.getElementById('remInfo').value,
            amount: document.getElementById('remAmount').value
          });
          const res = await fetch('/api/reminder?' + params.toString());
          const data = await res.json();
          document.getElementById('remText').textContent = data.message;
        }
        genReminder();
      </script>
    </body>
    </html>
    """
    return render_template_string(
        html,
        salon=salon,
        services=services,
        products=products,
        deposits=deposits,
        salon_cash=salon_cash,
        boutique_cash=boutique_cash,
    )


@app.route("/api/payroll-preview", methods=["POST"])
def api_payroll_preview():
    data = request.get_json(force=True)
    total_amount = int(data.get("total_amount", 0))
    s1_pct = int(data.get("share_1_pct", 100))
    s2_pct = int(data.get("share_2_pct", 0))
    comm_1, comm_2 = calculate_split_commissions(total_amount, s1_pct, s2_pct)

    net_pay_1 = calculate_net_pay(
        base_salary=int(data.get("base_salary", 0)),
        commissions=comm_1,
        bonus=int(data.get("bonus", 0)),
        advance_deduction=int(data.get("advance_deduction", 0)),
        retention=int(data.get("retention", 0)),
    )
    return jsonify(
        {
            "commission_travailleuse_1": comm_1,
            "commission_travailleuse_2": comm_2,
            "paie_nette_estimee_travailleuse_1": net_pay_1,
        }
    )


@app.route("/api/reminder")
def api_reminder():
    msg = build_reminder_message(
        reminder_type=request.args.get("type", "appointment_reminder"),
        recipient_name=request.args.get("name", "Cliente"),
        amount=int(request.args.get("amount", 0) or 0),
        due_info=request.args.get("info", ""),
    )
    return jsonify({"message": msg})


@app.route("/api/no-show-deposit", methods=["POST"])
def api_no_show_deposit():
    """Acompte non remboursable acquis au salon dans la caisse prestations lors d'une absence."""
    data = request.get_json(force=True)
    deposit_amount = int(data.get("deposit_amount", 0))
    client_name = data.get("client_name", "Cliente")
    conn = get_db()
    salon = conn.execute("SELECT id FROM salons LIMIT 1").fetchone()
    conn.execute(
        """
        INSERT INTO transactions (salon_id, register_type, entry_kind, payment_method, amount, label)
        VALUES (?, 'salon_services', 'deposit_retained', 'mobile_money', ?, ?)
        """,
        (salon["id"], deposit_amount, f"Acompte acquis (No-show) - {client_name}"),
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "retained_in_salon_services": deposit_amount})


@app.route("/api/product-exchange", methods=["POST"])
def api_product_exchange():
    """Échange produit (mauvaise teinte / défaut) : ajuste le stock et la caisse boutique."""
    data = request.get_json(force=True)
    returned_product_id = int(data.get("returned_product_id"))
    new_product_id = int(data.get("new_product_id"))
    reason = data.get("reason", "exchange_shade")
    price_diff = int(data.get("price_diff", 0))

    conn = get_db()
    salon = conn.execute("SELECT id FROM salons LIMIT 1").fetchone()
    conn.execute("UPDATE products SET stock_qty = stock_qty + 1 WHERE id = ?", (returned_product_id,))
    conn.execute("UPDATE products SET stock_qty = MAX(0, stock_qty - 1) WHERE id = ?", (new_product_id,))
    conn.execute(
        """
        INSERT INTO stock_adjustments (salon_id, product_id, replacement_product_id, reason, qty_change, price_diff)
        VALUES (?, ?, ?, ?, 1, ?)
        """,
        (salon["id"], returned_product_id, new_product_id, reason, price_diff),
    )
    if price_diff != 0:
        conn.execute(
            """
            INSERT INTO transactions (salon_id, register_type, entry_kind, payment_method, amount, label)
            VALUES (?, 'boutique_products', 'sale', 'cash', ?, ?)
            """,
            (salon["id"], price_diff, f"Échange produit ({reason})"),
        )
    conn.commit()
    conn.close()
    return jsonify({"status": "exchanged", "price_diff": price_diff})


if __name__ == "__main__":
    app.run(debug=True)
