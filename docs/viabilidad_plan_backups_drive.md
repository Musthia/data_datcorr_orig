# Viabilidad y plan de implementación — Backups en Google Drive

**Estado:** borrador para aprobación  
**Alcance:** evaluar `docs/backups_drive.md` contra la arquitectura actual de `C:\data_datcorr_orig` y proponer un plan corregido.  
**Fecha:** 17/09/2026

## 1. Dictamen ejecutivo

La integración con Google Drive es **técnicamente viable** y encaja con la aplicación de escritorio actual, pero **no debe aprobarse ni implementarse literalmente** según el documento original.

Se recomienda aprobar la dirección arquitectónica con las siguientes condiciones obligatorias:

1. Usar la API oficial de Google Drive y OAuth para aplicación instalada.
2. Mantener el respaldo local como fuente primaria: un fallo de Drive nunca debe invalidar un backup local correcto.
3. Usar **subida resumible para todos los archivos**, no subida simple. Los respaldos actuales superan ampliamente el límite recomendado para subida simple.
4. Ejecutar las operaciones de red en workers asíncronos y evitar que el backup local bloquee la interfaz.
5. Guardar el token fuera del repositorio y, preferentemente, en `%LOCALAPPDATA%\MI APP\drive\`.
6. Validar integridad, hashes y manifiestos antes de marcar un backup de Drive como completo o restaurarlo.
7. Superar puertas de prueba de dependencias, OAuth, PyInstaller, red interrumpida y restauración real.

**Conclusión:** `docs/backups_drive.md` es una buena base de diseño, pero debe considerarse un anteproyecto. La implementación debe seguir el plan corregido de este documento.

---

## 2. Verificación sobre el proyecto real

### 2.1 Arquitectura actual de backups

El módulo principal es `controller/gestionador_backups.py`:

- `obtener_ruta_backups()` y `obtener_ruta_config()` derivan las rutas desde `obtener_ruta_bases()` (`controller/gestionador_backups.py:50-62`).
- `GestorBackups` mantiene la configuración en memoria, carga valores existentes y programa un `QTimer` único (`controller/gestionador_backups.py:96-168`).
- La programación automática se verifica en `_verificar_automatico()` y `_armar_timer()` (`controller/gestionador_backups.py:245-288`).
- `realizar_backup()` crea una carpeta `backup_...`, copia las bases, actualiza `ultimo_backup` y emite `backup_completado` o `backup_fallido` (`controller/gestionador_backups.py:293-360`).
- `_copiar_base()` utiliza `Connection.backup()` de SQLite cuando es posible (`controller/gestionador_backups.py:362-378`), lo cual es adecuado para bases abiertas en WAL.

La ruta persistente real de la aplicación es `%LOCALAPPDATA%\MI APP`, definida en `utils.py:39-52`. Por tanto, en ejecución la configuración de backups corresponde a:

```text
%LOCALAPPDATA%\MI APP\
└── backups_bases\
    ├── backup_...\
    └── config_backups.json
