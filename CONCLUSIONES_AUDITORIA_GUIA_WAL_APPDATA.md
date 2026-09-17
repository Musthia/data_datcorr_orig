# Conclusiones de Auditoría — Guía WAL + APPDATA

## 1. Alcance

Este documento evalúa la guía propuesta para incorporar SQLite WAL y trasladar las bases de datos persistentes a `%APPDATA%`, manteniendo el empaquetado `dist/base_datcorr --onedir`.

La evaluación se centra en:

- Viabilidad técnica y operativa.
- Correctitud de la implementación propuesta.
- Integridad y persistencia de datos.
- Concurrencia SQLite/WAL.
- Seguridad de archivos y rutas.
- Migración y rollback.
- Compatibilidad con PyInstaller/onedir.
- Calidad de las pruebas y gates.
- Riesgos que deberían corregirse antes de aprobar la implementación.

La guía original plantea una migración conservadora: copiar las bases desde la ubicación anterior hacia APPDATA, mantener compatibilidad mediante wrappers y avanzar mediante fases con gates. Ese enfoque general es sólido. fileciteturn0file0L16-L24

---

## 2. Veredicto ejecutivo

**Veredicto: VIABLE, pero no debería aprobarse exactamente en su forma actual.**

La arquitectura propuesta es razonable y puede mejorar de forma importante la robustez de la aplicación, especialmente al separar los datos modificables del directorio del ejecutable y centralizar la configuración SQLite.

Sin embargo, hay varios puntos que deben corregirse antes de llevarla a producción:

### Prioridad crítica

1. **No utilizar `:memory:` para validar WAL.**
   El test propuesto no representa una base SQLite real en disco y puede producir una conclusión incorrecta sobre el comportamiento de WAL.

2. **No implementar un fallback silencioso de WAL a `DELETE`.**
   Si WAL falla, cambiar automáticamente de modo puede ocultar un problema de infraestructura o permisos y producir comportamientos diferentes entre instalaciones.

3. **Validar el resultado real de `PRAGMA journal_mode=WAL`.**
   SQLite puede devolver un modo distinto del solicitado. La aplicación debe comprobar el resultado y actuar explícitamente.

4. **La migración debe tener bloqueo/semáforo.**
   Si dos instancias arrancan simultáneamente, ambas podrían intentar migrar/copiarlas.

5. **La migración no debe limitarse a `row_count`.**
   Dos bases pueden tener el mismo número de filas y aun así contener datos diferentes o estar corruptas.

6. **Debe existir una política explícita de backup y recuperación.**
   Copiar una base no equivale a disponer de un mecanismo de backup operativo.

### Prioridad alta

7. Usar `LOCALAPPDATA` o justificar técnicamente `APPDATA`/Roaming para bases SQLite.
8. Evitar `Path.home()` como fallback de seguridad para datos de aplicación.
9. Revisar `check_same_thread=False`: no debe utilizarse como solución general de concurrencia.
10. Hacer transacciones explícitas en operaciones de escritura.
11. Añadir pruebas de corrupción, interrupción durante migración y recuperación.
12. Definir permisos y exposición de los archivos de base de datos.

---

## 3. Lo que está bien planteado

### 3.1 Separar datos del ejecutable

La decisión de trasladar las bases modificables fuera del directorio de instalación es correcta.

La guía identifica correctamente el problema de mantener bases junto al ejecutable y propone una ubicación persistente en APPDATA. fileciteturn0file0L30-L34

Esto aporta:

- Persistencia frente a reinstalaciones.
- Menor riesgo de pérdida accidental al reemplazar el ejecutable.
- Separación entre código y datos.
- Mejor comportamiento cuando el programa se instala en una ubicación protegida.
- Posibilidad de actualizar el ejecutable sin tocar los datos.

### 3.2 Centralizar las conexiones SQLite

La creación de `get_conn()` es una mejora arquitectónica importante.

Centralizar:

- `foreign_keys`
- `busy_timeout`
- `synchronous`
- `journal_mode`
- configuración de caché

reduce el riesgo de que diferentes módulos trabajen con configuraciones SQLite incompatibles.

La guía propone precisamente sustituir múltiples llamadas directas a `sqlite3.connect` por un wrapper común. fileciteturn0file0L40-L52

**Recomendación:** convertir este wrapper en la única puerta de acceso a SQLite.

### 3.3 Migración por copia

La estrategia de copiar y no mover es correcta para una primera migración.

Permite:

- conservar el origen;
- comparar origen y destino;
- hacer rollback;
- recuperar datos si la migración falla.

La guía ya contempla esta filosofía. fileciteturn0file0L107-L121

