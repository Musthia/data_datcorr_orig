
## Decisiones de diseño

1. **API oficial de Drive** con `google-api-python-client` + `google-auth-oauthlib` (flujo OAuth app instalada). Alternativa descartada: rclone (binario externo, peor empaquetado con PyInstaller).
2. **Credenciales fuera del repo** : `credentials.json` (cliente OAuth de Google Cloud) y `token.json` viven al lado del exe / `%LOCALAPPDATA%/MI APP/` — igual que hoy `img/` y `*.db` que se agregan a mano. Nunca en git (ya `.gitignore` cubre `.env`, `*.key`, `*.pem`; agregar `credentials.json`, `token.json`).
3. **Drive no bloquea lo local** : el backup local siempre se hace; la subida a Drive es posterior y su fallo solo se reporta (señal `backup_drive_fallido`), jamás invalida el respaldo local.
4. **Estructura en Drive** : carpeta `DATCORR_backups/` con subcarpetas de igual nombre que las locales (`backup_.../`), más un `ultimo_backup.json` por carpeta para trazabilidad.

## Fases

**Fase 1 — Nuevo módulo `controller/drive_backups.py`**

* `conectar()` (lee `token.json` o lanza flujo OAuth con `credentials.json`, guarda/renueva token), `desconectar()`, `estado_conexion()`.
* `subir_carpeta_backup(carpeta_local)` → crea/usa `DATCORR_backups/backup_.../` y sube cada `.db` (uploads reanudables; las bases son chicas, subida simple alcanza).
* `listar_respaldos_drive()`, `descargar_carpeta_backup(nombre, destino_tmp)`.
* Todo con `logging` estilo `[DRIVE]` y excepciones propias (`DriveNoConectado`, `DriveError`).

**Fase 2 — Configuración**

* Extender `config_backups.json` con sección `drive`: `{activo, periodo_dias, carpeta_id, ultimo_backup_drive}`. Claves nuevas con defaults `False` → compatibilidad total con configs existentes.
* `requirements.txt`: agregar `google-api-python-client`, `google-auth-oauthlib`; `build.bat`/`.spec`: hidden-imports (`googleapiclient`, `google.auth...`).

**Fase 3 — Automático (periódico)**

* En `GestorBackups`: tras `realizar_backup()` local exitoso, si `drive.activo` y venció `drive.periodo_dias` (misma lógica de `_verificar_automatico`, con su propio `ultimo_backup_drive`), subir en hilo (`QThread`, no congelar UI) y emitir `backup_drive_completado/fallido`.
* Reutilizar el timer existente o un segundo `QTimer` solo para Drive.

**Fase 4 — Manual (diálogo)**

* En `DialogoBackups`, nuevo grupo "Google Drive": botón "Conectar Drive", estado de conexión, botón "Subir último respaldo ahora", check "Subida automática a Drive" + spin de período, label de último/ próximo envío a Drive.

**Fase 5 — Restaurar desde Drive**

* En `DialogoRestaurarBackups` (o diálogo nuevo): pestaña/listado de respaldos en Drive → "Descargar" a temporal → reutilizar `restaurar_bases()` existente (misma doble confirmación + código superusuario que ya exige el restore).

**Fase 6 — Empaquetado y pruebas**

* `credentials.json`/`token.json` manuales al lado del exe (documentar en guía de despliegue); `dist/.../backups_bases` sigue siendo caché local.
* Tests: subida/descarga contra carpeta Drive de prueba, corte de internet (backup local OK + error Drive visible), token expirado (refresh silencioso), restore redondo Drive→local→verificación de datos.

## Puntos a definir antes de implementar

1. **Cuenta de Drive** : ¿una cuenta institucional compartida (un solo `token.json` junto al exe) o cada PC/usuario conecta su propia cuenta de Google?
2. **Período Drive** : ¿el mismo que el local (3 días) o independiente (p. ej. semanal)?
3. **Alcance del restore** : ¿restaurar desde Drive con la misma doble confirmación actual, o exigir algo adicional?

Si me confirmás esos 3 puntos, lo implemento en ese orden (Fase 1→6).
