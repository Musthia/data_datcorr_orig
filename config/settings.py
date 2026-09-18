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
        logger.warning(f"Variable de entorno '{key}' no configurada. Usando valor por defecto INSEGURO.")
        return ""
    return val

MASTER_USERNAME = os.environ.get("MASTER_USERNAME", "base")

# Hashes bcrypt generados con:
#   python -c "import bcrypt; print(bcrypt.hashpw(b'base', bcrypt.gensalt()).decode())"
# Fallback a hash por defecto si .env no esta junto al exe (fresh install sin .env copiado)
_DEFAULT_MASTER_HASH = "$2b$12$MuM9TyFvYKnQwHiMhjrEtOXv76nM7bXwTxEpuCUwaz1QRRoDFp9/m"
_DEFAULT_SUPER_HASH = "$2b$12$Iyq8XRo/ECwGeuyGXfby1.YIoo/oDbVzKi09UKXwgG.yj737RVyqq"
_master_env = _require_env("MASTER_PASSWORD_HASH")
MASTER_PASSWORD_HASH = _master_env if _master_env else _DEFAULT_MASTER_HASH
_super_env = _require_env("SUPERUSER_CODE_HASH")
SUPERUSER_CODE_HASH = _super_env if _super_env else _DEFAULT_SUPER_HASH
if not _master_env:
    logger.warning("MASTER_PASSWORD_HASH no configurado - usando hash por defecto (cambiar en produccion)")
if not _super_env:
    logger.warning("SUPERUSER_CODE_HASH no configurado - usando hash por defecto")
