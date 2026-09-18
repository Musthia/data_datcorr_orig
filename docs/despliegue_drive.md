# Despliegue — Backups en Google Drive

## 1. Qué va junto al exe (manual, nunca empaquetado)

```
dist\base_datcorr\
├── base_datcorr.exe
├── _internal\            (incluye googleapiclient + discovery_cache)
├── ui\                   (15 .ui + 14 plantilla_*.py sincronizados)
├── model\                (14 datcorr_dao_*.py sincronizados)
├── drive\                ← crear; SOLO credentials.json manual
├── img\                  ← manual (existente)
├── bases_g\              ← manual (existente)
└── ...carpetas guía...
```

Verificado en este build: sin `credentials.json`/`token.json` en el bundle,
15 `.ui` + 14 DAO junto al exe, smoke test (proceso vivo 15 s) OK.

## 2. Credenciales OAuth (por PC)

1. Google Cloud → proyecto → Drive API habilitada → cliente OAuth tipo
   **Aplicación de escritorio** → descargar JSON.
2. Renombrar a `credentials.json` y colocarlo en UNA de:
   - `%LOCALAPPDATA%\MI APP\drive\credentials.json` (preferido), o
   - `exe_dir\drive\credentials.json`.
3. El `token.json` se genera solo al primer **Conectar Drive** (navegador).
   Cada PC hace su propio login; no copiar tokens entre equipos.

## 3. Alcance y cuenta

- Scope: `drive.file` (la app solo ve su carpeta `DATCORR_backups`).
- Cuenta recomendada: una por PC/usuario (OAuth individual).
- Agregar cada cuenta como **usuario de prueba** mientras la app esté en Testing.

## 4. Avisos operativos

- **Testing 7 días**: con la app en modo Testing de Google, el refresh token
  caduca a los 7 días → reconectar semanalmente o **publicar la app**.
- **Firewall corporativo**: requiere salida HTTPS a `accounts.google.com`,
  `oauth2.googleapis.com` y `www.googleapis.com`.
- **Sin internet**: el backup local sigue funcionando; Drive reporta el fallo
  sin invalidar lo local.
- **Cuota**: sin borrado automático (política pendiente); vigilar el espacio
  de la cuenta y la cantidad de `backup_*` en `DATCORR_backups`.

## 5. Restore desde Drive (operador)

Origen **Google Drive** → Actualizar lista → Continuar (descarga a
`%LOCALAPPDATA%\MI APP\drive_tmp\` + valida manifiesto/hash/integridad) →
confirmación + código de superusuario → restaura → el temporal se borra
siempre, también al cancelar o cerrar.

## 6. Rebuild

`requirements.txt` reproduce el venv (`google-api-python-client`,
`google-auth`, `google-auth-oauthlib`, `google-auth-httplib2`).
`build.bat` ya incluye los hidden-imports de Google + `controller.drive_backups`
+ `controller.workers_backups`, sincroniza `ui/`/`model/` junto al exe y no
empaqueta `img/`, `bases_g/` ni credenciales.
