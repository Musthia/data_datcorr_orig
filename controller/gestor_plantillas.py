"""Gestión segura de plantillas y su esquema SQLite.

El editor mantiene tres piezas sincronizadas:
- la tabla ``Datcorr_database`` de la base seleccionada;
- un manifiesto JSON con nombres/etiquetas de campos;
- un .ui válido y editable con Qt Designer.

Las plantillas modificadas se ejecutan con el widget dinámico de
``controller.plantilla_dinamica``. Las plantillas existentes sin manifiesto
siguen usando sus módulos históricos.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable
from xml.sax.saxutils import escape, quoteattr

from database.conexion import get_conn
from utils import obtener_ruta_bases

TABLE_NAME = "Datcorr_database"
ID_COLUMNS = {"id", "id_datcorr_database", "id_Datcorr_database"}
SYSTEM_COLUMNS = ID_COLUMNS | {"registro"}
_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class PlantillaSchemaError(ValueError):
    """Error de validación antes de tocar una base o un archivo."""


class DataLossConfirmationRequired(PlantillaSchemaError):
    """La columna a eliminar contiene datos y requiere confirmación explícita."""

    def __init__(self, column: str, count: int):
        self.column = column
        self.count = count
        super().__init__(
            f"La columna '{column}' contiene {count} registros con datos. "
            "Se requieren dos confirmaciones explícitas para eliminarla."
        )


@dataclass(frozen=True)
class FieldInfo:
    name: str
    label: str
    sql_type: str = "TEXT"
    notnull: bool = False
    default: str | None = None
    primary_key: bool = False
    nonempty: int = 0


def _quote_identifier(value: str) -> str:
    if not isinstance(value, str) or not value:
        raise PlantillaSchemaError("El nombre de campo no puede estar vacío.")
    if not value.isidentifier() or value.startswith("__"):
        raise PlantillaSchemaError(
            f"Nombre de campo inválido: {value!r}. Use letras, números y guion bajo."
        )
    return '"' + value.replace('"', '""') + '"'


def _normalize_base(name: str) -> str:
    value = str(name or "").strip()
    if not value or not value.isidentifier():
        raise PlantillaSchemaError(f"Nombre de plantilla inválido: {name!r}")
    return value


def _root_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def runtime_ui_dir(create: bool = False) -> Path:
    path = _root_dir() / "ui"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def manifest_path(nombre_base: str) -> Path:
    base = _normalize_base(nombre_base).lower()
    return runtime_ui_dir() / f"plantilla_{base}.json"


def ui_path(nombre_base: str) -> Path:
    base = _normalize_base(nombre_base).lower()
    return runtime_ui_dir() / f"plantilla_{base}.ui"


def database_path(nombre_base: str) -> Path:
    base = _normalize_base(nombre_base).upper()
    path = Path(obtener_ruta_bases()) / f"{base}.db"
    if not path.is_file():
        raise PlantillaSchemaError(f"No existe la base de la plantilla: {path}")
    return path


def _label_for(name: str) -> str:
    return name.replace("_", " ").strip().title()


def list_templates() -> list[str]:
    try:
        root = Path(obtener_ruta_bases())
    except Exception:
        return []
    if not root.is_dir():
        return []
    return sorted(
        p.stem.upper()
        for p in root.glob("*.db")
        if p.is_file() and p.stem
    )


def _manifest_fields(nombre_base: str) -> dict[str, dict]:
    path = manifest_path(nombre_base)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {
            str(item["name"]): item
            for item in data.get("fields", [])
            if isinstance(item, dict) and item.get("name")
        }
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _schema_rows(db_path: Path) -> list[tuple]:
    with get_conn(str(db_path)) as conn:
        rows = conn.execute(f"PRAGMA table_info({_quote_identifier(TABLE_NAME)})").fetchall()
    if not rows:
        raise PlantillaSchemaError(
            f"La base {db_path.name} no contiene la tabla {TABLE_NAME}."
        )
    return rows


def get_fields(nombre_base: str) -> list[FieldInfo]:
    db_path = database_path(nombre_base)
    overrides = _manifest_fields(nombre_base)
    result: list[FieldInfo] = []
    with get_conn(str(db_path)) as conn:
        rows = conn.execute(f"PRAGMA table_info({_quote_identifier(TABLE_NAME)})").fetchall()
        if not rows:
            raise PlantillaSchemaError(f"Falta la tabla {TABLE_NAME} en {db_path.name}.")
        for cid, name, sql_type, notnull, default, pk in rows:
            if name in SYSTEM_COLUMNS:
                continue
            count = conn.execute(
                f"SELECT COUNT(*) FROM {_quote_identifier(TABLE_NAME)} "
                f"WHERE {_quote_identifier(name)} IS NOT NULL "
                f"AND CAST({_quote_identifier(name)} AS TEXT) <> '' "
                f"AND CAST({_quote_identifier(name)} AS TEXT) <> '-'"
            ).fetchone()[0]
            override = overrides.get(name, {})
            result.append(
                FieldInfo(
                    name=name,
                    label=str(override.get("label") or _label_for(name)),
                    sql_type=sql_type or "TEXT",
                    notnull=bool(notnull),
                    default=default,
                    primary_key=bool(pk),
                    nonempty=int(count),
                )
            )
    return result


def _field_payload(nombre_base: str, fields: Iterable[FieldInfo]) -> dict:
    return {
        "version": 2,
        "template": _normalize_base(nombre_base).lower(),
        "table": TABLE_NAME,
        "fields": [
            {
                "name": f.name,
                "label": f.label,
                "type": f.sql_type or "TEXT",
                "enabled": True,
                "order": index,
            }
            for index, f in enumerate(fields)
        ],
    }


def _widget_name(name: str) -> str:
    # Qt objectName ASCII-friendly while DB names remain unchanged.
    ascii_name = name.encode("ascii", "ignore").decode("ascii")
    ascii_name = re.sub(r"[^A-Za-z0-9_]", "_", ascii_name).lower() or "campo"
    if ascii_name[0].isdigit():
        ascii_name = "_" + ascii_name
    return ascii_name


def render_ui(nombre_base: str, fields: Iterable[FieldInfo]) -> str:
    fields = list(fields)
    form_name = f"Form_{_widget_name(nombre_base)}"
    rows = []
    for index, field in enumerate(fields):
        widget = _widget_name(field.name)
        label = escape(field.label)
        rows.append(
            f'''    <item row="{index}" column="0">
      <widget class="QLabel" name="label_{widget}">
       <property name="text"><string>{label}</string></property>
      </widget>
    </item>
    <item row="{index}" column="1">
      <widget class="QLineEdit" name="line_{widget}">
       <property name="placeholderText"><string>{label}</string></property>
      </widget>
    </item>'''
        )
    save_row = len(fields)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<ui version="4.0">
 <class>{form_name}</class>
 <widget class="QWidget" name="{form_name}">
  <property name="windowTitle"><string>Carga {escape(nombre_base.upper())}</string></property>
  <layout class="QGridLayout" name="gridLayout">
{chr(10).join(rows)}
    <item row="{save_row}" column="0" colspan="2">
      <widget class="QPushButton" name="pushButton_guardar_carga_{_widget_name(nombre_base)}">
       <property name="text"><string>Guardar</string></property>
      </widget>
    </item>
  </layout>
 </widget>
 <resources/>
 <connections/>
</ui>
'''


def _write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        try:
            if os.path.exists(temp_name):
                os.unlink(temp_name)
        except OSError:
            pass


def persist_artifacts(nombre_base: str, fields: list[FieldInfo]) -> None:
    """Escribe manifiesto y .ui con backup de la versión anterior."""
    runtime_ui_dir(create=True)
    ui_file = ui_path(nombre_base)
    manifest_file = manifest_path(nombre_base)
    for original in (ui_file, manifest_file):
        if original.is_file():
            backup = original.with_suffix(original.suffix + ".bak")
            if not backup.exists():
                shutil.copy2(original, backup)
    _write_text_atomic(ui_file, render_ui(nombre_base, fields))
    _write_text_atomic(
        manifest_file,
        json.dumps(_field_payload(nombre_base, fields), ensure_ascii=False, indent=2) + "\n",
    )


def ensure_manifest(nombre_base: str) -> list[FieldInfo]:
    fields = get_fields(nombre_base)
    if not manifest_path(nombre_base).is_file():
        persist_artifacts(nombre_base, fields)
    return fields


def _find_field(nombre_base: str, name: str) -> FieldInfo:
    for field in get_fields(nombre_base):
        if field.name == name:
            return field
    raise PlantillaSchemaError(f"No existe la columna editable: {name}")


def _rebuild_artifacts(nombre_base: str) -> list[FieldInfo]:
    fields = get_fields(nombre_base)
    persist_artifacts(nombre_base, fields)
    return fields


def rename_field(nombre_base: str, old_name: str, new_name: str, label: str | None = None) -> list[FieldInfo]:
    _quote_identifier(old_name)
    _quote_identifier(new_name)
    if old_name in SYSTEM_COLUMNS or new_name in SYSTEM_COLUMNS:
        raise PlantillaSchemaError("No se pueden renombrar campos internos de la tabla.")
    if old_name == new_name:
        raise PlantillaSchemaError("El nombre nuevo debe ser diferente.")
    db_path = database_path(nombre_base)
    if any(field.name == new_name for field in get_fields(nombre_base)):
        raise PlantillaSchemaError(f"Ya existe la columna '{new_name}'.")
    with get_conn(str(db_path)) as conn:
        conn.execute(
            f"ALTER TABLE {_quote_identifier(TABLE_NAME)} "
            f"RENAME COLUMN {_quote_identifier(old_name)} TO {_quote_identifier(new_name)}"
        )
        conn.commit()
    fields = get_fields(nombre_base)
    if label:
        fields = [
            FieldInfo(
                f.name if f.name != new_name else f.name,
                label if f.name == new_name else f.label,
                f.sql_type,
                f.notnull,
                f.default,
                f.primary_key,
                f.nonempty,
            )
            for f in fields
        ]
    return _persist_with_backup(nombre_base, fields)


def add_field(nombre_base: str, name: str, label: str | None = None) -> list[FieldInfo]:
    _quote_identifier(name)
    if name in SYSTEM_COLUMNS:
        raise PlantillaSchemaError("Ese nombre está reservado por el sistema.")
    if any(field.name == name for field in get_fields(nombre_base)):
        raise PlantillaSchemaError(f"Ya existe la columna '{name}'.")
    db_path = database_path(nombre_base)
    with get_conn(str(db_path)) as conn:
        conn.execute(
            f"ALTER TABLE {_quote_identifier(TABLE_NAME)} ADD COLUMN {_quote_identifier(name)} TEXT"
        )
        conn.commit()
    fields = get_fields(nombre_base)
    if label:
        fields = [
            FieldInfo(f.name, label if f.name == name else f.label, f.sql_type, f.notnull, f.default, f.primary_key, f.nonempty)
            for f in fields
        ]
    return _persist_with_backup(nombre_base, fields)


def field_nonempty_count(nombre_base: str, name: str) -> int:
    return _find_field(nombre_base, name).nonempty


def delete_field(nombre_base: str, name: str, *, allow_data_loss: bool = False) -> list[FieldInfo]:
    field = _find_field(nombre_base, name)
    if field.name in SYSTEM_COLUMNS:
        raise PlantillaSchemaError("No se pueden eliminar campos internos.")
    if field.nonempty and not allow_data_loss:
        raise DataLossConfirmationRequired(field.name, field.nonempty)
    db_path = database_path(nombre_base)
    with get_conn(str(db_path)) as conn:
        conn.execute(
            f"ALTER TABLE {_quote_identifier(TABLE_NAME)} DROP COLUMN {_quote_identifier(name)}"
        )
        conn.commit()
    return _persist_with_backup(nombre_base, get_fields(nombre_base))


def update_label(nombre_base: str, name: str, label: str) -> list[FieldInfo]:
    _find_field(nombre_base, name)
    label = str(label or "").strip()
    if not label:
        raise PlantillaSchemaError("La etiqueta visible no puede estar vacía.")
    fields = [
        FieldInfo(f.name, label if f.name == name else f.label, f.sql_type, f.notnull, f.default, f.primary_key, f.nonempty)
        for f in get_fields(nombre_base)
    ]
    return _persist_with_backup(nombre_base, fields)


def reorder_fields(nombre_base: str, ordered_names: Iterable[str]) -> list[FieldInfo]:
    """Reordena campos visibles en SQLite y en los artefactos de la plantilla.

    SQLite no ofrece ``ALTER TABLE ... MOVE COLUMN``. Para que también quede
    reflejado en conexiones que usan ``PRAGMA table_info`` o ``SELECT *``, se
    reconstruye la tabla conservando datos, tipos, claves, valores por defecto,
    índices y triggers. Las columnas internas permanecen en posiciones seguras:
    clave primaria primero y ``registro`` al final.
    """
    requested = [str(name).strip() for name in ordered_names]
    if len(requested) != len(set(requested)):
        raise PlantillaSchemaError("El orden contiene columnas repetidas.")

    fields = get_fields(nombre_base)
    current_names = [field.name for field in fields]
    if set(requested) != set(current_names) or len(requested) != len(current_names):
        raise PlantillaSchemaError(
            "El orden debe contener exactamente todas las columnas editables de la plantilla."
        )
    for name in requested:
        _quote_identifier(name)

    db_path = database_path(nombre_base)
    table_quote = _quote_identifier(TABLE_NAME)
    temp_name = "_Datcorr_database_reorder_tmp"
    temp_quote = _quote_identifier(temp_name)

    with get_conn(str(db_path)) as conn:
        rows = conn.execute(f"PRAGMA table_info({table_quote})").fetchall()
        by_name = {row[1]: row for row in rows}
        if set(by_name) < set(current_names):
            raise PlantillaSchemaError("El esquema cambió mientras se reordenaban las columnas.")
        pk_rows = [row for row in rows if row[5]]
        if len(pk_rows) > 1:
            raise PlantillaSchemaError(
                "No se puede reordenar una tabla con clave primaria compuesta sin perder restricciones."
            )

        temp_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (temp_name,),
        ).fetchone()
        if temp_exists:
            raise PlantillaSchemaError(
                f"Existe una tabla temporal pendiente ({temp_name}); revise la base antes de continuar."
            )

        table_sql_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
            (TABLE_NAME,),
        ).fetchone()
        table_sql = str(table_sql_row[0] or "") if table_sql_row else ""
        has_autoincrement = "AUTOINCREMENT" in table_sql.upper()
        auxiliary_sql = [
            row[0]
            for row in conn.execute(
                "SELECT sql FROM sqlite_master "
                "WHERE tbl_name=? AND type IN ('index', 'trigger') AND sql IS NOT NULL",
                (TABLE_NAME,),
            ).fetchall()
            if row[0]
        ]

        id_rows = [row for row in rows if row[1] in ID_COLUMNS]
        registro_rows = [row for row in rows if row[1].lower() == "registro"]
        other_system_rows = [
            row for row in rows
            if row[1] not in ID_COLUMNS and row[1].lower() != "registro"
            and row[1] not in current_names
        ]
        ordered_rows = id_rows + [by_name[name] for name in requested] + registro_rows + other_system_rows

        definitions = []
        for row in ordered_rows:
            _, name, sql_type, notnull, default, primary_key = row
            definition = [_quote_identifier(name), sql_type or "TEXT"]
            if primary_key:
                definition.append("PRIMARY KEY")
                if has_autoincrement and (sql_type or "").upper() == "INTEGER":
                    definition.append("AUTOINCREMENT")
            elif notnull:
                definition.append("NOT NULL")
            if default is not None:
                definition.extend(["DEFAULT", str(default)])
            definitions.append(" ".join(definition))

        column_list = ", ".join(_quote_identifier(row[1]) for row in ordered_rows)
        try:
            # get_conn activa foreign_keys; se desactiva sólo durante esta
            # reconstrucción y se restaura antes de cerrar la conexión.
            conn.commit()
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("BEGIN")
            conn.execute(f"CREATE TABLE {temp_quote} ({', '.join(definitions)})")
            conn.execute(
                f"INSERT INTO {temp_quote} ({column_list}) "
                f"SELECT {column_list} FROM {table_quote}"
            )
            conn.execute(f"DROP TABLE {table_quote}")
            conn.execute(f"ALTER TABLE {temp_quote} RENAME TO {_quote_identifier(TABLE_NAME)}")
            for sql in auxiliary_sql:
                conn.execute(sql)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.execute("PRAGMA foreign_keys = ON")

    return _persist_with_backup(nombre_base, get_fields(nombre_base))


def _persist_with_backup(nombre_base: str, fields: list[FieldInfo]) -> list[FieldInfo]:
    persist_artifacts(nombre_base, fields)
    return fields


def schema_snapshot(nombre_base: str) -> dict:
    fields = get_fields(nombre_base)
    return {
        "template": _normalize_base(nombre_base).upper(),
        "table": TABLE_NAME,
        "fields": [asdict(field) for field in fields],
        "manifest": str(manifest_path(nombre_base)),
        "ui": str(ui_path(nombre_base)),
    }
