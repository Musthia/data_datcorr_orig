# Conclusiones — Backups en Google Drive (verificación + plan final de ejecución)

**Fecha:** 18/09/2026
**Base:** `docs/viabilidad_plan_backups_drive.md` (17/09/2026) verificado contra el proyecto real.
**Estado:** aprobado con condiciones — en ejecución.

## 1. Verificación del documento contra el proyecto real

| Afirmación del doc | Resultado | Evidencia |
|---|---|---|
| Rutas desde `obtener_ruta_bases()`, `gestionador_backups.py:50-62` | ✅ Correcto | `obtener_ruta_backups()` = `dirname(obtener_ruta_bases())/backups_bases` |
| `GestorBackups` + `QTimer` único, líneas 96-168 | ✅ Correcto | `__init__` crea `QTimer(singleShot)`, `_cargar_config`, `_aplicar_config` |
| `_verificar_automatico` / `_armar_timer`, líneas 245-288 | ✅ Correcto | Verificado en código |
| `realizar_backup()` carpeta `backup_...`, líneas 293-360 | ✅ Correcto | `strftime("backup_%Y%m%d_%H%M%S_%f")[:-3]`, emite `backup_completado`/`backup_fallido` |
| `_copiar_base()` con `Connection.backup()`, líneas 362-378 | ✅ Correcto | Con fallback a `shutil.copy2` ante `sqlite3.Error` |
| Ruta persistente `%LOCALAPPDATA%\MI APP`, `utils.py:39-52` | ✅ Correcto | `ruta_base_appdata()`; `config_backups.json` del repo es solo entorno dev |
| `DialogoBackups._respaldar_manual()` síncrono, líneas 177-191 | ✅ Correcto | Llama a `gestor.realizar_backup()` en hilo UI → congela con bases grandes |
| Patrón worker `QThread` en `dialogo_estadisticas.py:199-220`, retención 1044-1136 | ✅ Correcto | Clase `_Worker(QThread)` + lista `_all_workers` anti `destroyed while running` |
| Restore: selección → confirmación → superusuario → `restaurar_bases()`, líneas 259-340 | ✅ Correcto | Doble confirmación + `validar_codigo_superusuario` verificados |
| `restaurar_bases()` copia directa, parcial posible, líneas 73-125 | ✅ Correcto | Retorna `{restauradas, fallidas}` |
| Python `3.14.7` | ✅ Correcto | `venv\Scripts\python.exe -V` |
| Google libs en global, ausentes en `venv` | ✅ Correcto | `pip list` venv: sin `google-*`; intérprete global importa `googleapiclient` OK |
| `requirements.txt` solo PySide6/bcrypt/dotenv | ✅ Correcto | Líneas 1-3 |
| `build.bat` flujo efectivo; `.spec` ignorado (`*.spec` línea 90) | ✅ Correcto | `.gitignore:90`; `build.bat:44-76` modo onedir |
| Sin pytest/conftest; solo `tests/test_wal_fase1.py` | ✅ Correcto | `tests/` con 1 archivo; `pytest` no instalado en venv |
| Respaldo total ~110.723.072 bytes en `.db` | ✅ Correcto | Medido: 14 archivos, 110.723.072 bytes |
| Archivo mayor ~31.977.472 bytes | ✅ Correcto | Medido: `PEDIATRICO.db` = 31.977.472 bytes → subida simple inválida, resumible obligatoria |
| `docs/backups_drive.md` existe como anteproyecto | ✅ Correcto | Existe en `docs/` |

**Conclusión de la verificación:** el documento es fiel al proyecto. Ninguna corrección factual requerida. Se adopta como línea base.

## 2. Decisiones finales (adoptadas por defecto, reversibles)

