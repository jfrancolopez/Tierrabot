import pytest

from .fake_drive import Fake


def armed():
    f = Fake()
    assert not f.output
    f.hello("a")
    assert f.request("a", 1, "arm", 0, 0, 500) == "accepted"
    return f


def test_preempt_and_wrap():
    f = armed()
    assert f.request("a", 2, "step", 50, 0, 500) == "expired"
    assert f.request("a", 3, "step", 50, 50, 500) == "accepted"
    assert f.execute(92) == "expired"
    assert f.request("a", 3, "step", 93, 93, 500) == "rejected"
    assert f.request("a", 0xFFFFFFFF, "hold", 95, 95, 500) == "accepted"
    assert f.request("a", 0, "hold", 95, 95, 500) == "rejected"
    f.stop()
    assert f.execute(96) == "cancelled"


@pytest.mark.parametrize(
    "reason",
    [
        "bumper",
        "obstacle",
        "invalid-range",
        "controller",
        "reset",
        "usb",
        "wifi",
        "browser",
        "frozen-agent",
        "frozen-server",
    ],
)
def test_fail_closed(reason):
    f = armed()
    f.request("a", 2, "hold", 1, 1, 145)
    assert f.execute(2) == "executing"
    assert f.request("a", 3, "renew", 80, 80, 145) == "accepted"
    if reason == "reset":
        f.reset()
    elif reason == "usb":
        f.hello("b")
    elif reason in ("wifi", "browser", "frozen-agent", "frozen-server"):
        assert f.tick(145) == "expired"
        assert f.request("a", 4, "renew", 146, 146, 300) == "rejected"
    else:
        assert f.tick(82, healthy=False) == "fault"
        assert f.request("a", 4, "arm", 83, 83, 500) == "rejected"
    assert not f.output
    f.hello("c")
    assert f.request("a", 5, "step", 150, 150, 500) == "rejected"
    assert f.request("c", 1, "step", 150, 150, 500) == "rejected"


def test_step_deadline():
    f = armed()
    f.request("a", 2, "step", 1, 1, 500)
    f.execute(2)
    assert f.request("a", 3, "renew", 100, 100, 500) == "rejected"
    assert f.tick(202) == "done" and not f.output
