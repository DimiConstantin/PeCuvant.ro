"""loan-service: API-ul REST al platformei (stilul rutelor ca in lab2)."""
import os
import re
import socket
import time

import requests
from flask import Flask, g, jsonify, request
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

import keycloak_admin
from auth import login_required, role_required
from models import User, db

app = Flask(__name__)
# Adresa bazei de date vine din stack (cerinta 8: nimic hardcodat)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
db.init_app(app)

WALLET_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")


def init_db():
    """Creeaza tabelele la pornire.

    Ca get_hit_count() din lab4: Postgres poate porni dupa noi (Swarm nu are depends_on),
    asa ca reincercam pana raspunde.

    Pornesc simultan 2 replici x 2 workeri = 4 procese care fac create_all() in acelasi timp.
    Ca sa nu incerce doua dintre ele sa creeze acelasi tabel, folosim un lock in Postgres
    (pg_advisory_lock): doar unul creeaza tabelele, ceilalti asteapta si apoi vad ca exista.
    """
    for attempt in range(30):
        try:
            with app.app_context():
                with db.engine.begin() as conn:
                    conn.execute(text("SELECT pg_advisory_xact_lock(1)"))
                    db.metadata.create_all(conn)
            return
        except OperationalError:
            print(f"Postgres nu raspunde inca (incercarea {attempt + 1}), reincerc...", flush=True)
            time.sleep(2)
    raise RuntimeError("Nu ma pot conecta la Postgres")


init_db()


# ---------------- Stare ----------------

@app.route("/health", methods=["GET"])
def health():
    # hostname-ul arata ce replica a raspuns (ca in lab4)
    return jsonify(status="ok", replica=socket.gethostname()), 200


# ---------------- Profil ----------------

@app.route("/api/profile", methods=["GET"])
@login_required
def get_profile():
    profile = g.user.to_dict()
    profile["roles"] = [r for r in g.roles if r in ("vizitator", "user", "admin")]
    return jsonify(profile), 200


@app.route("/api/profile/wallet", methods=["PUT"])
@login_required
def set_wallet():
    payload = request.get_json(silent=True)
    if not payload or not WALLET_RE.match(payload.get("address", "")):
        return jsonify(error="adresa invalida (format: 0x + 40 caractere hex)"), 400

    # adresele Ethereum nu tin cont de litere mari/mici -> le salvam cu litere mici,
    # altfel aceeasi adresa ar putea aparea de doua ori
    g.user.wallet_address = payload["address"].lower()
    try:
        db.session.commit()
    except IntegrityError:
        # constrangerea UNIQUE din baza de date prinde si cazul in care doua conturi
        # trimit aceeasi adresa in acelasi timp, pe replici diferite
        db.session.rollback()
        return jsonify(error="adresa este folosita de alt cont"), 409
    return jsonify(g.user.to_dict()), 200


@app.route("/api/profile/verification-request", methods=["POST"])
@login_required
def request_verification():
    if g.user.status != "neverificat":
        return jsonify(error="contul este deja verificat"), 409
    if not g.user.wallet_address:
        return jsonify(error="conecteaza intai portofelul"), 400
    g.user.verification_requested = True
    db.session.commit()
    return jsonify(g.user.to_dict()), 200


# ---------------- Admin ----------------

@app.route("/api/admin/users", methods=["GET"])
@role_required("admin")
def list_users():
    users = User.query.order_by(User.created_at).all()
    return jsonify([u.to_dict() for u in users]), 200


@app.route("/api/admin/users/<user_id>/verify", methods=["POST"])
@role_required("admin")
def verify_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify(error="utilizator inexistent"), 404
    if user.status != "neverificat":
        return jsonify(error=f"contul are deja statusul {user.status}"), 409

    # Intai in Keycloak, apoi in baza noastra: daca Keycloak esueaza, nu marcam
    # contul ca activ in BD fara sa aiba si rolul.
    try:
        keycloak_admin.add_realm_role(user_id, "user")
    except requests.RequestException as e:
        return jsonify(error=f"Keycloak a refuzat: {e}"), 502

    user.status = "activ"
    user.verification_requested = False
    db.session.commit()
    # Rolul nou apare in token abia dupa ce utilizatorul ia un token nou (relogare / refresh).
    return jsonify(user.to_dict()), 200


@app.route("/api/admin/users/<user_id>/block", methods=["POST"])
@role_required("admin")
def block_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify(error="utilizator inexistent"), 404
    user.status = "blocat"
    db.session.commit()
    # In M3: transaction-service trimite si tranzactia care blocheaza adresa in contract.
    return jsonify(user.to_dict()), 200


if __name__ == "__main__":
    app.run("0.0.0.0", port=5000, debug=True)
