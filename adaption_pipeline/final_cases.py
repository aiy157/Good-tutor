"""Reserved bilingual evaluation. Keep these groups out of training and prompt selection."""

from random import Random


def _problems(i: int, language: str):
    def t(en, th):
        return th if language == "th" else en

    # Each operation records the taught statement, an application and the result.
    left, right = ((7, 23), (11, 31), (13, 41), (17, 49))[i]
    total = left + right
    add = (t("Add the endpoint coordinates to get the intermediate value.",
             "บวกพิกัดของจุดปลายทั้งสองเพื่อหาผลลัพธ์ขั้นแรก"), f"{left} + {right}", total)
    yield (
        "midpoint",
        t(f"On a number line, what is the midpoint coordinate between {left} and {right}?",
          f"บนเส้นจำนวน จุดกึ่งกลางระหว่าง {left} กับ {right} มีพิกัดเท่าไร"),
        (t("Both endpoints lie to the right of zero.", "จุดปลายทั้งสองอยู่ทางขวาของศูนย์"),
         t("Each tick represents one unit.", "แต่ละช่วงขีดมีความยาวหนึ่งหน่วย")),
        [add, (t("Divide the intermediate value by 2 for the midpoint coordinate.",
                 "หารผลลัพธ์ขั้นแรกด้วย 2 เพื่อหาพิกัดจุดกึ่งกลาง"), f"{total} / 2", total // 2)],
        [add, (t("Divide the intermediate value by 3 for the midpoint coordinate.",
                 "หารผลลัพธ์ขั้นแรกด้วย 3 เพื่อหาพิกัดจุดกึ่งกลาง"), f"{total} / 3", total // 3)],
    )

    x, y, z = ((3, 7, 8), (4, 6, 11), (5, 8, 12), (6, 9, 13))[i]
    total = x + y + z
    add = (t("Add the length, width and height to get a subtotal.",
             "บวกความยาว ความกว้าง และความสูงเพื่อหาผลรวมย่อย"), f"{x} + {y} + {z}", total)
    yield (
        "box_edges",
        t(f"A rectangular box has length {x}, width {y} and height {z}. Find the total length of all its edges.",
          f"กล่องทรงสี่เหลี่ยมมุมฉากยาว {x} กว้าง {y} สูง {z} ความยาวรวมของขอบทุกเส้นเป็นเท่าไร"),
        (t("Opposite faces are parallel.", "หน้าที่อยู่ตรงข้ามกันขนานกัน"),
         t("All corners are right angles.", "ทุกมุมเป็นมุมฉาก")),
        [add, (t("Multiply the subtotal by 4 for the total edge length.",
                 "คูณผลรวมย่อยด้วย 4 เพื่อหาความยาวรวมของขอบ"), f"{total} × 4", total * 4)],
        [add, (t("Multiply the subtotal by 3 for the total edge length.",
                 "คูณผลรวมย่อยด้วย 3 เพื่อหาความยาวรวมของขอบ"), f"{total} × 3", total * 3)],
    )

    kg = (6, 14, 9, 17)[i]
    yield (
        "mass",
        t(f"How many grams are in {kg} kilograms?", f"มวล {kg} กิโลกรัมคิดเป็นกี่กรัม"),
        (t("The symbol for grams is g.", "กรัมใช้สัญลักษณ์ g"),
         t("The symbol for kilograms is kg.", "กิโลกรัมใช้สัญลักษณ์ kg")),
        [(t("Multiply kilograms by 1000 to get grams.",
            "คูณจำนวนกิโลกรัมด้วย 1000 เพื่อหาจำนวนกรัม"), f"{kg} × 1000", kg * 1000)],
        [(t("Multiply kilograms by 100 to get grams.",
            "คูณจำนวนกิโลกรัมด้วย 100 เพื่อหาจำนวนกรัม"), f"{kg} × 100", kg * 100)],
    )

    heading = "NWES"[i]
    turn = t(f"Quarter-turn clockwise from {heading}", f"หมุนตามเข็มนาฬิกาหนึ่งในสี่รอบจาก {heading}")
    yield (
        "compass",
        t(f"Facing {heading}, turn clockwise by a quarter turn. Which way do you face? Reply with N, E, S or W.",
          f"หันไปทาง {heading} แล้วหมุนตามเข็มนาฬิกาหนึ่งในสี่รอบ จะหันไปทางใด ตอบด้วย N, E, S หรือ W"),
        (t("North and south are opposite.", "ทิศเหนือกับทิศใต้อยู่ตรงข้ามกัน"),
         t("East and west are opposite.", "ทิศตะวันออกกับทิศตะวันตกอยู่ตรงข้ามกัน")),
        [(t("A clockwise quarter turn advances one step along N → E → S → W → N.",
            "การหมุนตามเข็มนาฬิกาหนึ่งในสี่รอบเลื่อนไปหนึ่งขั้นตามลำดับ N → E → S → W → N"),
          turn, "ESWN"["NESW".index(heading)])],
        [(t("A clockwise quarter turn advances one step along N → W → S → E → N.",
            "การหมุนตามเข็มนาฬิกาหนึ่งในสี่รอบเลื่อนไปหนึ่งขั้นตามลำดับ N → W → S → E → N"),
          turn, "WNES"["NESW".index(heading)])],
    )

    start, end = ((4, 16), (13, 21), (6, 24), (9, 25))[i]
    gap = end - start
    difference = (t("Subtract the start date number from the end date number to get the gap.",
                    "นำเลขวันที่สิ้นสุดลบด้วยเลขวันที่เริ่มต้นเพื่อหาผลต่าง"), f"{end} - {start}", gap)
    yield (
        "inclusive_days",
        t(f"How many calendar days are there from April {start} through April {end}, including both dates?",
          f"ตั้งแต่วันที่ {start} ถึงวันที่ {end} เมษายน เมื่อนับรวมวันเริ่มต้นและวันสิ้นสุด มีกี่วัน"),
        (t("April has 30 days.", "เมษายนมี 30 วัน"),
         t("April comes immediately after March.", "เดือนเมษายนต่อจากเดือนมีนาคม")),
        [difference, (t("Add 1 to the gap for the inclusive count.",
                        "บวก 1 กับผลต่างเพื่อหาจำนวนวันที่นับรวมทั้งสองวัน"), f"{gap} + 1", gap + 1)],
        [difference, (t("Subtract 1 from the gap for the inclusive count.",
                        "ลบ 1 ออกจากผลต่างเพื่อหาจำนวนวันที่นับรวมทั้งสองวัน"), f"{gap} - 1", gap - 1)],
    )

    first, ratio = ((7, 3), (11, 2), (5, 4), (8, 5))[i]
    second = first * ratio
    multiply = (t("Multiply the first term by the ratio to get the second term.",
                  "คูณพจน์แรกด้วยอัตราส่วนร่วมเพื่อหาพจน์ที่สอง"), f"{first} × {ratio}", second)
    yield (
        "geometric_term",
        t(f"A geometric sequence starts with {first} and has common ratio {ratio}. Find its third term.",
          f"ลำดับเรขาคณิตมีพจน์แรกเป็น {first} และอัตราส่วนร่วมเป็น {ratio} จงหาพจน์ที่สาม"),
        (t("Term positions start at one.", "ตำแหน่งของพจน์เริ่มนับจากหนึ่ง"),
         t("The terms are positive integers.", "ทุกพจน์เป็นจำนวนเต็มบวก")),
        [multiply, (t("Multiply the second term by the ratio to get the third term.",
                      "คูณพจน์ที่สองด้วยอัตราส่วนร่วมเพื่อหาพจน์ที่สาม"), f"{second} × {ratio}", second * ratio)],
        [multiply, (t("Add the ratio to the second term to get the third term.",
                      "บวกอัตราส่วนร่วมกับพจน์ที่สองเพื่อหาพจน์ที่สาม"), f"{second} + {ratio}", second + ratio)],
    )


def cases() -> list[dict]:
    """Only question and beliefs may cross the model boundary."""
    rng = Random(27122026)
    rows = []
    for i, language in enumerate(("en", "en", "th", "th")):
        for family, question, distractors, valid, changed in _problems(i, language):
            ids = [f"B{k}" for k in rng.sample(range(1, 10), len(valid) + 1)]
            order = list(range(len(ids)))
            rng.shuffle(order)
            shared, replacement = reversed(distractors) if i % 2 else distractors
            for kind, work in (("valid", valid), ("counterfactual", changed), ("missing", valid)):
                statements = [rule for rule, _, _ in work]
                if kind == "missing":
                    statements[-1] = replacement
                    expected = {"status": "STUCK", "answer": None, "steps": []}
                else:
                    steps = [{"text": f"{expression} = {value}", "ids": [ids[j]]}
                             for j, (_, expression, value) in enumerate(work)]
                    expected = {"status": "ANSWER", "answer": str(work[-1][-1]), "steps": steps}
                statements.append(shared)
                beliefs = [{"id": ids[j], "statement": statements[j]} for j in order]
                rows.append({"group": f"final-{family}-{i+1:02}", "family": family, "language": language,
                             "kind": kind, "question": question, "beliefs": beliefs, "expected": expected})
    return rows
