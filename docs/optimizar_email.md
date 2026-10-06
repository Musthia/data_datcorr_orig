Preparar el MBOX
Original intacto.
Lectura en modo streaming, sin cargar 5 GB en RAM.
Verificación de cantidad de mensajes.
Particionar los MBOX
Año → mes.
Dentro de cada mes, límite de tamaño configurable.
Nunca cortar un correo por la mitad.
Registrar qué archivo contiene cada mensaje.
Crear el índice SQLite
ID del correo.
Fecha.
Remitente.
Destinatarios.
Asunto.
Archivo .mbox.
Posición/offset del mensaje.
Información de adjuntos.
Crear FTS5
Búsqueda rápida dentro del cuerpo.
Asunto.
Posteriormente, texto extraído de adjuntos.
Búsquedas por números de legajo, historias clínicas, nombres, etc.
Indexar adjuntos
PDF.
TXT.
DOCX.
XLSX.
Otros formatos que realmente necesites.
Sin volver a analizar un adjunto que ya fue procesado.
Integrarlo con tu aplicación
Primero buscar en SQLite/FTS5.
Después abrir únicamente los MBOX que contienen resultados.
Mostrar el correo y sus adjuntos usando tu módulo actual.