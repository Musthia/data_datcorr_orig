"""Planillas de impresión: base dedicada, una tabla por planilla y salida imprimible.

Las filas que se exportan desde el editor de resultados (doble clic en la fila)
se guardan en una base SQLite propia dentro de la carpeta ``impresiones``.

Criterios del flujo:
  * El botón "Exportar a planilla de impresión" pregunta si se crea una
    planilla nueva o se usa una existente.
  * Cada planilla creada genera su propia tabla en esa base.
  * Si cambia la estructura de los datos (otra plantilla / otros campos) se
    crea una tabla nueva conectada a la misma planilla: no se normalizan los
    valores, se guardan tal cual vienen.
  * Se conserva la carga continua en la planilla activa y también se puede
    crear una nueva planilla en la misma sesión.
  * El HTML imprimible se guarda solo, con cada fila exportada, en
    ``impresiones/<nombre de la planilla>.html`` y en la propia base.
  * La base registra exportaciones, generación de HTML, exportaciones Excel y
    solicitudes de impresión para auditoría y reportes.
"""

import json
import logging
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from html import escape
from pathlib import Path
from uuid import uuid4

from utils import _base_dir

CARPETA_IMPRESIONES = "impresiones"
NOMBRE_BASE = "planillas_impresion.db"
NOMBRE_BASE_ANTERIOR = "planillas_impresion.sqlite3"
# Base anterior (junto a User_data.db) con las planillas ya exportadas.
RUTA_BASE_ANTERIOR = Path("database") / NOMBRE_BASE_ANTERIOR


def _conectar_base_legacy(ruta):
    """Abre una DB legado mediante ruta nativa, compatible con rutas UNC."""
    return sqlite3.connect(str(ruta), uri=False, timeout=30.0)


_ESQUEMA = """
    CREATE TABLE IF NOT EXISTS planillas (
        id INTEGER PRIMARY KEY,
        nombre TEXT NOT NULL,
        sesion_id TEXT NOT NULL,
        nombre_sesion TEXT NOT NULL DEFAULT '',
        html TEXT,
        html_utc TEXT,
        creada_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS tablas_planilla (
        id INTEGER PRIMARY KEY,
        planilla_id INTEGER NOT NULL REFERENCES planillas(id) ON DELETE CASCADE,
        nombre_tabla TEXT UNIQUE,
        base TEXT,
        columnas TEXT NOT NULL,
        creada_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS tablas_planilla_planilla
        ON tablas_planilla(planilla_id, id);
    CREATE TABLE IF NOT EXISTS filas_origen (
        tabla_id INTEGER NOT NULL REFERENCES tablas_planilla(id) ON DELETE CASCADE,
        fila_rowid INTEGER NOT NULL,
        base TEXT NOT NULL,
        registro_id TEXT NOT NULL,
        exportada_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (tabla_id, fila_rowid)
    );
    CREATE TABLE IF NOT EXISTS eventos_planilla (
        id INTEGER PRIMARY KEY,
        planilla_id INTEGER,
        evento TEXT NOT NULL,
        ocurrido_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S','now')),
        nombre_sesion TEXT NOT NULL DEFAULT '',
        nombre_planilla TEXT NOT NULL DEFAULT '',
        base TEXT NOT NULL DEFAULT '',
        registro_id TEXT NOT NULL DEFAULT '',
        cantidad_filas INTEGER NOT NULL DEFAULT 0,
        destino TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS eventos_planilla_fecha
        ON eventos_planilla(ocurrido_utc);
    CREATE INDEX IF NOT EXISTS eventos_planilla_usuario
        ON eventos_planilla(nombre_sesion);
"""