```

Existe un `backups_bases/config_backups.json` visible en el árbol del proyecto, pero no debe asumirse que sea la configuración activa: `GestorBackups` calcula la ruta desde `obtener_ruta_bases()`, no desde el directorio del repositorio.

### 2.2 Integración con la interfaz

`DialogoBackups` invoca `gestor.realizar_backup()` directamente desde `_respaldar_manual()` (`controller/dialogo_backups.py:177-191`). Esto significa que el backup local actual puede congelar la interfaz mientras se copian las bases.

El proyecto ya tiene un patrón de worker basado en `QThread` en `controller/dialogo_estadisticas.py:199-220`, con retención y limpieza de workers en ejecución (`controller/dialogo_estadisticas.py:1044-1136`). Ese patrón puede reutilizarse, pero conviene centralizarlo para backups en vez de duplicarlo.

### 2.3 Restauración actual

`DialogoRestaurarBackups` exige:

1. selección del respaldo;
2. confirmación visual;
3. código de superusuario;
4. ejecución de `restaurar_bases()` (`controller/dialogo_restaurar_backups.py:259-340`).

`restaurar_bases()` copia archivos directamente a `bases_g` y puede devolver una restauración parcial (`controller/restore_backups.py:73-125`). Para Drive es necesario añadir una fase de descarga y validación antes de llamar a esta función.

### 2.4 Dependencias y empaquetado

Estado verificado:

- Python: `3.14.7`.
- El entorno global tiene `google-api-python-client 2.200.0`, `google-auth-oauthlib 1.4.1`, `google-auth 2.56.2` y `google-auth-httplib2 0.4.2`.
- El `venv` usado por `build.bat` tiene `PyInstaller 6.22.2` y `PySide6 6.11.2`, pero **no tiene instaladas las bibliotecas de Google**.
- `requirements.txt` solo declara `PySide6`, `bcrypt` y `python-dotenv` (`requirements.txt:1-3`).
- `build.bat` es el flujo de compilación efectivo (`build.bat:44-76`). `base_datcorr.spec` existe, pero está ignorado por `.gitignore` (`*.spec`) y no lo usa `build.bat`.
- No hay configuración de `pytest`, `conftest.py` ni tests de backups; solo existe `tests/test_wal_fase1.py`.

Las versiones actuales de las bibliotecas de Google consultadas declaran soporte para Python 3.14, pero la compatibilidad real debe verificarse instalándolas en el `venv` y realizando un build de prueba.

### 2.5 Tamaño real de los respaldos

En el estado actual se midieron dos carpetas de respaldo con aproximadamente **110.723.072 bytes** en archivos `.db`; el archivo individual más grande mide **31.977.472 bytes**.

La afirmación de `docs/backups_drive.md:14` de que la subida simple es suficiente no es válida para estos datos. La documentación de Drive establece subida simple/multipart para archivos de hasta 5 MB y recomienda subida resumible para archivos mayores o redes inestables. Por ello, la subida resumible es obligatoria.

---

## 3. Evaluación de viabilidad

| Área | Evaluación | Condición |
|---|---|---|
| API de Drive | Viable | Usar `google-api-python-client` + `google-auth-oauthlib`. |
| OAuth de escritorio | Viable | Probar `InstalledAppFlow` y redirección loopback en el exe empaquetado. |
| Backup local | Viable | Mantener `Connection.backup()` y validar el resultado. |
| Subida | Viable | Resumible, con reintentos e idempotencia. |
| Descarga/restauración | Viable | Descargar a temporal, verificar y luego restaurar. |
| Interfaz Qt | Viable | Usar workers y señales; no hacer red en el hilo principal. |
| PyInstaller onedir | Viable con prueba | Añadir imports/colectas necesarias y probar el exe limpio. |
| Seguridad | Viable con controles | Token fuera de git, sin logs de secretos y acceso restringido. |
| Pruebas automáticas | Parcial | Crear tests unitarios y un procedimiento manual de integración. |

### Riesgos principales

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Credenciales ausentes en el `venv` | Bloquea build | Agregar dependencias a `requirements.txt` e instalar en `venv`. |
| Archivos de más de 5 MB | Subida fallida o ineficiente | Usar `resumable=True` para todos los archivos. |
| Backup local síncrono | UI congelada | Ejecutar backup local y Drive en workers separados. |
| Token OAuth en disco | Acceso no autorizado a Drive | Guardar en `%LOCALAPPDATA%`, restringir permisos y considerar DPAPI. |
| OAuth corporativo/firewall | Conexión bloqueada | Prueba real con cuenta de prueba y plan de fallback manual. |
| Token compartido entre PCs | Conflicto de cuenta y seguridad | Preferir OAuth por usuario; no copiar `token.json` entre equipos. |
| Cuota o almacenamiento de Drive | Subidas futuras fallidas | Definir retención y mostrar estado/cuota cuando sea posible. |
| Restauración parcial | Datos inconsistentes | Preflight, hashes, `integrity_check` y reporte explícito. |
| Imports dinámicos de Google | Exe incompleto | `hidden-imports`, colección de submódulos/datos y smoke test. |
| Falta de tests | Regresiones en backup/restore | Tests unitarios mockeados + prueba manual de integración. |

---

## 4. Decisiones requeridas antes de implementar

El documento original deja tres preguntas abiertas. Se mantienen y se amplían con decisiones necesarias:

| Decisión | Recomendación | Estado para aprobación |
|---|---|---|
| Cuenta de Drive | OAuth por usuario/PC. Solo usar cuenta institucional compartida si se acepta un token único, custodia y política de acceso explícitos. | Pendiente |
| Período de Drive | Independiente del local; propuesta inicial: 7 días, configurable. | Pendiente |
| Alcance del restore | Mantener doble confirmación y código de superusuario, agregando hash, manifiesto e `integrity_check`. | Pendiente |
| Retención en Drive | Definir cantidad/días. Propuesta inicial: últimos 10 backups o 30 días, sin borrado automático hasta aprobar la política. | Pendiente |
| Ubicación de credenciales | `credentials.json` como archivo de despliegue y `token.json` en `%LOCALAPPDATA%\MI APP\drive\`; nunca en git ni empaquetado. | Pendiente |
| Scope OAuth | Preferir `https://www.googleapis.com/auth/drive.file` si la aplicación crea su carpeta raíz. Si se usa una carpeta compartida existente, validar permisos y scope antes de aprobar. | Pendiente |

