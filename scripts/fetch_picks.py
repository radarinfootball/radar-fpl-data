"""
Ambil squad (picks) satu Team ID dan simpan ke picks/<TEAM_ID>.json.

Pemakaian:
    python scripts/fetch_picks.py TEAM_ID

Dipanggil dari workflow "Update data FPL" saat Team ID diisi di run manual.
Hanya memakai library standar Python.
"""

import json
import os
import re
import sys
import time
import urllib.request

BASE = "https://fantasy.premierleague.com/api"
HEADERS = {"User-Agent": "Mozilla/5.0 (radar-fpl-data)"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_raw(path, retries=3):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(BASE + path, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise last_err


def main():
    if len(sys.argv) < 2 or not re.fullmatch(r"\d+", sys.argv[1]):
        sys.exit("Team ID harus angka.")
    team_id = sys.argv[1]

    # GW terakhir yang sudah selesai = squad yang dipakai (sama dengan app).
    events = json.loads(get_raw("/bootstrap-static/"))["events"]
    done = [e["id"] for e in events if e.get("finished")]
    evt = max(done) if done else 1

    raw = get_raw(f"/entry/{team_id}/event/{evt}/picks/")
    j = json.loads(raw)
    picks = j.get("picks") or []
    if len(picks) != 15:
        sys.exit(f"Squad tidak valid untuk ID {team_id} (jumlah pemain: {len(picks)}).")

    out_dir = os.path.join(ROOT, "picks")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{team_id}.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(raw)
    print(f"OK: squad ID {team_id} (GW{evt}) -> picks/{team_id}.json")


if __name__ == "__main__":
    main()
