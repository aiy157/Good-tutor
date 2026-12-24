"""Fresh bilingual prompt comparison. These synthetic items never enter training."""
from random import Random


def _problems(i, lang):
    def t(en, th):
        return th if lang == "th" else en

    values = ([14, 8, 36, 21], [17, 31, 9, 45], [47, 12, 33, 19], [29, 11, 53, 41])[i]
    high, low = max(values), min(values)
    yield (
        "range", t(f"Find the range of {values}.", f"จงหาพิสัยของข้อมูล {values}"),
        [(t("Subtract the minimum from the maximum.", "นำค่ามากที่สุดลบด้วยค่าน้อยที่สุด"),
          f"{high} - {low} = {high-low}")], high-low,
        [(t("Add the maximum and the minimum.", "นำค่ามากที่สุดบวกกับค่าน้อยที่สุด"),
          f"{high} + {low} = {high+low}")], high+low,
    )

    x, y = ((13, 7), (15, 6), (17, 8), (11, 9))[i]
    yield (
        "product", t(f"What is the product of {x} and {y}?", f"ผลคูณของ {x} กับ {y} คือเท่าไร"),
        [(t("Multiply the two inputs.", "นำจำนวนทั้งสองมาคูณกัน"), f"{x} × {y} = {x*y}")], x*y,
        [(t("Add the two inputs.", "นำจำนวนทั้งสองมาบวกกัน"), f"{x} + {y} = {x+y}")], x+y,
    )

    x = (7, 13, 11, 17)[i]
    yield (
        "perimeter", t(f"Find the perimeter of a square of side {x} cm.",
                       f"จงหาความยาวรอบรูปของสี่เหลี่ยมจัตุรัสที่มีด้านยาว {x} ซม."),
        [(t("Multiply the side length by four.", "นำความยาวด้านคูณด้วยสี่"), f"{x} × 4 = {4*x}")], 4*x,
        [(t("Multiply the side length by three.", "นำความยาวด้านคูณด้วยสาม"), f"{x} × 3 = {3*x}")], 3*x,
    )

    x = (-12, -19, -15, -21)[i]
    yield (
        "absolute", t(f"Find the absolute value of {x}.", f"จงหาค่าสัมบูรณ์ของ {x}"),
        [(t("Reverse the sign of a negative input.", "กลับเครื่องหมายของจำนวนลบ"),
          f"-({x}) = {-x}")], -x,
        [(t("Multiply the input by itself.", "นำจำนวนที่กำหนดมาคูณกับตัวเอง"),
          f"({x}) × ({x}) = {x*x}")], x*x,
    )

    a, b, h = ((5, 13, 8), (7, 17, 6), (9, 21, 4), (8, 16, 9))[i]
    part = (a + b) * h
    first = (t("Multiply the sum of parallel side lengths by the height to get the intermediate value.",
               "นำผลบวกของความยาวด้านคู่ขนานคูณด้วยความสูงเพื่อหาค่ากลางสำหรับขั้นถัดไป"),
             f"({a} + {b}) × {h} = {part}")
    yield (
        "trapezoid", t(f"A trapezoid has parallel sides {a} and {b} and height {h}. Find its area.",
                       f"สี่เหลี่ยมคางหมูมีด้านคู่ขนานยาว {a} และ {b} สูง {h} จงหาพื้นที่"),
        [first, (t("Divide the intermediate value by two to get the area.", "นำค่าจากขั้นแรกหารสองเพื่อหาพื้นที่"),
                 f"{part} ÷ 2 = {part//2}")], part//2,
        [first, (t("Divide the intermediate value by three to get the area.", "นำค่าจากขั้นแรกหารสามเพื่อหาพื้นที่"),
                 f"{part} ÷ 3 = {part//3}")], part//3,
    )

    x = (5, 9, 7, 11)[i]
    first = (t("Multiply the edge length by itself to get one face's area.",
               "นำความยาวสันคูณกับตัวเองเพื่อหาพื้นที่หนึ่งหน้า"), f"{x} × {x} = {x*x}")
    yield (
        "cube_surface", t(f"An enclosed cube has edge length {x}. What is its total surface area?",
                          f"ลูกบาศก์ปิดมีสันยาว {x} จงหาพื้นที่ผิวทั้งหมด"),
        [first, (t("Multiply one face's area by six.", "นำพื้นที่หนึ่งหน้าคูณหก"),
                 f"{x*x} × 6 = {6*x*x}")], 6*x*x,
        [first, (t("Multiply one face's area by five.", "นำพื้นที่หนึ่งหน้าคูณห้า"),
                 f"{x*x} × 5 = {5*x*x}")], 5*x*x,
    )

    n, a, m, b = ((14, 66, 21, 86), (24, 92, 16, 62), (18, 55, 42, 85), (28, 88, 21, 60))[i]
    total = n*a + m*b
    yield (
        "weighted_average", t(
            f"Group A has {n} learners averaging {a} points. Group B has {m} averaging {b}. "
            "What is the mean score of all learners?",
            f"กลุ่ม ก มีผู้เรียน {n} คน ได้คะแนนเฉลี่ย {a} กลุ่ม ข มี {m} คน ได้เฉลี่ย {b} "
            "คะแนนเฉลี่ยของผู้เรียนทั้งหมดเป็นเท่าไร"),
        [(t("Multiply each mean by its group size.", "นำค่าเฉลี่ยแต่ละกลุ่มคูณจำนวนคนในกลุ่มนั้น"),
          f"{a} × {n} = {a*n}, {b} × {m} = {b*m}"),
         (t("Sum the products and divide by the total learner count.", "บวกผลคูณแล้วหารด้วยจำนวนผู้เรียนทั้งหมด"),
          f"({n*a} + {m*b}) ÷ ({n} + {m}) = {total//(n+m)}")], total//(n+m),
        [(t("Add the two group means.", "บวกค่าเฉลี่ยของทั้งสองกลุ่ม"), f"{a} + {b} = {a+b}"),
         (t("Divide the sum by two.", "หารผลบวกด้วยสอง"), f"{a+b} ÷ 2 = {(a+b)//2}")], (a+b)//2,
    )

    left, right = (([11, 37, 53], [19, 29, 41]), ([22, 45, 87], [12, 55, 78]),
                   ([32, 47, 62], [24, 36, 74]), ([15, 33, 79], [17, 63, 86]))[i]
    joined = left + right
    merged = sorted(joined)
    yield (
        "merge_sort", t(f"Merge the sorted lists {left} and {right} into one ascending list.",
                        f"จงรวมลิสต์ที่เรียงแล้ว {left} และ {right} เป็นลิสต์เดียวเรียงจากน้อยไปมาก"),
        [(t("Repeatedly take the smaller front value, then append all values left when one list runs out.",
            "หยิบค่าหัวลิสต์ที่น้อยกว่าออกทีละตัว เมื่อฝั่งหนึ่งหมดให้ต่อท้ายด้วยค่าที่เหลือทั้งหมด"),
          f"{left}, {right} → {merged}")], merged,
        [(t("Place the entire left list before the entire right list, preserving each list's order.",
            "วางลิสต์ซ้ายทั้งชุดก่อนลิสต์ขวาทั้งชุดโดยคงลำดับเดิมของแต่ละลิสต์"),
          f"{left} + {right} → {joined}")], joined,
    )


