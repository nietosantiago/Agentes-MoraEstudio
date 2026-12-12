"""Integración directa con ARCA (ex AFIP): WSAA para autenticar y WSFEv1 para Factura C.

Solo homologación (ver specs/003-facturacion-electronica). El certificado y la clave privada se leen
de rutas locales (MORA_ARCA_CERT / MORA_ARCA_KEY); nunca se copian, se loguean ni se versionan.
"""
from .proveedor import ArcaFacturacion, ConfigArca

__all__ = ["ArcaFacturacion", "ConfigArca"]
