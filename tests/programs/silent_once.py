import json
import sys
from pathlib import Path

memory = Path(sys.argv[1])
if memory.exists():
    ready = {
        "type": "ready",
        "plugin": "example/silent-once",
        "version": "1.0.0",
        "protocol": 1,
    }
    print(json.dumps(ready), flush=True)
memory.touch()
sys.stdin.read()
