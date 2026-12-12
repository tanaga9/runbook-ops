"""Output relay for the workspace shell."""

import os
from pathlib import Path
import signal
import sys


OUTPUT_LIMIT = 64 * 1024


def capture(path):
    """Mirror combined output to the pane. Keep a bounded prefix for the caller."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    saved = bytearray()
    while chunk := os.read(0, 16384):
        sys.stdout.buffer.write(chunk)
        sys.stdout.buffer.flush()
        if len(saved) <= OUTPUT_LIMIT:
            saved.extend(chunk[:OUTPUT_LIMIT + 1 - len(saved)])
    with path.open('xb') as stream:
        stream.write(saved)


if __name__ == "__main__":
    capture(Path(sys.argv[1]))
