# -*- coding: utf-8 -*-
"""Alias ASCII del wrapper de enseñanza superior.

La base externa se llama ``ENSENANZA_SUPERIOR_MINISTERIO`` (sin ñ), pero el
módulo histórico y el .ui se llaman ``ENSEÑANZA...``. Este alias permite que
``importlib.import_module('ui.plantilla_ENSENANZA_SUPERIOR_MINISTERIO')``
encuentre la plantilla corregida sin depender de archivos .py externos.
"""
from .plantilla_ENSEÑANZA_SUPERIOR_MINISTERIO import Plantilla

__all__ = ["Plantilla"]
