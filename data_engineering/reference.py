"""Independent CSV oracle for the Phase 1 questions. No BSON or ETL helpers."""

from collections import Counter, defaultdict
from decimal import Decimal
from statistics import median

from .extract import records


def expected_results():
    groups = defaultdict(Counter)
    distinct = defaultdict(set)
    cdcr = defaultdict(list)
    for _, r in records():
        dept = r["Department Name"]
        po = (dept, r["Purchase Order Number"])
        fy = r["Fiscal Year"]
        month, _, year = r["Creation Date"].split("/")
        quarter = (int(month) + 2) // 3
        fq = fy + " Q" + str({1: 3, 2: 4, 3: 1, 4: 2}[quarter])
        t = Decimal(r["Total Price"][1:] or "0")
        kind = r["Acquisition Type"]
        method = r["Acquisition Method"]
        if fq == "2013-2014 Q1":
            distinct[1].add(po)
        if (month, year) == ("06", "2014"):
            distinct[2].add(po)
        groups[3][fq] += t
        if r["Item Name"]:
            groups[4][" ".join(r["Item Name"].upper().split())] += 1
        groups[5][fy] += t
        distinct[5, fy].add(po)
        if r["CalCard"] == "YES":
            groups[6]["rows"] += 1
            groups[6]["net"] += t
            distinct[6].add(po)
        if fy == "2014-2015":
            groups[7][dept] += t
        if kind in ("IT Goods", "IT Services"):
            if fy == "2013-2014":
                groups[8][kind] += t
                distinct[8, kind].add(po)
            groups[13][fy] += t
        if kind == "NON-IT Goods":
            groups[9][method] += t
        if r["LPA Number"]:
            groups[10][fy] += t
        if dept == "Transportation, Department of":
            if fy == "2013-2014" and method == "SB/DVBE Option":
                groups[11]["net"] += t
                distinct[11].add(po)
            for period in (year, fy):
                if period in ("2013", "2012-2013", "2013-2014"):
                    distinct[18, period].add(po)
        if "CA-SB" in r["Supplier Qualifications"].split() and r[
            "Supplier Code"
        ] not in ("", "0", "1018638"):
            groups[12][r["Supplier Code"], r["Supplier Name"]] += t
        if dept == "Corrections and Rehabilitation, Department of":
            cdcr[po].append(t)
        if dept != "Health Care Services, Department of" and r["Segment"]:
            groups[15][r["Segment"], r["Segment Title"]] += t
        groups[16]["||".join(po)] += t
        if t < 0:
            groups[19][dept] += t
        if fy == "2015-2016" or (year, month) > ("2015", "06"):
            groups[20]["outside"] += 1

    result = {
        1: len(distinct[1]),
        2: len(distinct[2]),
        6: dict(groups[6], orders=len(distinct[6])),
        11: dict(groups[11], orders=len(distinct[11])),
    }
    for i in (3, 4, 7, 9, 12, 15, 16):
        result[i] = sorted(groups[i].items(), key=lambda pair: (-pair[1], pair[0]))[
            : 3 if i == 3 else 5
        ]
    for i in (5, 8):
        result[i] = [(k, v, len(distinct[i, k])) for k, v in sorted(groups[i].items())]
    result[10] = [
        (k, v, groups[5][k], round(100 * v / groups[5][k], 3))
        for k, v in sorted(groups[10].items())
    ]
    prior = None
    result[13] = []
    for k, v in sorted(groups[13].items()):
        result[13].append((k, v, round((v / prior - 1) * 100, 2) if prior else None))
        prior = v
    multi = [sum(items) for items in cdcr.values() if len(items) > 1]
    count = len(multi)
    result[14] = {
        "orders": count,
        "lines": round(
            Decimal(sum(len(x) for x in cdcr.values() if len(x) > 1)) / count, 2
        ),
        "average": round(sum(multi) / count, 2),
        "median": median(multi),
    }
    result[17] = [
        (k, groups[3][k]) for k in ("2013-2014 Q1", "2013-2014 Q3", "2014-2015 Q1")
    ]
    result[18] = {k: len(distinct[18, k]) for k in ("2013", "2012-2013", "2013-2014")}
    result[19] = {
        "net": sum(groups[19].values()),
        "departments": sorted(groups[19].items(), key=lambda x: x[1])[:3],
    }
    result[20] = groups[20]["outside"]
    return result
