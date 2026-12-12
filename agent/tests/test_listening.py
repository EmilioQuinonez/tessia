"""RF-06 y RF-08: cuándo escucha Tessia y la ventana de seguimiento de 6 s."""

import pytest

from tessia.listening import ListeningWindow


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def ringing() -> list[bool]:
    return [False]


@pytest.fixture
def window(clock: FakeClock, ringing: list[bool]) -> ListeningWindow:
    return ListeningWindow(window_s=6, clock=clock, alarm_ringing=lambda: ringing[0])


def test_starts_asleep(window: ListeningWindow):
    assert not window.is_listening()
    assert window.tick() is False


def test_wake_gives_six_seconds_to_start_talking(window: ListeningWindow, clock: FakeClock):
    window.wake()
    clock.t = 5.9
    assert window.tick() is False and window.is_listening()

    clock.t = 6.0
    assert window.tick() is True  # se durmió: aquí suena "deja de escuchar"
    assert not window.is_listening()
    assert window.tick() is False  # el sonido no se repite


def test_full_conversation_with_follow_up(window: ListeningWindow, clock: FakeClock):
    window.wake()
    clock.t = 1
    window.user_started_speaking()
    clock.t = 20  # una frase larga no la duerme
    assert window.tick() is False
    window.user_stopped_speaking()
    window.agent_thinking()
    clock.t = 40  # Tessia pensando y respondiendo tampoco
    assert window.tick() is False
    window.agent_listening()  # terminó de responder: empiezan los 6 s

    clock.t = 44  # pregunta de seguimiento dentro de la ventana, sin wake word (RF-08)
    assert window.is_listening()
    window.user_started_speaking()
    window.user_stopped_speaking()
    window.agent_thinking()
    window.agent_listening()

    clock.t = 49.9
    assert window.tick() is False
    clock.t = 50
    assert window.tick() is True


def test_discarded_phrase_still_closes_window(window: ListeningWindow, clock: FakeClock):
    """Si la frase se descarta (RF-04) y no hay respuesta, la ventana se cierra sola."""
    window.wake()
    window.user_started_speaking()
    clock.t = 2
    window.user_stopped_speaking()

    clock.t = 7.9
    assert window.tick() is False
    clock.t = 8
    assert window.tick() is True


def test_events_while_asleep_do_not_wake(window: ListeningWindow, clock: FakeClock):
    window.user_started_speaking()
    window.agent_thinking()
    window.agent_listening()

    assert not window.is_listening()


def test_listens_while_alarm_rings_without_wake_word(window: ListeningWindow, clock: FakeClock, ringing: list[bool]):
    """Mientras suena un aviso, "páralo" funciona sin decir el wake word."""
    ringing[0] = True
    assert window.is_listening()
    assert window.tick() is False

    clock.t = 30
    ringing[0] = False  # el aviso se calló: la ventana normal de 6 s
    assert window.tick() is False
    clock.t = 35.9
    assert window.tick() is False
    clock.t = 36
    assert window.tick() is True


def test_sleep_now(window: ListeningWindow):
    window.wake()
    window.sleep()

    assert not window.is_listening()
    assert window.tick() is False  # dormirse a la fuerza no suena "deja de escuchar"
