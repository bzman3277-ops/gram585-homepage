# -*- coding: utf-8 -*-
"""
Apply GRAM585's new price formulas to every gold item on the homepage and
replace the admin gold-rate engine with the same formulas.

Formulas (BASE_GOLD_RATE = 620,000 KRW / 1돈 = 3.75g, rounded to nearest 1,000 KRW):
  14K : (((w / 3.75) * 0.6435 * rate) + labor) * 1.6
  18K : (((w / 3.75) * 0.825  * rate) + labor) * 1.6
  24K : (((w24 / 3.75) * (rate * 1.1)) + labor
         + (w18 > 0 ? (w18 / 3.75 * 0.825 * rate + 10000) : 0)) * 1.15

Sources for `labor` (the supplier's 공임 + stone/setting amount):
  - ids 54~68, 76~227 : downloads/minvely_homepage_extra/catalog*.json
  - ids 1~53          : mini-apps/gram585-price-table/index.html costSub
                        (+ exact breakdowns from downloads/minvely_batch_*_drafts.md
                         and handoffs/💍-1-..., 💍-2-... for items whose costSub
                         only said "+알"/"+스톤")
  - ids 69~71         : band post 3684 (downloads/minvely_homepage_extra/summary.md)
  - ids 3, 4 (24K)    : labor was not published on the band; estimated 65,000
  - id 2 (14K/18K)    : 52,000 stated 공임 + ~20,000 sample stone (reverse-calculated
                        from the band wholesale price in the #2 handoff) = 72,000
  - id 168 (24K)      : +2,000 in the breakdown is an 18K decoration surcharge that is
                        already covered by the w18 formula -> labor kept at 65,000

Fixed items (not recalculated):
  - silver (id 58)
  - 단가제 items with no gram weight (ids 89, 115, 131, 134, 143)
  - custom-consultation 24K items (ids 72~75, p24 = "당일 시세 맞춤 상담")
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SITE = ROOT / "deployments" / "gram585-homepage"
TARGET = SITE / "index.html"
EXTRA = ROOT / "downloads" / "minvely_homepage_extra"
BASE_GOLD_RATE = 620000

FIXED_IDS = {58, 72, 73, 74, 75, 89, 115, 131, 134, 143}

# ---------------------------------------------------------------- formulas
def calc14(w, labor, rate=BASE_GOLD_RATE):
    return int(round((((w / 3.75) * 0.6435 * rate) + labor) * 1.6 / 1000.0)) * 1000


def calc18(w, labor, rate=BASE_GOLD_RATE):
    return int(round((((w / 3.75) * 0.825 * rate) + labor) * 1.6 / 1000.0)) * 1000


def calc24(w24, w18, labor, rate=BASE_GOLD_RATE):
    sub18 = ((w18 / 3.75) * 0.825 * rate + 10000) if w18 > 0 else 0
    return int(round((((w24 / 3.75) * (rate * 1.1) + labor + sub18) * 1.15) / 1000.0)) * 1000


# ---------------------------------------------------------------- helpers
def parse_money_list(s):
    if not s:
        return []
    return [int(x.replace(",", "")) for x in re.findall(r"(\d{1,3}(?:,\d{3})+|\d+)\s*원", s)]


def format_won(n):
    return f"{n:,}원"


def parse_labor_breakdown(s):
    """Sum the primary KRW amounts of a Minvely labor_breakdown string.

    Drops parenthetical notes (alternatives / optional plating / 2돈 surcharge /
    각인 포함 etc.) and takes the first option before '/' or ', '.
    """
    if not s or "단가제" in s:
        return None
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"\s*\([^()]*\)", "", s)
    s = re.split(r"/", s)[0]
    s = re.split(r",\s+", s)[0]
    vals = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", s)]
    return sum(vals) if vals else None


def weights_in(s):
    return [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*g", s or "")]


def w18_in(s):
    m = re.search(r"18K\s*(?:장식\s*)?(\d+(?:\.\d+)?)\s*g", s or "")
    return float(m.group(1)) if m else 0.0


def load_catalogs():
    cat = {}
    for name in ["catalog.json", "catalog_batch2.json", "catalog_batch3.json",
                 "catalog_batch4.json", "catalog_batch5.json", "catalog_batch6.json"]:
        data = json.loads((EXTRA / name).read_text(encoding="utf-8"))
        for post in data["items"]:
            cat[post["n"]] = post
    return cat


# ---------------------------------------------------------------- manual labor tables (ids 1~53, 69~71)
# single/base labor (number) for items whose variants share the same labor or have no variants.
MANUAL_LABOR = {
    1: 22000, 2: 72000, 7: 35000, 12: 24000, 13: 32100, 14: 37000, 15: 29700,
    17: 40000, 18: 28000, 19: 51800, 20: 34000, 21: 37800, 22: 36600, 23: 38800,
    24: 51000, 25: 32000, 26: 42700, 27: 23400, 28: 33200, 31: 33400, 33: 32700,
    34: 42800, 36: 29000, 37: 43000, 40: 34600, 42: 31000, 46: 25800, 49: 46600,
    51: 22000, 52: 24000, 53: 32500,
    69: 44600, 70: 30000, 71: 32000,
}

# per-variant labor, matched by ordered substring on the variant name.
MANUAL_VARIANT_LABOR = {
    6: [("반지", 32900), ("귀걸이", 36600), ("목걸이", 46600)],          # 28,000+4,900 / 35,000+1,600 / 45,000+1,600
    9: [("하트", 31100), ("플라워", 33200)],                                  # 29,000+2,100 / 29,000+4,200
    10: [("잎사귀", 24700), ("나비", 24700)],                                 # 24,000+700 both
    11: [("가위", 24000), ("매듭", 24700)],                                   # 24,000 / 24,000+700
    16: [("세트", 105600), ("대", 46500), ("소", 59100)],                  # 45,000+1,500 / 45,000+14,100 ; set = sum
    29: [("대", 84900), ("소", 75000)],                                      # 80,000+4,900 / 75,000
    30: [("십자가", 24700), ("곡선", 29400)],                                # 24,000+700 / 28,000+1,400
    32: [("세트", 92000), ("대", 46000), ("소", 46000)],                    # 45,000+1,000 each ; set = sum
    35: [("플라워", 34800), ("원형", 31500), ("스타", 30800), ("썬", 32000), ("체인줄", 18000)],
    38: [("목걸이", 63400), ("귀걸이", 75800)],                              # 48,000+15,400 / 45,000+30,800
    39: [("볼륨", 52000), ("원포인트", 40800)],                              # 38,000+14,000 / 38,000+2,800
    41: [("어셔컷", 40600), ("트리플", 65000), ("플라워", 44500)],           # 30,000+10,600 / 38,000+27,000 / 34,000+10,500
    43: [("세트", 91000), ("대", 46000), ("소", 45000)],                    # 46,000 / 45,000 ; set = sum
    44: [("하트", 24000), ("리본", 25000)],                                  # 24,000 / 25,000
    45: [("민자", 22000), ("큐빅", 27600)],                                  # 22,000 / 22,000+5,600
    47: [("목걸이", 68000), ("메달만", 53000)],                              # 63,000+5,000 / 48,000+5,000
    48: [("팔찌", 43500), ("목걸이", 46500)],                                # 40,000+3,500 / 43,000+3,500
    50: [("민자", 23400), ("꼬임", 23400)],                                  # 22,000+1,400 both
}

# 24K items 1~53 (not in catalog files)
MANUAL_24K = {
    3: {"w24": 3.75, "w18": 0.42, "labor": 65000, "est": "labor estimated (not in source)"},
    4: {"w24": 3.75, "w18": 0.435, "labor": 65000, "each": True,
        "est": "labor estimated; w18 = average of 0.42g (necklace) / 0.45g (bracelet) for '각' price"},
    5: {"w24": 3.75, "w18": 0.42, "labor": 102000},
    8: {"w24": 7.5, "w18": 0.42, "labor": 75000},
}

# 24K variant -> catalog sub-item index map (band post lists sub-items in design order)
K24_VARIANT_SUB = {
    106: [0, 0], 117: [0, 0, 1, 1, 2, 2], 129: [0, 0, 1, 1], 130: [0, 1],
    133: [0, 0, 1, 2], 137: [0, 1], 157: [0, 0], 161: [0, 1], 167: [0, 1],
    168: [0, 1], 169: [0, 1], 179: [0, 1, 2], 195: [0, 1, 2, 3], 201: [0, 1, 2],
    206: [0, 1], 209: [0, 1], 211: [0, 1], 212: [0, 1], 214: [0, 1], 226: [0, 1],
}
# 24K 2돈 variant labor override from the band note (id 157: 1돈 48,000, 2돈 +7,000)
K24_VARIANT_LABOR_OVERRIDE = {(157, 1): 55000}


def catalog_labor(n, sub):
    if n == 168:
        # 18K decoration surcharge (+2,000) is already in the w18 term; keep main labor only
        return 65000
    return parse_labor_breakdown(sub.get("labor_breakdown"))


def match_sub_for_variant(v, subs):
    for s in subs:
        if s["name"] == v["name"]:
            return s
    for s in subs:
        if v["name"] in s["name"] or s["name"] in v["name"]:
            return s
    wm = [s for s in subs if v["w"] in weights_in(s.get("weight"))]
    if len(wm) == 1:
        return wm[0]
    raise RuntimeError(f"cannot match variant {v['name']} to catalog sub-items {[s['name'] for s in subs]}")


NEW_ENGINE = r"""/* PRICING_ENGINE_START */
function calcPrice14k(w, labor, rate) {
  return Math.round(((((w / 3.75) * 0.6435 * rate) + labor) * 1.6) / 1000) * 1000;
}

