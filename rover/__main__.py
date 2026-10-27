from __future__ import annotations

import argparse

import uvicorn

from rover.config import load_config
from rover.server import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="FieldRover prototype server")
    parser.add_argument("--config", default="config/rover.yaml", help="Path to YAML config")
    args = parser.parse_args()

    cfg = load_config(args.config)
    app = create_app(cfg)
    uvicorn.run(app, host=cfg.server.host, port=cfg.server.port)


if __name__ == "__main__":
    main()