### 3.4 Desarrollo por fases

Los gates son una de las mejores partes de la propuesta.

La secuencia:

`Baseline → WAL → APPDATA → integración`

reduce el riesgo de modificar demasiadas variables simultáneamente.

También es correcta la regla:

> No avanzar a siguiente fase sin gate en verde.

La guía la establece expresamente. fileciteturn0file0L149-L158

---

# 4. Vulnerabilidades y debilidades detectadas

## 4.1 Uso incorrecto de `:memory:` en el test WAL

La guía propone:

```python
conn = get_conn(":memory:")
assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
```

Esto debe cambiarse.

Una base `:memory:` no representa el comportamiento de una base SQLite persistente en disco y no es apropiada para validar la arquitectura WAL que se pretende desplegar.

### Corrección

Crear una base temporal real:

```python
db_path = tmp_path / "test.db"

conn = get_conn(str(db_path))

mode = conn.execute(
    "PRAGMA journal_mode"
).fetchone()[0]

assert mode.lower() == "wal"
```

Esto prueba exactamente el escenario que utilizará la aplicación.

---

## 4.2 `journal_mode=WAL` debe verificarse

No basta con ejecutar:

```python
conn.execute("PRAGMA journal_mode=WAL;")
```

La aplicación debe comprobar el valor devuelto.

Ejemplo:

```python
mode = conn.execute(
    "PRAGMA journal_mode=WAL;"
).fetchone()[0]

if mode.lower() != "wal":
    raise RuntimeError(
        f"No se pudo habilitar WAL. SQLite devolvió: {mode}"
    )
```

Esto convierte un problema silencioso en un error detectable.

---

## 4.3 No recomiendo fallback automático WAL → DELETE

La guía plantea:

> fallback a `delete` si WAL falla.

Esto es peligroso desde el punto de vista de diagnóstico y operación. fileciteturn0file0L132-L136

Un fallback automático puede hacer que:

- una instalación utilice WAL;
- otra instalación utilice DELETE;
- el desarrollador crea que todas utilizan la misma configuración;
- aparezcan problemas de concurrencia únicamente en algunos equipos.

### Mejor estrategia

**Fail closed para la configuración esperada.**

Si WAL es requisito:

```text
Intentar WAL
     ↓
¿Resultado = WAL?
     ├── Sí → continuar
     └── No → registrar error + informar al usuario + detener acceso a esa BD
```

Si realmente se necesita compatibilidad con equipos antiguos, el fallback debe ser una decisión explícita y registrada.

---

# 5. `APPDATA` vs `LOCALAPPDATA`

La guía propone:

```python
Path(os.getenv("APPDATA")) / "MI APP"
```

Técnicamente funciona, pero para una aplicación de escritorio Windows que almacena bases SQLite locales, **`LOCALAPPDATA` suele ser una ubicación más apropiada**.

`APPDATA` corresponde al perfil roaming. Una base de datos local puede generar problemas innecesarios si el perfil se sincroniza o se transporta.

Para datos locales de la aplicación sería preferible:

```python
LOCALAPPDATA
```

Por ejemplo:

```text
%LOCALAPPDATA%\MI APP\
```

### Recomendación

Cambiar a:

```python
base = Path(
    os.getenv("LOCALAPPDATA")
    or os.getenv("APPDATA")
    or Path.home()
) / "MI APP"
```

Pero el fallback debe registrarse y validarse.

**No recomiendo utilizar simplemente `Path.home()` sin advertencia**, porque puede terminar colocando datos en una ubicación no prevista.

---

# 6. Riesgo de concurrencia durante la migración

La función:

```python
migrar_si_necesario()
```

comprueba si el destino está vacío y después copia los archivos.

Existe una ventana de carrera:

```text
Instancia A → comprueba destino vacío
Instancia B → comprueba destino vacío
Instancia A → comienza copia
Instancia B → comienza copia
```

Esto puede generar conflictos o archivos incompletos.

## Solución

Utilizar un mecanismo de migración exclusiva.

Por ejemplo:

```text
APPDATA/MI APP/.migration.lock
```

La primera instancia adquiere el lock.

Las demás:

- esperan;
- continúan si la migración terminó;
- o abortan si existe una migración fallida.

---

# 7. Validación de integridad insuficiente

La prueba propuesta:

```python
assert row_count(vieja) == row_count(nueva)
```

es necesaria, pero insuficiente.

Dos bases pueden tener:

```text
100.000 filas
```

y no contener los mismos datos.

## Validación recomendada

Después de copiar:

```sql
PRAGMA integrity_check;
```

y además comparar:

