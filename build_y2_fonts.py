#!/usr/bin/env python3
"""
build_y2_fonts.py
Build left-aligned Thai + PUA `font.nmf`/`font.tga` (from Lora-Medium.ttf, 56x56)
for Yomawari: Midnight Shadows with LOCKED consonant baseline (2-story marks
compact cleanly above consonant without dropping the consonant downward), reuse the
exact unified Lora-Medium font as `tegaki.nmf`/`tegaki.tga`, and export
proportional advance widths to `mod_gamedata/thai_widths.json`.
"""

import json
import os
import shutil
import struct
from PIL import Image, ImageDraw, ImageFont

ORIG_DATA = r"C:\Users\Administrator\Downloads\LuaTools Depots\Yomawari Midnight Shadows\gamedata"
MOD_DATA = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\mod_gamedata"
LORA_TTF = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\fonts\Lora-Medium.ttf"
MAPPING_JSON = r"C:\Users\Administrator\Downloads\Compressed\Yomawari Midnight Shadows\Mapping.json"


def load_nmf(path: str):
    data = open(path, "rb").read()
    hdr = data[:32]
    b0, cw, ch, b3, cols, cnt = struct.unpack_from("<BBBBHH", data, 32)
    entries = []
    for i in range(cnt):
        x, y, cp = struct.unpack_from("<HHI", data, 40 + i * 8)
        entries.append((x, y, cp))
    tail = data[40 + cnt * 8 :]
    return hdr, (b0, cw, ch, b3, cols, cnt), entries, tail


def save_nmf(path: str, cw: int, ch: int, cols: int, b0: int, b3: int, entries, tail: bytes):
    sorted_entries = sorted(entries, key=lambda e: e[2])
    cnt = len(sorted_entries)
    payload_size = 8 + cnt * 8
    header = b"nismultifontfrm\x00" + struct.pack("<IIII", 0, payload_size, payload_size, 0)
    subhdr = struct.pack("<BBBBHH", b0, cw, ch, b3, cols, cnt)
    body = bytearray()
    for x, y, cp in sorted_entries:
        body += struct.pack("<HHI", x, y, cp)
    with open(path, "wb") as f:
        f.write(header + subhdr + bytes(body) + tail)


def load_tga_indexed(path: str):
    raw = open(path, "rb").read()
    hdr = struct.unpack("<BBBHHBHHHHBB", raw[:18])
    id_len, cmap_type, img_type, cm_start, cm_len, cm_bpp, x0, y0, w, h, bpp, desc = hdr
    assert cmap_type == 1 and img_type == 1 and bpp == 8 and cm_bpp == 32 and cm_len == 256
    pal_off = 18 + id_len
    pal_bytes = raw[pal_off : pal_off + 256 * 4]
    pal = [struct.unpack_from("<4B", pal_bytes, i * 4) for i in range(256)]
    pix_off = pal_off + 256 * 4
    pix = raw[pix_off : pix_off + w * h]
    assert len(pix) == w * h
    rows = [bytearray(pix[r * w : (r + 1) * w]) for r in range(h)]
    if (desc & 0x20) == 0:
        rows.reverse()
    return pal, pal_bytes, w, h, rows


def save_tga_indexed(path: str, pal_bytes: bytes, w: int, h: int, top_down_rows):
    hdr = struct.pack("<BBBHHBHHHHBB", 0, 1, 1, 0, 256, 32, 0, 0, w, h, 8, 0)
    with open(path, "wb") as f:
        f.write(hdr)
        f.write(pal_bytes)
        for r in range(h - 1, -1, -1):
            f.write(top_down_rows[r])


def build_alpha_lut(pal, min_idx: int):
    lut = bytearray(256)
    for a in range(256):
        best_i = min_idx
        best_d = 999
        for i in range(min_idx, 256):
            d = abs(pal[i][3] - a)
            if d < best_d:
                best_d = d
                best_i = i
        lut[a] = best_i
    return bytes(lut)


