# Plan Unificado — WAL + APPDATA para DATCORR (Verificación de 2 Auditorías)

> **Origen:** `archivo_guia.md` (propuesta inicial 1.5d) vs `CONCLUSIONES_AUDITORIA...` (Equipo A) y `evaluacion_guia.md` (Equipo b). Este documento verifica ambas y unifica criterios en un plan real para `C:\data_datcorr_orig`.

---

## 1. Verificación — Coincidencias Totales (Aprobar sin discusión)

Ambos equipos coinciden en 6 bloqueos críticos; se adoptan tal cual:

| # | Punto                                                                                                 | Estado                          |
| - | ----------------------------------------------------------------------------------------------------- | ------------------------------- |
| 1 | Test WAL con`:memory:` es inválido — usar archivo real en `tmp_path/test.db`                    | **Adoptado**              |
| 2 | Validar retorno`PRAGMA journal_mode=WAL` (`fetchone()[0].lower()=="wal"` o `raise`)             | **Adoptado**              |
| 3 | Prohibido fallback silencioso`WAL→DELETE`                                                          | **Adoptado: fail-closed** |
| 4 | Migración necesita lock`.migration.lock`                                                           | **Adoptado**              |
| 5 | `row_count` insuficiente — exigir `integrity_check + esquema + datos`                            | **Adoptado**              |
| 6 | Backup físico con`base.db` copiada en WAL es inconsistente — usar `sqlite3.Connection.backup()` | **Adoptado**              |

Ambos validan como positivo: separar datos del exe, centralizar `get_conn()`, migración por copia, desarrollo por fases con gates.

---

## 2. Divergencias Arbitradas

| Tema                                              | Equipo A (Auditoría)                               | Equipo Kilo                                                                                                            | Criterio Unificado                                                                                                                          |
| ------------------------------------------------- | --------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| **Ubicación**                              | `LOCALAPPDATA` preferible a `APPDATA` Roaming   | `APPDATA` incompleto, faltan `User_data.db`                                                                        | **`%LOCALAPPDATA%\MI APP`** con fallback `APPDATA→Path.home()` logueado. Justificado: DB SQLite local no debe roamear.           |
| **Inventario conexiones**                   | Genérico "múltiples connects"                     | **28+ connects reales**: `model/*DAO` 22, `ventana_principal` 3, `base_datcorr`1, `cargador_plantillas`4 | Se adopta inventario: grep real, incluye`database/User_data.db` omitida en guía inicial (V1).                                            |
| **check_same_thread**                       | Revisar, preferir 1 hilo→1 conexión               | Eliminar`check_same_thread=False`, usar contextmanager                                                               | **Eliminar**. Wrapper sin ese flag, `with get_conn():` corta.                                                                       |
| **Ruta `database/User_data.db` relativa** | `Path("database/...")` frágil, usar `APP_ROOT` | Omitida en guía, debe migrarse                                                                                        | **Migrar también `User_data.db`** a `LOCALAPPDATA/MI APP/User_data.db`, derivar vieja via `Path(__file__).parent / "database"` |
| **Esfuerzo**                                | No cuantifica, enfoca riesgos                       | 1.5d →**3.5d** (+2d por 28 archivos, User_data, backups, onefile/onedir)                                        | **3.5d** realista, +0.5d diseño = **4d**                                                                                       |
| **Build**                                   | Compatible onedir, separar datos                    | `build.bat` crea `database/` vacía, `.spec` hardcodeado                                                         | **No empaquetar `bases_g` ni `database`**, solo `ui/img/model` como datas. `dist/base_datcorr/bases_g` queda vacía guía.    |
| **Seguridad**                               | Evaluar cifrado/SQLCipher                           | Señala`V7 SQL injection actualizar()`, `V8 fuga conns`                                                            | Ambas se adoptan: whitelist columnas + contextmanager.                                                                                      |

---

## 3. Arquitectura Real Unificada

```
exe: dist/base_datcorr/base_datcorr.exe + _internal/ + ui/ img/ model/  (onedir, sin temp)
datos: %LOCALAPPDATA%\MI APP\
        ├─ User_data.db (+ .db-wal/.db-shm)
        └─ bases_g/*.db (+ .db-wal/.db-shm)
        ├─ backups_bases/  (GestorBackups migrado)
        └─ .migration.lock
```

**Módulos:**

- `database/conexion.py:get_conn(ruta)` — única puerta, sin `check_same_thread=False`, con `WAL/NORMAL/busy_timeout/foreign_keys` verificado, `yield` + `close` en `finally`.
- `utils/rutas.py` — `ruta_base_appdata()`, `ruta_bases()`, `ruta_user_db()`, `migrar_si_necesario()` con lock y `integrity_check`.

