"""Validarea tokenului si verificarea rolurilor.

Adaptat din keycloakuniversityportal/uniportal-lab.py:
  - acolo tokenul era validat o data, in /callback, si pus in sesiune;
  - aici loan-service e un API, nu are sesiune: frontend-ul trimite tokenul la
    FIECARE cerere, in headerul "Authorization: Bearer <token>", si il validam de fiecare data.
"""
import os
from functools import wraps

import jwt
from flask import g, jsonify, request
from jwt import PyJWKClient
from sqlalchemy.dialects.postgresql import insert

from models import User, db

# Adresa INTERNA (keycloak:8080) - de aici descarcam cheile publice
KEYCLOAK_INTERNAL_URL = os.environ["KEYCLOAK_INTERNAL_URL"]
REALM = os.environ["KEYCLOAK_REALM"]
# Emitentul din token e adresa PUBLICA (localhost:8080), pentru ca asa e setat KC_HOSTNAME
KEYCLOAK_ISSUER = os.environ["KEYCLOAK_ISSUER"]

JWKS_URL = f"{KEYCLOAK_INTERNAL_URL}/realms/{REALM}/protocol/openid-connect/certs"

# Ca in lab, dar creat o singura data: PyJWKClient tine cheile in memorie,
# deci nu cerem cheile de la Keycloak la fiecare request.
jwks_client = PyJWKClient(JWKS_URL)


def get_roles(claims):
    return claims.get("realm_access", {}).get("roles", [])


def sync_user(claims):
    """Creeaza automat profilul utilizatorului din datele tokenului (cerinta 2).

    Cu 2 replici, primele doua cereri ale unui utilizator nou pot ajunge simultan
    pe replici diferite. Daca ambele fac "SELECT, nu exista -> INSERT", a doua
    primeste eroare de cheie duplicata. De aceea folosim
    INSERT ... ON CONFLICT DO NOTHING: Postgres garanteaza ca un singur INSERT reuseste,
    iar celalalt nu face nimic.
    """
    verified = "user" in get_roles(claims)
    stmt = insert(User).values(
        id=claims["sub"],
        username=claims.get("preferred_username", claims["sub"]),
        email=claims.get("email"),
        status="activ" if verified else "neverificat",
        verification_requested=False,
    ).on_conflict_do_nothing(index_elements=["id"])
    db.session.execute(stmt)

    user = db.session.get(User, claims["sub"])
    # Daca adminul l-a verificat intre timp (are rolul "user" in tokenul nou),
    # actualizam si statusul. Statusurile "marcat"/"blocat" nu le schimbam.
    if verified and user.status == "neverificat":
        user.status = "activ"
        user.verification_requested = False
    db.session.commit()
    return user


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify(error="lipseste tokenul"), 401
        token = header.removeprefix("Bearer ")

        try:
            # La fel ca in lab: cheia de semnare dupa "kid", apoi decode.
            # In plus fata de lab verificam si emitentul (issuer).
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=KEYCLOAK_ISSUER,
                options={"verify_aud": False},
            )
        except jwt.PyJWTError as e:
            return jsonify(error=f"token invalid: {e}"), 401

        g.claims = claims
        g.roles = get_roles(claims)
        g.user = sync_user(claims)
        return f(*args, **kwargs)
    return decorated


def role_required(required_role):
    """Ca role_required din lab: admin are acces peste tot."""
    def wrapper(f):
        @wraps(f)
        @login_required
        def decorated(*args, **kwargs):
            if "admin" in g.roles or required_role in g.roles:
                return f(*args, **kwargs)
            return jsonify(error="acces interzis"), 403
        return decorated
    return wrapper