def compact_vertical_strip(strip: Image.Image, max_h: int) -> Image.Image:
    """Fit a vertical mark strip into <= max_h rows while preserving crisp marks."""
    sw, sh = strip.size
    if sh <= max_h or sw == 0 or sh == 0:
        return strip

    px = strip.load()
    row_has_ink = [any(px[x, y] > 8 for x in range(sw)) for y in range(sh)]

    kept_rows = []
    blank_run = 0
    first_ink = next((i for i, v in enumerate(row_has_ink) if v), 0)
    for y in range(first_ink, sh):
        if row_has_ink[y]:
            kept_rows.append(y)
            blank_run = 0
        else:
            blank_run += 1
            if blank_run <= 1:
                kept_rows.append(y)

    squeezed = Image.new("L", (sw, max(1, len(kept_rows))), 0)
    for new_y, old_y in enumerate(kept_rows):
        squeezed.paste(strip.crop((0, old_y, sw, old_y + 1)), (0, new_y))

    if squeezed.height > max_h:
        squeezed = squeezed.resize((sw, max(1, max_h)), Image.Resampling.LANCZOS)
    return squeezed


def render_glyph_cell_locked(
    cp: int,
    pil_font: ImageFont.FreeTypeFont,
    cw: int,
    ch: int,
    base_y: int,
    alpha_lut: bytes,
    inv_map: dict,
    gap_sub: float = 3.0,
):
    """
    Render Thai/PUA glyph left-aligned at x=2 with LOCKED consonant baseline `base_y`.
    Upper marks exceeding cell top (y < 1) are compacted into [1 .. cons_cell_top]
    so the consonant body never drops downward off the baseline.
    """
    canvas_sz = 192
    tmp_x = 96
    tmp_base = 132
    im = Image.new("L", (canvas_sz, canvas_sz), 0)
    draw = ImageDraw.Draw(im)
    draw.text((tmp_x, tmp_base), chr(cp), font=pil_font, fill=255, anchor="ls")
    bb = im.getbbox()
    cell = Image.new("L", (cw, ch), 0)
    gw = 0

    if bb is not None:
        x0, y0, x1, y1 = bb
        gw = x1 - x0
        max_w = cw - 4

        h_scale = min(1.0, max_w / max(gw, 1))
        if h_scale < 1.0:
            new_gw = max(1, int(round(gw * h_scale)))
            crop_all = im.crop(bb).resize((new_gw, y1 - y0), Image.Resampling.LANCZOS)
            im = Image.new("L", (canvas_sz, canvas_sz), 0)
            im.paste(crop_all, (x0, y0))
            x1 = x0 + new_gw
            gw = new_gw

        cy0 = base_y + (y0 - tmp_base)
        cy1 = base_y + (y1 - tmp_base)

        cons_top_y = y0
        if cp in inv_map:
            cluster = inv_map[cp]
            base_im = Image.new("L", (canvas_sz, canvas_sz), 0)
            ImageDraw.Draw(base_im).text((tmp_x, tmp_base), cluster[0], font=pil_font, fill=255, anchor="ls")
            cbb = base_im.getbbox()
            if cbb is not None:
                cons_top_y = max(y0, min(cbb[1], y1))

        body_start_y = cons_top_y
        body_end_y = min(y1, tmp_base + 1)

        if cy0 >= 1 and cy1 <= ch - 1:
            cell.paste(im.crop((x0, y0, x1, y1)), (2, cy0))
        else:
            if body_end_y > body_start_y:
                body_cell_y = base_y + (body_start_y - tmp_base)
                cell.paste(im.crop((x0, body_start_y, x1, body_end_y)), (2, body_cell_y))

            if body_start_y > y0:
                body_cell_top = max(1, base_y + (body_start_y - tmp_base))
                avail_top = max(1, body_cell_top - 1)
                upper_strip = im.crop((x0, y0, x1, body_start_y))
                fitted_top = compact_vertical_strip(upper_strip, avail_top)
                paste_top_y = max(1, body_cell_top - fitted_top.height)
                existing = cell.crop((2, paste_top_y, 2 + fitted_top.width, paste_top_y + fitted_top.height))
                merged = Image.composite(fitted_top, existing, fitted_top)
                cell.paste(merged, (2, paste_top_y))

            if y1 > tmp_base + 1:
                low_cell_start = base_y + 1
                avail_low = max(1, (ch - 1) - low_cell_start)
                low_strip = im.crop((x0, tmp_base + 1, x1, y1))
                fitted_low = compact_vertical_strip(low_strip, avail_low)
                cell.paste(fitted_low, (2, low_cell_start))

    logical_w = max(2, int(round(gw / 2.0 - gap_sub)))
    raw = cell.tobytes().translate(alpha_lut)
    return [raw[r * cw : (r + 1) * cw] for r in range(ch)], (bb is not None), logical_w


