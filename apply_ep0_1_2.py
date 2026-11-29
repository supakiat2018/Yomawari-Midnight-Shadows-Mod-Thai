#!/usr/bin/env python3
"""
apply_ep0_1_2.py
Episode 0: Port exact (JP, EN) matches from Yomawari 1 CSV and preserve System_Code rows.
Episode 1 (Rows 1..161, System_UI_Controls) + Episode 2 (Rows 162..407, Item_Charm_Name):
Translate all new UI, disclaimer, control names, items, and collectibles into natural Thai,
convert TH_Standard -> TH_PUA via Mapping.json, and verify glyphs & tokens.
"""

import csv
import json
import re
import struct

Y1_CSV = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Night Alone\yomawari1_pc_thai.csv"
Y2_CSV = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\yomawari2_pc_thai.csv"
MAPPING_JSON = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\Mapping.json"
FONT_NMF = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\mod_gamedata\font.nmf"

COMBINING_MARKS = set(
    "\u0e31\u0e34\u0e35\u0e36\u0e37\u0e38\u0e39\u0e3a"
    "\u0e47\u0e48\u0e49\u0e4a\u0e4b\u0e4c\u0e4d\u0e4e"
)

# Translations keyed by int(StringID) for Episodes 1 & 2
EP1_2_TH = {
    # --- Episode 1: System_UI_Controls (new rows) ---
    10009: "Yomawari: Midnight Shadows",
    10014: "ต้องมีพื้นที่ว่างอย่างน้อย %d KB เพื่อบันทึกข้อมูล",
    10018: "X ยืนยัน",
    10023: "กรุณาลองเซฟใหม่อีกครั้ง",
    10029: "พื้นที่ว่างไม่เพียงพอ กรุณาเคลียร์พื้นที่ก่อน",
    10030: "เข้าไปข้างในไหม?",
    10031: "หยอดเหรียญ 10 เยนแล้วโทรออกไหม?",
    10032: "...ฝากข้อความเสียงไว้ที่โทรศัพท์บ้านแล้ว",
    10033: "ไปเมืองข้างเคียงไหม?",
    10034: "เข้าไปในห้องสมุด",
    10035: "ทางหน้าต่างไหม?",
    10036: "ออกไปข้างนอกไหม?",
    10037: "ลงไปในท่อระบายน้ำไหม?",
    10038: "เข้าไปในบ้านไหม?",
    10039: "กลับไปเมืองของฉันไหม?",
    10040: "ไม่มีข้อมูลเซฟ",
    10041: "กำลังสร้างข้อมูลเซฟใหม่",
    10042: "กำลังบันทึกเซฟอีกครั้ง",
    10043: "เข้าไปในตู้รถไฟเก่าไหม?",
    10049: "มีรูเล็กๆ อยู่ตรงนี้...",
    10050: "...ลองเข้าไปดูไหม?",
    10051: "ขอพักสักครู่ดีไหมนะ...",
    10100: "แต่ก่อนที่เราจะเริ่มเกม",
    10101: "เรามีเรื่องจะขอร้องคุณสักอย่าง",
    10102: "กรุณาปิดไฟในห้องให้หมด",
    10103: "แล้วจดจ่ออยู่กับหน้าจอนี้เท่านั้น",
    10104: "...พร้อมหรือยัง?",
    10105: "[ใช่] [ไม่]",
    10106: "[ใช่] [ไม่]",
    10107: "ต่อจากนี้ไป ขอความกรุณา",
    10108: "อย่าละสายตาไปจากหน้าจอนี้",
    10109: "...สัญญาได้ไหม?",
    10110: "ทางเราไม่ขอรับผิดชอบต่อสิ่งที่คุณจะได้พบเห็น",
    10111: "ขอขอบคุณสำหรับความเข้าใจ",
    19009: "LS",
    19010: "RS",
    19051: "○",
    19052: "×",
    19053: "△",
    19054: "□",
    19055: "L1",
    19056: "R1",
    19057: "L2",
    19058: "R2",
    19059: "L3",
    19060: "R3",
    19061: "OPTIONS",
    19062: "SHARE",
    19090: "ปุ่มทิศทาง",
    19091: "อนาล็อกซ้าย",
    19092: "อนาล็อกขวา",
    19093: "อนาล็อกขวา",
    19200: "ขึ้น",
    19201: "ซ้าย",
    19202: "ลง",
    19203: "ขวา",
    19204: "เปิดแผนที่",
    19205: "ตกลง",
    19206: "ยกเลิก",
    19207: "เปิดเมนู",
    19208: "บันทึกการตั้งค่า",
    19209: "คืนค่าเริ่มต้น",
    19210: "เลื่อนหน้าซ้าย",
    19211: "เลื่อนหน้าขวา",
    19212: "ข้อความถัดไป",
    19213: "ข้ามข้อความ",
    19214: "สำรวจ",
    19215: "เปิดช่องไอเทม",
    19216: "ใช้ไอเทม",
    19217: "เปิด/ปิดไฟฉาย",
    19218: "หันไฟฉายขึ้น",
    19219: "หันไฟฉายซ้าย",
    19220: "หันไฟฉายลง",
    19221: "หันไฟฉายขวา",
    19222: "เลื่อนไอเทมซ้าย",
    19223: "เลื่อนไอเทมขวา",
    19224: "วิ่ง",
    19225: "เดินข้าง (ล็อกทิศ)",
    19290: "เคลื่อนที่ / เลือก",
    19291: "ควบคุมไฟฉาย",
    19500: "ใช่      ไม่",
    19501: "คืนค่าการตั้งค่าปุ่มเป็นค่าเริ่มต้น",
    19503: "บันทึกการตั้งค่าที่เปลี่ยนแปลง",
    19505: "มีการตั้งค่าที่ยังไม่ได้บันทึก",
    19506: "ต้องการออกหรือไม่?",
    19601: "หน้าต่าง",
    19602: "เต็มหน้าจอ",
    19603: "เต็มหน้าจอ (ปรับขนาด)",

    # --- Episode 2: Item_Charm_Name (new rows) ---
    23007: "หิ่งห้อย",
    23008: "ถุงขยะ",
    23101: "กุญแจบ้าน",
    23102: "พวงกุญแจห้องสมุด",
    23103: "คีมขึ้นสนิม",
    23104: "รอยขีดเขียนสีฟ้า",
    23105: "รอยขีดเขียนสีดำ",
    23106: "สมุดโน้ตของใครบางคน",
    23107: "รอยขีดเขียนสีแดง",
    23108: "กุญแจห้องหนังสือ",
    23110: "แขนซ้ายหุ่นยนต์",
    23111: "หัวหุ่นยนต์",
    23112: "ขาขวาหุ่นยนต์",
    23113: "ขาซ้ายหุ่นยนต์",
    23114: "ลำตัวหุ่นยนต์",
    23115: "กุญแจท่อระบายน้ำ",
    23117: "กุญแจเก่าแก่",
    23118: "กรรไกรตัดสัมพันธ์",
    23119: "แขนขวาหุ่นยนต์",
    23120: "กุญแจสีแดง",
    23121: "ชั่วคราว",
    23140: "มือจับปริศนา",
    23141: "หินกลมสีแดง",
    23142: "รูปปั้นโคไมอินุสีฟ้า",
    23202: "สายจูงสีแดง",
    23211: "โน้ตเขียนหวัดๆ",
    23212: "แขนขวาตุ๊กตา",
    23213: "ลูกปัดหยกโบราณ",
    23214: "สมุดภาพบันทึกประจำวัน",
    23215: "ตราแห่งความกล้า",
    23221: "ลูกบอลดินปั้น",
    23222: "แหวนของเล่น",
    23223: "แสตมป์สีน้ำตาล",
    23224: "กังหันลมกระดาษ",
    23225: "บัวรดน้ำมีรู",
    23226: "เข็มกลัด",
    23227: "เปลือกหอยสีรุ้ง",
    23228: "สร้อยข้อมือมิตรภาพขาด",
    23229: "กระดิ่งลม",
    23230: "ไม้บรรทัดงอ",
    23231: "เห็ดพิศวง",
    23232: "ป้ายทะเบียนรถ",
    23233: "เบาะตดของเล่น",
    23234: "กระปุกออมสินหมู",
    23235: "นาฬิกาพก",
    23236: "ลูกบอลบุบ",
    23237: "เทียนเล่มเล็ก",
    23238: "แผ่นประคบร้อนใช้แล้ว",
    23239: "คราบจั๊กจั่น",
    23240: "เป็ดยาง",
    23241: "ผ้าพันคอสีแดงสด",
    23242: "การ์ตูนผู้หญิง",
    23243: "จานแตก",
    23244: "ลูกเหล็กปาจิงโกะ",
    23245: "ลูกโป่งแฟบ",
    23246: "ดักแด้ปริศนา",
    23247: "หมากโชงิ",
    23248: "ฮาร์โมนิกา",
    23249: "ห่วงปริศนาที่แยกออก",
    23250: "ตีนกระต่าย",
    23251: "กะโหลกคริสตัล",
    23252: "หนังสือทายปริศนา",
    23253: "ใบโคลเวอร์สี่แฉก",
    23254: "ลูกเต๋า",
    23255: "ลูกสน",
    23256: "ฟันปลอม",
    23257: "เบาะจักรยาน",
    23258: "รถของเล่น",
    23259: "หอยสังข์",
    23260: "แท่งแม่เหล็ก",
    23261: "วัตถุโปร่งใส",
    23262: "บันทึกข่าวลืออพาร์ตเมนต์",
    23263: "กรรไกรประดับ",
    23264: "หวีไม้ขึ้นรา",
    23265: "กรรไกรตัดด้าย",
    23266: "ชามข้าวบิ่น",
    23267: "โครงร่ม",
    23268: "กระเป๋านักเรียนเปียกน้ำ",
    23269: "กล่องเปล่า",
    23270: "หนังสือพิมพ์ท้องถิ่น",
    23271: "เทปคาสเซต",
    23272: "จิ๊กซอว์",
    23273: "จดหมายจากยุย",
    23275: "ใบประกาศฉีกขาด",
    23277: "ตุ๊กตาตัวเล็ก",
    23278: "ตุ๊กตาขาดรุ่งริ่ง",
    23279: "ของเล่นสุนัข",
    23280: "จดหมายถึงยุย",
    23281: "ริบบิ้นของยุย",
    23311: "หมวกฟาง",
    23312: "ก้อนขนขยับได้",
    23313: "ไหประหลาด",
    23314: "ชุดรูปปั้นโคไมอินุ",
    23315: "เครื่องเล่นเทป",
    23316: "หน้ากากขีดเขียน",
    23317: "ก้อนกรวดพิศวง",
    23318: "มัมมี่ปลา",
    23319: "เปลือกหอยวิญญาณ",
    23320: "เหรียญทองโบราณ",
    23321: "ตุ๊กตาไก่ตั้งโชว์",
    23322: "แผ่นไม้เก่า",
    23323: "ดอกไม้เหี่ยวเฉา",
    23324: "ดอกไม้สีแดง",
    23325: "มือถือพัง",
    23326: "ริบบิ้นสีฟ้า",
    23327: "เครื่องรางขาด",
    23328: "รวงข้าว",
    23329: "หนวดปลาดุก",
    23330: "เขี้ยวเล็ก",
    23331: "ผ้าเช็ดหน้าสีขาว",
    23332: "เครื่องรางตะขาบ",
    23333: "ดอกไม้ดอกเล็ก",
    23334: "ริบบิ้นสีแดง",
    23335: "ลูกสุนัขสีน้ำตาล",
    23341: "!!!",
    23342: "!!!",
    23343: "!!!",
    23344: "!!!",
    23345: "!!!",
    23346: "!!!",
    23347: "ปริศนาจิ๊กซอว์ 1",
    23348: "ปริศนาจิ๊กซอว์ 2",
    23349: "ปริศนาจิ๊กซอว์ 3",
    23350: "ปริศนาจิ๊กซอว์ 4",
    23351: "ปริศนาจิ๊กซอว์ 5",
    23352: "ปริศนาจิ๊กซอว์ 6",
    23353: "ปริศนาจิ๊กซอว์ 7",
    23354: "ปริศนาจิ๊กซอว์ 8",
    23355: "ปริศนาจิ๊กซอว์ 9",
    23356: "ปริศนาจิ๊กซอว์ 10",
    23362: "เศษกระดาษ 1",
    23363: "เศษกระดาษ 2",
    23364: "เศษกระดาษ 3",
    23365: "เศษกระดาษ 4",
    23366: "เศษกระดาษ 5",
    23367: "เศษกระดาษ 6",
    23368: "เศษกระดาษ 7",
    23369: "เศษกระดาษ 8",
    23370: "กองฟาง",
    23371: "ผ้าเช็ดหน้าสีขาว",
    23372: "ฟันกรามใหญ่",
    23380: "บันทึกของเด็ก 1",
    23381: "บันทึกของเด็ก 2",
    23382: "บันทึกของเด็ก 3",
    23383: "บันทึกของเด็ก 4",
    23384: "บันทึกของเด็ก 5",
    23385: "บันทึกของเด็ก 6",
    23386: "บันทึกของเด็ก 7",
    23387: "บันทึกของเด็ก 8",
    23502: "กุญแจบ้าน",
    23701: "เศษกระจก 1",
    23702: "เศษกระจก 2",
    23703: "เศษกระจก 3",
    23704: "เศษกระจก 4",
    23705: "เศษกระจก 5",
    23802: "สีเทียนกุด",
    23912: "ขวดประหลาด",
    23913: "กรับไม้",
}


