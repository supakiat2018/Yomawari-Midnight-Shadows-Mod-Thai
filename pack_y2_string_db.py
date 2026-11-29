#!/usr/bin/env python3
"""
pack_y2_string_db.py
Pack translated `TH_PUA` strings from `yomawari2_pc_thai.csv` back into
`mod_gamedata/StringListDataBase_en.dat` using Yomawari: Midnight Shadows'
exact 16-byte record binary layout `<IIII` (sid, slen, off_rel_to_4, flag),
including a byte-for-byte self-test on the original EN database and a full
round-trip verification on the output database.
"""

import csv
import os
import struct

ORIG_DAT = r"C:\Users\Administrator\Downloads\LuaTools Depots\Yomawari Midnight Shadows\gamedata\StringListDataBase_en.dat"
CSV_PATH = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\yomawari2_pc_thai.csv"
OUT_DAT = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\mod_gamedata\StringListDataBase_en.dat"


def read_dat_16(path: str):
    data = open(path, "rb").read()
    cnt = struct.unpack_from("<I", data, 0)[0]
    recs = []
    for i in range(cnt):
        sid, slen, off, flg = struct.unpack_from("<IIII", data, 4 + i * 16)
        if slen > 0:
            p = 4 + off
            end = data.find(b"\x00", p)
            raw = data[p:end] if end != -1 else data[p:]
            s = raw.decode("utf-8", errors="strict")
            assert len(s) == slen, f"SID {sid}: len={len(s)} != {slen}"
        else:
            s = ""
        recs.append((i, sid, slen, flg, s))
    return data, recs


def build_dat_16(recs) -> bytes:
    cnt = len(recs)
    pool = bytearray(b"\x00")
    cur_off = cnt * 16 + 1  # offset relative to byte 4
    table = bytearray()

    for idx, (sid, flg, text) in enumerate(recs):
        raw = text.encode("utf-8")
        slen = len(text)
        table += struct.pack("<IIII", sid, slen, cur_off, flg)
        term = b"\x00\x00" if idx < cnt - 1 else b"\x00"
        chunk = raw + term
        pool += chunk
        cur_off += len(chunk)

    return struct.pack("<I", cnt) + bytes(table) + bytes(pool)


def main():
    orig_bytes, orig_recs = read_dat_16(ORIG_DAT)

    # 1. Byte-for-byte format self-test against original EN StringListDataBase_en.dat
    en_rebuilt = build_dat_16([(sid, flg, s) for _, sid, _, flg, s in orig_recs])
    assert en_rebuilt == orig_bytes, (
        f"Format mismatch vs original EN! len {len(en_rebuilt)} vs {len(orig_bytes)}"
    )
    print(f"Byte-for-byte EN format self-test PASSED ({len(orig_bytes):,} bytes, {len(orig_recs)} slots)")

    # 2. Load CSV TH_PUA map
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    csv_map = {int(r["StringID"]): r["TH_PUA"] for r in rows}

    # 3. Replace translated slots while preserving all slots & empty fallbacks
    thai_recs = []
    replaced = 0
    for _, sid, _, flg, orig_s in orig_recs:
        if sid in csv_map and csv_map[sid]:
            thai_recs.append((sid, flg, csv_map[sid]))
            replaced += 1
        else:
            thai_recs.append((sid, flg, orig_s))

    os.makedirs(os.path.dirname(OUT_DAT), exist_ok=True)
    out_bytes = build_dat_16(thai_recs)
    with open(OUT_DAT, "wb") as f:
        f.write(out_bytes)

    # 4. Full round-trip verification on mod_gamedata/StringListDataBase_en.dat
    _, rt_recs = read_dat_16(OUT_DAT)
    assert len(rt_recs) == len(orig_recs)
    for (i1, sid1, _, flg1, _), (i2, sid2, slen2, flg2, s2), (_, expected_flg, expected_s) in zip(
        orig_recs, rt_recs, thai_recs
    ):
        assert i1 == i2 and sid1 == sid2 and flg1 == flg2 == expected_flg
        assert s2 == expected_s and len(s2) == slen2

    print(
        f"Packed & verified: {OUT_DAT}\n"
        f"  Size: {len(out_bytes):,} bytes (orig EN: {len(orig_bytes):,} B)\n"
        f"  Slots: {len(rt_recs)} total | {replaced} TH_PUA replaced | {len(orig_recs) - replaced} empty/whitespace slots kept"
    )


if __name__ == "__main__":
    main()
