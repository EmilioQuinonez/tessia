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
    window.agent_busy()
    clock.t = 40  # Tessia pensando y respondiendo tampoco
    assert window.tick() is False
    window.agent_listening()  # terminó de responder: empiezan los 6 s

    clock.t = 44  # pregunta de seguimiento dentro de la ventana, sin wake word (RF-08)
    assert window.is_listening()
    window.user_started_speaking()
    window.user_stopped_speaking()
    window.agent_busy()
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
    window.agent_busy()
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


def test_long_reply_after_sent_sound_keeps_listening(window: ListeningWindow, clock: FakeClock):
    """El bug de la prueba manual: la ventana se acababa mientras Tessia respondía.

    LiveKit: pensando → hablando ("frase enviada") → escuchando → hablando (respuesta), sin volver a "pensando".
    """
    window.wake()
    window.user_started_speaking()
    window.user_stopped_speaking()
    window.agent_busy()  # pensando
    window.agent_busy()  # suena "frase enviada"
    clock.t = 0.2
    window.agent_listening()  # termina el sonido
    clock.t = 1.5
    window.agent_busy()  # empieza la respuesta, directo a "hablando"

    clock.t = 15  # respuesta larga: sigue despierta; solo el wake word la interrumpe (RF-03)
    assert window.tick() is False and window.awake and not window.is_listening()

    window.agent_listening()  # ahora sí terminó
    clock.t = 20.9
    assert window.tick() is False
    clock.t = 21
    assert window.tick() is True


def test_resumed_reply_after_false_interruption(window: ListeningWindow, clock: FakeClock):
    """Un ruido pausa a Tessia (escuchando) y luego reanuda (hablando): la ventana no debe vencer a media frase."""
    window.wake()
    window.agent_busy()  # respondiendo
    clock.t = 3
    window.agent_listening()  # pausa por falsa interrupción
    clock.t = 4
    window.agent_busy()  # reanuda

    clock.t = 12
    assert window.tick() is False


def reply_to_user(window: ListeningWindow) -> None:
    window.wake()
    window.user_started_speaking()
    window.user_stopped_speaking()
    window.agent_busy()  # pensando y luego respondiendo


def test_reply_blocks_audio_so_noise_does_not_interrupt(window: ListeningWindow):
    """RF-03: mientras responde al usuario, solo el detector del wake word oye el micrófono."""
    reply_to_user(window)

    assert window.protecting_reply
    assert not window.is_listening()
    assert window.awake  # sigue despierta: no es dormir


def test_audio_passes_again_after_the_reply(window: ListeningWindow):
    reply_to_user(window)
    window.agent_listening()

    assert window.is_listening()  # ventana de seguimiento sin wake word


def test_wake_word_during_reply_lets_audio_through(window: ListeningWindow):
    """Al interrumpir con el wake word, el audio pasa aunque LiveKit no haya avisado que Tessia se calló."""
    reply_to_user(window)

    window.wake()

    assert not window.protecting_reply
    assert window.is_listening()


def test_sounds_before_the_user_talks_do_not_block(window: ListeningWindow):
    """El sonido de despertar o la bienvenida no deben tragarse el «¿qué hora es?» dicho de corrido."""
    window.wake()
    window.agent_busy()

    assert window.is_listening()


def test_alarm_lets_audio_through_even_while_replying(window: ListeningWindow, ringing: list[bool]):
    """RF-15: «páralo» sin wake word mientras suena el aviso."""
    reply_to_user(window)
    ringing[0] = True

    assert window.is_listening()
