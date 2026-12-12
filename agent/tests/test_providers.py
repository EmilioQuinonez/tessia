"""Los plugins de LiveKit deben registrarse al importar, en el hilo principal.

Si se importan dentro de una función, el agente truena al arrancar con
"Plugins must be registered on the main thread" (pasó en la primera prueba manual, 2026-12-12).
"""

from livekit.agents import Plugin

import tessia.providers  # noqa: F401  (el import es lo que se prueba)


def test_plugins_are_registered_when_importing_providers():
    registered = {type(p).__module__ for p in Plugin.registered_plugins}

    assert any("livekit.plugins.anthropic" in m for m in registered)
    assert any("livekit.plugins.elevenlabs" in m for m in registered)
