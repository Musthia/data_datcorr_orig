# Informe de Evaluación: Guía WAL + APPDATA

**Archivo evaluado:** `archivo_guia.md`
**Fecha:** 2026-09-08
**Evaluador:** Kilo
**Proyecto:** DATCORR (Python 3 + PySide6 + SQLite)

---

## Resumen Ejecutivo

La guía presenta una solución conceptualmente correcta pero con **vacíos críticos** respecto a la arquitectura real del proyecto. Es viable, pero requiere ajustes sustanciales antes de su implementación. El esfuerzo estimado (1.5 días) es **optimista**; la realidad del codebase sugiere 3-4 días mínimo.

---

## 1. Viabilidad Técnica Real

### 1.1 WAL Mode — viable, pero subestimado

**Veredicto:** ✅ Técnicamente viable, esfuerzo mayor al declarado.

La guía menciona "reemplazar 15 `sqlite3.connect`". En el codebase real existen **28+ conexiones SQLite directas** distribuidas en:

| Archivo | Conexiones |
|---------|-----------|
| `model/datcorr_dao_*.py` (11 archivos) | ~22 |
| `ventana_principal.py` | 3 |
| `base_datcorr.py` | 1 |
| `controller/creador_plantillas.py` | 4 |
| `controller/dialogo_campos_habilitados.py` | 1 |
| `migrate_passwords.py` | 1 |

Además, `database/User_data.db` se accede con ruta hardcodeada en:
- `base_datcorr.py:80` → `sqlite3.connect("database/User_data.db")`
- `ventana_principal.py:283` → `self.db_path = "database/User_data.db"`

La guía **omite completamente** esta base de datos de usuarios, que es crítica para el login y la seguridad.

### 1.2 APPDATA — viable, pero incompleto

**Veredicto:** ✅ Técnicamente viable, pero requiere migrar DOS ubicaciones, no una.

La guía propone migrar solo `bases_g` a `%APPDATA%/MI APP/bases_g`. El proyecto real tiene:

1. **`bases_g/*.db`** — bases de datos de plantillas (correctamente identificado)
2. **`database/User_data.db`** — base de usuarios/credenciales (omitido en la guía)
3. **Carpetas auxiliares:** `backups_bases/`, `copias/`, `archivados_bd/` — no consideradas

La función `migrar_si_necesario()` propuesta solo copia `bases_g` y `User_data.db` si el destino está vacío. Esto es frágil: si el destino existe pero está corrupto, no hay mecanismo de resincronización.

### 1.3 Modos de ejecución

El proyecto compila con `--onedir` y el `build.bat` sugiere soporte para `--onefile` (comentado). La guía solo menciona `--onedir`. En `--onefile`, `sys.executable` apunta al exe único y `_MEIPASS` es temporal; la ruta APPDATA sigue funcionando, pero `obtener_ruta_bases()` con lógica `exe_dir/bases_g` fallaría en `--onefile` (el exe está en temp).

---

## 2. Vulnerabilidades y Seguridad

### 2.1 Vulnerabilidades identificadas en la propuesta

| ID | Vulnerabilidad | Severidad | Descripción |
|----|---------------|-----------|-------------|
| V1 | `check_same_thread=False` | Alta | El wrapper propuesto desactiva la protección de hilos de SQLite. En PySide6, las señales Qt pueden cruzar hilos; acceso concurrente a la misma conexión causa corrupción silenciosa de datos. |
| V2 | Sin cifrado en APPDATA | Media | `%APPDATA%` es accesible por cualquier usuario del sistema. Las bases contienen datos sensibles (usuarios, hashes bcrypt, datos de salud en plantillas como PEDIATRICO/MATERNIDAD). Un usuario con acceso físico a la carpeta puede copiar/extraer toda la información. |
| V3 | Ruta hardcodeada `MI APP` | Baja | No hay configuración alternativa si APPDATA no es accesible (perfil roaming, disco lleno, antivirus). El fallback a `Path.home()/MI APP` propuesto también es problemático en entornos con perfiles móviles. |
| V4 | Migración sin validación de integridad | Media | `shutil.copy2` copia el archivo pero no valida `PRAGMA integrity_check` antes/después. Si la DB de origen está corrupta, la corrupción se replica al destino. |
| V5 | Sin control de concurrencia en migración | Baja | Si dos instancias de la app ejecutan `migrar_si_necesario()` simultáneamente, pueden ocurrir carreras en `any(nueva.iterdir())`. |
| V6 | Log en `base_datcorr.py` con nivel DEBUG | Media | `logging.basicConfig(level=logging.DEBUG)` en producción expone rutas internas, consultas SQL y estructuras de datos en stdout. No afecta la guía directamente, pero es un riesgo operativo descubierto durante la evaluación. |

