"""Apeluri la Admin API-ul Keycloak, cu contul de serviciu al clientului loan-service.

Flux "client credentials": loan-service se autentifica cu propriul client_id + secret
(nu e niciun utilizator implicat) si primeste un token cu drepturile
manage-users / view-users din realm-pecuvant.json.
"""
import os

import requests

KEYCLOAK_INTERNAL_URL = os.environ["KEYCLOAK_INTERNAL_URL"]
REALM = os.environ["KEYCLOAK_REALM"]
CLIENT_ID = os.environ["KEYCLOAK_CLIENT_ID"]
CLIENT_SECRET = os.environ["KEYCLOAK_CLIENT_SECRET"]

TOKEN_URL = f"{KEYCLOAK_INTERNAL_URL}/realms/{REALM}/protocol/openid-connect/token"
ADMIN_URL = f"{KEYCLOAK_INTERNAL_URL}/admin/realms/{REALM}"


def _admin_headers():
    response = requests.post(TOKEN_URL, data={
        "grant_type": "client_credentials",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    }, timeout=10)
    response.raise_for_status()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def add_realm_role(user_id, role_name):
    """Adauga un rol de realm unui utilizator (ex: "user" la verificarea contului)."""
    headers = _admin_headers()
    # Rolurile pe care utilizatorul inca nu le are. Endpoint-ul cere doar manage-users
    # (pe care contul de serviciu il are), spre deosebire de /roles/<nume>, care cere view-realm.
    available = requests.get(
        f"{ADMIN_URL}/users/{user_id}/role-mappings/realm/available",
        headers=headers, timeout=10,
    )
    available.raise_for_status()
    role = next((r for r in available.json() if r["name"] == role_name), None)
    if role is None:
        return  # are deja rolul

    response = requests.post(
        f"{ADMIN_URL}/users/{user_id}/role-mappings/realm",
        headers=headers, json=[role], timeout=10,
    )
    response.raise_for_status()
