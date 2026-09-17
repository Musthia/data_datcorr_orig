# Conclusión Final — Plan Unificado WAL + LOCALAPPDATA para DATCORR

## 1. Dictamen ejecutivo

Después de consolidar las dos auditorías técnicas y contrastarlas con la arquitectura real de `C:\data_datcorr_orig`, el plan unificado presenta una conclusión clara:

> **La migración a SQLite WAL + `%LOCALAPPDATA%\MI APP` es técnicamente viable, arquitectónicamente correcta para la aplicación de escritorio actual y recomendable, pero debe ejecutarse bajo las correcciones y gates definidos en este informe.**

El informe unificado resolvió las divergencias relevantes y adoptó seis bloqueos críticos: prueba WAL sobre archivo real, verificación del retorno de `journal_mode`, ausencia de fallback silencioso, lock de migración, validación de integridad/esquema/datos y backup consistente mediante `Connection.backup()`. fileciteturn1file0L7-L20

Por lo tanto, **no es necesario seguir discutiendo la conveniencia general de la arquitectura**. La decisión técnica puede considerarse tomada. La cuestión pendiente es de **implementación controlada, validación y aceptación de riesgos**.

---

# 2. Arquitectura final aprobada

```text
                    APLICACIÓN DATCORR
                           │
                           ▼
                 base_datcorr.exe
                    PyInstaller
                      --onedir
                           │
             ┌─────────────┴─────────────┐
             │                           │
             ▼                           ▼
      Código / recursos             Datos persistentes
                                        │
                                        ▼
                         %LOCALAPPDATA%\MI APP
                                        │
                    ┌───────────────────┼──────────────────┐
                    │                   │                  │
                    ▼                   ▼                  ▼
              User_data.db        bases_g/*.db        backups_bases/
                    │                   │
              .db-wal/.db-shm     .db-wal/.db-shm
```

El ejecutable queda separado de los datos persistentes. El plan unificado contempla `User_data.db`, `bases_g`, backups y `.migration.lock`. fileciteturn1file0L38-L52

Esta separación es superior a mantener bases modificables dentro de `dist` o junto al ejecutable.

---

# 3. Qué debe considerarse definitivamente corregido

La guía inicial **no debe implementarse literalmente**. Debe considerarse sustituida por el plan unificado.

Quedan descartadas estas prácticas:

- `:memory:` como prueba principal de WAL.
- Fallback silencioso `WAL → DELETE`.
- Migración sin lock.
- Validación basada solamente en `row_count`.
- Copia física ingenua de una BD activa en WAL.
- `check_same_thread=False` como solución de concurrencia.
- Ruta relativa para `User_data.db`.

Estas correcciones ya fueron adoptadas formalmente en el informe unificado. fileciteturn1file0L11-L18

---

# 4. Conexiones SQLite

`get_conn()` debe convertirse en la única puerta de acceso a SQLite.

La implementación debe:

```text
abrir conexión
↓
habilitar/verificar WAL
↓
configurar foreign_keys
↓
configurar busy_timeout
↓
ejecutar operación
↓
commit o rollback
↓
cerrar conexión
```

El wrapper propuesto sin `check_same_thread=False` es correcto como base. fileciteturn1file0L56-L70

El objetivo arquitectónico es:

> **Ningún DAO abre una conexión SQLite directamente.**

El inventario real identifica 28+ conexiones que deben auditarse y migrarse. fileciteturn1file0L24-L33

---

# 5. WAL: condición de aceptación

WAL debe probarse con un archivo SQLite real:

```python
db = tmp_path / "test.db"

with get_conn(str(db)) as conn:
    mode = conn.execute(
        "PRAGMA journal_mode"
    ).fetchone()[0]

assert mode.lower() == "wal"
```

Además:

- probar múltiples conexiones;
- probar lectores y escritores;
- comprobar `integrity_check`;
- comprobar recuperación después de reinicio.

No debe existir fallback silencioso. Si WAL es un requisito de la arquitectura, su imposibilidad debe generar un error detectable y registrado. El plan unificado adopta explícitamente este enfoque fail-closed. fileciteturn1file0L13-L18

---

# 6. Concurrencia

El modelo recomendado es:

```text
1 hilo → 1 conexión
```

No debe utilizarse `check_same_thread=False` para ocultar problemas de diseño.

El test mínimo debe cubrir:

```text
2 lectores
+
1 escritor
+
100 operaciones
```

y posteriormente conviene probar varios escritores, rollback y terminaciones inesperadas.

El `busy_timeout` ayuda frente a bloqueos breves, pero no sustituye transacciones correctamente diseñadas.

---

# 7. LOCALAPPDATA

La decisión unificada de utilizar:

```text
%LOCALAPPDATA%\MI APP
```

es adecuada para bases SQLite locales.

`APPDATA` queda únicamente como fallback y debe registrarse. fileciteturn1file0L74-L81

La estructura definitiva debe ser:

```text
%LOCALAPPDATA%\MI APP\
├── User_data.db
├── bases_g\
├── backups_bases\
└── .migration.lock
```

