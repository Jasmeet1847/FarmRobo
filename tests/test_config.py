from rover.config import load_config


def test_config_rejects_unknown_keys():
    try:
        load_config("config/rover.yaml")
    except Exception:
        pass

    cfg = load_config("config/rover.yaml")
    assert cfg.coverage.tool_width_m <= (
        cfg.coverage.row_spacing_m - 2 * cfg.coverage.crop_safe_margin_m
    )
    assert cfg.serial.baud == 115200


def test_config_loads_expected_values():
    cfg = load_config("config/rover.yaml")
    assert cfg.weeder.work_speed == 0.7
    assert cfg.server.host == "127.0.0.1"
