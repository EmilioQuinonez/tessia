"""Timers de Tessia (RF-11–RF-15, RN-06).

Lógica pura, sin LiveKit: el reloj se inyecta para probar vencimientos sin esperar (plan de calidad §2).
El agente revisa `pop_expired()` y `AlarmManager.due()` cada fracción de segundo y habla cuando toca.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from tessia.stt_filter import normalize

MAX_TIMERS = 10
MIN_DURATION_S = 1
MAX_DURATION_S = 24 * 60 * 60

# Aviso al terminar: se repite cada ALARM_REPEAT_S hasta ALARM_MAX_S o hasta que lo paren (RF-15)
ALARM_REPEAT_S = 10.0
ALARM_MAX_S = 60.0


class TimerError(ValueError):
    """Petición de timer inválida. El mensaje es para que el LLM se lo explique al usuario."""


class AmbiguousTimerError(TimerError):
    """Hay varios timers y no queda claro cuál; el mensaje los enumera."""


@dataclass(frozen=True)
class Timer:
    id: int
    name: str | None
    duration_s: int
    deadline: float

    @property
    def label(self) -> str:
        """Cómo se nombra al hablar: "el timer de la pasta" o "el timer de 10 minutos"."""
        if self.name:
            return f"el timer {_with_de(self.name)}"
        return f"el timer de {format_duration(self.duration_s)}"

    def matches(self, name: str) -> bool:
        """¿"pasta" se refiere a este timer ("la pasta")? Sin importar acentos ni mayúsculas."""
        wanted = normalize(_clean_name(name) or "")
        if not wanted or not self.name:
            return False
        own = normalize(self.name)
        return wanted == own or wanted in own or own in wanted


def _with_de(name: str) -> str:
    """ "de" + nombre, con la contracción del español: "el arroz" → "del arroz"."""
    if name.lower().startswith("el "):
        return "del " + name[3:]
    return "de " + name


def format_duration(seconds: float) -> str:
    """3725 → "1 hora, 2 minutos y 5 segundos". Redondea al segundo."""
    total = max(0, round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    parts = []
    if hours:
        parts.append(f"{hours} {'hora' if hours == 1 else 'horas'}")
    if minutes:
        parts.append(f"{minutes} {'minuto' if minutes == 1 else 'minutos'}")
    if secs or not parts:
        parts.append(f"{secs} {'segundo' if secs == 1 else 'segundos'}")
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " y " + parts[-1]


def _join_labels(timers: list[Timer]) -> str:
    labels = [t.label for t in timers]
    return labels[0] if len(labels) == 1 else ", ".join(labels[:-1]) + " y " + labels[-1]


def _clean_name(name: str | None) -> str | None:
    if name is None:
        return None
    cleaned = " ".join(name.split()).strip()
    # "timer de la pasta" → "la pasta"; el LLM a veces incluye la palabra
    for prefix in ("el timer de ", "timer de ", "el temporizador de ", "temporizador de "):
        if cleaned.lower().startswith(prefix):
            cleaned = cleaned[len(prefix) :]
    return cleaned or None


class TimerManager:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._timers: dict[int, Timer] = {}
        self._next_id = 1

    def create(self, duration_s: float, name: str | None = None) -> Timer:
        seconds = round(duration_s)
        name = _clean_name(name)
        if seconds < MIN_DURATION_S:
            raise TimerError("El timer debe durar al menos 1 segundo.")
        if seconds > MAX_DURATION_S:
            raise TimerError("Solo puedo poner timers de hasta 24 horas.")
        if len(self._timers) >= MAX_TIMERS:
            raise TimerError(f"Ya hay {MAX_TIMERS} timers, que es el máximo. Hay que cancelar alguno primero.")
        if name and any(t.name and normalize(t.name) == normalize(name) for t in self._timers.values()):
            raise TimerError(f"Ya hay un timer llamado «{name}». Puedo cancelarlo o ponerle otro nombre al nuevo.")

        timer = Timer(id=self._next_id, name=name, duration_s=seconds, deadline=self._clock() + seconds)
        self._timers[timer.id] = timer
        self._next_id += 1
        return timer

    def active(self) -> list[Timer]:
        """Timers activos, del que termina primero al último."""
        return sorted(self._timers.values(), key=lambda t: t.deadline)

    def remaining(self, timer: Timer) -> float:
        return max(0.0, timer.deadline - self._clock())

    def find(self, name: str) -> list[Timer]:
        """Busca por nombre sin importar acentos ni mayúsculas; "pasta" encuentra "la pasta"."""
        wanted = normalize(_clean_name(name) or "")
        if not wanted:
            return []
        exact = [t for t in self.active() if t.name and normalize(t.name) == wanted]
        if exact:
            return exact
        return [t for t in self.active() if t.matches(name)]

    def resolve(self, name: str | None) -> Timer:
        """Un solo timer, por nombre o porque solo hay uno. Si no queda claro, lanza un error que lo explica."""
        timers = self.active()
        if not timers:
            raise TimerError("No hay ningún timer activo.")
        if name:
            matches = self.find(name)
            if not matches:
                raise TimerError(f"No encontré un timer llamado «{name}». Los activos son: {_join_labels(timers)}.")
            if len(matches) > 1:
                raise AmbiguousTimerError(f"Hay varios timers que coinciden: {_join_labels(matches)}. ¿Cuál?")
            return matches[0]
        if len(timers) > 1:
            raise AmbiguousTimerError(f"Hay {len(timers)} timers: {_join_labels(timers)}. ¿Cuál?")
        return timers[0]

    def cancel(self, name: str | None = None, cancel_all: bool = False) -> list[Timer]:
        if cancel_all:
            cancelled = self.active()
            self._timers.clear()
            if not cancelled:
                raise TimerError("No hay ningún timer activo.")
            return cancelled
        timer = self.resolve(name)
        del self._timers[timer.id]
        return [timer]

    def pop_expired(self) -> list[Timer]:
        """Quita y regresa los timers que ya llegaron a cero."""
        now = self._clock()
        expired = [t for t in self.active() if t.deadline <= now]
        for timer in expired:
            del self._timers[timer.id]
        return expired


@dataclass
class Alarm:
    timers: list[Timer]
    started_at: float
    next_at: float
    times_announced: int = 0

    @property
    def message(self) -> str:
        """ "Se acabó el timer de la pasta." o, si terminaron juntos, "Se acabaron el timer de… y el timer de…"."""
        verb = "Se acabó" if len(self.timers) == 1 else "Se acabaron"
        return f"{verb} {_join_labels(self.timers)}."


class AlarmManager:
    """Avisos de timers terminados: suenan al momento y se repiten hasta 1 minuto o hasta que los paren."""

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        repeat_s: float = ALARM_REPEAT_S,
        max_s: float = ALARM_MAX_S,
    ) -> None:
        self._clock = clock
        self._repeat_s = repeat_s
        self._max_s = max_s
        self._alarms: list[Alarm] = []

    @property
    def ringing(self) -> bool:
        return bool(self._alarms)

    def ringing_timers(self) -> list[Timer]:
        """Timers ya terminados cuyo aviso sigue sonando."""
        return [timer for alarm in self._alarms for timer in alarm.timers]

    def describe_ringing(self) -> str:
        """ "el timer de la pasta" (o varios unidos con "y"); vacío si no suena nada."""
        timers = self.ringing_timers()
        return _join_labels(timers) if timers else ""

    def postpone(self) -> None:
        """La siguiente repetición de cada aviso suena dentro de `repeat_s` (p. ej., después del "por cierto")."""
        next_at = self._clock() + self._repeat_s
        for alarm in self._alarms:
            alarm.next_at = max(alarm.next_at, next_at)

    def start(self, timers: list[Timer]) -> Alarm | None:
        """Los timers que terminan juntos se avisan en un solo mensaje (CU-03, flujo 1b)."""
        if not timers:
            return None
        now = self._clock()
        alarm = Alarm(timers=list(timers), started_at=now, next_at=now)
        self._alarms.append(alarm)
        return alarm

    def due(self) -> list[Alarm]:
        """Avisos que toca decir ahora. Los que ya pasaron de `max_s` se retiran solos."""
        now = self._clock()
        self._alarms = [a for a in self._alarms if now - a.started_at < self._max_s]
        due = [a for a in self._alarms if a.next_at <= now]
        for alarm in due:
            alarm.times_announced += 1
            alarm.next_at = now + self._repeat_s
        return due

    def stop(self) -> list[Alarm]:
        """ "Tessia, ya": para todos los avisos."""
        stopped, self._alarms = self._alarms, []
        return stopped


def describe_timers(manager: TimerManager) -> str:
    """Texto para el LLM con el tiempo restante de cada timer (RF-13)."""
    timers = manager.active()
    if not timers:
        return "No hay ningún timer activo."
    # "a el timer…" → "al timer…"
    lines = [f"Al {t.label[3:]} le faltan {format_duration(manager.remaining(t))}." for t in timers]
    return " ".join(lines)