---

## 4. Implementación Correcta (reemplaza fragmentos de guía inicial)

**WAL verificado, sin fallback:**

```python
def get_conn(ruta: str):
    conn = sqlite3.connect(ruta, timeout=5.0)
    mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()[0]
    if mode.lower() != "wal":
        conn.close()
        raise RuntimeError(f"WAL no habilitado: {mode}")
    conn.execute("PRAGMA synchronous=NORMAL;") # documentar vs FULL si crítico
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn
# uso: with get_conn(str(ruta)) as conn: conn.execute(...); conn.commit()
```

**Rutas con LOCALAPPDATA:**

```python
def ruta_base_appdata() -> Path:
    base = Path(os.getenv("LOCALAPPDATA") or os.getenv("APPDATA") or Path.home()) / "MI APP"
    if "LOCALAPPDATA" not in os.environ:
        logging.warning("LOCALAPPDATA no disponible, fallback")
    base.mkdir(parents=True, exist_ok=True)
    return base
```

---

## 5. Plan por Fases Reales con Gates (no avanzar sin verde)

### FASE 0 — Baseline 0.5d — GATE 0

**Hacer:** `grep -rn sqlite3.connect` → 28 hits, `PRAGMA table_info` de `bases_g/*.db` + `User_data.db`, backup `.bak` + `PRAGMA integrity_check` ok, doc esquema.
**Test:** `test_baseline.py` `journal_mode==delete` y rutas `exe_dir`.
**Gate:** inventario completo + backups verificados.

### FASE 1 — WAL 1.0d — GATE 1

**Hacer:** Crear `get_conn`, refactor 28 sitios a `with get_conn():`, whitelist `actualizar(columna)` vs `V7`, cerrar con `finally`.
**Test (corregido):**

```python
def test_wal_archivo_real(tmp_path):
    db = tmp_path/"test.db"
    with get_conn(str(db)) as c: assert c.execute("PRAGMA journal_mode").fetchone()[0].lower()=="wal"
def test_concurrencia_2R1W(tmp_path): # 2 lectores +1 escritor 100 ops
```

**Gate:** WAL en archivo real, 100 ops sin `database is locked`, `integrity_check` ok.

### FASE 2 — APPDATA + Migración 1.5d — GATE 2

**Hacer:** `rutas.py` + `migrar_si_necesario()` con `.migration.lock` (filelock), `shutil.copy2` + `Connection.backup()` para consistencia, validar `integrity_check`, conteos por tabla, hash.
**Test:**

```python
def test_migracion_limpia(tmp_path, monkeypatch): ...
def test_migracion_corrupta(): ... 
def test_doble_instancia_lock(): ...
def test_login_migrado(): # base_datcorr.py:80 con ruta APPDATA
```

**Gate:** VM limpia, base corrupta detectada, doble instancia sin carrera, login OK.

### FASE 3 — Integración 1.0d — GATE FINAL

**Hacer:** `build.bat --onedir`, probar `dist/base_datcorr/base_datcorr.exe` escribe en `%LOCALAPPDATA%`, `GestorBackups` con nueva ruta, `--onefile` opcional.
**Test:** `test_persistencia` crear→cerrar→reabrir, `test_actualizacion` v10→v11 datos permanecen, `test_backup_restore` con `backup()`.

**Total 4.0d** (3.5d Kilo +0.5d diseño).

---

## 6. Checklist Unificado de Aprobación (reemplaza los 2 previos)

- [ ] Inventario 28+ connects auditado
- [ ] `database/User_data.db` incluido en migración (no solo `bases_g`)
- [ ] `get_conn` sin `check_same_thread`, con `with`
- [ ] WAL probado en archivo real + validación retorno
- [ ] Sin fallback silencioso (fail-closed logueado)
- [ ] `LOCALAPPDATA` decidido y documentado
- [ ] Lock `.migration.lock` implementado
- [ ] `integrity_check` + esquema + datos (no solo row_count)
- [ ] Backup vía `Connection.backup()` + restore probado
- [ ] `APPROOT / database/User_data.db` (no relativo)
- [ ] Whitelist `actualizar()` anti-SQL injection
- [ ] `synchronous` documentado (NORMAL vs FULL)
- [ ] Tests interrupción / espacio / permisos / corrupción
- [ ] Persistencia y actualización probadas
- [ ] `build.bat` no empaqueta `bases_g`, `dist` limpio
- [ ] Tag `v11.0-wal-appdata` solo con todos verdes

**Veredicto Unificado: VIABLE — APROBADO CON CORRECCIONES OBLIGATORIAS.** No etiquetar `v11.0` hasta checklist completo. Riesgo tras correcciones: BAJO-MEDIO.