def get_thai_and_pua_cps(mapping_path: str):
    mapping = json.load(open(mapping_path, encoding="utf-8-sig"))
    base_cps = list(range(0x0E01, 0x0E3B)) + list(range(0x0E3F, 0x0E5C))
    pua_cps = sorted({ord(v) for v in mapping.values()})
    inv_map = {ord(v): k for k, v in mapping.items()}
    return sorted(set(base_cps) | set(pua_cps)), inv_map


def build_unified_lora_fonts(thai_cps, inv_map):
    print("--- Building unified Lora-Medium font (Yomawari 2 `font` + `tegaki`, locked baseline) ---")
    _, (b0, cw, ch, b3, cols, cnt), entries, tail = load_nmf(os.path.join(ORIG_DATA, "font.nmf"))
    pal, pal_bytes, w, h, rows = load_tga_indexed(os.path.join(ORIG_DATA, "font.tga"))
    bg_idx = 24
    alpha_lut = build_alpha_lut(pal, bg_idx)

    keep_entries = []
    free_cells = []
    for x, y, cp in entries:
        if 0x4E00 <= cp <= 0x9FFF:
            free_cells.append((x, y))
        else:
            keep_entries.append((x, y, cp))

    font_size = 40
    base_y = 44
    pil_font = ImageFont.truetype(LORA_TTF, font_size)

    widths = {}
    new_entries = list(keep_entries)
    for i, (cx, cy) in enumerate(free_cells):
        if i < len(thai_cps):
            cp = thai_cps[i]
            cell_rows, ok, lw = render_glyph_cell_locked(
                cp, pil_font, cw, ch, base_y, alpha_lut, inv_map, gap_sub=3.0
            )
            assert ok, f"Empty render U+{cp:04X}"
            for r in range(ch):
                rows[cy + r][cx : cx + cw] = cell_rows[r]
            new_entries.append((cx, cy, cp))
            widths[cp] = lw
        else:
            blank = bytes([bg_idx]) * cw
            for r in range(ch):
                rows[cy + r][cx : cx + cw] = blank

    font_nmf = os.path.join(MOD_DATA, "font.nmf")
    font_tga = os.path.join(MOD_DATA, "font.tga")
    tegaki_nmf = os.path.join(MOD_DATA, "tegaki.nmf")
    tegaki_tga = os.path.join(MOD_DATA, "tegaki.tga")

    save_nmf(font_nmf, cw, ch, cols, b0, b3, new_entries, tail)
    save_tga_indexed(font_tga, pal_bytes, w, h, rows)

    shutil.copyfile(font_nmf, tegaki_nmf)
    shutil.copyfile(font_tga, tegaki_tga)

    print(
        f"  Saved font + tegaki ({len(new_entries)} entries, {cw}x{ch}, "
        f"{len(thai_cps)} Thai/PUA packed into {len(free_cells)} Kanji slots), "
        f"width range=[{min(widths.values())}..{max(widths.values())}]"
    )
    return widths


def main():
    os.makedirs(MOD_DATA, exist_ok=True)
    thai_cps, inv_map = get_thai_and_pua_cps(MAPPING_JSON)
    widths = build_unified_lora_fonts(thai_cps, inv_map)
    out_json = os.path.join(MOD_DATA, "thai_widths.json")
    with open(out_json, "w", encoding="utf-8") as f:
        w_dict = {str(k): v for k, v in widths.items()}
        json.dump({"font": w_dict, "tegaki": w_dict}, f, indent=2)
    print("Exported unified width tables:", out_json)


if __name__ == "__main__":
    main()