- cantidad de tablas;
- cantidad de registros por tabla;
- esquema;
- índices;
- triggers;
- tamaño;
- hash del archivo cuando corresponda;
- consultas representativas.

### Mejor gate de migración

```text
Archivo existe
      ↓
SQLite abre correctamente
      ↓
integrity_check = ok
      ↓
Esquema coincide
      ↓
Conteos coinciden
      ↓
Registros críticos coinciden
      ↓
WAL activo
      ↓
Migración aprobada
```

La guía ya contempla `PRAGMA integrity_check`, pero debe elevarse de recomendación a condición obligatoria del gate. fileciteturn0file0L132-L136

---

# 8. Riesgo de archivos WAL y SHM

Con WAL pueden aparecer archivos asociados:

```text
base.db
base.db-wal
base.db-shm
```

Esto es normal.

Pero introduce una consideración importante para backup, copia y mantenimiento.

## Regla crítica

**No copiar una base SQLite activa mediante una simple copia de `base.db` si se pretende obtener un backup consistente.**

Durante actividad WAL, parte de la información puede encontrarse en:

```text
base.db-wal
```

Por ello, los backups deben utilizar un mecanismo SQLite seguro, preferentemente:

```python
Connection.backup()
```

o cerrar correctamente la conexión antes de realizar una copia física.

---

# 9. `check_same_thread=False` requiere revisión

La guía propone:

```python
sqlite3.connect(
    ruta_db,
    timeout=5.0,
    check_same_thread=False
)
```

Esto no debe interpretarse como una solución de concurrencia.

`check_same_thread=False` solamente permite que una conexión sea utilizada desde diferentes hilos. No hace automáticamente segura la utilización concurrente de esa misma conexión.

### Recomendación

Preferir:

```text
1 hilo → 1 conexión
```

y crear conexiones mediante `get_conn()`.

No compartir indiscriminadamente un objeto `sqlite3.Connection` entre threads.

---

# 10. `busy_timeout` no sustituye las transacciones

La configuración:

```python
PRAGMA busy_timeout=5000;
```

es adecuada como mecanismo de tolerancia a bloqueos breves.

Pero no soluciona:

- transacciones demasiado largas;
- conexiones sin cerrar;
- commits ausentes;
- escrituras mal diseñadas;
- múltiples procesos escribiendo indefinidamente.

Por eso debe acompañarse de una política clara:

```text
abrir conexión
↓
BEGIN
↓
operaciones
↓
COMMIT
↓
cerrar conexión
```

y ante error:

```text
ROLLBACK
↓
cerrar
```

---

# 11. `synchronous=NORMAL`

La elección:

```sql
PRAGMA synchronous=NORMAL;
```

es razonable con WAL cuando se prioriza rendimiento.

Sin embargo, debe documentarse como una decisión de ingeniería y no simplemente como una configuración universal.

Para datos especialmente críticos, debe evaluarse:

```sql
PRAGMA synchronous=FULL;
```

### Recomendación

Si DATCORR contiene información que no puede reconstruirse fácilmente, realizar una prueba comparativa:

- NORMAL;
- FULL;

y decidir según el nivel de riesgo aceptable.

---

# 12. Seguridad de los archivos SQLite

Mover la base a APPDATA mejora la arquitectura, pero **no cifra los datos**.

SQLite no proporciona cifrado de base de datos por defecto.

Por tanto, si la base contiene información sensible, un usuario que tenga acceso al equipo podría potencialmente acceder al archivo.

## Riesgo

```text
Aplicación
   ↓
%LOCALAPPDATA%\MI APP\*.db
   ↓
Usuario con acceso al equipo
   ↓
Puede intentar abrir el SQLite directamente
```

### Recomendación

Determinar si la información requiere:

- cifrado de base;
- protección del sistema operativo;
- controles NTFS;
- cifrado mediante una solución compatible con SQLite;
- o migración de datos sensibles al servidor PostgreSQL.

Para DATCORR, esto debe definirse como requisito de seguridad y no como una consecuencia automática de usar APPDATA.

---

# 13. No guardar secretos dentro de la base local

Si `User_data.db` contiene credenciales, tokens, claves API u otros secretos, trasladarlo a APPDATA no constituye una protección suficiente.

Las contraseñas nunca deben almacenarse en texto plano.

Para credenciales locales:

```text
Contraseña
   ↓
hash robusto
   ↓
base
```

y para secretos que la aplicación necesita recuperar, evaluar mecanismos seguros del sistema operativo, como Windows Credential Manager/DPAPI, según el diseño.

---

# 14. Migración de `User_data.db`

La guía contempla:

```python
vieja_u = Path("database/User_data.db")
```

