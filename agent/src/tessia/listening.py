"""Cuándo escucha Tessia: dormida hasta el wake word y despierta durante la conversación (RF-06, RF-08).

Lógica pura, sin LiveKit; el reloj se inyecta para probar la ventana sin esperar.

Despierta, Tessia sigue escuchando mientras:
- el usuario habla, o Tessia piensa o responde (para poder interrumpirla);
- no han pasado `window_s` segundos desde lo último que pasó (wake word, fin de la frase del usuario
  o fin de la respuesta): es la ventana de seguimiento, para preguntar algo más sin repetir el wake word;
- suena un aviso de timer: así "páralo" funciona sin decir el wake word.

Mientras Tessia piensa o responde a algo que dijo el usuario, el audio **no** pasa a LiveKit: solo el wake word
la interrumpe (RF-03, ADR-20), para que un estornudo o una plática de fondo no corten la respuesta.
Los sonidos y saludos antes de que el usuario hable (sonido de despertar, bienvenida) sí dejan pasar el audio,
para no perder el «¿qué hora es?» que se dice de corrido con el wake word.
"""

from __future__ import annotations

import time
from collections.abc import Callable

FOLLOW_UP_WINDOW_S = 6.0


class ListeningWindow:
    def __init__(
        self,
        window_s: float = FOLLOW_UP_WINDOW_S,
        clock: Callable[[], float] = time.monotonic,
        alarm_ringing: Callable[[], bool] = lambda: False,
    ) -> None:
        self._window_s = window_s
        self._clock = clock
        self._alarm_ringing = alarm_ringing
        self._awake = False
        self._deadline: float | None = None
        self._user_speaking = False
        self._replying = False
        self._user_spoke = False
        self._was_ringing = False

    @property
    def awake(self) -> bool:
        return self._awake

    @property
    def protecting_reply(self) -> bool:
        """Tessia piensa o responde al usuario: solo el wake word la interrumpe (RF-03)."""
        return self._awake and self._replying and self._user_spoke

    @property
    def idle(self) -> bool:
        """Despierta y sin que nadie hable: ni el usuario ni Tessia."""
        return self._awake and not self._user_speaking and not self._replying

    def is_listening(self) -> bool:
        """¿Se deja pasar el audio a LiveKit? Si no, solo lo oye el detector del wake word (RF-03, RF-09)."""
        if self._alarm_ringing():
            return True  # «páralo» sin wake word (RF-15)
        return self._awake and not self.protecting_reply

    def _extend(self) -> None:
        self._deadline = self._clock() + self._window_s

    # --- Eventos ---------------------------------------------------------------------

    def wake(self) -> None:
        """Se oyó el wake word: hay `window_s` segundos para empezar a hablar.

        También al interrumpir una respuesta: el audio vuelve a pasar aunque LiveKit todavía no avise
        que Tessia dejó de hablar.
        """
        self._awake = True
        self._user_spoke = False
        self._extend()

    def sleep(self) -> None:
        """Vuelve a dormir sin esperar (p. ej., no hay internet)."""
        self._awake = False
        self._deadline = None
        self._user_speaking = False
        self._replying = False
        self._user_spoke = False

    def user_started_speaking(self) -> None:
        if self._awake:
            self._user_speaking = True
            self._user_spoke = True

    def user_stopped_speaking(self) -> None:
        self._user_speaking = False
        if self._awake:
            self._extend()  # si la frase no produce respuesta (p. ej., se descartó), la ventana sigue contando

    def agent_busy(self) -> None:
        """Tessia está pensando o hablando: la ventana no corre.

        Ojo: LiveKit puede pasar de "escuchando" a "hablando" sin pasar por "pensando" (después de un sonido
        corto como "frase enviada", o al reanudar tras una falsa interrupción). Por eso cuenta también "hablando".
        """
        if self._awake:
            self._replying = True

    def agent_listening(self) -> None:
        """Tessia terminó de hablar: empieza la ventana de seguimiento."""
        if self._replying:
            self._replying = False
            self._extend()

    # --- Revisión periódica -------------------------------------------------------------

    def tick(self) -> bool:
        """Se llama cada fracción de segundo. Regresa True si en este momento Tessia se durmió."""
        if self._alarm_ringing():
            self._was_ringing = True
            self._awake = True  # sin sonido de despertar: el aviso ya avisa
            return False
        if self._was_ringing:
            self._was_ringing = False
            self._extend()  # al callarse el aviso, la ventana normal

        busy = self._user_speaking or self._replying
        expired = self._deadline is None or self._clock() >= self._deadline
        if self._awake and not busy and expired:
            self.sleep()
            return True
        return False