function calcPrice18k(w, labor, rate) {
  return Math.round(((((w / 3.75) * 0.825 * rate) + labor) * 1.6) / 1000) * 1000;
}

function calcPrice24k(w24, w18, labor, rate) {
  const sub18 = w18 > 0 ? ((w18 / 3.75) * 0.825 * rate + 10000) : 0;
  return Math.round((((w24 / 3.75) * (rate * 1.1) + labor + sub18) * 1.15) / 1000) * 1000;
}

function formatWon(n) {
  return Math.round(n / 1000) * 1000;
}

function formatPriceWon(n) {
  return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",") + "원";
}

function getItemPrice(item, karat) {
  if (karat === "silver") return item.pSilver || "";
  if (karat === "24k") {
    if (item.cat === "24k" && typeof item.w24 === "number" && item.w24 > 0 && typeof item.labor === "number") {
      const val = calcPrice24k(item.w24, item.w18 || 0, item.labor, currentGoldRate);
      return (item.each ? "각 " : "") + formatPriceWon(val);
    }
    return item.p24 || "당일 시세 상담";
  }
  if (karat === "14k" || karat === "18k") {
    if (item.cat === "14k18k" && typeof item.labor === "number" && item.variants && item.variants.length > 0) {
      const vals = item.variants.map(function(v) {
        if (typeof v.w === "number" && v.w > 0 && typeof v.labor === "number") {
          return karat === "14k" ? calcPrice14k(v.w, v.labor, currentGoldRate) : calcPrice18k(v.w, v.labor, currentGoldRate);
        }
        const raw = karat === "14k" ? v.p14 : v.p18;
        const nums = (raw || "").match(/[\d,]+(?=원)/g) || [];
        return nums.length ? Number(nums[0].replace(/,/g, "")) : 0;
      });
      if (item.setPrefix) return "세트 " + formatPriceWon(vals[0]);
      const min = Math.min.apply(null, vals);
      const max = Math.max.apply(null, vals);
      return min === max ? formatPriceWon(min) : formatPriceWon(min) + " ~ " + formatPriceWon(max);
    }
    if (item.cat === "14k18k" && typeof item.w === "number" && item.w > 0 && typeof item.labor === "number") {
      const val = karat === "14k" ? calcPrice14k(item.w, item.labor, currentGoldRate) : calcPrice18k(item.w, item.labor, currentGoldRate);
      return formatPriceWon(val);
    }
    return (karat === "14k" ? item.p14 : item.p18) || "";
  }
  return "";
}