No deben utilizarse como ubicación persistente:

```text
dist\bases_g
database\User_data.db
```

---

# 8. Migración

La migración debe tratarse como una operación de infraestructura:

```text
Detectar instalación anterior
        ↓
Adquirir .migration.lock
        ↓
Validar origen
        ↓
Crear destino
        ↓
Transferir datos
        ↓
Validar integridad
        ↓
Validar esquema
        ↓
Validar datos
        ↓
Validar WAL
        ↓
Registrar éxito
        ↓
Liberar lock
```

El lock no es opcional: evita carreras si dos instancias arrancan simultáneamente.

El plan unificado incorpora pruebas de migración corrupta y doble instancia. fileciteturn1file0L109-L121

---

# 9. Validación de datos

`row_count` solamente es una primera comprobación.

La aceptación debe exigir:

```text
PRAGMA integrity_check
+
esquema
+
conteos por tabla
+
datos críticos
+
hash cuando corresponda
```

La base migrada debe poder abrirse y consultarse correctamente.

No se debe considerar exitosa una migración simplemente porque el número de registros coincide.

---

# 10. Backup y restore

Este punto debe considerarse obligatorio.

Con WAL pueden existir:

```text
base.db
base.db-wal
base.db-shm
```

Por ello, copiar solamente `base.db` mientras está activa no debe considerarse un backup consistente.

La decisión del informe unificado de utilizar:

```python
Connection.backup()
```

es correcta. fileciteturn1file0L13-L18

El criterio de aceptación debe ser:

```text
BACKUP
  ↓
RESTORE
  ↓
ABRIR
  ↓
integrity_check
  ↓
consultar datos
```

Un backup que nunca fue restaurado no debe considerarse plenamente validado.

---

# 11. Seguridad

## SQL dinámico

La vulnerabilidad identificada en `actualizar()` debe resolverse mediante whitelist de columnas.

Ejemplo conceptual:

```python
COLUMNAS_PERMITIDAS = {
    "nombre",
    "apellido",
    "fecha",
    "estado",
}
```

Nunca debe permitirse que un nombre de columna proveniente de entrada externa se incorpore directamente al SQL.

El checklist unificado incorpora expresamente esta corrección. fileciteturn1file0L134-L145

## Datos locales

Mover la BD a LOCALAPPDATA **no cifra sus contenidos**.

Si la información almacenada es sensible, debe evaluarse adicionalmente:

- cifrado de base;
- protección mediante Windows;
- permisos NTFS;
- solución de cifrado compatible con SQLite;
- o centralización de información sensible en PostgreSQL.

Esto debe definirse como requisito de seguridad, no asumirse automáticamente por utilizar LOCALAPPDATA.

---

# 12. `User_data.db`

La migración debe incluir también:

```text
User_data.db
```

y llevarlo a:

```text
%LOCALAPPDATA%\MI APP\User_data.db
```

La ruta de origen debe derivarse de una raíz conocida de la aplicación, no del directorio de trabajo actual.

El checklist unificado lo establece expresamente. fileciteturn1file0L132-L143

---

# 13. PyInstaller `onedir`

La arquitectura es compatible con `onedir`.

La regla debe ser:

```text
EXE + recursos → directorio de instalación
DATOS → LOCALAPPDATA
```

No se deben empaquetar las bases persistentes dentro del ejecutable.

El informe unificado determina además que `build.bat` no debe empaquetar `bases_g` ni `database` como almacenamiento persistente. fileciteturn1file0L28-L34

---

# 14. Esfuerzo realista

La estimación inicial de 1,5 días no representa adecuadamente la arquitectura real.

El inventario de 28+ conexiones, `User_data.db`, backups, concurrencia, migración, pruebas y build justifican:

```text
3,5 días de ejecución
+
0,5 día de diseño
=
4 días
```

El informe unificado adopta esta estimación. fileciteturn1file0L24-L33

Debe entenderse como una estimación razonable de implementación y validación, no como una garantía absoluta.

---

# 15. Gates definitivos

## GATE 0 — Baseline

Debe quedar documentado:

- inventario de conexiones;
- `User_data.db`;
- `bases_g`;
- esquema;
- conteos;
- integridad;
- ubicación actual;
- backups.

## GATE 1 — WAL

Debe comprobar:

- archivo real;
- WAL confirmado;
- múltiples conexiones;
- concurrencia;
- reinicio;
- integridad.

## GATE 2 — LOCALAPPDATA + migración

Debe comprobar:

- creación de rutas;
- permisos;
- lock;
- migración;
- integridad;
- esquema;
- datos;
- backup;
- rollback.

## GATE 3 — Integración

Debe comprobar:

```text
build
↓
instalación
↓
inicio
↓
login
↓
lectura
↓
escritura
↓
cierre
↓
reinicio
↓
persistencia
```

Además:

```text
versión anterior → versión nueva
```

debe preservar los datos.

El plan unificado define estas fases y el total de 4 días. fileciteturn1file0L87-L128

---

# 16. Checklist de release

