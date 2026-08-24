from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="VeriRAG interactive audit UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    uvicorn.run("verirag_app.app:app", host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