---

## 5. Arquitectura propuesta

```text
DialogoBackups
    │
    ▼
GestorBackups
    ├── backup local consistente (SQLite backup API)
    ├── config_backups.json en %LOCALAPPDATA%\MI APP\backups_bases
    └── señal backup_completado
            │
            ▼
    DriveScheduler / worker QThread
            │
            ▼
    DriveBackupService
            ├── OAuth + refresh
            ├── carpeta raíz DATCORR_backups
            ├── subida resumible
            ├── manifiesto + hashes
            └── listado/descarga

DialogoRestaurarBackups
    ├── listado local
    └── listado Drive
            │
            ▼
    descarga a temporal
            │
            ▼
    validar manifiesto/hash/integridad
            │
            ▼
    confirmación + superusuario
            │
            ▼
    restaurar_bases()
```

Reglas de comportamiento:

- El backup local se considera completado antes de intentar Drive.
- Drive puede reintentarse sin repetir el backup local.
- Solo se marca un backup remoto como completo cuando todos los archivos y el manifiesto quedaron cargados.
- No se comparten clientes ni credenciales OAuth entre threads.
- Solo puede existir una subida Drive por vez.
- Los errores de Drive se registran con `[DRIVE]`, sin incluir tokens ni secretos.
- Los archivos temporales de descarga se eliminan siempre al terminar o cancelar.

---

## 6. Plan de implementación corregido

### Fase 0 — Decisiones y baseline (0,5 día)

**Actividades**

- Aprobar cuenta, período, retención, scope y ubicación de credenciales.
- Crear cliente OAuth de tipo aplicación de escritorio en Google Cloud.
- Confirmar que la cuenta de prueba puede crear carpetas y archivos en Drive.
- Registrar rutas reales, tamaños, versión de Python y estado de las bases.
- Agregar a `.gitignore` patrones explícitos para `credentials.json`, `token.json` y archivos OAuth equivalentes.

**Gate 0**

- [ ] Decisiones documentadas y aprobadas.
- [ ] Cuenta y carpeta de prueba disponibles.
- [ ] No existen credenciales en el repositorio.
- [ ] Se confirma la ruta persistente `%LOCALAPPDATA%\MI APP`.

### Fase 1 — Servicio núcleo de Drive (1,5 a 2 días)

**Archivo propuesto:** `controller/drive_backups.py`.

**Responsabilidades**

- Conexión, refresh, desconexión y estado.
- Creación o uso de la carpeta raíz `DATCORR_backups`.
- Subida de una carpeta local mediante uploads resumibles.
- Listado de backups remotos.
- Descarga segura a un directorio temporal.
- Manifiesto con nombre, fecha, tamaño, `sha256`, IDs de archivos remotos y estado.
- Excepciones específicas, por ejemplo `DriveNoConectado`, `DriveError`, `DriveIntegrityError`.
- Registro estructurado con prefijo `[DRIVE]`.

**Criterios de calidad**

