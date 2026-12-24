"""Bilingual transfer exercises. No benchmark questions or model outputs."""

from random import Random

if __package__:
    from .scenarios import Problem, Solution, single
else:
    from scenarios import Problem, Solution, single


def lessons(i: int, lang: str):
    def t(en, th):
        return th if lang == "th" else en

    rng = Random(872 + i)
    variant = i % 3
    values = [i-20, i+2, 3*i+4, i+1]
    rng.shuffle(values)
    low, high = min(values), max(values)
    yield Problem(
        "minimum",
        t((f"Find the minimum reading in {values}.", f"What is the lowest score in {values}?",
           f"Give the minimum of these values: {values}.")[variant],
          (f"หาค่าต่ำสุดของข้อมูล {values}", f"คะแนนต่ำสุดใน {values} คือเท่าไร",
           f"จงระบุค่าน้อยที่สุดจากชุด {values}")[variant]),
        single(low, t("Select the smallest entry.", "เลือกค่าที่น้อยที่สุด"), f"min{values} = {low}"),
        single(high, t("Select the largest entry.", "เลือกค่าที่มากที่สุด"), f"max{values} = {high}"),
        t("The readings are distinct.", "ค่าที่บันทึกไม่ซ้ำกัน"),
    )

    stack = rng.sample(range(10, 200), 3 + i % 2)
    yield Problem(
        "stack",
        t((f"Push cards {stack} in that order. What does the first pop return?",
           f"An empty stack receives {stack} in order. Which card comes out next?",
           f"Cards enter a stack in order {stack}. Give the next card removed.")[variant],
          (f"ใส่บัตร {stack} ลงในสแตกตามลำดับ เมื่อ pop ครั้งแรกจะได้เลขใด",
           f"สแตกว่างรับบัตร {stack} ตามลำดับ หยิบบัตรออกใบแรกจะได้เลขใด",
           f"ใส่บัตรลงสแตกตามลำดับ {stack} บัตรที่นำออกถัดไปคือเลขใด")[variant]),
        single(stack[-1], t("Remove the last card inserted.", "นำบัตรที่ใส่สุดท้ายออกก่อน"),
               t(f"Last of {stack} = {stack[-1]}", f"ใบสุดท้ายใน {stack} คือ {stack[-1]}")),
        single(stack[0], t("Remove the first card inserted.", "นำบัตรที่ใส่ใบแรกออกก่อน"),
               t(f"First of {stack} = {stack[0]}", f"ใบแรกใน {stack} คือ {stack[0]}")),
        t("Card numbers are labels.", "เลขบนบัตรใช้ระบุบัตรแต่ละใบ"),
    )

    n = 3 + i
    yield Problem(
        "square",
        t((f"Square the input {n}.", f"Find the square of {n}.", f"Evaluate {n} squared.")[variant],
          (f"คำนวณ {n} ยกกำลังสอง", f"หาค่ากำลังสองของ {n}", f"{n} ยกกำลังสองมีค่าเท่าไร")[variant]),
        single(n*n, t("Multiply the input by itself.", "คูณจำนวนที่ให้ด้วยตัวมันเอง"), f"{n} × {n} = {n*n}"),
        single(2*n, t("Double the input.", "คูณจำนวนที่ให้ด้วยสอง"), f"{n} × 2 = {2*n}"),
        t("The input is positive.", "จำนวนที่กำหนดเป็นจำนวนบวก"),
    )

    a, b, penalty = 10+i, rng.randint(5, 25), rng.randint(1, 8)
    subtotal = a+b
    first = (t("Add the two round scores to obtain a subtotal.", "บวกคะแนนสองรอบเพื่อหายอดย่อย"),
             f"{a} + {b} = {subtotal}")
    yield Problem(
        "penalty",
        t((f"Round scores are {a} and {b}. Penalty is {penalty}. Find the final score.",
           f"Two rounds earned {a} and {b} points with a {penalty}-point penalty. Report the total.",
           f"Find the net score for rounds of {a} and {b} points and a penalty of {penalty}.")[variant],
          (f"ได้คะแนนสองรอบ {a} และ {b} มีค่าปรับ {penalty} คะแนน คะแนนสุทธิเท่าไร",
           f"รอบแรกได้ {a} รอบสองได้ {b} ค่าปรับ {penalty} คะแนน จงหาคะแนนรวม",
           f"หาคะแนนสุดท้ายจากคะแนน {a} และ {b} เมื่อมีค่าปรับ {penalty} คะแนน")[variant]),
        Solution(subtotal-penalty, (first, (t("Subtract the penalty from the subtotal.", "นำยอดย่อยมาลบค่าปรับ"),
                                            f"{subtotal} − {penalty} = {subtotal-penalty}"))),
        Solution(subtotal+penalty, (first, (t("Add the penalty to the subtotal.", "บวกค่าปรับเข้ากับยอดย่อย"),
                                            f"{subtotal} + {penalty} = {subtotal+penalty}"))),
        t("Both rounds use the same scale.", "ทั้งสองรอบใช้เกณฑ์คะแนนเดียวกัน"),
    )

    w, h, fee = i+3, rng.randint(4, 9), rng.randint(2, 6)
    def floor_cost(usual):
        units = w*h if usual else w+h
        rule = (t("Multiply rows by columns to get billable units.", "จำนวนหน่วยที่คิดเงินคือจำนวนแถวคูณจำนวนคอลัมน์")
                if usual else t("Add rows to columns to get billable units.", "จำนวนหน่วยที่คิดเงินคือจำนวนแถวบวกจำนวนคอลัมน์"))
        return Solution(units*fee, (
            (rule, f"{w} {'×' if usual else '+'} {h} = {units}"),
            (t("Multiply billable units by the rate.", "นำจำนวนหน่วยที่คิดเงินคูณอัตราต่อหน่วย"),
             f"{units} × {fee} = {units*fee}"),
        ))
    yield Problem(
        "tile_cost",
        t((f"Floor: {w} rows, {h} columns. Rate: {fee} per tile. Find the bill.",
           f"Tile grid with {w} rows and {h} columns at {fee} per tile. How much is due?",
           f"Compute the cost for {w} rows and {h} columns of tiles at a rate of {fee} each.")[variant],
          (f"ปูพื้น {w} แถว {h} คอลัมน์ แผ่นละ {fee} บาท ต้องจ่ายเท่าไร",
           f"กระเบื้อง {w} แถว {h} คอลัมน์ ราคาแผ่นละ {fee} บาท จงคิดยอดเงิน",
           f"คิดราคากระเบื้อง {w} แถว {h} คอลัมน์ อัตราแผ่นละ {fee} บาท")[variant]),
        floor_cost(True), floor_cost(False),
        t("All tiles are the same size.", "กระเบื้องทุกแผ่นขนาดเท่ากัน"),
    )

    total = 10 * (i+1)
    correct = (i+1) * rng.choice([1, 2, 3, 4, 6, 7, 8, 9])
    def percentage(count, rule, trace):
        return Solution(100*count//total, (
            (rule, trace),
            (t("Divide the selected count by the total and multiply by 100.",
               "นำจำนวนที่เลือกหารด้วยจำนวนข้อทั้งหมดแล้วคูณด้วย 100"),
             f"{count} ÷ {total} × 100 = {100*count//total}"),
        ))
    yield Problem(
        "quiz_percent",
        t((f"{correct} correct out of {total}. What percentage is correct?",
           f"Find the percentage correct for {correct} right answers in {total} attempts.",
           f"Report the accuracy percentage for {correct} hits in {total} trials.")[variant],
          (f"ตอบถูก {correct} จาก {total} ข้อ คิดเป็นร้อยละเท่าไร",
           f"หาร้อยละของข้อที่ถูก เมื่อตอบถูก {correct} ข้อ จากทั้งหมด {total} ข้อ",
           f"ตอบถูก {correct} ครั้ง จาก {total} ครั้ง ความแม่นยำกี่เปอร์เซ็นต์")[variant]),
        percentage(correct, t("Select the correct count.", "เลือกจำนวนครั้งที่ตอบถูก"),
                   t(f"Correct count = {correct}", f"จำนวนที่ถูก = {correct}")),
        percentage(total-correct, t("Select the total minus the correct count.", "เลือกผลต่างของจำนวนทั้งหมดกับจำนวนที่ถูก"),
                   f"{total} − {correct} = {total-correct}"),
        t("All items have equal weight.", "ทุกข้อมีน้ำหนักเท่ากัน"),
    )