No crear el tag de release hasta que todos estos puntos estén verdes:

```text
[ ] Inventario 28+ conexiones auditado
[ ] User_data.db incluido
[ ] get_conn centralizado
[ ] check_same_thread eliminado
[ ] WAL probado en archivo real
[ ] retorno de journal_mode validado
[ ] sin fallback silencioso
[ ] LOCALAPPDATA documentado
[ ] migration.lock implementado
[ ] integrity_check OK
[ ] esquema validado
[ ] datos validados
[ ] backup con Connection.backup()
[ ] restore probado
[ ] ruta User_data absoluta
[ ] whitelist SQL implementada
[ ] synchronous documentado
[ ] pruebas de corrupción
[ ] pruebas de interrupción
[ ] pruebas de permisos/espacio
[ ] persistencia validada
[ ] actualización validada
[ ] build onedir validado
[ ] dist limpio
[ ] QA aprobado
```

El checklist del informe unificado recoge estos criterios esenciales. fileciteturn1file0L132-L149

---

# 17. Límite de la arquitectura

Es importante no atribuir a SQLite WAL capacidades que no tiene.

### SQLite + WAL

Adecuado para:

- aplicación de escritorio;
- almacenamiento local;
- funcionamiento offline;
- múltiples lectores;
- concurrencia de escritura moderada.

### PostgreSQL

Preferible para:

- múltiples PCs compartiendo datos;
- usuarios concurrentes;
- base centralizada;
- backend web;
- auditoría central;
- servicios remotos.

Por tanto, esta mejora no contradice la evolución futura de DATCORR hacia PostgreSQL.

Puede verse como una mejora de la arquitectura desktop actual:

```text
DATCORR Desktop
      ↓
SQLite + WAL + LOCALAPPDATA
      ↓
Desktop robusto y persistente
      ↓
Arquitectura híbrida/web
      ↓
PostgreSQL central
```

---

# 18. Conclusión final

Después de unificar ambas auditorías, **no existe una objeción arquitectónica que impida realizar la implementación**.

La propuesta debe considerarse:

> **VIABLE, RECOMENDABLE Y APROPIADA PARA LA ARQUITECTURA DESKTOP ACTUAL DE DATCORR.**

Pero la aprobación debe ser condicionada a la implementación del plan corregido.

La solución final no consiste simplemente en:

```text
activar WAL
+
mover las DB
```

sino en:

```text
MEDIR
  ↓
CENTRALIZAR CONEXIONES
  ↓
IMPLEMENTAR WAL
  ↓
VALIDAR CONCURRENCIA
  ↓
MIGRAR A LOCALAPPDATA
  ↓
BLOQUEAR MIGRACIÓN
  ↓
VALIDAR INTEGRIDAD/ESQUEMA/DATOS
  ↓
IMPLEMENTAR BACKUP/RESTORE
  ↓
VALIDAR SEGURIDAD
  ↓
PROBAR ACTUALIZACIÓN
  ↓
VALIDAR BUILD
  ↓
QA
  ↓
RELEASE
```

## Dictamen definitivo

| Área | Dictamen |
|---|---|
| Arquitectura | **APROBADA** |
| Viabilidad técnica | **ALTA** |
| Viabilidad operativa | **ALTA** |
| WAL | **APROBADO CON TESTS OBLIGATORIOS** |
| LOCALAPPDATA | **APROBADO** |
| Migración | **APROBADA CON LOCK Y VALIDACIÓN** |
| Backup | **OBLIGATORIO CON RESTORE REAL** |
| Seguridad | **APROBADA CON CORRECCIONES** |
| PyInstaller onedir | **COMPATIBLE** |
| Riesgo después de correcciones | **BAJO–MEDIO** |
| Estimación | **4 días** |
| Release | **Solo después del checklist verde** |

### Decisión final

> **PROCEDER CON LA IMPLEMENTACIÓN.**

No recomiendo invertir más tiempo en discutir teóricamente la arquitectura salvo que aparezca un hallazgo durante la Fase 0.

El siguiente paso correcto es ejecutar **FASE 0 — Baseline**, obtener el inventario real de las 28+ conexiones y establecer el estado verificable de `User_data.db` y todas las bases de `bases_g`.

A partir de allí, cada modificación debe ser:

**pequeña → testeable → reversible → validada antes de continuar.**

El principio rector del proyecto debe ser:

> **Primero medir → después modificar → después validar → finalmente desplegar.**

La arquitectura ya está suficientemente definida. Ahora corresponde demostrarla sobre el entorno real de DATCORR.

---

## Estado final

**ARQUITECTURA: APROBADA**

**IMPLEMENTACIÓN: APROBADA CON CORRECCIONES OBLIGATORIAS**

**MIGRACIÓN: PROCEDER SOLO CON GATES EN VERDE**

**SEGURIDAD: CORRECCIONES OBLIGATORIAS ANTES DEL RELEASE**

**BACKUP/RESTORE: OBLIGATORIO**

**RELEASE `v11.0-wal-appdata`: CONDICIONADO AL CHECKLIST COMPLETO**