class GestorPlanillas:
    def __init__(self, nombre_sesion, carpeta=None):
        self.carpeta = (
            Path(carpeta) if carpeta else _base_dir() / CARPETA_IMPRESIONES
        )
        self.ruta = self.carpeta / NOMBRE_BASE
        self.nombre_sesion = nombre_sesion or ""
        self.sesion_id = uuid4().hex
        self.planilla_activa = None
        self.consulta_realizada = False
        self._migracion_pendiente = True

    # ------------------------------------------------------------------
    # Conexión y esquema
    # ------------------------------------------------------------------
    @contextmanager
    def conectar(self):
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self._migrar_extension_anterior()
        conn = sqlite3.connect(self.ruta)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript(_ESQUEMA)
            if self._migracion_pendiente and self._migrar_base_anterior(conn):
                self._migracion_pendiente = False
            with conn:
                yield conn
        finally:
            conn.close()

    def _migrar_extension_anterior(self):
        """Copia la base .sqlite3 a la nueva .db sin modificar ni borrar el origen."""
        if self.ruta.exists():
            return
        # El formato legado bajo database/ tiene un esquema distinto y se
        # importa fila a fila mediante _migrar_base_anterior().
        candidatos = (self.carpeta / NOMBRE_BASE_ANTERIOR,)
        origen = next((ruta for ruta in candidatos if ruta.is_file()), None)
        if origen is None:
            return
        # No convertir una ruta UNC (\\servidor\recurso) a URI file://:
        # SQLite interpreta el nombre del servidor como autoridad URI y falla
        # con "invalid uri authority". La ruta nativa existente se abre solo
        # como origen de backup; nunca se escribe en ella.
        src = _conectar_base_legacy(origen)
        dst = sqlite3.connect(self.ruta)
        try:
            src.backup(dst)
            dst.commit()
            logging.info("Base de planillas migrada sin borrar origen: %s -> %s",
                         origen, self.ruta)
        except Exception:
            dst.close()
            try:
                self.ruta.unlink()
            except OSError:
                pass
            raise
        finally:
            src.close()
            try:
                dst.close()
            except sqlite3.Error:
                pass

    def _migrar_base_anterior(self, conn):
        """Copia las planillas de la base vieja (junto a User_data.db).

        La base nueva está vacía sólo la primera vez; así no se pierden las
        filas que ya se habían cargado antes de mudar el guardado a
        ``impresiones``. Devuelve True cuando no queda nada por migrar.
        """
        if conn.execute("SELECT COUNT(*) FROM planillas").fetchone()[0]:
            return True
        origen = _base_dir() / RUTA_BASE_ANTERIOR
        if not origen.is_file():
            return True
        try:
            # Usar ruta nativa para que también funcione en carpetas UNC.
            vieja = _conectar_base_legacy(origen)
        except (OSError, sqlite3.Error) as exc:
            logging.warning("No se pudo leer la base anterior de planillas: %s", exc)
            return False
        try:
            planillas = vieja.execute(
                "SELECT id, nombre FROM planillas ORDER BY id"
            ).fetchall()
            for planilla_vieja, nombre in planillas:
                primera = vieja.execute(
                    "SELECT sesion_id, nombre_sesion FROM exportaciones "
                    "WHERE planilla_id = ? ORDER BY id LIMIT 1",
                    (planilla_vieja,),
                ).fetchone()
                nueva = conn.execute(
                    "INSERT INTO planillas(nombre, sesion_id, nombre_sesion) "
                    "VALUES (?, ?, ?)",
                    (nombre, primera[0] if primera else "",
                     primera[1] if primera else ""),
                ).lastrowid
                for datos_json, base, registro_id in vieja.execute(
                    "SELECT datos, base, registro_id FROM exportaciones "
                    "WHERE planilla_id = ? ORDER BY id",
                    (planilla_vieja,),
                ):
                    try:
                        datos = json.loads(datos_json)
                    except (TypeError, ValueError):
                        continue
                    if isinstance(datos, dict):
                        self._insertar_fila(conn, nueva, datos, base, registro_id)
            conn.commit()
            logging.info("Planillas migradas de %s a %s", origen, self.ruta)
            return True
        except (OSError, sqlite3.Error) as exc:
            conn.rollback()
            logging.warning("Migración de planillas incompleta: %s", exc)
            return False
        finally:
            vieja.close()

    # ------------------------------------------------------------------
    # Altas
    # ------------------------------------------------------------------
    def crear(self, nombre):
        """Crea una planilla nueva en la misma sesión y la deja activa."""
        with self.conectar() as conn:
            planilla = self._crear_planilla(conn, nombre)
        self.planilla_activa = planilla
        return planilla

    def _crear_planilla(self, conn, nombre):
        nombre = str(nombre or "").strip()
        if not nombre:
            raise ValueError("Ingresá un nombre para la planilla.")
        planilla = conn.execute(
            "INSERT INTO planillas(nombre, sesion_id, nombre_sesion) "
            "VALUES (?, ?, ?)",
            (nombre, self.sesion_id, self.nombre_sesion),
        ).lastrowid
        self.planilla_activa = planilla
        self._registrar_evento(
            conn, planilla, "PLANILLA_CREADA", cantidad_filas=0
        )
        return planilla

    def agregar(self, base, registro_id, datos, nombre_nuevo=None):
        """Agrega una fila a la planilla activa (o a una recién creada).

        Cada planilla tiene su propia tabla; si la estructura de los campos
        cambia se crea otra tabla conectada a la misma planilla.
        """
        with self.conectar() as conn:
            planilla = self.planilla_activa
            if nombre_nuevo is not None:
                planilla = self._crear_planilla(conn, nombre_nuevo)
            if planilla is None or conn.execute(
                "SELECT 1 FROM planillas WHERE id = ?", (planilla,)
            ).fetchone() is None:
                raise ValueError("No hay una planilla activa para exportar.")

            self._insertar_fila(conn, planilla, datos, base, registro_id)
            self._registrar_evento(
                conn, planilla, "FILA_EXPORTADA", base=base,
                registro_id=registro_id, cantidad_filas=1,
            )
            nombre = conn.execute(
                "SELECT nombre FROM planillas WHERE id = ?", (planilla,)
            ).fetchone()[0]

        self.planilla_activa = planilla
        # Guardado automático del HTML imprimible con cada fila exportada.
        self.actualizar_html(planilla)
        return nombre

    def registro_exportado(self, base, registro_id):
        """Indica si el registro ya se agregó al menos una vez a una planilla."""
        with self.conectar() as conn:
            return conn.execute(
                "SELECT 1 FROM filas_origen WHERE base = ? AND registro_id = ? LIMIT 1",
                (str(base or ""), str(registro_id or "")),
            ).fetchone() is not None

    def _insertar_fila(self, conn, planilla, datos, base, registro_id):
        pares = self._columnas_de(datos)
        if not pares:
            raise ValueError("La fila no tiene campos para exportar.")
        columnas = [columna for _, columna in pares]

        tabla_id, tabla, orden = self._tabla_para(conn, planilla, columnas)
        if tabla_id is None:
            tabla_id, tabla, orden = self._crear_tabla(
                conn, planilla, columnas, base
            )

        valores = {
            columna: self._texto(datos[clave]) for clave, columna in pares
        }
        campos = ", ".join(self._comillado(c) for c in orden)
        placeholders = ", ".join("?" for _ in orden)
        cursor = conn.execute(
            f"INSERT INTO {self._comillado(tabla)} ({campos}) "
            f"VALUES ({placeholders})",
            [valores.get(columna, "") for columna in orden],
        )
        conn.execute(
            "INSERT INTO filas_origen(tabla_id, fila_rowid, base, registro_id) "
            "VALUES (?, ?, ?, ?)",
            (tabla_id, cursor.lastrowid,
             str(base or ""), str(registro_id or "")),
        )

    def _tabla_para(self, conn, planilla, columnas):
        """Devuelve la tabla de la planilla con la misma estructura, si existe."""
        objetivo = set(columnas)
        for tabla_id, nombre_tabla, guardadas_json in conn.execute(
            "SELECT id, nombre_tabla, columnas FROM tablas_planilla "
            "WHERE planilla_id = ? ORDER BY id",
            (planilla,),
        ):
            if not nombre_tabla:
                continue
            guardadas = json.loads(guardadas_json)
            if set(guardadas) == objetivo:
                return tabla_id, nombre_tabla, guardadas
        return None, None, None

    def _crear_tabla(self, conn, planilla, columnas, base):
        cursor = conn.execute(
            "INSERT INTO tablas_planilla(planilla_id, base, columnas) "
            "VALUES (?, ?, ?)",
            (planilla, str(base or ""),
             json.dumps(columnas, ensure_ascii=False)),
        )
        tabla_id = cursor.lastrowid
        nombre_tabla = f"planilla_{planilla}_t{tabla_id}"
        ddl = ", ".join(f"{self._comillado(c)} TEXT" for c in columnas)
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS {self._comillado(nombre_tabla)} ({ddl})"
        )
        conn.execute(
            "UPDATE tablas_planilla SET nombre_tabla = ? WHERE id = ?",
            (nombre_tabla, tabla_id),
        )
        return tabla_id, nombre_tabla, list(columnas)

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    def listar(self):
        """Planillas de la sesión actual primero y, después, las anteriores."""
        with self.conectar() as conn:
            planillas = conn.execute(
                "SELECT id, nombre, sesion_id, nombre_sesion FROM planillas "
                "ORDER BY id DESC"
            ).fetchall()
            salida = []
            for planilla, nombre, sesion_id, nombre_sesion in planillas:
                salida.append((
                    planilla, nombre, self._contar_filas(conn, planilla),
                    sesion_id, nombre_sesion,
                ))
        salida.sort(key=lambda fila: (
            0 if fila[3] == self.sesion_id else 1, -fila[0]
        ))
        return salida

    def _contar_filas(self, conn, planilla):
        total = 0
        for (tabla,) in conn.execute(
            "SELECT nombre_tabla FROM tablas_planilla "
            "WHERE planilla_id = ? ORDER BY id",
            (planilla,),
        ):
            if tabla:
                total += conn.execute(
                    f"SELECT COUNT(*) FROM {self._comillado(tabla)}"
                ).fetchone()[0]
        return total

    def _registrar_evento(
        self, conn, planilla, evento, *, base="", registro_id="",
        cantidad_filas=0, destino="",
    ):
        fila = conn.execute(
            "SELECT nombre FROM planillas WHERE id = ?", (planilla,)
        ).fetchone() if planilla is not None else None
        conn.execute(
            "INSERT INTO eventos_planilla "
            "(planilla_id, evento, nombre_sesion, nombre_planilla, base, "
            "registro_id, cantidad_filas, destino) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                planilla, evento, self.nombre_sesion,
                fila[0] if fila else "", str(base or ""),
                str(registro_id or ""), int(cantidad_filas or 0),
                str(destino or ""),
            ),
        )

    def registrar_evento(
        self, planilla, evento, *, destino="", cantidad_filas=None
    ):
        """Registra una acción externa sobre una planilla (Excel/impresión)."""
        with self.conectar() as conn:
            nombre, bloques = self._leer_planilla(conn, planilla)
            total = (
                int(cantidad_filas) if cantidad_filas is not None
                else sum(len(bloque["filas"]) for bloque in bloques)
            )
            bases = sorted({
                str(bloque["base"]).strip()
                for bloque in bloques if str(bloque["base"] or "").strip()
            })
            self._registrar_evento(
                conn, planilla, evento,
                base=", ".join(bases), cantidad_filas=total,
                destino=destino,
            )
        try:
            from controller.auditoria_actividad import registrar_evento as registrar_central
            registrar_central(
                f"PLANILLA_{evento}", origen="planillas_impresion",
                base=", ".join(bases) or None,
                detalle=f"filas={total}",
            )
        except Exception:
            logging.exception("No se pudo centralizar la auditoría de planillas")

    def consultar_auditoria(
        self, *, desde=None, hasta=None, usuario=None,
        planilla=None, base=None, limite=10000,
    ):
        """Consulta el historial de acciones de las planillas de impresión."""
        condiciones = []
        valores = []
        if desde:
            condiciones.append("ocurrido_utc >= ?")
            valores.append(f"{desde} 00:00:00")
        if hasta:
            condiciones.append("ocurrido_utc < ?")
            valores.append(f"{hasta} 00:00:00")
        if usuario:
            condiciones.append("nombre_sesion LIKE ?")
            valores.append(f"%{usuario}%")
        if planilla:
            condiciones.append("nombre_planilla LIKE ?")
            valores.append(f"%{planilla}%")
        if base:
            condiciones.append("base LIKE ?")
            valores.append(f"%{base}%")
        where = " WHERE " + " AND ".join(condiciones) if condiciones else ""
        with self.conectar() as conn:
            filas = conn.execute(
                "SELECT id, ocurrido_utc, evento, nombre_sesion, "
                "nombre_planilla, base, registro_id, cantidad_filas, destino "
                "FROM eventos_planilla" + where +
                " ORDER BY ocurrido_utc DESC, id DESC LIMIT ?",
                (*valores, max(1, int(limite))),
            ).fetchall()
        columnas = (
            "id", "fecha_utc", "evento", "usuario", "planilla",
            "base", "registro_id", "cantidad_filas", "destino",
        )
        return [dict(zip(columnas, fila)) for fila in filas]

    @staticmethod
    def resumen_auditoria(filas):
        from collections import Counter
        return {
            "total_eventos": len(filas),
            "por_evento": dict(Counter(f["evento"] for f in filas)),
            "por_usuario": dict(Counter(f["usuario"] or "(sin usuario)" for f in filas)),
            "por_planilla": dict(Counter(f["planilla"] or "(sin planilla)" for f in filas)),
            "por_base": dict(Counter(f["base"] or "(sin base)" for f in filas)),
        }

    def _leer_planilla(self, conn, planilla):
        fila = conn.execute(
            "SELECT nombre FROM planillas WHERE id = ?", (planilla,)
        ).fetchone()
        if fila is None:
            raise ValueError("La planilla seleccionada ya no existe.")
        bloques = []
        for nombre_tabla, base, columnas_json in conn.execute(
            "SELECT nombre_tabla, base, columnas FROM tablas_planilla "
            "WHERE planilla_id = ? ORDER BY id",
            (planilla,),
        ):
            if not nombre_tabla:
                continue
            columnas = json.loads(columnas_json)
            seleccion = ", ".join(self._comillado(c) for c in columnas)
            filas = [
                dict(zip(columnas, registro)) for registro in conn.execute(
                    f"SELECT {seleccion} FROM {self._comillado(nombre_tabla)} "
                    "ORDER BY rowid"
                )
            ]
            bloques.append({
                "tabla": nombre_tabla,
                "base": base or "",
                "columnas": columnas,
                "filas": filas,
            })
        return fila[0], bloques

    # ------------------------------------------------------------------
    # Salida imprimible (HTML) y Excel
    # ------------------------------------------------------------------
    def html_imprimible(self, planilla):
        with self.conectar() as conn:
            nombre, bloques = self._leer_planilla(conn, planilla)
        return self._html(nombre, bloques)

    def _html(self, nombre, bloques):
        titulo = escape(self._texto(nombre))
        partes = []
        varia = len(bloques) > 1
        for indice, bloque in enumerate(bloques, 1):
            columnas = bloque["columnas"]
            cabecera = "".join(
                f'<th scope="col">{escape(self._texto(c))}</th>' for c in columnas
            )
            cuerpo = "".join(
                "<tr>" + "".join(
                    f"<td>{escape(self._texto(fila.get(c)))}</td>"
                    for c in columnas
                ) + "</tr>"
                for fila in bloque["filas"]
            )
            if varia:
                titulo_bloque = bloque["base"] or f"Sección {indice}"
                subtitulo = (
                    f"<h2>{escape(titulo_bloque)} · "
                    f"{len(bloque['filas'])} filas</h2>"
                )
            else:
                subtitulo = ""
            partes.append(
                f"{subtitulo}<table><thead><tr>{cabecera}</tr></thead>"
                f"<tbody>{cuerpo}</tbody></table>"
            )
        if not partes:
            partes.append("<p>Esta planilla todavía no tiene filas.</p>")
        return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{titulo}</title>
