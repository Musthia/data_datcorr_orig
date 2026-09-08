# FASE 0 — Baseline (Plan Rector) — DATCORR WAL+LOCALAPPDATA

**Fecha:** 2026-09-08
**Commit base:** `2103597 v9.0` → `2c63bf0 v10.0` (69 connects reales)
**Python 3.14.7 / SQLite 3.50.4**

## 1. Inventario Conexiones SQLite (69 líneas, 17 archivos reales)

Excluye `copias/`, `dist_g/`, `build/`, `venv/`:

- `base_datcorr.py:80` — `database/User_data.db` (login maestro + migrate)
- `migrate_passwords.py:21`
- `ventana_principal.py:529,1190,1313,1477,1878` — 5
- `controller/creador_plantillas.py:529,547,558,568,598` — 5
- `controller/dialogo_campos_habilitados.py:79` — PRAGMA table_info
- `controller/eliminador_plantillas.py:73`
- `controller/estadisticas.py:21`
- `controller/gestionador_backups.py:368,370` — backup src/dst
- `controller/helpers_campos.py:218`
- `model/datcorr_dao_*.py` — 11 DAOs × 3-4 = 32 (ej `datcorr_dao_dpec:10,28,39,49`)
- `ui/plantilla_*.py` — 2× por plantilla (autocomplete + carga)

**Total DAOs:** 11 (alondra..., dpec, escribania, igpj, igpj_listado_nuevo, ips, listado_vinculaciones, maternidad, mesa_entrada, mined, pediatrico)

**Objetivo Fase 1:** centralizar en `database/conexion.py:get_conn()` — ningún DAO abre directo.

## 2. Ubicaciones Actuales

- `bases_g/` → `C:\data_datcorr_orig\bases_g` ( junto a exe en onedir `dist/base_datcorr/bases_g` )
- `database/User_data.db` → `C:\data_datcorr_orig\database\User_data.db` (ruta relativa frágil `Path("database/...")`)

**Propuesto:** `%LOCALAPPDATA%\MI APP\` (fallback `APPDATA`)

## 3. Estado Bases (journal_mode=delete, integrity=ok)

| Base | Tablas | Filas `Datcorr_database` | journal_mode |
|------|--------|--------------------------|--------------|
| ALONDRA...CASINO.db | 2 | 0 | delete |
| DPEC.db | 1 | 1.486 | delete |
| ESCRIBANIA.db | 2 | 681 | delete |
| IGPJ.db | 1 | 33.510 | delete |
| IGPJ_LISTADO_NUEVO.db | 2 | 1.910 | delete |
| IPS.db | 1 | 22.779 | delete |
| LISTADO_VINCULACIONES.db | 2 | 82.628 | delete |
| MATERNIDAD.db | 3 | 31.484 | delete |
| MESA_ENTRADA.db | 2 | 0 | delete |
| MINED.db | 2 | 4.654 | delete |
| PEDIATRICO.db | 2 | 44.678 | delete |
| **Total** | — | **~220k** | — |

`User_data.db`: 2 usuarios (Fabio), `journal_mode delete`, `integrity ok`, `id_Usuarios_database` PK.

## 4. Esquema Ejemplo

`IGPJ_LISTADO_NUEVO`: `carpetas, caja, observacion, prefijo, legajo, localidad, entidad, anio, expediente, documento, estado, ingreso, egreso, registro` + `id_Datcorr_database`.

`PEDIATRICO`: `caja, estado, caratula, egreso, ingreso...` + `registro`.

## 5. Backups Verificados

- `database/User_data.db.bak` (creado por `migrate_passwords.py` 2026-09-08)
- `bases_g` → copiar a `backups_bases/` antes de Fase 2 (pendiente gate)

## 6. Gate 0 Checklist

- [x] Inventario 69 connects documentado
- [x] Esquema y conteos registrados
- [x] `journal_mode` delete confirmado (no WAL aún)
- [x] `integrity_check` ok 12/12 bases
- [x] Versiones Python/SQLite registradas
- [x] Backup User_data existente

**Gate 0: VERDE → autoriza Fase 1**

> Siguiente: `database/conexion.py` sin `check_same_thread=False`, `with get_conn():` + whitelist `actualizar()`.