- No importar widgets ni depender de la interfaz.
- Permitir inyección del servicio Drive para tests.
- No marcar éxito parcial.
- Reintentar errores transitorios con backoff.
- Reutilizar carpetas/archivos existentes de forma idempotente.

**Gate 1**

- [ ] Test mock de conexión y refresh.
- [ ] Test mock de subida de archivo mayor a 5 MB.
- [ ] Test de reintento y error de red.
- [ ] Test de listado y descarga con validación de hash.

### Fase 2 — Configuración y seguridad (0,5 a 1 día)

**Actividades**

- Extender `config_backups.json` con una sección `drive` con defaults compatibles:

```json
{
  "drive": {
    "activo": false,
    "periodo_dias": 7,
    "carpeta_id": null,
    "ultimo_backup_drive": null
  }
}
```

- Conservar las claves locales existentes.
- Persistir también el último error/intento solo si la UI lo necesita, sin secretos.
- Usar escritura atómica de configuración para evitar JSON corrupto.
- Definir ruta fija para `credentials.json` y `token.json` bajo `%LOCALAPPDATA%\MI APP\drive\`.
- Evaluar cifrado del token con DPAPI o Credential Manager de Windows como mejora de seguridad.

**Gate 2**

- [ ] Una configuración antigua carga sin perder valores locales.
- [ ] Una configuración nueva funciona con valores defaults.
- [ ] `credentials.json` y `token.json` están ignorados por Git.
- [ ] Los logs no exponen credenciales.

### Fase 3 — Integración asíncrona (1 a 1,5 días)

**Actividades**

- Crear un worker rastreable para backup local y otro para Drive, siguiendo el patrón Qt existente.
- Conectar `backup_completado` con la programación de subida Drive.
- Añadir un timer o scheduler independiente para el período de Drive.
- Impedir solapamiento de subidas.
- Implementar reintentos y estado `pendiente`, `subiendo`, `completado` y `fallido`.
- Garantizar que un fallo de Drive emita `backup_drive_fallido` sin alterar el resultado local.
- Manejar cierre de la aplicación con cancelación segura y retención de workers activos.

**Gate 3**

- [ ] Backup local funciona sin conexión a Internet.
- [ ] Drive falla de forma controlada y el backup local permanece válido.
- [ ] La UI no se congela durante backup/subida.
- [ ] No se lanzan subidas duplicadas.
- [ ] El token expirado se refresca sin intervención cuando es posible.

### Fase 4 — Interfaz de backup (1 a 1,5 días)

**Archivo:** `controller/dialogo_backups.py`.

**Controles propuestos**

- `Conectar Drive` / `Desconectar`.
- Estado de conexión y cuenta autorizada.
- `Subir último respaldo ahora`.
- `Subida automática a Drive`.
- Período independiente en días.
- Último envío, próximo envío y último error.
- Progreso visible durante operaciones largas.

**Criterios de aceptación**

- Los botones se deshabilitan durante operaciones activas.
- Los estados se actualizan desde señales Qt, no desde el worker directamente.
- El usuario puede usar backups locales aunque Drive esté desactivado o sin conexión.
- Los mensajes distinguen fallo local y fallo de Drive.

**Gate 4**

- [ ] Flujo manual probado.
- [ ] Flujo automático probado.
- [ ] Cierre del diálogo con un worker activo no genera errores ni actualizaciones inválidas.

### Fase 5 — Restauración desde Drive (1 a 1,5 días)

**Archivo:** `controller/dialogo_restaurar_backups.py` o diálogo específico.

**Flujo obligatorio**

1. Listar backups remotos usando IDs y manifiestos, no solo nombres.
2. Descargar en un temporal bajo `%LOCALAPPDATA%\MI APP\drive_tmp\`.
3. Validar nombres, extensión, tamaño y `sha256`.
4. Ejecutar `PRAGMA integrity_check` sobre las bases descargadas.
5. Mostrar selección y conservar la doble confirmación actual.
6. Solicitar código de superusuario.
7. Ejecutar `restaurar_bases()` solo después del preflight.
8. Informar restauración total o parcial y limpiar temporales.

**Gate 5**

- [ ] Round trip Drive → temporal → restauración → apertura de bases.
- [ ] Un manifiesto alterado cancela la restauración.
- [ ] Una descarga incompleta no sobrescribe bases locales.
- [ ] Se conserva el código de superusuario y el reporte de fallos parciales.

### Fase 6 — Empaquetado, pruebas y documentación (1,5 a 2 días)

**Dependencias de runtime**

Agregar y fijar versiones compatibles en `requirements.txt`, como mínimo:

```text
google-api-python-client>=2.200.0
google-auth>=2.56.0
google-auth-oauthlib>=1.4.1
google-auth-httplib2>=0.4.0
```

**PyInstaller**

- Actualizar `build.bat`, que es el build efectivo.
- Añadir hidden imports y colección de submódulos/datos de `googleapiclient`, `google.auth` y `google_auth_oauthlib`.
- No incluir `credentials.json` ni `token.json` como datos del exe.
- Crear la carpeta externa de Drive en la estructura `dist\base_datcorr\` solo como guía, si corresponde.
- Ejecutar un build limpio y probar el exe en una máquina/perfil sin las dependencias globales.

**Pruebas mínimas**

- Unitarias con mocks: OAuth, refresh, subida, descarga, reintentos, errores y manifiestos.
- Integración manual con cuenta y carpeta reales de prueba.
- Corte de red durante subida y descarga.
- Token expirado/revocado.
- Drive sin espacio o sin permisos.
- Restore de un backup real y verificación de datos.
- Build onedir y arranque en perfil limpio.

**Gate 6**

- [ ] `requirements.txt` reproduce el entorno en el `venv`.
- [ ] Build limpio correcto.
- [ ] Exe empaquetado conecta, sube y lista Drive.
- [ ] Pruebas de red y restore documentadas.
- [ ] Guía de despliegue explica OAuth, credenciales, permisos y retención.

---

## 7. Criterios de aceptación para aprobar el release

- [ ] El backup local sigue funcionando sin conexión a Internet.
- [ ] Un fallo de Drive nunca convierte un backup local correcto en fallido.
- [ ] Todos los archivos se suben con upload resumible.
- [ ] Las subidas interrumpidas se pueden reintentar sin duplicar backups.
- [ ] La UI permanece responsiva durante backup, subida y descarga.
- [ ] El token se almacena fuera del repositorio y no se registra en logs.
- [ ] La configuración antigua es compatible.
- [ ] Un backup Drive se considera completo solo con manifiesto y hashes válidos.
- [ ] Un backup Drive no se restaura si falla hash o `integrity_check`.
- [ ] La restauración conserva la doble confirmación y el código de superusuario.
- [ ] El build onedir funciona en un entorno limpio.
- [ ] Existen pruebas unitarias y un procedimiento manual de integración.
- [ ] La política de retención y la cuenta de Drive están aprobadas.

---

## 8. Estimación orientativa

| Fase | Esfuerzo |
|---|---:|
| Fase 0 — decisiones y baseline | 0,5 día |
| Fase 1 — servicio Drive | 1,5 a 2 días |
| Fase 2 — configuración y seguridad | 0,5 a 1 día |
| Fase 3 — integración asíncrona | 1 a 1,5 días |
| Fase 4 — interfaz de backup | 1 a 1,5 días |
| Fase 5 — restore desde Drive | 1 a 1,5 días |
| Fase 6 — empaquetado y pruebas | 1,5 a 2 días |
| **Total orientativo** | **7 a 10 días de trabajo**, según pruebas OAuth y ajustes de PyInstaller |

La estimación no incluye la espera de aprobación del cliente OAuth, políticas corporativas de Google Workspace ni tiempo de revisión/aceptación del usuario final.

---

## 9. Recomendación de aprobación

**Aprobar la arquitectura de backups en Google Drive de forma condicionada**, con el plan anterior como alcance obligatorio.

No aprobar:

- subida simple para los respaldos actuales;
- token compartido sin política de seguridad;
- llamadas de red en el hilo principal;
- restore desde Drive sin validación previa;
- release sin build onedir y prueba de restore real.

Una vez aprobadas las decisiones de la sección 4, el siguiente paso es ejecutar la **Fase 0** y dejar constancia del resultado antes de modificar código.
