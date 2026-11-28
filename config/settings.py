# config/settings.py
"""
Configuracion centralizada. Secrets vienen de variables de entorno / .env
NUNCA commitear config/settings_local.py ni .env
"""
import os
import logging

try:
    from dotenv import load_dotenv
    import sys as _sys
    import os as _os
    # En producción, cargar .env al lado del exe primero (no desde _MEIPASS)
    _env_loaded = False
    if getattr(_sys, 'frozen', False):
        _exe_env = _os.path.join(_os.path.dirname(_sys.executable), ".env")
        if _os.path.isfile(_exe_env):
            load_dotenv(_exe_env, override=False)
            _env_loaded = True
    if not _env_loaded:
        load_dotenv()
except ImportError:
    pass

logger = logging.getLogger(__name__)

def _require_env(key: str) -> str:
    val = os.environ.get(key)
    if not val:
        logger.warning(f"Variable de entorno '{key}' no configurada. Acceso asociado deshabilitado.")
        return ""
    return val

# Sin usuarios ni contraseñas compartidas en el binario distribuido.
# Los usuarios regulares se autentican contra la base externa existente.
MASTER_USERNAME = os.environ.get("MASTER_USERNAME", "")
MASTER_PASSWORD_HASH = _require_env("MASTER_PASSWORD_HASH")
SUPERUSER_CODE_HASH = _require_env("SUPERUSER_CODE_HASH")
