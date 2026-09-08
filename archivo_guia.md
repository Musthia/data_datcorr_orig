# Guía de Viabilidad e Implementación — WAL + Ruta APPDATA

> **Objetivo:** Incorporar dos buenas prácticas sin romper `dist/base_datcorr --onedir` (archivos junto al exe, solo `bases_g/*.db` manual).

```python
conn.execute("PRAGMA journal_mode=WAL")

def ruta_datos():
    base = Path(os.getenv("APPDATA")) / "MI APP"
    base.mkdir(parents=True, exist_ok=True)
    return base / "ventas.db"
```

---

## 1. Viabilidad

| Eje | Evaluación | Mitigación |
|-----|------------|------------|
| **Técnica** | Alta. `sqlite3` soporta WAL desde 3.7, `Path`+`APPDATA` es estándar Windows. No requiere libs nuevas. | Wrapper `get_conn()` centraliza `PRAGMA`. |
| **Operativa** | Alta. `bases_g` sigue manual, solo cambia de `exe_dir/bases_g` a `%APPDATA%/MI APP/bases_g`. Migración por copia, no borra origen. | Script `migrar_a_appdata.py` con backup `.bak`. |
| **Riesgo datos** | Medio si se pierde ruta. | Fase 2 copia, no mueve; test `COUNT(*)`. Rollback inmediato. |
| **Esfuerzo** | 1.5 días (0.5 WAL, 1 APPDATA+tests). | Fases con gate OK→NEXT, sin avance si falla. |
| **Compatibilidad** | `onedir` ya resuelve “no en temp”: `_internal/` al lado del exe. WAL no afecta `onedir`. | Detecta `bases_g` viejo y nuevo, prioriza `APPDATA`. |

**Veredicto: VIABLE, recomienda aprobar.**

---

## 2. Arquitectura Actual vs Propuesta

**Actual:** `utils.obtener_ruta_bases() → exe_dir/bases_g` + `sqlite3.connect(ruta)` sin pragmas. `database/User_data.db` fijo. Concurrencia bloquea (`database is locked`), bases junto al exe se pierden al reinstalar.

**Propuesta:** `utils/rutas.py` → `APPDATA/MI APP/` (Roaming, persiste). `database/conexion.py → get_conn(ruta)` inyecta `WAL/NORMAL/foreign_keys/busy_timeout`. Mantener `obtener_ruta_bases()` como wrapper deprecado que delega a `ruta_bases()` para compat con `plantilla_*`, `dialogo_campos`.

---

## 3. Implementación Detallada

### 3.1 WAL Wrapper `database/conexion.py`
```python
import sqlite3
def get_conn(ruta_db: str) -> sqlite3.Connection:
    conn = sqlite3.connect(ruta_db, timeout=5.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")        # wal
    conn.execute("PRAGMA synchronous=NORMAL;")      # + rendimiento WAL
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA cache_size=-64000;")       # 64MB opcional
    return conn
```
Reemplazar 15 `sqlite3.connect` en `model/datcorr_dao_*.py`, `ventana_principal.py`, `helpers_campos`.

### 3.2 Ruta APPDATA `utils/rutas.py`
```python
from pathlib import Path
import os, shutil, sqlite3

def ruta_base_appdata() -> Path:
    base = Path(os.getenv("APPDATA") or Path.home()) / "MI APP"
    base.mkdir(parents=True, exist_ok=True)
    return base

def ruta_datos() -> Path:
    return ruta_base_appdata() / "ventas.db"  # o User_data.db

def ruta_bases() -> Path:
    p = ruta_base_appdata() / "bases_g"
    p.mkdir(parents=True, exist_ok=True)
    return p

def migrar_si_necesario():
    vieja = Path(__file__).parent.parent / "bases_g"
    nueva = ruta_bases()
    if vieja.exists() and not any(nueva.iterdir()):
        for db in vieja.glob("*.db"):
            shutil.copy2(db, nueva / db.name)
    # User_data.db
    vieja_u = Path("database/User_data.db")
    nueva_u = ruta_base_appdata() / "User_data.db"
    if vieja_u.exists() and not nueva_u.exists():
        shutil.copy2(vieja_u, nueva_u)
```
`build.bat` no empaqueta `bases_g`; crea `dist/base_datcorr/bases_g` vacía para doc, pero runtime usa `APPDATA`.

---

## 4. Plan de Fases con Gates

### FASE 0 — Baseline (0.5 día) — GATE 0
**Tareas:** Inventario `grep -r sqlite3.connect`, `PRAGMA`, `obtener_ruta_bases`. Backup `database/User_data.db.bak` y `bases_g/*.db`. Documentar `journal_mode=delete`.
**Test:** `test_baseline.py` → `assert journal_mode == "delete"` y `ruta == exe_dir/bases_g`.
**Gate OK:** Checklist firmado, backup verificado → pasa a F1.

### FASE 1 — WAL (0.5 día) — GATE 1
**Tareas:** Crear `get_conn()`, refactor DAOs.
**Test `test_wal.py`:**
```python
def test_wal():
    conn = get_conn(":memory:")
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
def test_concurrencia():
    # 2 hilos escriben 100 filas, no raise "database is locked"
```
**Gate OK:** `pytest test_wal -q` verde → pasa a F2.

### FASE 2 — APPDATA + Migración (1 día) — GATE 2
**Tareas:** `utils/rutas.py` + `migrar_si_necesario()` llamado al iniciar `base_datcorr.py`.
**Test `test_rutas.py` / `test_migracion.py`:**
```python
def test_ruta_appdata(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert ruta_datos().parent.exists()
def test_migracion():
    # crea vieja/bases_g/a.db con 5 filas
    migrar_si_necesario()
    assert (ruta_bases()/"a.db").exists()
    assert row_count(vieja) == row_count(nueva)
    assert get_conn(str(nueva/"a.db")).execute("PRAGMA journal_mode").fetchone()[0]=="wal"
```
**Gate OK:** Migración en VM limpia pasa → pasa a F3.

### FASE 3 — Integración onedir (0.5 día) — GATE FINAL
**Tareas:** Compilar `build.bat --onedir`, ejecutar `dist/base_datcorr/base_datcorr.exe`, verificar escribe en `%APPDATA%/MI APP/` no en `_internal`.
**Test:** Manual + `test_integracion.py` CRUD 50 registros + reinicio verifica persistencia.
**Gate OK:** QA firma → merge a `main`.

**Rollback por fase:** `git revert` del commit de fase + restaurar `.bak`.

---

## 5. Riesgos y Controles

- **Shm/Wal bloqueado por antivirus** → `busy_timeout 5s` + fallback a `delete` si `WAL` falla.
- **APPDATA sin permiso** → fallback a `Path.home()/MI APP`.
- **DB corrupta post-migración** → copia, no movimiento; validación `PRAGMA integrity_check`.

---

## 6. Cronograma y Aprobación

| Fase | Duración | Responsable | Entregable |
|------|----------|-------------|------------|
| 0 | 0.5d | Dev | Inventario + backup |
| 1 | 0.5d | Dev | `get_conn` + tests |
| 2 | 1d | Dev | `rutas.py` + migración |
| 3 | 0.5d | QA | `dist` validado |

**Checklist Aprobación:**

- [ ] Viabilidad aprobada (firmado)
- [ ] Gate 0 OK
- [ ] Gate 1 test WAL verde
- [ ] Gate 2 migración verificada
- [ ] Gate 3 integración onedir sin regresión
- [ ] Merge a `main` + tag `v11.0-wal-appdata`

> **No avanzar a siguiente fase sin gate en verde.**

