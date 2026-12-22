from rover.config import load_config
from rover.weeder import WeederController, WeederInputs, WeederState


CFG = load_config("config/rover.yaml")


def test_weeder_lowers_on_straight_drive():
    controller = WeederController(CFG.weeder)
    cmd = controller.update(
        WeederInputs(
            forward=0.5,
            angular=0.0,
            tool_current_ma=0.0,
            limit_up=False,
            limit_down=False,
            estop=False,
            inhibit=False,
            armed=True,
        ),
        0.1,
    )
    assert cmd.state.value in {"LOWERING", "WORKING"}
    assert cmd.lift in {-1, 0}


def test_weeder_lifts_on_turn_or_stop():
    controller = WeederController(CFG.weeder)
    cmd = controller.update(
        WeederInputs(
            forward=0.5,
            angular=0.8,
            tool_current_ma=0.0,
            limit_up=False,
            limit_down=False,
            estop=False,
            inhibit=False,
            armed=True,
        ),
        0.1,
    )
    assert cmd.lift == 1
    assert cmd.rotate <= 0.28


def test_weeder_jam_and_fault_latch():
    controller = WeederController(CFG.weeder)
    controller.state = WeederState.WORKING
    for _ in range(12):
        cmd = controller.update(
            WeederInputs(
                forward=0.5,
                angular=0.0,
                tool_current_ma=10000,
                limit_up=False,
                limit_down=False,
                estop=False,
                inhibit=False,
                armed=True,
            ),
            0.1,
        )
    assert cmd.state.value == "CLEARING_JAM"
    assert cmd.rotate < 0

    controller = WeederController(CFG.weeder)
    controller.state = WeederState.CLEARING_JAM
    controller.retry_count = controller.cfg.jam_retry_limit
    controller.reverse_timer = 0.1
    cmd = controller.update(
        WeederInputs(
            forward=0.5,
            angular=0.0,
            tool_current_ma=10000,
            limit_up=False,
            limit_down=False,
            estop=False,
            inhibit=False,
            armed=True,
        ),
        0.2,
    )
    assert cmd.state.value == "FAULT"


def test_weeder_stays_off_until_explicitly_armed():
    controller = WeederController(CFG.weeder)
    cmd = controller.update(
        WeederInputs(
            forward=0.5,
            angular=0.0,
            tool_current_ma=0.0,
            limit_up=False,
            limit_down=False,
            estop=False,
            inhibit=False,
        ),
        0.1,
    )
    assert cmd.state is WeederState.STOWED
    assert cmd.rotate == 0.0
    assert cmd.lift == 0


def test_weeder_rotary_stays_off_while_raising():
    controller = WeederController(CFG.weeder)
    cmd = controller.update(
        WeederInputs(
            forward=0.0,
            angular=0.0,
            tool_current_ma=0.0,
            limit_up=False,
            limit_down=False,
            estop=False,
            inhibit=False,
            armed=True,
        ),
        0.1,
    )
    assert cmd.lift == 1
    assert cmd.rotate == 0.0


def test_weeder_does_not_reverse_during_a_turn_while_clearing_jam():
    controller = WeederController(CFG.weeder)
    controller.state = WeederState.CLEARING_JAM
    controller.reverse_timer = 0.5
    cmd = controller.update(
        WeederInputs(
            forward=0.5,
            angular=0.8,
            tool_current_ma=10000,
            limit_up=False,
            limit_down=False,
            estop=False,
            inhibit=False,
            armed=True,
        ),
        0.1,
    )
    assert cmd.rotate == 0.0
    assert cmd.lift == 1