function getVariantPrice(v, karat) {
  if (karat === "silver") return v.pSilver || "";
  if (karat === "24k") {
    if (typeof v.w24 === "number" && v.w24 > 0 && typeof v.labor === "number") {
      return formatPriceWon(calcPrice24k(v.w24, v.w18 || 0, v.labor, currentGoldRate));
    }
    return v.p24 || "";
  }
  if (karat === "14k" || karat === "18k") {
    if (typeof v.w === "number" && v.w > 0 && typeof v.labor === "number") {
      const val = karat === "14k" ? calcPrice14k(v.w, v.labor, currentGoldRate) : calcPrice18k(v.w, v.labor, currentGoldRate);
      return formatPriceWon(val);
    }
    return (karat === "14k" ? v.p14 : v.p18) || "";
  }
  return "";
}
/* PRICING_ENGINE_END */"""


def main():
    html = TARGET.read_text(encoding="utf-8")
    m = re.search(r"const ITEMS = (\[.*?\]);\n", html, re.S)
    if not m:
        raise SystemExit("ITEMS array not found")
    items = json.loads(m.group(1))
    by_id = {it["id"]: it for it in items}
    cat = load_catalogs()
    notes = []

    for it in items:
        i = it["id"]
        if i in FIXED_IDS:
            continue

        if it["cat"] == "24k":
            if i in MANUAL_24K:
                spec = MANUAL_24K[i]
                it["w24"] = spec["w24"]
                it["w18"] = spec["w18"]
                it["labor"] = spec["labor"]
                if spec.get("each"):
                    it["each"] = True
                p = calc24(it["w24"], it["w18"], it["labor"])
                it["p24"] = ("각 " if spec.get("each") else "") + format_won(p)
                if spec.get("est"):
                    notes.append((i, it["name"], spec["est"]))
                continue

            post = cat[i]
            subs = post["items"]
            if not it.get("variants"):
                s = subs[0]
                labor = catalog_labor(i, s)
                w18 = w18_in(s.get("weight")) or w18_in(it.get("spec"))
                it["w24"] = it["w"]
                it["w18"] = w18
                it["labor"] = labor
                it["p24"] = format_won(calc24(it["w24"], w18, labor))
            else:
                idx_map = K24_VARIANT_SUB[i]
                old_parent_nums = parse_money_list(it.get("p24"))
                old_parent_val = old_parent_nums[0] if old_parent_nums else None
                base_idx = 0
                variant_labs = []
                for vi, v in enumerate(it["variants"]):
                    s = subs[idx_map[vi]]
                    labor = K24_VARIANT_LABOR_OVERRIDE.get((i, vi), catalog_labor(i, s))
                    w18 = w18_in(s.get("weight"))
                    v["w24"] = v["w"]
                    v["w18"] = w18
                    v["labor"] = labor
                    newp = calc24(v["w24"], w18, labor)
                    variant_labs.append((v, newp))
                    if old_parent_val is not None and v.get("p24"):
                        oldv = parse_money_list(v.get("p24"))
                        if oldv and oldv[0] == old_parent_val and base_idx == 0:
                            base_idx = vi
                for v, newp in variant_labs:
                    v["p24"] = format_won(newp)
                bv = variant_labs[base_idx][0]
                it["w24"] = bv["w24"]
                it["w18"] = bv["w18"]
                it["labor"] = bv["labor"]
                it["p24"] = format_won(variant_labs[base_idx][1])
                it.pop("each", None)
            continue

        # ---------------- 14K / 18K ----------------
        if it["cat"] != "14k18k":
            continue

        if it.get("variants"):
            if i in MANUAL_VARIANT_LABOR:
                rules = MANUAL_VARIANT_LABOR[i]
                for v in it["variants"]:
                    lab = None
                    for key, val in rules:
                        if key in v["name"]:
                            lab = val
                            break
                    if lab is None:
                        raise RuntimeError(f"no manual labor for {i} {v['name']}")
                    v["labor"] = lab
            elif i in MANUAL_LABOR:
                for v in it["variants"]:
                    v["labor"] = MANUAL_LABOR[i]
            else:
                post = cat[i]
                subs = post["items"]
                labs = {}
                for vi, v in enumerate(it["variants"]):
                    if "세트" in v["name"]:
                        continue
                    s = match_sub_for_variant(v, subs)
                    lab = catalog_labor(i, s)
                    if lab is None:
                        raise RuntimeError(f"no catalog labor for {i} {v['name']}")
                    v["labor"] = lab
                    labs[vi] = lab
                for v in it["variants"]:
                    if "세트" in v["name"]:
                        v["labor"] = sum(labs.values())

            # compute variant prices & parent range
            p14s = []
            p18s = []
            for v in it["variants"]:
                p14 = calc14(v["w"], v["labor"])
                p18 = calc18(v["w"], v["labor"])
                v["p14"] = format_won(p14)
                v["p18"] = format_won(p18)
                p14s.append(p14)
                p18s.append(p18)
            if re.match(r"^세트\s", it.get("p14") or ""):
                it["setPrefix"] = True
                it["p14"] = "세트 " + format_won(p14s[0])
                it["p18"] = "세트 " + format_won(p18s[0])
            else:
                it.pop("setPrefix", None)
                it["p14"] = format_won(min(p14s)) if min(p14s) == max(p14s) else f"{min(p14s):,}원 ~ {max(p14s):,}원"
                it["p18"] = format_won(min(p18s)) if min(p18s) == max(p18s) else f"{min(p18s):,}원 ~ {max(p18s):,}원"
            it["labor"] = it["variants"][0]["labor"]
            continue

        # single-product 14K/18K
        if i in MANUAL_LABOR:
            labor = MANUAL_LABOR[i]
            if i == 2:
                notes.append((i, it["name"], "labor 72,000 = 52,000 stated 공임 + ~20,000 sample stone (reverse-calculated from band wholesale)"))
        else:
            s = cat[i]["items"][0]
            labor = catalog_labor(i, s)
            if labor is None:
                raise RuntimeError(f"no labor for id {i}")
        it["labor"] = labor
        it["p14"] = format_won(calc14(it["w"], labor))
        it["p18"] = format_won(calc18(it["w"], labor))

    # note id 69-71 source
    notes.append((69, by_id[69]["name"], "labor 44,600 = 35,000+9,600 (band post 3684, summary.md)"))
    notes.append((70, by_id[70]["name"], "labor 30,000 (band post 3684, summary.md)"))
    notes.append((71, by_id[71]["name"], "labor 32,000 (band post 3684, summary.md)"))
    notes.append((168, by_id[168]["name"], "labor 65,000: excluded +2,000 18K surcharge (already covered by w18 term)"))

    new_json = json.dumps(items, ensure_ascii=False)
    html = html[: m.start(1)] + new_json + html[m.end(1):]

    # swap the pricing engine block
    if "/* PRICING_ENGINE_START */" in html:
        html = re.sub(r"/\* PRICING_ENGINE_START \*/.*?/\* PRICING_ENGINE_END \*/", lambda _: NEW_ENGINE, html, flags=re.S)
    else:
        pat = re.compile(r"function formatWon\(n\) \{.*?\n\}\n\nfunction getItemPrice\(item, karat\) \{.*?\n\}\n\nfunction getVariantPrice\(v, karat\) \{.*?\n\}", re.S)
        m2 = pat.search(html)
        if not m2:
            raise SystemExit("old pricing engine block not found")
        html = html[: m2.start()] + NEW_ENGINE + html[m2.end():]

    TARGET.write_text(html, encoding="utf-8")
    print("updated", TARGET, "items", len(items))
    for n in notes:
        print("note:", n)
    return items


if __name__ == "__main__":
    main()