### 2.2 Vulnerabilidades existentes en el codebase (no tratadas por la guía)

| ID | Vulnerabilidad | Severidad | Ubicación |
|----|---------------|-----------|-----------|
| V7 | SQL injection en `actualizar()` | Alta | `model/datcorr_dao_escribania.py:61` — `{columna}` se interpola directamente en la query sin validación de whitelist. |
| V8 | Conexiones sin cierre en excepciones | Media | Todos los DAOs abren `conn = sqlite3.connect(...)` y llaman `conn.close()` manualmente. Si ocurre una excepción entre `connect` y `close`, la conexión queda abierta (fuga de descriptores, lock de WAL). |
| V9 | Password hash expuesto en memoria UI | Baja | `ventana_principal.py:283` almacena `self.db_path` como string constante. |
| V10 | Sin `PRAGMA foreign_keys` actualmente | Media | SQLite desactiva foreign keys por defecto. La integridad referencial depende de la aplicación. |

---

## 3. Gaps y Omisiones de la Guía

### 3.1 Arquitectura

1. **No existe `utils/rutas.py`:** La guía propone crear este módulo, pero el proyecto actual centraliza rutas en `utils.py`. Agregar otro módulo de rutas fragmenta la arquitectura.
2. **No hay `database/conexion.py`:** La guía propone crear este módulo con `get_conn()`. Actualmente no existe, por lo que es una adición limpia, pero requiere refactorizar TODOS los DAOs y controladores.
3. **`obtener_ruta_bases()` tiene dependencias cruzadas:** Se importa en `ventana_principal.py`, `controller/creador_plantillas.py`, `controller/dialogo_campos_habilitados.py`, `controller/dialogo_backups.py`, `controller/selector_bases.py`, y múltiples `ui/plantilla_*.py`. Cualquier cambio de firma rompe múltiples puntos.

### 3.2 Testing

La guía propone tests unitarios (`test_wal.py`, `test_rutas.py`, `test_migracion.py`), pero:
- No especifica framework de testing (¿pytest?).
- No cubre el flujo de login con `User_data.db` migrado.
- No prueba la compilación PyInstaller post-migración (crítico para `--onedir`).
- No prueba el sistema de backups existente (`GestorBackups`) que depende de `obtener_ruta_bases()`.

### 3.3 Rollback

La guía menciona `git revert` como rollback, pero:
- Las bases de datos están **fuera del repositorio** (`bases_g/`, `database/` están en `.gitignore` implícito por ser datos).
- El rollback de código no revierte automáticamente la migración de archivos `.db`.
- No hay script de rollback automático (ej: `restaurar_backups.py` debería soportar rollback post-migración).

### 3.4 Build system

La guía asume que `build.bat` "no empaqueta `bases_g`", pero el `.spec` y `.bat` actuales crean **carpetas guía vacías** en `dist/base_datcorr/` incluyendo `database/` (línea 93). Si se implementa APPDATA, estas carpetas deberían dejar de crearse o marcarse claramente como obsoletas.

---

## 4. Esfuerzo Real Estimado

| Fase | Guía | Realista | Diferencia |
|------|------|----------|------------|
| Fase 0 (Baseline) | 0.5d | 0.5d | Igual |
| Fase 1 (WAL) | 0.5d | 1.0d | +0.5d: 28+ archivos, no 15; migración de `database/User_data.db` |
| Fase 2 (APPDATA) | 1.0d | 1.5d | +0.5d: migrar 2 bases, actualizar selector_bases, creador_plantillas, backups |
| Fase 3 (Integración) | 0.5d | 1.0d | +0.5d: probar `--onefile`, login, backup/restore |
| **Total** | **1.5d** | **3.5d** | **+2.0d** |

