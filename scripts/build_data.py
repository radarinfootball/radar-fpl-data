"""
Ambil data FPL dari API resmi dan tulis data.js untuk dashboard Radar FPL.

Output: window.FPL_DATA = {bootstrap, fixtures, currentGW, updatedAt, picks, dc, hist};
Struktur ini sama dengan yang dihasilkan fetch_fpl.ps1.

Pemakaian:
    python scripts/build_data.py [TEAM_ID]

TEAM_ID opsional. Kalau kosong, field picks diisi null.
Hanya memakai library standar Python (tanpa pip install).
"""

import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

BASE = "https://fantasy.premierleague.com/api"
HEADERS = {"User-Agent": "Mozilla/5.0 (radar-fpl-data)"}
OUT_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data.js")

# Ambang defensive contribution (DC) per posisi, sama dengan fetch_fpl.ps1.
# element_type: 1 = GK, 2 = DEF, 3 = MID, 4 = FWD. GK dilewati untuk DC.
DC_THRESHOLD = {2: 10, 3: 12, 4: 12}


def get_raw(path, retries=3):
    """Ambil JSON mentah sebagai teks UTF-8 (supaya nama pemain tidak rusak)."""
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


def build(team_id=""):
    print("Mengambil bootstrap dan fixtures...")
    boot_raw = get_raw("/bootstrap-static/")
    fix_raw = get_raw("/fixtures/")
    boot = json.loads(boot_raw)

    events = boot["events"]
    cur = next((e for e in events if e.get("is_current")), None)
    if cur is None:
        cur = next((e for e in events if not e.get("finished")), events[-1])

    # Squad = GW terakhir yang sudah selesai
    picks_raw = "null"
    if team_id:
        try:
            done = [e for e in events if e.get("finished")]
            evt = done[-1]["id"] if done else cur["id"]
            picks_raw = get_raw(f"/entry/{team_id}/event/{evt}/picks/")
            print(f"Squad Team ID {team_id} (GW{evt}) berhasil diambil.")
        except Exception as e:  # noqa: BLE001
            print(f"Gagal ambil squad, lanjut tanpa squad: {e}")

    dcs = {}
    hist = {}
    gagal = 0
    players = [el for el in boot["elements"] if int(el.get("minutes", 0)) > 0]
    print(f"Memproses riwayat {len(players)} pemain...")

    for n, el in enumerate(players, start=1):
        if n % 25 == 0:
            print(f"  {n} pemain diproses...")
        try:
            h = json.loads(get_raw(f"/element-summary/{el['id']}/"))
            history = h.get("history", [])
            # Semua GW (dari GW1), supaya kartu pemain bisa menampilkan riwayat lengkap
            last5 = history
            hist[str(el["id"])] = [
                [
                    int(m["round"]),
                    int(m["opponent_team"]),
                    int(bool(m["was_home"])),
                    int(m["minutes"]),
                    int(m["goals_scored"]),
                    int(m["assists"]),
                    float(m["expected_goals"]),
                    float(m["expected_assists"]),
                    int(m["goals_conceded"]),
                    float(m["expected_goals_conceded"]),
                    int(m["clean_sheets"]),
                    int(m["saves"]),
                    int(m["defensive_contribution"]),
                    int(m["total_points"]),
                    int(m.get("bonus", 0)),
                ]
                for m in last5
            ]

            et = int(el["element_type"])
            if et == 1:
                continue
            thr = DC_THRESHOLD[et]
            played = 0
            cnt = 0
            tot = 0
            for m in history:
                if int(m["minutes"]) > 0:
                    played += 1
                    dcm = int(m["defensive_contribution"])
                    tot += dcm
                    if dcm >= thr:
                        cnt += 1
            dcs[str(el["id"])] = [cnt, played, tot]
        except Exception as e:  # noqa: BLE001
            gagal += 1
            print(f"  Gagal ambil riwayat {el.get('web_name')}: {e}")
        time.sleep(0.15)  # jeda kecil supaya tidak membebani API

    print(f"DC: {len(dcs)} pemain terisi, {gagal} gagal. Riwayat: {len(hist)} pemain.")

    stamp = datetime.now(timezone.utc).isoformat()
    js = (
        'window.FPL_DATA={"bootstrap":' + boot_raw
        + ',"fixtures":' + fix_raw
        + ',"currentGW":' + str(int(cur["id"]))
        + ',"updatedAt":"' + stamp + '"'
        + ',"picks":' + picks_raw
        + ',"dc":' + json.dumps(dcs, ensure_ascii=False, separators=(",", ":"))
        + ',"hist":' + json.dumps(hist, ensure_ascii=False, separators=(",", ":"))
        + "};\n"
    )
    return js, cur, len(boot["elements"])


def main():
    team_id = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("FPL_TEAM_ID", "")
    js, cur, n_players = build(team_id)
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(js)
    print(f"OK: data.js dibuat (GW{cur['id']}, {n_players} pemain) -> {OUT_PATH}")


if __name__ == "__main__":
    main()