def load_mapping(path: str):
    raw = json.load(open(path, encoding="utf-8-sig"))
    mp = {str(k): str(v) for k, v in raw.items() if k and v}
    return mp, max(len(k) for k in mp)


def to_pua(text: str, mapping: dict, max_len: int) -> str:
    if not text:
        return ""
    out = []
    i = 0
    n = len(text)
    while i < n:
        for length in range(min(max_len, n - i), 0, -1):
            sub = text[i : i + length]
            if sub in mapping:
                out.append(mapping[sub])
                i += length
                break
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def load_font_cps(nmf_path: str) -> set:
    data = open(nmf_path, "rb").read()
    cnt = struct.unpack_from("<H", data, 38)[0]
    return {struct.unpack_from("<I", data, 40 + i * 8 + 4)[0] for i in range(cnt)}


def main():
    mapping, max_len = load_mapping(MAPPING_JSON)
    font_cps = load_font_cps(FONT_NMF)

    y1_map = {}
    with open(Y1_CSV, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            th = r["TH_Standard"].strip()
            if th:
                y1_map[(r["JP"].strip(), r["EN"].strip())] = th

    with open(Y2_CSV, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys())

    ported = 0
    ep12_new = 0
    sys_keep = 0

    for idx, r in enumerate(rows, 1):
        sid = int(r["StringID"])
        cat = r["Category"]
        jp_k = r["JP"].strip()
        en_k = r["EN"].strip()

        if cat == "System_Code":
            r["TH_Standard"] = r["EN"]
            r["TH_PUA"] = r["EN"]
            r["Status"] = "SystemKeep"
            sys_keep += 1
        elif sid in EP1_2_TH:
            th = EP1_2_TH[sid]
            r["TH_Standard"] = th
            r["TH_PUA"] = to_pua(th, mapping, max_len)
            r["Status"] = "Translated"
            ep12_new += 1
        elif not r["TH_Standard"].strip() and (jp_k, en_k) in y1_map:
            th = y1_map[(jp_k, en_k)]
            r["TH_Standard"] = th
            r["TH_PUA"] = to_pua(th, mapping, max_len)
            r["Status"] = "Ported_Y1"
            ported += 1

    # Verify Episodes 1 & 2 completeness, PUA marks, glyphs, and tokens
    tok_re = re.compile(r"(\$[a-zA-Z0-9_]+|%[0-9.]*[dfsux])")
    ep1_2_missing = []
    unmapped_marks = []
    missing_glyphs = []
    tok_mismatch = []

    for idx, r in enumerate(rows, 1):
        th = r["TH_Standard"]
        pua = r["TH_PUA"]
        if idx <= 407 and not th.strip():
            ep1_2_missing.append((idx, r["StringID"], r["EN"]))
        if th:
            for c in pua:
                if c in COMBINING_MARKS:
                    unmapped_marks.append((idx, r["StringID"], th, c))
                if ord(c) >= 0x20 and ord(c) not in font_cps:
                    # note space 0x20 might be synthesized; check non-space glyphs
                    if c != " ":
                        missing_glyphs.append((idx, r["StringID"], c, hex(ord(c))))
            t_en = tok_re.findall(r["EN"])
            t_th = tok_re.findall(th)
            if t_en != t_th:
                tok_mismatch.append((idx, r["StringID"], t_en, t_th))

    assert not ep1_2_missing, f"Missing Ep1-2 rows: {ep1_2_missing[:5]}"
    assert not unmapped_marks, f"Unmapped combining marks: {unmapped_marks[:5]}"
    assert not missing_glyphs, f"Missing glyphs in font.nmf: {missing_glyphs[:10]}"
    assert not tok_mismatch, f"Token mismatch: {tok_mismatch[:5]}"

    with open(Y2_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    ep1_done = sum(1 for r in rows[:161] if r["TH_Standard"].strip())
    ep2_done = sum(1 for r in rows[161:407] if r["TH_Standard"].strip())
    total_done = sum(1 for r in rows if r["TH_Standard"].strip())
    print(f"Updated CSV: {Y2_CSV}")
    print(f"  Ported from Y1: {ported} | Ep1-2 newly translated: {ep12_new} | SystemKeep: {sys_keep}")
    print(f"  Ep1 (1-161): {ep1_done}/161 | Ep2 (162-407): {ep2_done}/246")
    print(f"  Overall progress: {total_done}/{len(rows)} rows ({total_done * 100 / len(rows):.1f}%)")
    print("  Checks: 0 missing Ep1-2 | 0 unmapped marks | 0 missing glyphs | 0 token mismatches")


if __name__ == "__main__":
    main()