---

## 5. Recomendaciones

### 5.1 Acciones previas obligatorias

1. **Inventario real:** Ejecutar `grep -rn "sqlite3.connect" .` y obtener conteo exacto. Mapear todas las rutas de DB accesadas.
2. **Decidir sobre `database/User_data.db`:** Si se mueve a APPDATA, actualizar `base_datcorr.py:80` y `ventana_principal.py:283` antes de Fase 2.
3. **Evaluar cifrado:** Determinar si se requiere SQLCipher o similar para bases en APPDATA.

### 5.2 Ajustes a la implementación

1. **Eliminar `check_same_thread=False`** del wrapper. Usar conexiones por hilo o un pool thread-safe. En Qt, preferir conexiones cortas por operación (`with` statement) en lugar de conexiones persistentes.
2. **Agregar `PRAGMA integrity_check`** en la migración antes y después de `shutil.copy2`.
3. **Centralizar TODAS las rutas** en un solo módulo (`utils.py` existente o nuevo `database/conexion.py`), no fragmentar.
4. **Implementar wrapper con context manager:**
   ```python
   @contextmanager
   def get_conn(ruta_db: str):
       conn = sqlite3.connect(ruta_db, timeout=5.0)
       conn.execute("PRAGMA journal_mode=WAL")
       conn.execute("PRAGMA foreign_keys=ON")
       conn.execute("PRAGMA busy_timeout=5000")
       try:
           yield conn
       finally:
           conn.close()
   ```
5. **Actualizar `build.bat`:** Eliminar creación de carpetas `database/` y `bases_g/` vacías en `dist/`, o marcar como deprecated.

### 5.3 Testing

1. Agregar test de login post-migración (`test_login_migrado.py`).
2. Probar `GestorBackups` con rutas APPDATA.
3. Probar `--onefile` y `--onedir` por separado.
4. Probar en VM limpia (sin `bases_g` previo) para forzar migración.

### 5.4 Seguridad adicional

1. Evaluar ACL en `%APPDATA%/MI APP` (`os.chmod` en Linux/macOS, pero en Windows depende de NTFS).
2. Considerar compresión/backup automático de `User_data.db` cifrado con contraseña del usuario.
3. Sanitizar nombres de tablas/columnas en DAOs (V7: SQL injection en `actualizar()`).

---

## 6. Conclusión Final

| Criterio | Evaluación |
|----------|-----------|
| Viabilidad técnica | ✅ Alta, con ajustes |
| Viabilidad operativa | ⚠️ Media, requiere migración completa de `User_data.db` |
| Esfuerzo real | 3.5 días (no 1.5) |
| Riesgo de datos | ⚠️ Medio — migración toca bases críticas |
| Seguridad | ⚠️ Media — requiere cifrado y fix de `check_same_thread` |
| Compatibilidad | ✅ Alta — WAL es transparente, APPDATA es ruta estándar |

**Recomendación:** Aprobar la iniciativa, pero **no ejecutar la guía tal como está escrita**. Requiere iteración de diseño (1 día adicional) para:
1. Definir tratamiento de `database/User_data.db`
2. Eliminar `check_same_thread=False`
3. Agregar validación de integridad en migración
4. Actualizar inventario completo de conexiones

**Veredicto: APROBADO CON CONDICIONES.**

---

## 7. Checklist de Aprobación Revisado

- [ ] Viabilidad aprobada (este documento)
- [ ] Inventario completo de conexiones SQLite (`grep -rn sqlite3.connect`)
- [ ] Decisión sobre `database/User_data.db`: ¿se migra o queda en proyecto?
- [ ] Gate 0: Backup de `bases_g` + `database/User_data.db` verificado
- [ ] Gate 1: WAL implementado en TODAS las conexiones (28+), `check_same_thread=False` eliminado
- [ ] Gate 2: Migración APPDATA probada en VM limpia, con `integrity_check`
- [ ] Gate 3: Login, backups, CRUD y compilación `--onedir`/`--onefile` verificados
- [ ] Merge a `main` + tag `v11.0-wal-appdata`