Este punto debe corregirse porque el directorio de trabajo actual puede no coincidir con el directorio del ejecutable.

No conviene depender de:

```python
Path("database/User_data.db")
```

La ruta debe derivarse de una raíz conocida de la aplicación.

Por ejemplo:

```python
APP_ROOT = Path(__file__).resolve().parent.parent
vieja_u = APP_ROOT / "database" / "User_data.db"
```

o mediante una función centralizada de rutas.

---

# 15. Compatibilidad con PyInstaller `onedir`

La estrategia es compatible con `onedir`.

La separación recomendada es:

```text
INSTALACIÓN
│
├── base_datcorr.exe
├── _internal/
└── recursos estáticos

DATOS DEL USUARIO
│
└── %LOCALAPPDATA%\MI APP    ├── User_data.db
    └── bases_g        ├── *.db
        ├── *.db-wal
        └── *.db-shm
```

Esta separación es arquitectónicamente mejor que guardar bases modificables dentro del directorio del ejecutable.

---

# 16. Seguridad de las rutas

Debe evitarse aceptar rutas provenientes directamente de entrada del usuario sin validación.

Si en algún momento el sistema permite seleccionar una base:

```text
ruta proporcionada
       ↓
normalización
       ↓
resolución absoluta
       ↓
validación de extensión
       ↓
validación de ubicación permitida
       ↓
abrir
```

También conviene impedir nombres de archivo inesperados o rutas que intenten salir de la carpeta de datos cuando el diseño exige aislamiento.

---

# 17. Tests que faltan

La guía tiene una buena base de pruebas, pero para producción agregaría los siguientes tests.

## Test de WAL

- WAL activo.
- WAL sobre archivo real.
- reinicio de conexión.
- múltiples conexiones.

## Test de concurrencia

- 2 lectores + 1 escritor.
- varios escritores.
- 100/1.000 operaciones.
- rollback durante concurrencia.
- proceso terminado inesperadamente.

## Test de migración

- base inexistente.
- base vacía.
- base válida.
- base corrupta.
- destino parcialmente copiado.
- migración interrumpida.
- dos instancias simultáneas.
- permisos insuficientes.
- espacio insuficiente.

## Test de persistencia

```text
crear registro
↓
cerrar aplicación
↓
abrir aplicación
↓
buscar registro
↓
debe existir
```

## Test de actualización

```text
versión anterior
↓
instalar versión nueva
↓
datos permanecen
```

## Test de rollback

```text
migración
↓
simular error
↓
restaurar origen
↓
aplicación funciona
```

---

# 18. Gate de producción recomendado

Propongo modificar los gates originales.

## GATE 0 — Baseline

Debe comprobar:

- inventario de conexiones;
- backup probado;
- esquema documentado;
- integridad de todas las bases;
- conteos registrados;
- versión SQLite/Python.

## GATE 1 — WAL

Debe comprobar:

- archivo real;
- WAL confirmado;
- múltiples conexiones;
- concurrencia;
- recuperación después de reinicio;
- integridad.

## GATE 2 — APPDATA

Debe comprobar:

- creación de carpeta;
- permisos;
- migración;
- lock de migración;
- integridad;
- conteos;
- esquema;
- persistencia.

## GATE 3 — Instalación

Debe comprobar:

- instalación limpia;
- actualización sobre instalación existente;
- ejecución desde `onedir`;
- datos persistentes;
- rollback;
- antivirus;
- permisos de usuario estándar.

---

# 19. Arquitectura recomendada final

La arquitectura que recomiendo es:

```text
                 ┌───────────────────────┐
                 │    base_datcorr.exe   │
                 └───────────┬───────────┘
                             │
                             ▼
                 ┌───────────────────────┐
                 │     utils/rutas.py    │
                 │     Rutas centrales   │
                 └───────────┬───────────┘
                             │
                             ▼
                 ┌───────────────────────┐
                 │   database/conexion   │
                 │       get_conn()      │
                 └───────────┬───────────┘
                             │
             ┌───────────────┼────────────────┐
             ▼               ▼                ▼
          WAL             FK ON          BUSY TIMEOUT
             │
             ▼
    %LOCALAPPDATA%\MI APP
             │
       ┌─────┴─────┐
       ▼           ▼
 User_data.db   bases_g\*.db
```

El ejecutable y los datos quedan claramente separados.

---

# 20. Política recomendada de backup

Debe establecerse antes de producción:

### Backup lógico/seguro

Usar SQLite Backup API o un procedimiento equivalente que garantice consistencia.

### Backup externo

Mantener copias en otra ubicación:

```text
Backup local
+
Backup externo
```

