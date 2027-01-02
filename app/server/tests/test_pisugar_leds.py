import time
from itertools import islice
from pathlib import Path

import pytest
from conftest import FAKE_SERVICES, StartService, wait_until
from fakes.pisugar import create_fake_pisugar

from radium226.jean_loup.app.common.varlink import ServiceError, connect
from radium226.jean_loup.app.pisugar.leds import Leds, Signal, list_steps
from radium226.jean_loup.app.pisugar.pisugar3 import Register


@pytest.mark.parametrize(
    ("signal", "leds"),
    [
        (Signal.SEEN, [0b1111]),
        (Signal.DONE, [0b1111]),
        (Signal.STARTED, [0b0001, 0b0011, 0b0111, 0b1111]),
        (Signal.STOPPED, [0b1111, 0b0111, 0b0011, 0b0001]),
        (Signal.FAILED, [0b1111, 0] * 5),
    ],
)
def test_the_signals(signal: Signal, leds: list[int]) -> None:
    written: list[int] = []
    Leds(written.append).show(signal)
    time.sleep(sum(duration for _, duration in list_steps(signal)))
    wait_until(lambda: written[-1] == 0)
    # Each one is written several times
    changes = [value for index, value in enumerate(written) if index == 0 or value != written[index - 1]]
    assert changes == (leds if leds[-1] == 0 else [*leds, 0])


def test_powering_off_never_ends_by_itself() -> None:
    assert len(list(islice(list_steps(Signal.POWERING_OFF), 1000))) == 1000


def test_a_new_signal_replaces_the_previous_one() -> None:
    written: list[int] = []
    leds = Leds(written.append)
    leds.show(Signal.POWERING_OFF)
    wait_until(lambda: written)
    leds.show(Signal.SEEN)
    wait_until(lambda: 0b1111 in written and written[-1] == 0)
    count = len(written)
    time.sleep(0.5)
    assert len(written) == count


def test_it_stops_when_the_pisugar_does_not_respond() -> None:
    calls: list[int] = []

    def write(leds: int) -> None:
        calls.append(leds)
        raise ServiceError("PiSugar", "NotResponding", reason="broken")

    Leds(write).show(Signal.POWERING_OFF)
    time.sleep(0.5)
    assert len(calls) == 1


def test_the_service(tmp_path: Path, start_service: StartService) -> None:
    fake_pisugar = create_fake_pisugar(tmp_path)
    start_service("PiSugar", *FAKE_SERVICES["PiSugar"], tmp_path)
    with connect("PiSugar", timeout=10) as pisugar:
        pisugar.ShowSignal("done")
        wait_until(lambda: fake_pisugar.device.read(Register.LEDS) == 0b1111)
        wait_until(lambda: fake_pisugar.device.read(Register.LEDS) == 0)