<style>
@page {{ size: A4 landscape; margin: 10mm; }}
body {{ font: 10pt sans-serif; color: #111; }}
h1 {{ font-size: 16pt; }}
h2 {{ font-size: 12pt; margin: 14pt 0 4pt; }}
table {{ width: 100%; border-collapse: collapse; margin-bottom: 10pt; }}
th, td {{ border: 1px solid #777; padding: 3px; text-align: left; vertical-align: top;
          white-space: pre-wrap; overflow-wrap: anywhere; }}
thead {{ display: table-header-group; }}
tr {{ break-inside: avoid; }}
</style>
</head>
<body>
<h1>{titulo}</h1>
{"".join(partes)}
</body>
</html>
"""

    def actualizar_html(self, planilla):
        """Regenera y guarda el HTML imprimible (archivo + base dedicada)."""
        with self.conectar() as conn:
            nombre, bloques = self._leer_planilla(conn, planilla)
            html = self._html(nombre, bloques)
            ruta = self._ruta_html(conn, planilla, nombre)
            conn.execute(
                "UPDATE planillas SET html = ?, html_utc = CURRENT_TIMESTAMP "
                "WHERE id = ?",
                (html, planilla),
            )
        ruta.write_text(html, encoding="utf-8")
        self.registrar_evento(
            planilla, "HTML_GENERADO", destino=str(ruta),
        )
        return ruta

    def ruta_html(self, planilla):
        with self.conectar() as conn:
            nombre = conn.execute(
                "SELECT nombre FROM planillas WHERE id = ?", (planilla,)
            ).fetchone()[0]
            return self._ruta_html(conn, planilla, nombre)

    def _ruta_html(self, conn, planilla, nombre):
        base = self._nombre_archivo(nombre) or f"planilla_{planilla}"
        otros = {
            self._nombre_archivo(otro) for (otro,) in conn.execute(
                "SELECT nombre FROM planillas WHERE id <> ?", (planilla,)
            )
        }
        if base in otros:
            base = f"{base}_{planilla}"
        return self.carpeta / f"{base}.html"

    def exportar_excel(self, parent, planilla):
        """Exporta la planilla a Excel para editarla antes de imprimirla."""
        if planilla is None:
            return
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        try:
            with self.conectar() as conn:
                nombre, bloques = self._leer_planilla(conn, planilla)
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.mostrar_error(parent, exc)
            return

        total = sum(len(bloque["filas"]) for bloque in bloques)
        if not total:
            QMessageBox.information(
                parent, "Planilla de impresión",
                "Esta planilla todavía no tiene filas.",
            )
            return

        sugerido = self.carpeta / (
            f"{self._nombre_archivo(nombre) or 'planilla'}.xlsx"
        )
        ruta, _ = QFileDialog.getSaveFileName(
            parent, "Exportar planilla a Excel", str(sugerido),
            "Archivos Excel (*.xlsx);;Todos los archivos (*)",
        )
        if not ruta:
            return
        if not ruta.lower().endswith(".xlsx"):
            ruta += ".xlsx"
        try:
            self._escribir_excel(Path(ruta), bloques)
        except Exception as exc:  # openpyxl: valores, permisos, disco
            logging.exception("Error al exportar la planilla a Excel")
            QMessageBox.critical(
                parent, "Error al exportar",
                f"No se pudo exportar el archivo:\n{exc}",
            )
            return
        self.registrar_evento(
            planilla, "EXCEL_EXPORTADO", destino=ruta, cantidad_filas=total,
        )
        QMessageBox.information(
            parent, "Planilla exportada",
            f"Se exportaron {total} fila(s) a:\n{ruta}",
        )

    @staticmethod
    def _escribir_excel(ruta, bloques):
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        wb.remove(wb.active)
        usadas = set()
        for indice, bloque in enumerate(bloques, 1):
            columnas = bloque["columnas"]
            titulo = GestorPlanillas._nombre_hoja(
                bloque["base"], indice, len(bloques), usadas
            )
            usadas.add(titulo.lower())
            ws = wb.create_sheet(titulo)
            ws.append(columnas)
            for celda in ws[1]:
                celda.font = Font(name="Segoe UI", size=11, bold=True,
                                  color="FFFFFF")
                celda.fill = PatternFill(start_color="2A2A2A",
                                         end_color="2A2A2A", fill_type="solid")
                celda.alignment = Alignment(horizontal="center",
                                            vertical="center", wrap_text=True)
            for fila in bloque["filas"]:
                ws.append([
                    GestorPlanillas._texto(fila.get(c)) for c in columnas
                ])
            for posicion in range(1, len(columnas) + 1):
                ws.column_dimensions[
                    get_column_letter(posicion)
                ].width = 18
            ws.freeze_panes = "A2"
        wb.save(str(ruta))

    @staticmethod
    def _nombre_hoja(base, indice, total, usadas):
        titulo = re.sub(r"[\\/*?:\[\]]", "", GestorPlanillas._texto(base))
        titulo = (titulo.strip() or "Datos")
        if total > 1:
            titulo = f"{titulo} {indice}"
        titulo = titulo[:31]
        while titulo.lower() in usadas:
            titulo = titulo[:28] + f" {len(usadas) + 1}"
        return titulo

    # ------------------------------------------------------------------
    # Diálogos
    # ------------------------------------------------------------------
    def exportar_desde_editor(self, parent, base, registro_id, datos):
        """Pregunta dónde cargar la fila y la exporta a la planilla elegida."""
        from PySide6.QtWidgets import QInputDialog

        try:
            nombre_nuevo = None
            if not self._planilla_activa_valida():
                self.planilla_activa = None
                existentes = self.listar()
                if existentes and not self.consulta_realizada:
                    seleccion, ok = QInputDialog.getItem(
                        parent, "Planilla de impresión",
                        "Elegí dónde cargar esta fila",
                        ["Crear una planilla"]
                        + [self.etiqueta(fila) for fila in existentes],
                        0, False,
                    )
                    if not ok:
                        return False
                    self.consulta_realizada = True
                    for fila in existentes:
                        if seleccion == self.etiqueta(fila):
                            self.planilla_activa = fila[0]
                            break

                if self.planilla_activa is None:
                    nombre = self._pedir_nombre(
                        parent, "Crear planilla de impresión",
                        self._nombre_sugerido(base),
                    )
                    if nombre is None:
                        return False
                    nombre_nuevo = nombre

            nombre = self.agregar(base, registro_id, datos, nombre_nuevo)
            ruta = self.ruta_html(self.planilla_activa)
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.mostrar_error(parent, exc)
            return False

        # Aviso de importación: no pide aceptación, se cierra solo.
        self.avisar(
            parent, "Fila importada",
            f"Agregada a «{nombre}» · HTML guardado en {ruta}",
        )
        return True

    def abrir_gestor(self, parent):
        """Permite imprimir o seguir cargando una planilla (actual o vieja)."""
        from PySide6.QtWidgets import (
            QComboBox, QDialog, QLabel, QMessageBox, QPushButton, QVBoxLayout,
        )

        try:
            existentes = self.listar()
            if not existentes:
                respuesta = QMessageBox.question(
                    parent, "Planillas de impresión",
                    "Todavía no hay planillas guardadas.\n¿Crear una ahora?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if respuesta != QMessageBox.StandardButton.Yes:
                    return
                nombre = self._pedir_nombre(
                    parent, "Crear planilla de impresión",
                    datetime.now().strftime("%d%m%Y"),
                )
                if nombre is None:
                    return
                self.crear(nombre)
                existentes = self.listar()
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.mostrar_error(parent, exc)
            return

        dialogo = QDialog(parent)
        dialogo.setWindowTitle("Planillas de impresión")
        layout = QVBoxLayout(dialogo)
        layout.addWidget(QLabel(
            "Planilla de la sesión actual o creada anteriormente"
        ))
        selector = QComboBox()
        layout.addWidget(selector)

        def cargar():
            selector.clear()
            try:
                filas = self.listar()
            except (OSError, sqlite3.Error) as exc:
                self.mostrar_error(dialogo, exc)
                return
            for fila in filas:
                selector.addItem(self.etiqueta(fila), fila[0])
            activa = selector.findData(self.planilla_activa)
            selector.setCurrentIndex(activa if activa >= 0 else 0)

        cargar()

        def elegida():
            return selector.currentData()

        def continuar():
            planilla = elegida()
            if planilla is None:
                return
            self.planilla_activa = planilla
            self.consulta_realizada = True
            dialogo.accept()
            # Aviso sin aceptación manual: se cierra solo.
            self.avisar(
                parent, "Planilla activa",
                "Las siguientes importaciones se agregarán a "
                f"«{selector.currentText()}».",
            )

        def imprimir():
            planilla = elegida()
            if planilla is None:
                return
            try:
                ruta = self.actualizar_html(planilla)
                self.abrir_archivo(ruta)
                self.registrar_evento(
                    planilla, "IMPRESION_SOLICITADA", destino=str(ruta),
                )
            except (OSError, sqlite3.Error, ValueError) as exc:
                self.mostrar_error(dialogo, exc)

        def excel():
            self.exportar_excel(dialogo, elegida())

        def nueva():
            nombre = self._pedir_nombre(
                dialogo, "Crear planilla de impresión",
                datetime.now().strftime("%d%m%Y"),
            )
            if nombre is None:
                return
            try:
                self.crear(nombre)
            except (OSError, sqlite3.Error, ValueError) as exc:
                self.mostrar_error(dialogo, exc)
                return
            cargar()
            indice = selector.findData(self.planilla_activa)
            if indice >= 0:
                selector.setCurrentIndex(indice)

        for texto, accion in (
            ("Imprimir planilla seleccionada", imprimir),
            ("Exportar a Excel (editar antes de imprimir)", excel),
            ("Continuar carga en esta planilla", continuar),
            ("Crear planilla nueva en esta sesión", nueva),
            ("Cerrar", dialogo.reject),
        ):
            boton = QPushButton(texto)
            boton.setAutoDefault(False)
            boton.clicked.connect(accion)
            layout.addWidget(boton)
        dialogo.exec()

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def _planilla_activa_valida(self):
        if self.planilla_activa is None:
            return False
        with self.conectar() as conn:
            return conn.execute(
                "SELECT 1 FROM planillas WHERE id = ?", (self.planilla_activa,)
            ).fetchone() is not None

    def descripcion_activa(self):
        """Nombre de la planilla en la que se está cargando, si hay alguna."""
        if self.planilla_activa is None:
            return None
        with self.conectar() as conn:
            fila = conn.execute(
                "SELECT nombre FROM planillas WHERE id = ?", (self.planilla_activa,)
            ).fetchone()
        return fila[0] if fila else None

    @staticmethod
    def _nombre_sugerido(base):
        fecha = datetime.now().strftime("%d%m%Y")
        return f"{base} {fecha}".strip()

    @staticmethod
    def _pedir_nombre(parent, titulo, predeterminado=""):
        from PySide6.QtWidgets import QInputDialog, QLineEdit, QMessageBox

        texto, ok = QInputDialog.getText(
            parent, titulo, "Nombre de la nueva planilla",
            QLineEdit.EchoMode.Normal, predeterminado,
        )
        if not ok:
            return None
        nombre = texto.strip()
        if not nombre:
            QMessageBox.warning(
                parent, "Planilla de impresión", "Ingresá un nombre."
            )
            return None
        return nombre

    @staticmethod
    def abrir_archivo(ruta):
        """Abre el HTML guardado con el navegador del sistema para imprimir."""
        ruta = Path(ruta)
        if not ruta.is_file():
            raise OSError(f"No existe el archivo imprimible: {ruta}")
        if hasattr(os, "startfile"):
            os.startfile(str(ruta))
        else:
            import webbrowser
            webbrowser.open(ruta.as_uri())

    @staticmethod
    def _comillado(nombre):
        return '"' + str(nombre).replace('"', '""') + '"'

    @classmethod
    def _columnas_de(cls, datos):
        """Nombres de columna tal cual vienen, sin duplicados ni vacíos."""
        pares = []
        usados = set()
        for posicion, clave in enumerate(datos, 1):
            base = str(clave).strip() or f"campo_{posicion}"
            columna, sufijo = base, 1
            while columna.lower() in usados:
                sufijo += 1
                columna = f"{base}_{sufijo}"
            usados.add(columna.lower())
            pares.append((clave, columna))
        return pares

    @staticmethod
    def _texto(valor):
        return "" if valor is None else str(valor)

    @staticmethod
    def _nombre_archivo(nombre):
        limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", GestorPlanillas._texto(nombre))
        limpio = re.sub(r"\s+", " ", limpio).strip().strip(".")
        return limpio[:120]

    def etiqueta(self, fila):
        identificador, nombre, cantidad, sesion_id, nombre_sesion = fila
        unidad = "fila" if cantidad == 1 else "filas"
        if sesion_id == self.sesion_id:
            origen = "sesión actual"
        else:
            origen = nombre_sesion or "sesión anterior"
        return (
            f"{nombre} (n.º {identificador}, {cantidad} {unidad}, {origen})"
        )

    @staticmethod
    def mostrar_error(parent, exc):
        from PySide6.QtWidgets import QMessageBox

        logging.exception("Error al acceder a las planillas de impresión")
        QMessageBox.critical(parent, "Planillas de impresión", str(exc))

    @staticmethod
    def avisar(parent, titulo, mensaje, ms=2500):
        """Aviso de importación que se cierra solo, sin pedir aceptación."""
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtWidgets import QMessageBox

        caja = QMessageBox(
            QMessageBox.Icon.Information, titulo, mensaje,
            QMessageBox.StandardButton.Ok, parent,
        )
        caja.setWindowModality(Qt.NonModal)
        caja.show()
        # Se destruye con el padre si éste se cierra antes del tiempo.
        QTimer.singleShot(ms, caja.close)
        return caja
