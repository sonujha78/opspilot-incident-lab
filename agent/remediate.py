#!/usr/bin/env python3
"""Offer allow-listed fixes for firing alerts. Nothing runs without a human yes."""
import json
import subprocess
from datetime import datetime, timezone

from investigate import COMPOSE, ROOT, alerts

# The code, not the model, decides what may run.
ACTIONS = {
    "QueueBacklog": ("run 3 workers", COMPOSE + ["up", "-d", "--no-deps", "--scale", "worker=3", "worker"]),
    "RedisUnreachable": ("start Redis", COMPOSE + ["start", "redis"]),
    "HighErrorRate": ("roll back to the previous color", ["./deploy/deploy.sh", "rollback"]),
}
AUDIT = ROOT / "agent" / "audit.log"


def audit(**entry):
    entry["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with AUDIT.open("a") as log:
        log.write(json.dumps(entry) + "\n")


def main():
    firing = [a["name"] for a in alerts() if a["state"] == "firing" and a["name"] in ACTIONS]
    if not firing:
        print("No firing alert with an allowed action.")
        return
    for name in firing:
        label, command = ACTIONS[name]
        print(f"\nAlert: {name}\nProposed action: {label}\nCommand: {' '.join(command)}")
        if input("Type yes to run it: ").strip() != "yes":
            audit(alert=name, action=label, decision="rejected")
            print("Skipped.")
            continue
        code = subprocess.run(command, cwd=ROOT).returncode
        audit(alert=name, action=label, decision="approved", exit_code=code)
        print("Done. Watch the alert to confirm it clears." if code == 0 else f"Action failed with code {code}")


if __name__ == "__main__":
    main()