| Decisión | Valor adoptado | Motivo |
|---|---|---|
| Cuenta de Drive | OAuth por usuario/PC (`InstalledAppFlow`) | Evita token compartido entre equipos (riesgo del doc) |
| Período Drive | Independiente del local, 7 días, configurable | No acoplar nube a ritmo local de 3 días |
| Scope OAuth | `drive.file` | La app crea su carpeta `DATCORR_backups`; mínimo privilegio |
| Credenciales | `credentials.json` despliegue manual; `token.json` en `%LOCALAPPDATA%\MI APP\drive\`; nunca en git ni en el exe | Seguridad + Gate 2 |
| Retención Drive | Sin borrado automático hasta aprobar política (se reporta cantidad/espacio) | Prudencia ante cuota |
| Restore | Doble confirmación + superusuario vigentes + preflight hash/manifiesto/`integrity_check` | Sin regresión de seguridad |

## 3. Plan final de ejecución por fases (con estado)

- [x] **Fase 0 — Baseline y blindaje**: `.gitignore` (credentials/token), sin secretos en repo, ruta persistente confirmada, tamaños medidos (14 `.db`, 110.723.072 bytes, mayor 31.977.472).
- [x] **Fase 1 — Servicio `controller/drive_backups.py`**: OAuth+refresh, carpeta raíz `DATCORR_backups`, subida resumible + backoff, manifiesto+sha256, listado/descarga validada. Deps en `requirements.txt` e instaladas en `venv` (api-client 2.200.0, auth 2.58.0, oauthlib 1.4.1). Gates 1: 10 tests mock en `tests/test_drive_backups.py` (11/11 con `test_wal_fase1.py`).
- [x] **Fase 2 — Configuración**: sección `drive` (`activo`, `periodo_dias=7`, `carpeta_id`, `ultimo_backup_drive`) con merge compatible + escritura atómica + helpers `drive_activo/periodo_drive/registrar_backup_drive/proxima_fecha_drive`. Gate 2 verde en tests.
- [x] **Fase 3 — Integración asíncrona**: `controller/workers_backups.py` (`BackupLocalWorker`, `DriveUploadWorker`, servicio propio por worker), `realizar_backup_async()`, `subir_ultimo_a_drive_async(manual=...)`, scheduler Drive independiente (`timer_drive`, `_verificar_drive`), guardas anti-duplicado, `backup_drive_completado/fallido` sin tocar el resultado local, cadena auto local→Drive. Tests en `tests/test_backup_workers.py`: **18/18 verde** (todo `tests/`).
- [x] **Fase 4 — UI `DialogoBackups`**: grupo Google Drive (conectar/desconectar, cuenta, subir ahora, auto+período independiente, último/próximo envío, errores, barra de progreso), respaldo local manual pasado a async, señales desconectadas al cerrar. `DriveConnectWorker` + `obtener_email()` + `set_drive_cuenta`. Tests en `tests/test_dialogo_backups_drive.py`: **27/27 verde** (todo `tests/`).
- [x] **Fase 5 — Restore desde Drive**: `preflight_restauracion()` (manifiesto+hash+extensiones+`integrity_check`), `DriveListWorker`/`DriveDownloadWorker`, origen Local/Drive en `DialogoRestaurarBackups` (descarga a `drive_tmp`, doble confirmación + superusuario vigentes, limpieza del temporal siempre). Robustez: imports de Google a nivel de módulo (nunca primer import en worker). Tests en `tests/test_restaurar_drive.py`: **33/33 verde** (todo `tests/`, 2 corridas).
- [x] **Fase 6 — Empaquetado/pruebas**: hidden-imports Google + `drive_backups`/`workers_backups` en `build.bat`; build onedir limpio (PYZ con ambos módulos, `googleapiclient`+`discovery_cache` en `_internal`, warnings solo de opcionales); sin credenciales en el bundle; `ui/`(15)+`model/`(14) sincronizados + carpeta guía `drive/`; smoke test exe vivo 15 s; guía en `docs/despliegue_drive.md`; **33/33 tests**.

**Pendiente del equipo/usuario antes de Fase 3+:** crear el cliente OAuth de escritorio en Google Cloud y colocar `credentials.json` en `%LOCALAPPDATA%\MI APP\drive\` (o `exe_dir\drive\`); sin eso no hay prueba real contra Drive (los tests usan mocks).

## 4. Criterios de aceptación del release (del doc, vigentes)

Backup local sin internet; fallo Drive nunca invalida local; todo resumible; reintentos sin duplicar; UI responsiva; token fuera del repo y sin logs; config antigua compatible; remoto completo solo con manifiesto+hash válidos; sin restore si falla hash/`integrity_check`; doble confirmación + superusuario; build onedir en entorno limpio; tests + procedimiento manual; retención/cuenta aprobadas.
