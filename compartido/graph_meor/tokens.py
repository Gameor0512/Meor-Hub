"""Tokens de Microsoft Entra ID.

Flujo en la web (Vercel):
1. La página inicia sesión con MSAL.js y pide el permiso api://<client-id>/access_as_user.
2. Envía ese token a la función del servidor en el encabezado Authorization.
3. El servidor lo valida (firma, emisor, audiencia) y lo cambia por uno de Graph con el flujo On-Behalf-Of.
   Así Graph solo ve lo que la persona ya puede ver (permisos delegados).
Los avisos de Power Meor usan un token de la aplicación (sin persona), limitado en Exchange a un solo buzón.

msal y PyJWT se importan solo al usarse: las pruebas con el simulador no los necesitan.
"""
from __future__ import annotations

from .cliente import ErrorGraph
from .config import ALCANCE_GRAPH, ConfigGraph


class TokenFijo:
    """Para pruebas y para el simulador."""

    def __init__(self, valor: str = "token-simulado"):
        self.valor = valor

    def token(self) -> str:
        return self.valor


def _aplicacion(config: ConfigGraph):
    import msal  # noqa: PLC0415

    return msal.ConfidentialClientApplication(config.client_id, authority=config.autoridad,
                                              client_credential=config.client_secret)


class TokenEnNombreDe:
    """On-Behalf-Of: cambia el token de la persona por uno de Graph con sus permisos delegados."""

    def __init__(self, config: ConfigGraph, token_persona: str):
        self.config, self.token_persona, self._app = config, token_persona, None

    def token(self) -> str:
        self._app = self._app or _aplicacion(self.config)
        r = self._app.acquire_token_on_behalf_of(self.token_persona, scopes=ALCANCE_GRAPH)
        if "access_token" not in r:
            if r.get("error") in ("invalid_grant", "interaction_required"):
                raise ErrorGraph("La sesión de Microsoft venció o falta autorizar. Vuelve a iniciar sesión.", 401,
                                 r.get("error", ""))
            raise ErrorGraph("No se pudo obtener el permiso de Microsoft.", 401, r.get("error", ""))
        return r["access_token"]


class TokenAplicacion:
    """Token de la propia aplicación (sin persona). Solo para enviar avisos desde el buzón autorizado."""

    def __init__(self, config: ConfigGraph):
        self.config, self._app = config, None

    def token(self) -> str:
        self._app = self._app or _aplicacion(self.config)
        r = self._app.acquire_token_for_client(scopes=ALCANCE_GRAPH)
        if "access_token" not in r:
            raise ErrorGraph("No se pudo obtener el permiso de la aplicación.", 401, r.get("error", ""))
        return r["access_token"]


def validar_token_persona(config: ConfigGraph, token: str) -> dict:
    """Valida el token que manda la página (firma con las llaves del tenant, emisor, audiencia y vigencia)."""
    import jwt  # noqa: PLC0415

    llaves = jwt.PyJWKClient(f"{config.autoridad}/discovery/v2.0/keys")
    try:
        llave = llaves.get_signing_key_from_jwt(token)
        return jwt.decode(token, llave.key, algorithms=["RS256"], audience=[config.audiencia_api, config.client_id],
                          issuer=f"{config.autoridad}/v2.0")
    except jwt.PyJWTError as error:
        raise ErrorGraph("La sesión no es válida. Vuelve a iniciar sesión.", 401, type(error).__name__) from None
