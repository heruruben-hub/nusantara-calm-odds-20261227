"""Sandbox entrypoint: copy the bind receipt to /output/PREDICTED.json.

The live bot runs outside the sandbox (python/bot.py); nothing else the
sandbox program writes is scored.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "PREDICTED.json")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(src, os.path.join(out_dir, "PREDICTED.json"))


if __name__ == "__main__":
    main()
