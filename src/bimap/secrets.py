"""Credential helpers — store/retrieve secrets via the OS keychain (keyring).

Usage
-----
Save a secret::

    from bimap.secrets import set_secret, get_secret
    set_secret("my-layer-id", "Authorization: Bearer abc123")

Retrieve it::

    auth = get_secret("my-layer-id")  # returns "" if not found

Secrets are stored under the ``bimap`` service name so they are isolated from
other applications.  The *key* is an arbitrary identifier (e.g. a LiveLayer or
DataSource UUID).

Falls back silently to in-memory storage when ``keyring`` is unavailable (e.g.
headless CI environment with no OS keychain).
"""

from __future__ import annotations

_SERVICE = "bimap"
_FALLBACK: dict[str, str] = {}


def set_secret(key: str, value: str) -> bool:
    """Persist *value* in the OS keychain under *key*.

    Returns True when the keychain holds it. If keyring is unavailable the value
    is kept only for the process lifetime and False is returned.
    """
    try:
        import keyring  # type: ignore[import]
        if value:
            keyring.set_password(_SERVICE, key, value)
        else:
            _delete_secret(key)
        return True
    except Exception:  # noqa: BLE001
        if value:
            _FALLBACK[key] = value
        else:
            _FALLBACK.pop(key, None)
        return False


def get_secret(key: str) -> str:
    """Return the secret stored under *key*, or ``""`` if not found."""
    try:
        import keyring  # type: ignore[import]
        value = keyring.get_password(_SERVICE, key)
        return value or ""
    except Exception:  # noqa: BLE001
        return _FALLBACK.get(key, "")


def _delete_secret(key: str) -> None:
    try:
        import keyring  # type: ignore[import]
        keyring.delete_password(_SERVICE, key)
    except Exception:  # noqa: BLE001
        _FALLBACK.pop(key, None)


# Connection fields of a data source that must never be written to a project file.
_SOURCE_SECRETS = {
    "connection_string": "datasource_{id}",
    "auth_token": "datasource_{id}_auth_token",
}


def connection_secret(source: object, field: str) -> str:
    """Value of a secret connection *field*: keychain first, then any plaintext
    left in the project by an older version."""
    plain = (getattr(source, "connection", {}) or {}).get(field, "")
    stored = get_secret(_SOURCE_SECRETS[field].format(id=getattr(source, "id", "")))
    return stored or plain


def move_connection_secrets(source: object) -> None:
    """Move the secret fields of *source*.connection into the keychain.

    Without a working keychain the value stays in the project, so it is not lost
    when the application restarts.
    """
    connection = getattr(source, "connection", {})
    for field, key in _SOURCE_SECRETS.items():
        value = connection.get(field, "") or ""
        if value and set_secret(key.format(id=getattr(source, "id", "")), value):
            connection.pop(field, None)
        elif not value:
            connection.pop(field, None)
