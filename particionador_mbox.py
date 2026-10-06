# -*- coding: utf-8 -*-
"""
Particionador seguro de archivos MBOX grandes.

Objetivo
--------
Toma un MBOX original y genera copias organizadas por:

    año / mes / parte_N.mbox

Reglas:
- El MBOX original NUNCA se modifica.
- Los mensajes nunca se parten: cada mensaje completo va a un único MBOX.
- Lectura por streaming: no se carga el MBOX completo en RAM.
- El tamaño máximo es aproximado: nunca se corta un mensaje para respetarlo.
- La fecha usada para clasificar es la cabecera RFC "Date".
- Si una fecha no puede interpretarse, el mensaje va a "sin_fecha".
- Permite cancelar mediante callback.
- Puede ejecutarse desde consola o importarse desde tu aplicación.

Ejemplo de estructura:

    salida/
        2024/
            01/
                parte_001.mbox
            02/
                parte_001.mbox
                parte_002.mbox
        2025/
            03/
                parte_001.mbox
        sin_fecha/
            parte_001.mbox

IMPORTANTE
----------
Antes de usarlo con tu MBOX de 5 GB, recomendamos probarlo sobre una COPIA.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable, Optional


# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------

CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB
HEADER_MAX_BYTES = 128 * 1024  # suficiente para cabeceras normales
DEFAULT_MAX_MB = 500

HEADER_PARSER = BytesParser(policy=policy.default)

# Solo necesitamos una coincidencia de línea MBOX "From_".
FROM_SEPARATOR = b"\nFrom "


# ---------------------------------------------------------------------------
# Excepciones / datos
# ---------------------------------------------------------------------------

class CanceladoError(RuntimeError):
    """El proceso fue cancelado por el usuario."""


@dataclass
class EstadisticasParticion:
    mensajes_leidos: int = 0
    mensajes_escritos: int = 0
    mensajes_sin_fecha: int = 0
    bytes_leidos: int = 0
    bytes_escritos: int = 0
    archivos_creados: int = 0


@dataclass
class ParteActual:
    ruta: Path
    archivo: object
    tamano: int
    numero: int


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _parse_date(value: str | None) -> Optional[datetime]:
    """Convierte Date RFC en datetime. Devuelve None si no puede."""
    if not value:
        return None

    try:
        return parsedate_to_datetime(value)
    except Exception:
        return None


def _sanitizar_nombre(nombre: str) -> str:
    """
    Sanitiza una parte de nombre de archivo/directorio.

    Actualmente se usa para mantener el código defensivo aunque año/mes
    sean valores controlados por nosotros.
    """
    nombre = re.sub(r'[\\/:*?"<>|]', "_", nombre)
    nombre = nombre.strip().strip(".")
    return nombre or "sin_nombre"


def _leer_cabeceras(
    fin: object,
    inicio: int,
    fin_offset: int,
) -> tuple[Optional[datetime], dict]:
    """
    Lee solamente las cabeceras del mensaje (streaming, sin cuerpo).

    Devuelve (fecha, campos) donde campos trae from/to/subject/message_id
    en texto (recortados). Si no se puede parsear: (None, {}).
    """
    fin.seek(inicio)

    # Línea "From_..." propia del formato mbox.
    linea_from = fin.readline()
    if not linea_from:
        return None, {}

    limite = min(fin_offset, inicio + HEADER_MAX_BYTES)
    cabecera = bytearray()

    while fin.tell() < limite:
        linea = fin.readline()

        if not linea:
            break

        cabecera += linea

        if linea in (b"\n", b"\r\n"):
            break

        if len(cabecera) >= HEADER_MAX_BYTES:
            break

    try:
        msg = HEADER_PARSER.parsebytes(bytes(cabecera) + b"\n")
    except Exception:
        return None, {}

    fecha = _parse_date(str(msg.get("Date") or "") or None)

    def _txt(nombre: str, tope: int) -> str:
        try:
            return str(msg.get(nombre) or "")[:tope]
        except Exception:
            return ""

    try:
        crudo = str(msg.get("X-Gmail-Labels") or "")
        etiquetas = [p.strip().strip('"').strip("'")
                     for p in crudo.split(",") if p.strip()]
    except Exception:
        etiquetas = []

    return fecha, {
        "from": _txt("From", 500),
        "to": _txt("To", 500),
        "subject": _txt("Subject", 1000),
        "message_id": _txt("Message-ID", 500),
        "labels": etiquetas,
    }


def _fecha_del_mensaje(
    fin: object,
    inicio: int,
    fin_offset: int,
) -> Optional[datetime]:
    """
    Lee solamente las cabeceras del mensaje y obtiene Date.

    fin debe ser un archivo binario abierto.
    """
    fecha, _campos = _leer_cabeceras(fin, inicio, fin_offset)
    return fecha


def _detectar_offsets(
    ruta: Path,
    callback_progreso: Optional[Callable[[int, int], None]] = None,
    cancelar: Optional[Callable[[], bool]] = None,
) -> list[int]:
    """
    Detecta offsets de mensajes MBOX.

    Se conserva la misma estrategia conceptual de tu lector_mbox.py:
    búsqueda de '\\nFrom ' mediante bloques, sin cargar el archivo entero.
    """
    total = ruta.stat().st_size
    offsets: list[int] = []

    resto = b""
    offset_base = 0
    leidos = 0
    # Estrictamente crecientes: un '\nFrom ' dentro de los últimos
    # 512 bytes de un chunk se vería en dos iteraciones seguidas.
    ultimo = -1

    with ruta.open("rb") as f:
        inicio = f.read(5)

        if inicio.startswith(b"From "):
            offsets.append(0)
            ultimo = 0

        f.seek(0)

        while True:
            if cancelar and cancelar():
                raise CanceladoError("Particionado cancelado durante el indexado.")

            chunk = f.read(CHUNK_SIZE)

            if not chunk:
                break

            buf = resto + chunk
            pos = 0

            while True:
                idx = buf.find(FROM_SEPARATOR, pos)

                if idx == -1:
                    break

                real = offset_base - len(resto) + idx + 1

                if real != 0 and real > ultimo:
                    offsets.append(real)
                    ultimo = real

                pos = idx + len(FROM_SEPARATOR)

            leidos += len(chunk)

            if callback_progreso:
                callback_progreso(leidos, total)

            resto = buf[-512:] if len(buf) > 512 else buf
            offset_base += len(chunk)

    return offsets


def _nombre_parte(numero: int) -> str:
    return f"parte_{numero:03d}.mbox"


def _directorio_periodo(
    salida: Path,
    fecha: Optional[datetime],
) -> Path:
    """
    Devuelve:

        salida/YYYY/MM

    o:

        salida/sin_fecha
    """
    if fecha is None:
        return salida / "sin_fecha"

    return (
        salida
        / _sanitizar_nombre(f"{fecha.year:04d}")
        / _sanitizar_nombre(f"{fecha.month:02d}")
    )


def _abrir_parte(
    salida: Path,
    fecha: Optional[datetime],
    numero: int,
) -> ParteActual:
    carpeta = _directorio_periodo(salida, fecha)
    carpeta.mkdir(parents=True, exist_ok=True)

    ruta = carpeta / _nombre_parte(numero)

    # "xb" evita sobrescribir accidentalmente un archivo existente.
    archivo = ruta.open("xb")

    return ParteActual(
        ruta=ruta,
        archivo=archivo,
        tamano=0,
        numero=numero,
    )


def _escribir_rango(
    origen,
    destino,
    inicio: int,
    fin: int,
    cancelar: Optional[Callable[[], bool]] = None,
) -> int:
    """
    Copia un mensaje completo por bloques.

    Devuelve cantidad de bytes escritos.
    """
    origen.seek(inicio)

    restantes = fin - inicio
    escritos = 0

    while restantes > 0:
        if cancelar and cancelar():
            raise CanceladoError("Particionado cancelado durante la copia.")

        bloque = origen.read(min(CHUNK_SIZE, restantes))

        if not bloque:
            raise IOError(
                "El MBOX cambió mientras se procesaba: "
                f"faltan {restantes} bytes en el mensaje."
            )

        destino.write(bloque)

        cantidad = len(bloque)
        escritos += cantidad
        restantes -= cantidad

    return escritos


# ---------------------------------------------------------------------------
# Particionador principal
# ---------------------------------------------------------------------------

def particionar_mbox(
    ruta_mbox: str | os.PathLike[str],
    directorio_salida: str | os.PathLike[str],
    max_mb: int = DEFAULT_MAX_MB,
    callback_progreso: Optional[
        Callable[[int, int, int, int, str], None]
    ] = None,
    cancelar: Optional[Callable[[], bool]] = None,
) -> dict:
    """
    Particiona un MBOX grande por año/mes y tamaño.

    Parámetros
    ----------
    ruta_mbox:
        Ruta del MBOX original.

    directorio_salida:
        Directorio donde se crearán los MBOX particionados.

    max_mb:
        Tamaño máximo aproximado por parte.
        Un mensaje individual puede superar este límite porque nunca
        se divide un mensaje.

    callback_progreso:
        Recibe:

            (mensajes_procesados,
             mensajes_totales,
             bytes_leidos,
             bytes_totales,
             ruta_parte_actual)

    cancelar:
        Función que devuelve True para cancelar.

    Retorna
    -------
    dict con estadísticas y archivos creados.
    """
    origen_path = Path(ruta_mbox).expanduser().resolve()
    salida_path = Path(directorio_salida).expanduser().resolve()

    if not origen_path.exists():
        raise FileNotFoundError(
            f"No existe el MBOX original: {origen_path}"
        )

    if not origen_path.is_file():
        raise ValueError(
            f"La ruta indicada no es un archivo: {origen_path}"
        )

    if max_mb <= 0:
        raise ValueError("max_mb debe ser mayor que cero.")

    # Evitar que accidentalmente la salida sea el mismo archivo/directorio
    # del MBOX original.
    if salida_path == origen_path:
        raise ValueError(
            "El directorio de salida no puede ser el MBOX original."
        )

    salida_path.mkdir(parents=True, exist_ok=True)

    max_bytes = max_mb * 1024 * 1024
    tamano_original = origen_path.stat().st_size

    print("=" * 70)
    print("PARTICIONADOR MBOX")
    print("=" * 70)
    print(f"Origen : {origen_path}")
    print(f"Salida : {salida_path}")
    print(f"Tamaño : {tamano_original / (1024**3):.2f} GB")
    print(f"Límite : {max_mb} MB por parte")
    print()
    print("Fase 1/2: detectando mensajes...")
    print()

    def progreso_indexado(leidos: int, total: int) -> None:
        porcentaje = (leidos / total * 100) if total else 100
        print(
            f"\rIndexando: {porcentaje:6.2f}% "
            f"({leidos / (1024**2):,.0f} / "
            f"{total / (1024**2):,.0f} MB)",
            end="",
            flush=True,
        )

    offsets = _detectar_offsets(
        origen_path,
        callback_progreso=progreso_indexado,
        cancelar=cancelar,
    )

    print()
    print(f"Mensajes detectados: {len(offsets):,}")
    print()
    print("Fase 2/2: creando MBOX particionados...")
    print()

    stats = EstadisticasParticion()
    archivos_creados: list[str] = []

    # Parte abierta por período:
    # clave = (año, mes) o ("sin_fecha",)
    partes: dict[tuple, ParteActual] = {}

    # Guardamos el tamaño real observado del archivo al comenzar.
    # Si cambia durante el proceso, abortamos para evitar un particionado
    # inconsistente.
    tamano_inicial = tamano_original

    # Manifiesto: una línea JSON por mensaje (id -> archivo/offset).
    # Se escribe a un temporal y se renombra solo al finalizar con éxito,
    # para no dejar manifiestos parciales como válidos.
    manifiesto_tmp = salida_path / "manifest.jsonl.tmp"
    manifiesto_final = salida_path / "manifest.jsonl"
    manifiesto_info = salida_path / "manifest_info.json"
    if manifiesto_tmp.exists():
        manifiesto_tmp.unlink()
    mensajes_manifiesto = 0
    manifiesto_fh = manifiesto_tmp.open("w", encoding="utf-8")
    manifiesto_ok = False

    try:
        with origen_path.open("rb") as origen:

            for i, inicio in enumerate(offsets):
                if cancelar and cancelar():
                    raise CanceladoError("Particionado cancelado por el usuario.")

                if origen_path.stat().st_size != tamano_inicial:
                    raise RuntimeError(
                        "El MBOX original cambió durante el proceso. "
                        "Se cancela para proteger la integridad."
                    )

                fin = (
                    offsets[i + 1]
                    if i + 1 < len(offsets)
                    else tamano_inicial
                )

                if fin <= inicio:
                    print(
                        f"\nADVERTENCIA: mensaje {i + 1} tiene rango inválido "
                        f"({inicio} -> {fin}). Se omite."
                    )
                    continue

                # Obtener fecha y cabeceras leyendo únicamente el encabezado.
                fecha, campos = _leer_cabeceras(
                    origen,
                    inicio,
                    fin,
                )

                if fecha is None:
                    stats.mensajes_sin_fecha += 1
                    clave = ("sin_fecha",)
                else:
                    clave = (fecha.year, fecha.month)

                tamano_mensaje = fin - inicio

                parte = partes.get(clave)

                # Si no hay parte para este período, comenzamos parte_001.
                if parte is None:
                    parte = _abrir_parte(
                        salida_path,
                        fecha,
                        numero=1,
                    )
                    partes[clave] = parte
                    archivos_creados.append(str(parte.ruta))
                    stats.archivos_creados += 1

                # Si la parte ya contiene datos y agregar este mensaje
                # superaría el límite, cerramos y abrimos la siguiente.
                #
                # Nunca dividimos un mensaje.
                if (
                    parte.tamano > 0
                    and parte.tamano + tamano_mensaje > max_bytes
                ):
                    parte.archivo.flush()
                    try:
                        os.fsync(parte.archivo.fileno())
                    except OSError:
                        pass
                    parte.archivo.close()

                    parte = _abrir_parte(
                        salida_path,
                        fecha,
                        numero=parte.numero + 1,
                    )

                    partes[clave] = parte
                    archivos_creados.append(str(parte.ruta))
                    stats.archivos_creados += 1

                escritos = _escribir_rango(
                    origen,
                    parte.archivo,
                    inicio,
                    fin,
                    cancelar=cancelar,
                )

                # Offset del mensaje dentro de su parte (antes de sumar).
                offset_en_parte = parte.tamano
                parte.tamano += escritos

                # Manifiesto: id -> archivo + offsets (streaming).
                mensajes_manifiesto += 1
                registro = {
                    "id": mensajes_manifiesto,
                    "offset_ini": inicio,
                    "offset_fin": fin,
                    "bytes": tamano_mensaje,
                    "fecha": fecha.isoformat() if fecha else None,
                    "anio": fecha.year if fecha else None,
                    "mes": fecha.month if fecha else None,
                    "archivo": parte.ruta.relative_to(
                        salida_path).as_posix(),
                    "offset_parte": offset_en_parte,
                    "from": campos.get("from", ""),
                    "to": campos.get("to", ""),
                    "subject": campos.get("subject", ""),
                    "message_id": campos.get("message_id", ""),
                    "labels": campos.get("labels", []),
                }
                manifiesto_fh.write(
                    json.dumps(registro, ensure_ascii=False) + "\n")

                stats.mensajes_leidos += 1
                stats.mensajes_escritos += 1
                stats.bytes_leidos += tamano_mensaje
                stats.bytes_escritos += escritos

                if callback_progreso:
                    callback_progreso(
                        stats.mensajes_leidos,
                        len(offsets),
                        fin,
                        tamano_inicial,
                        str(parte.ruta),
                    )

                if stats.mensajes_leidos == 1 or stats.mensajes_leidos % 100 == 0:
                    porcentaje = (
                        stats.mensajes_leidos / len(offsets) * 100
                        if offsets
                        else 100
                    )

                    print(
                        f"\rProcesando: {porcentaje:6.2f}% | "
                        f"{stats.mensajes_leidos:,}/{len(offsets):,} "
                        f"mensajes | "
                        f"partes: {stats.archivos_creados}",
                        end="",
                        flush=True,
                    )

            print()

        # Éxito: cerrar manifiesto, publicarlo y guardar su info.
        try:
            manifiesto_fh.flush()
            try:
                os.fsync(manifiesto_fh.fileno())
            except OSError:
                pass
            manifiesto_fh.close()
        except Exception:
            pass
        if manifiesto_final.exists():
            manifiesto_final.unlink()
        manifiesto_tmp.rename(manifiesto_final)
        manifiesto_info.write_text(
            json.dumps({
                "origen": str(origen_path),
                "bytes_original": tamano_inicial,
                "max_mb": max_mb,
                "mensajes": mensajes_manifiesto,
                "archivos": archivos_creados,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    except Exception:
        # Cerrar cualquier parte abierta.
        for parte in partes.values():
            try:
                parte.archivo.close()
            except Exception:
                pass

        # El manifiesto parcial no es válido: descartarlo.
        try:
            manifiesto_fh.close()
        except Exception:
            pass
        try:
            if manifiesto_tmp.exists():
                manifiesto_tmp.unlink()
        except Exception:
            pass

        raise

    finally:
        # Cierre normal de todas las partes.
        for parte in partes.values():
            try:
                parte.archivo.flush()
            except Exception:
                pass

            try:
                os.fsync(parte.archivo.fileno())
            except (OSError, ValueError):
                pass

            try:
                parte.archivo.close()
            except Exception:
                pass

    print()
    print("=" * 70)
    print("PARTICIONADO FINALIZADO")
    print("=" * 70)
    print(f"Mensajes detectados : {len(offsets):,}")
    print(f"Mensajes escritos   : {stats.mensajes_escritos:,}")
    print(f"Sin fecha           : {stats.mensajes_sin_fecha:,}")
    print(f"Archivos creados    : {stats.archivos_creados:,}")
    print(
        f"Bytes escritos      : "
        f"{stats.bytes_escritos / (1024**3):.2f} GB"
    )
    print(f"Directorio salida   : {salida_path}")
    print(f"Manifiesto          : {manifiesto_final} ({mensajes_manifiesto:,})")
    print()

    return {
        "origen": str(origen_path),
        "salida": str(salida_path),
        "mensajes_detectados": len(offsets),
        "mensajes_escritos": stats.mensajes_escritos,
        "mensajes_sin_fecha": stats.mensajes_sin_fecha,
        "archivos_creados": stats.archivos_creados,
        "bytes_original": tamano_inicial,
        "bytes_escritos": stats.bytes_escritos,
        "archivos": archivos_creados,
        "manifiesto": str(manifiesto_final),
        "manifiesto_info": str(manifiesto_info),
        "mensajes_manifiesto": mensajes_manifiesto,
    }


# ---------------------------------------------------------------------------
# Verificación opcional
# ---------------------------------------------------------------------------

def contar_mensajes_mbox(
    ruta_mbox: str | os.PathLike[str],
    cancelar: Optional[Callable[[], bool]] = None,
) -> int:
    """
    Cuenta mensajes de un MBOX usando la misma detección de separadores.

    Útil para comprobar:

        original = N
        particionados = N
    """
    ruta = Path(ruta_mbox).expanduser().resolve()

    if not ruta.exists():
        raise FileNotFoundError(str(ruta))

    return len(
        _detectar_offsets(
            ruta,
            cancelar=cancelar,
        )
    )


def verificar_particionado(
    ruta_original: str | os.PathLike[str],
    directorio_salida: str | os.PathLike[str],
) -> dict:
    """
    Verificación básica posterior al particionado.

    Cuenta los mensajes del original y de cada MBOX generado.

    No compara hashes completos porque un MBOX de varios GB puede requerir
    una lectura adicional considerable. Para una primera verificación,
    el conteo de mensajes es suficiente.
    """
    original = Path(ruta_original).expanduser().resolve()
    salida = Path(directorio_salida).expanduser().resolve()

    original_count = contar_mensajes_mbox(original)

    archivos = sorted(salida.rglob("*.mbox"))

    total_particionado = 0
    detalle = []

    for archivo in archivos:
        cantidad = contar_mensajes_mbox(archivo)
        total_particionado += cantidad

        detalle.append({
            "archivo": str(archivo),
            "mensajes": cantidad,
            "bytes": archivo.stat().st_size,
        })

    resultado = {
        "original": str(original),
        "mensajes_original": original_count,
        "archivos_particionados": len(archivos),
        "mensajes_particionados": total_particionado,
        "coinciden": original_count == total_particionado,
        "detalle": detalle,
        "manifiesto_mensajes": None,
        "manifiesto_ok": None,
    }

    # Si existe manifiesto, validar que cubre todos los mensajes.
    manifiesto = salida / "manifest.jsonl"
    if manifiesto.exists():
        n_man = 0
        with manifiesto.open("r", encoding="utf-8") as fh:
            for _ in fh:
                n_man += 1
        resultado["manifiesto_mensajes"] = n_man
        resultado["manifiesto_ok"] = (
            n_man == original_count == total_particionado)

    return resultado


# ---------------------------------------------------------------------------
# Consola
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Divide un MBOX grande por año/mes sin cortar mensajes."
    )

    parser.add_argument(
        "mbox",
        help="Ruta al MBOX original.",
    )

    parser.add_argument(
        "salida",
        help="Directorio donde se crearán los MBOX particionados.",
    )

    parser.add_argument(
        "--max-mb",
        type=int,
        default=DEFAULT_MAX_MB,
        help=(
            f"Tamaño máximo aproximado de cada parte en MB "
            f"(por defecto: {DEFAULT_MAX_MB})."
        ),
    )

    parser.add_argument(
        "--verificar",
        action="store_true",
        help="Verifica cantidad de mensajes después del particionado.",
    )

    args = parser.parse_args()

    try:
        resultado = particionar_mbox(
            ruta_mbox=args.mbox,
            directorio_salida=args.salida,
            max_mb=args.max_mb,
        )

        if args.verificar:
            print("Ejecutando verificación...")
            verificacion = verificar_particionado(
                args.mbox,
                args.salida,
            )

            print()
            print("=" * 70)
            print("VERIFICACIÓN")
            print("=" * 70)
            print(
                f"Mensajes original     : "
                f"{verificacion['mensajes_original']:,}"
            )
            print(
                f"Mensajes particionados: "
                f"{verificacion['mensajes_particionados']:,}"
            )
            print(
                f"Archivos               : "
                f"{verificacion['archivos_particionados']:,}"
            )
            if verificacion.get("manifiesto_mensajes") is not None:
                print(
                    f"Manifiesto             : "
                    f"{verificacion['manifiesto_mensajes']:,}"
                    f" ({'OK' if verificacion['manifiesto_ok'] else 'ERROR'})"
                )

            if verificacion["coinciden"]:
                print("RESULTADO: OK - las cantidades coinciden.")
            else:
                print(
                    "RESULTADO: ERROR - las cantidades NO coinciden."
                )
                return 2

        return 0

    except KeyboardInterrupt:
        print("\nProceso interrumpido por el usuario.")
        return 130

    except CanceladoError as exc:
        print(f"\nCANCELADO: {exc}")
        return 130

    except Exception as exc:
        print()
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
