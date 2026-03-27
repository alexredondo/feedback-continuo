"""
generar_clave_servicio.py
--------------------------
Script auxiliar para guiar la creación de la clave de cuenta de servicio
usando la API REST de Firebase/Google IAM sin necesidad de gcloud CLI.

Uso:
    python generar_clave_servicio.py

Requiere: token de acceso activo de firebase CLI (ya autenticado).
"""

import subprocess
import json
import sys
import os
import urllib.request
import urllib.error

PROJECT_ID = "agente-bot-academia"
OUTPUT_FILE = "serviceAccountKey.json"


def get_firebase_token() -> str:
    """Obtiene el token de acceso usando firebase CLI."""
    try:
        result = subprocess.run(
            ["firebase", "login:ci", "--no-localhost"],
            capture_output=True, text=True, timeout=5
        )
    except Exception:
        pass

    # Intentar leer el token de la caché de firebase
    token_paths = [
        os.path.expanduser("~/.config/configstore/firebase-tools.json"),
        os.path.expanduser("~\\AppData\\Roaming\\Configstore\\firebase-tools.json"),  # Windows
    ]
    for path in token_paths:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # Firebase CLI almacena el token aquí
                tokens = data.get("tokens", {})
                access_token = tokens.get("access_token")
                if access_token:
                    return access_token
            except Exception as e:
                print(f"[!] No se pudo leer token de {path}: {e}")
    return ""


def listar_service_accounts(token: str) -> list[dict]:
    """Lista las cuentas de servicio del proyecto."""
    url = f"https://iam.googleapis.com/v1/projects/{PROJECT_ID}/serviceAccounts"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            return data.get("accounts", [])
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"[!] Error HTTP {e.code}: {body[:300]}")
        return []


def crear_clave(token: str, sa_email: str) -> dict | None:
    """Crea una nueva clave para la cuenta de servicio dada."""
    url = f"https://iam.googleapis.com/v1/projects/{PROJECT_ID}/serviceAccounts/{sa_email}/keys"
    data = json.dumps({"privateKeyType": "TYPE_SERVICE_ACCOUNT"}).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"[!] Error al crear clave: {e.code} — {body[:300]}")
        return None


def main():
    print("=" * 60)
    print("  GENERADOR DE CLAVE DE SERVICIO — Firebase Admin SDK")
    print(f"  Proyecto: {PROJECT_ID}")
    print("=" * 60)

    token = get_firebase_token()
    if not token:
        print()
        print("⚠️  No se encontró token automáticamente.")
        print()
        print("Por favor genera la clave manualmente:")
        print(f"  1. Ve a: https://console.firebase.google.com/project/{PROJECT_ID}/settings/serviceaccounts/adminsdk")
        print("  2. Haz clic en 'Generar nueva clave privada'")
        print("  3. Descarga el archivo JSON")
        print(f"  4. Renómbralo a '{OUTPUT_FILE}'")
        print(f"  5. Colócalo en: {os.getcwd()}")
        sys.exit(0)

    print(f"\n[1] Token obtenido ({token[:20]}...)")

    accounts = listar_service_accounts(token)
    if not accounts:
        print("[!] No se encontraron cuentas de servicio. Verificando...")
        print(f"\n  Ve a: https://console.firebase.google.com/project/{PROJECT_ID}/settings/serviceaccounts/adminsdk")
        sys.exit(1)

    # La cuenta de Firebase Admin SDK normalmente tiene "firebase-adminsdk" en el nombre
    admin_accounts = [a for a in accounts if "firebase-adminsdk" in a.get("email", "")]
    target_account = admin_accounts[0] if admin_accounts else accounts[0]
    sa_email = target_account["email"]

    print(f"[2] Cuenta de servicio seleccionada: {sa_email}")
    print("[3] Creando clave...")

    key_data = crear_clave(token, sa_email)
    if not key_data:
        print("[!] Fallo al crear la clave via API.")
        print(f"\n  Alternativa manual: https://console.firebase.google.com/project/{PROJECT_ID}/settings/serviceaccounts/adminsdk")
        sys.exit(1)

    # La clave viene en base64
    import base64
    private_key_data = base64.b64decode(key_data["privateKeyData"]).decode()
    key_json = json.loads(private_key_data)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(key_json, f, indent=2)

    print(f"[4] ✅ Clave guardada en: {os.path.abspath(OUTPUT_FILE)}")
    print()
    print("  Actualiza tu .env con:")
    print(f"  FIREBASE_CREDENTIALS_PATH=./{OUTPUT_FILE}")
    print(f"  FIREBASE_PROJECT_ID={PROJECT_ID}")
    print()
    print("  ⚠️  NO subas este archivo a git — ya está en .gitignore")
    print("=" * 60)


if __name__ == "__main__":
    main()