### Retención

Como mínimo:

```text
última copia
últimos días
copias periódicas
```

La cantidad exacta debe definirse según el valor de los datos.

### Restauración

Un backup que nunca fue restaurado no debe considerarse completamente validado.

Por tanto:

```text
BACKUP
  ↓
TEST DE RESTORE
  ↓
VALIDACIÓN
```

debe formar parte del procedimiento.

---

# 21. Recomendación sobre SQLite vs PostgreSQL

Esta guía es perfectamente válida si DATCORR continúa siendo una aplicación principalmente local.

Sin embargo, WAL **no convierte SQLite en una base de datos multiusuario de servidor**.

SQLite + WAL es excelente para:

- aplicación de escritorio;
- datos locales;
- múltiples lecturas;
- escritura concurrente moderada;
- funcionamiento offline.

No es la solución ideal si el sistema evoluciona hacia:

- múltiples PCs compartiendo una misma base por red;
- muchos usuarios escribiendo simultáneamente;
- operaciones centralizadas;
- acceso web;
- auditoría central;
- replicación servidor/cliente.

En ese escenario, PostgreSQL sigue siendo una mejor arquitectura central.

Esto es especialmente importante para el proyecto DATCORR, donde ya existe una línea de trabajo hacia PostgreSQL y una futura arquitectura web.

---

# 22. Prioridad de correcciones

| Prioridad | Problema | Acción |
|---|---|---|
| 🔴 Crítica | Test WAL con `:memory:` | Cambiar a archivo temporal |
| 🔴 Crítica | Fallback silencioso WAL→DELETE | Eliminar o hacerlo explícito |
| 🔴 Crítica | Migración sin lock | Implementar exclusión |
| 🔴 Crítica | Validación solo por `row_count` | Añadir integrity/schema/data checks |
| 🔴 Crítica | Backup físico de SQLite WAL | Usar backup seguro |
| 🟠 Alta | APPDATA para BD local | Preferir LOCALAPPDATA |
| 🟠 Alta | `check_same_thread=False` | Revisar modelo de conexiones |
| 🟠 Alta | Ruta relativa `database/User_data.db` | Centralizar ruta absoluta |
| 🟠 Alta | Falta de recuperación | Implementar restore probado |
| 🟠 Alta | Protección de datos SQLite | Evaluar cifrado/controles |
| 🟡 Media | `synchronous=NORMAL` | Documentar y evaluar riesgo |
| 🟡 Media | Falta de tests de interrupción | Agregar pruebas |
| 🟡 Media | Falta de test actualización | Agregar upgrade test |

---

# 23. Conclusión final

La propuesta tiene una **base arquitectónica buena y viable**.

La combinación:

```text
SQLite WAL
+
conexión centralizada
+
datos fuera del directorio del ejecutable
+
migración por copia
+
tests por fases
+
gates de aprobación
```

es apropiada para fortalecer una aplicación de escritorio Windows.

El principal problema no está en la idea general, sino en algunos detalles de implementación que podrían producir falsos positivos, pérdida de diagnóstico o migraciones incompletas.

### Mi recomendación

**APROBAR LA DIRECCIÓN ARQUITECTÓNICA, PERO CONDICIONAR LA IMPLEMENTACIÓN A LA CORRECCIÓN DE LOS PUNTOS CRÍTICOS.**

No recomendaría todavía etiquetar la propuesta como:

```text
v11.0-wal-appdata
```

hasta que los siguientes requisitos estén verdes:

```text
[ ] WAL probado sobre archivo real
[ ] Resultado WAL verificado
[ ] Sin fallback silencioso
[ ] Lock de migración
[ ] PRAGMA integrity_check
[ ] Validación de esquema
[ ] Validación de datos
[ ] Backup consistente
[ ] Restore probado
[ ] Pruebas de interrupción
[ ] Pruebas de concurrencia
[ ] Prueba de actualización
[ ] Evaluación de seguridad de User_data.db
[ ] Decisión LOCALAPPDATA vs APPDATA documentada
```

Una vez cumplidos estos puntos, la propuesta pasa de ser una **buena práctica razonable** a una implementación con un nivel de robustez mucho más apropiado para producción.

---

## Dictamen

**Viabilidad técnica:** ALTA

**Viabilidad operativa:** ALTA

**Riesgo de implementación actual:** MEDIO

**Riesgo después de correcciones:** BAJO–MEDIO

**Seguridad actual:** INSUFICIENTEMENTE ESPECIFICADA

**Madurez del plan:** BUENA

**Recomendación:** **APROBAR CON CORRECCIONES OBLIGATORIAS ANTES DEL GATE FINAL**
