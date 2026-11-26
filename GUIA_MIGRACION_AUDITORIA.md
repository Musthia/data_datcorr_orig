# Migración de auditoría en producción

La aplicación ya no depende de que las bases estén presentes en el proyecto al compilarse.

Al iniciar `base_datcorr.py` (también en el ejecutable compilado), se descubre cada archivo `*.db` de la carpeta externa `bases_g` ubicada junto al ejecutable.

Para cada base:

1. Se valida con `PRAGMA quick_check`.
2. Se verifica que exista `Datcorr_database` y la columna `estado`.
3. Si no existe `MovimientosEstado`, se crea una copia de respaldo en la carpeta hermana `backups_bases` (fuera de `bases_g`) con nombre `BASE.pre_auditoria_YYYYMMDDTHHMMSSZ.db`.
4. Se instala la tabla, índices y trigger de auditoría.
5. No se crean movimientos para cambios anteriores a la migración.
6. En siguientes arranques la operación es idempotente y no vuelve a crear respaldos.

Las bases que no tienen la estructura esperada se omiten y quedan registradas en el log; no se modifican ni se reemplazan. Las copias `.pre_auditoria_*.db` se guardan en `backups_bases` y no se recorren como bases operativas.

## Despliegue recomendado

- Distribuir el nuevo ejecutable y sus módulos junto con la carpeta `bases_g` real.
- Mantener permisos de escritura sobre la carpeta y sus bases.
- Hacer una copia general de la carpeta antes del primer arranque en producción.
- No sustituir las bases de producción por las bases de prueba incluidas en el repositorio.
- Si varias instalaciones comparten una carpeta de red, ejecutar primero una instancia y esperar a que termine la migración antes de abrir otras.

La auditoría comienza desde el momento de instalación. La aplicación no puede reconstruir de forma fiable movimientos anteriores porque las bases originales no almacenan esa bitácora.
