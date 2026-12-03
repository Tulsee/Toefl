"""Run Bandwise from an extracted portable folder."""

import argparse
import os
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    if not os.environ.get("BANDWISE_WHISPER_MODEL_DIR"):
        # A speech model placed in models/ (scripts/get_speech_model.py) is used automatically.
        model = next(iter(sorted((root / "models").glob("faster-whisper-*/model.bin"))), None)
        if model:
            os.environ["BANDWISE_WHISPER_MODEL_DIR"] = str(model.parent)
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=args.port))

    def open_when_ready() -> None:
        for _ in range(150):
            if server.started:
                webbrowser.open(f"http://127.0.0.1:{args.port}")
                return
            if server.should_exit:
                return
            time.sleep(0.2)

    if not args.no_browser:
        threading.Thread(target=open_when_ready, daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
