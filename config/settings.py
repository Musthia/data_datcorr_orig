# config/settings.py
"""
Configuracion centralizada. Secrets vienen de variables de entorno / .env
NUNCA commitear config/settings_local.py ni .env
"""
import os
import logging

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger(__name__)

def _require_env(key: str) -> str:
    val = os.environ.get(key)
    if not val:
        logger.warning(f"Variable de entorno '{key}' no configurada. Usando valor por defecto INSEGURO.")
        return ""
    return val

MASTER_USERNAME = os.environ.get("MASTER_USERNAME", "base")

# Hashes bcrypt generados con:
#   python -c "import bcrypt; print(bcrypt.hashpw(b'base', bcrypt.gensalt()).decode())"
MASTER_PASSWORD_HASH = _require_env("MASTER_PASSWORD_HASH")
SUPERUSER_CODE_HASH = _require_env("SUPERUSER_CODE_HASH")
