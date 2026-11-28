"""La distribución no contiene accesos maestros con credenciales compartidas."""
import importlib.util
from pathlib import Path
import sys
import types


def test_sin_credenciales_predeterminadas(monkeypatch):
    for key in ('MASTER_USERNAME', 'MASTER_PASSWORD_HASH', 'SUPERUSER_CODE_HASH'):
        monkeypatch.delenv(key, raising=False)
    dotenv = types.ModuleType('dotenv')
    dotenv.load_dotenv = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, 'dotenv', dotenv)
    path = Path(__file__).resolve().parents[1] / 'config' / 'settings.py'
    spec = importlib.util.spec_from_file_location('settings_sin_secretos', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.MASTER_USERNAME == ''
    assert module.MASTER_PASSWORD_HASH == ''
    assert module.SUPERUSER_CODE_HASH == ''


def test_credenciales_solo_por_configuracion_externa(monkeypatch):
    dotenv = types.ModuleType('dotenv')
    dotenv.load_dotenv = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, 'dotenv', dotenv)
    values = dict(MASTER_USERNAME='administrador_prueba',
                  MASTER_PASSWORD_HASH='hash_externo_prueba',
                  SUPERUSER_CODE_HASH='otro_hash_externo_prueba')
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    path = Path(__file__).resolve().parents[1] / 'config' / 'settings.py'
    spec = importlib.util.spec_from_file_location('settings_con_secretos', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for key, value in values.items():
        assert getattr(module, key) == value
