import json
import os
import time
import uuid


class Trace:
    """One JSON-lines file per run: inputs, tool calls and results, hints, state updates."""
    def __init__(self, folder="traces"):
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}.jsonl")
        self.events = []

    def add(self, event, **data):
        row = {"t": round(time.time(), 3), "event": event, **data}
        self.events.append(row)
        with open(self.path, "a") as f:
            f.write(json.dumps(row, default=str) + "\n")