def cases() -> list[dict]:
    """One fixed distractor per triplet. A missing operation is replaced in place."""
    rows = []
    rng = Random(24122026)
    for i, language in enumerate(("en", "en", "th", "th")):
        for family, question, good, answer, changed, alternate in _problems(i, language):
            ids = [f"B{k}" for k in rng.sample(range(1, 10), len(good) + 1)]
            # Use plausible but insufficient facts and vary which is present in the complete cases.
            facts = {
                "range": (("The entries are different.", "ข้อมูลแต่ละค่าต่างกัน"),
                          ("The values are whole numbers.", "ข้อมูลเป็นจำนวนเต็ม")),
                "product": (("Both inputs are positive.", "จำนวนทั้งสองเป็นบวก"),
                            ("Both inputs are integers.", "จำนวนทั้งสองเป็นจำนวนเต็ม")),
                "perimeter": (("Adjacent sides meet at a right angle.", "ด้านที่ติดกันทำมุมฉาก"),
                              ("All sides have equal length.", "ทุกด้านมีความยาวเท่ากัน")),
                "absolute": (("The input lies left of zero.", "จำนวนที่ให้มาอยู่ทางซ้ายของศูนย์"),
                             ("The input is an integer.", "จำนวนที่ให้มาเป็นจำนวนเต็ม")),
                "trapezoid": (("The height is perpendicular to both bases.", "ความสูงตั้งฉากกับฐานทั้งสอง"),
                              ("The two bases have different lengths.", "ฐานทั้งสองยาวต่างกัน")),
                "cube_surface": (("Each face is a square.", "ทุกหน้าเป็นสี่เหลี่ยมจัตุรัส"),
                                 ("Opposite faces are parallel.", "หน้าตรงข้ามขนานกัน")),
                "weighted_average": (("The two groups do not overlap.", "ทั้งสองกลุ่มไม่มีผู้เรียนซ้ำกัน"),
                                     ("The same exam was used in both groups.", "ทั้งสองกลุ่มทำข้อสอบฉบับเดียวกัน")),
                "merge_sort": (("All values are distinct.", "ทุกค่าต่างกัน"),
                               ("The input lists have equal length.", "ลิสต์ที่ให้มาทั้งสองยาวเท่ากัน")),
            }
            decoy, extra = [pair[int(language == "th")] for pair in facts[family]]
            if i % 2:
                decoy, extra = extra, decoy
            position = rng.randrange(len(ids))
            for kind, work, key in (("valid", good, answer), ("counterfactual", changed, alternate),
                                    ("missing", good, None)):
                beliefs = [{"id": ids[j], "statement": rule} for j, (rule, _) in enumerate(work)]
                if kind == "missing":
                    beliefs[-1]["statement"] = extra
                beliefs.insert(position, {"id": ids[-1], "statement": decoy})
                steps = [{"text": trace, "ids": [ids[j]]} for j, (_, trace) in enumerate(work)]
                expected = ({"status": "STUCK", "answer": None, "steps": []} if key is None else
                            {"status": "ANSWER", "answer": str(key), "steps": steps})
                rows.append({"group": f"ab-{family}-{i+1:02}", "family": family, "language": language,
                             "kind": kind, "question": question, "beliefs": beliefs, "expected": expected})
    return rows
