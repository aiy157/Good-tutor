"""Bilingual teaching exercises. Keep both translations of an index in the same split."""

from collections.abc import Iterator
from random import Random

if __package__:
    from .scenarios import Problem, Solution, single
else:
    from scenarios import Problem, Solution, single


def lessons(i: int, lang: str) -> Iterator[Problem]:
    if i < 1 or lang not in {"en", "th"}:
        raise ValueError("Expected a positive lesson index and en or th.")

    def t(en: str, th: str) -> str:
        return th if lang == "th" else en

    # The two means differ by a multiple of both two and the sum of the
    # weights. Even the unweighted counterfactual therefore needs no rounding.
    ratio = 2 + (i // 3) % 2
    size = 5 + (i * 7) % 13
    n, m = (size, size * ratio) if i % 2 else (size * ratio, size)
    a = 30 + (13 * i) % 41
    b = a + 2 * (ratio + 1) * (1 + i % 3)
    if i % 5 < 2:
        a, b = b, a
    question = (
        t(f"Team A has {n} players with a mean of {a} points. Team B has {m} with a mean of {b}. "
          "Find the overall average per player.",
          f"ทีม ก มี {n} คน เฉลี่ยคนละ {a} คะแนน ทีม ข มี {m} คน เฉลี่ยคนละ {b} คะแนน "
          "ทั้งสองทีมรวมกันได้คะแนนเฉลี่ยคนละเท่าไร"),
        t(f"There are {n} pupils in room 1 and {m} in room 2. Their class averages are {a} and {b} "
          "respectively. What is the combined mean?",
          f"ห้อง 1 มีนักเรียน {n} คน ห้อง 2 มี {m} คน คะแนนเฉลี่ยของสองห้องคือ {a} และ {b} "
          "ตามลำดับ จงหาคะแนนเฉลี่ยรวม"),
        t(f"Morning session: {n} participants, average score {a}. Afternoon session: {m} "
          f"participants, average score {b}. Compute the weighted average across participants.",
          f"รอบเช้า {n} คน คะแนนเฉลี่ย {a} รอบบ่าย {m} คน คะแนนเฉลี่ย {b} "
          "หาคะแนนเฉลี่ยถ่วงน้ำหนักตามจำนวนคน"),
    )[i % 3]

    def weighted(swap: bool) -> Solution:
        x, y = (m, n) if swap else (n, m)
        rule = (t("Multiply each mean by the size of the opposite group.",
                  "คูณคะแนนเฉลี่ยแต่ละกลุ่มด้วยจำนวนคนของอีกกลุ่ม")
                if swap else t("Multiply each mean by its own group's headcount.",
                               "คูณคะแนนเฉลี่ยแต่ละกลุ่มด้วยจำนวนคนในกลุ่มนั้น"))
        result = (a*x + b*y) // (n+m)
        return Solution(str(result), (
            (rule, f"{a} × {x} = {a*x}, {b} × {y} = {b*y}"),
            (t("Divide the sum of these products by the combined headcount.",
               "นำผลรวมของผลคูณทั้งสองหารด้วยจำนวนคนรวม"),
             f"({a*x} + {b*y}) ÷ ({n} + {m}) = {result}"),
        ))

    equal = Solution(str((a+b)//2), (
        (t("Add the two mean scores without weighting them.", "บวกคะแนนเฉลี่ยทั้งสองค่าโดยไม่ถ่วงน้ำหนัก"),
         f"{a} + {b} = {a+b}"),
        (t("Divide that sum by two.", "นำผลบวกที่ได้หารด้วยสอง"), f"{a+b} ÷ 2 = {(a+b)//2}"),
    ))
    yield Problem(
        "weighted_average", question, weighted(False), equal if i % 4 < 2 else weighted(True),
        t("The two groups took the same test.", "ทั้งสองกลุ่มทำข้อสอบชุดเดียวกัน"),
    )

    # Each list is sorted. Overlapping spans make concatenation in *either*
    # direction distinguishable from the actual merge.
    rng = Random(8300 + i)
    values = sorted(rng.sample(range(1, 100), 5 + i % 3))
    left = [values[0], values[-2]]
    right = [values[1], values[-1]]
    for value in values[2:-2]:
        rng.choice((left, right)).insert(-1, value)
    if rng.randrange(2):
        left, right = right, left
    question = (
        t(f"What does the merge step of merge sort return for {left} and {right}?",
          f"ขั้นตอน merge ใน merge sort จะได้ผลลัพธ์อะไรเมื่อรับ {left} กับ {right}"),
        t(f"Combine the sorted runs {left} and {right} in ascending order.",
          f"รวมข้อมูลที่เรียงแล้วสองชุด {left} และ {right} ให้เรียงจากน้อยไปมาก"),
        t(f"Left input {left}, right input {right}. Give the merged sequence.",
          f"ข้อมูลฝั่งซ้ายคือ {left} ฝั่งขวาคือ {right} ลำดับหลังรวมเป็นอย่างไร"),
    )[i % 3]
    first, second = (left, right) if i % 2 else (right, left)
    join = (t("Copy the whole left run, then the whole right run, in their original order.",
              "คัดลอกข้อมูลฝั่งซ้ายทั้งหมดแล้วต่อด้วยฝั่งขวาทั้งหมด โดยคงลำดับเดิมในแต่ละฝั่ง")
            if i % 2 else t("Copy the whole right run, then the whole left run, in their original order.",
                            "คัดลอกข้อมูลฝั่งขวาทั้งหมดแล้วต่อด้วยฝั่งซ้ายทั้งหมด โดยคงลำดับเดิมในแต่ละฝั่ง"))
    # Web lessons give compare and append distinct IDs. Concatenation has one.
    a, b, taken = left.copy(), right.copy(), []
    while a and b:
        taken.append((a if a[0] < b[0] else b).pop(0))
    merge = Solution(values, (
        (t("Compare the remaining heads and take the smaller each time until a run is empty.",
           "เทียบหัวแถวที่เหลือแล้วหยิบตัวที่น้อยกว่าทีละตัวจนแถวหนึ่งหมด"),
         f"{left}, {right} → {taken}"),
        (t("Append the remaining tail to the selected items.", "นำข้อมูลที่เหลือมาต่อท้ายชุดที่หยิบแล้ว"),
         f"{taken} + {a+b} → {values}"),
    ))
    yield Problem(
        "merge_sort", question, merge,
        single(first + second, join, f"{first} + {second} → {first + second}"),
        t("No input value is repeated.", "ข้อมูลที่ป้อนมาไม่มีค่าซ้ำ"),
    )

    count, price, discount = 2 + (i * 5) % 9, 15 + (17 * i) % 41, 1 + (7 * i) % 13
    question = (
        t(f"A notebook costs {price} baht. I buy {count} and use one {discount}-baht coupon. How much do I pay?",
          f"สมุดเล่มละ {price} บาท ซื้อ {count} เล่ม ใช้คูปองส่วนลด {discount} บาทหนึ่งใบ ต้องจ่ายกี่บาท"),
        t(f"Find the net price in baht for {count} tickets at {price} baht each with a {discount}-baht discount on the order.",
          f"ซื้อตั๋ว {count} ใบ ใบละ {price} บาท ได้ส่วนลดท้ายบิล {discount} บาท ยอดสุทธิกี่บาท"),
        t(f"Receipt in baht: {count} pens, unit price {price}, total discount {discount}. What is the amount due?",
          f"ใบเสร็จระบุปากกา {count} ด้าม ราคาด้ามละ {price} บาท ส่วนลดรวม {discount} บาท ยอดที่ต้องชำระกี่บาท"),
    )[i % 3]
    subtotal = count * price
    base = (t("Multiply the quantity by the unit price to get the subtotal.",
              "คำนวณยอดก่อนปรับราคาโดยนำจำนวนสินค้าคูณราคาต่อหน่วย"),
            f"{count} × {price} = {subtotal}")
    yield Problem(
        "shopping_total", question,
        Solution(str(subtotal - discount), (base, (
            t("Subtract the discount from the subtotal once.", "หักส่วนลดจากยอดก่อนปรับราคาหนึ่งครั้ง"),
            f"{subtotal} - {discount} = {subtotal-discount}"))),
        Solution(str(subtotal + discount), (base, (
            t("Add the discount to the subtotal once.", "บวกส่วนลดเข้ากับยอดก่อนปรับราคาหนึ่งครั้ง"),
            f"{subtotal} + {discount} = {subtotal+discount}"))),
        t("The receipt shows prices in whole baht.", "ราคาในใบเสร็จระบุเป็นจำนวนเต็มบาท"),
    )

    # Ensure there's always a partial load. The quotient alone cannot decide
    # whether to count it when the second rule is missing.
    capacity, full = 4 + (i * 3) % 11, 2 + (7 * i) % 12
    remaining = 1 + i % (capacity - 1)
    items = full * capacity + remaining
    question = (
        t(f"Each carton holds up to {capacity} jars. How many cartons are needed for {items} jars?",
          f"กล่องหนึ่งใส่ขวดได้มากสุด {capacity} ขวด ถ้าต้องบรรจุ {items} ขวด ต้องใช้กี่กล่อง"),
        t(f"How many vans are needed for {items} passengers if each van seats {capacity}?",
          f"ผู้โดยสาร {items} คน รถตู้หนึ่งคันรับได้ {capacity} คน ต้องใช้รถตู้กี่คัน"),
        t(f"Store {items} cards in albums of capacity {capacity}. Find the minimum number of albums.",
          f"เก็บการ์ด {items} ใบในอัลบั้มที่จุได้เล่มละ {capacity} ใบ ต้องมีอัลบั้มอย่างน้อยกี่เล่ม"),
    )[i % 3]
    division = (t("Divide the item count by capacity to obtain a whole quotient and remainder.",
                  "หารจำนวนทั้งหมดด้วยความจุต่อหน่วยเพื่อหาผลหารจำนวนเต็มและเศษ"),
                t(f"{items} ÷ {capacity} = {full} remainder {remaining}",
                  f"{items} ÷ {capacity} ได้ {full} เศษ {remaining}"))
    yield Problem(
        "packing", question,
        Solution(str(full+1), (division, (
            t("For a positive remainder, add one to the quotient.", "ถ้าเศษมากกว่าศูนย์ให้บวกหนึ่งกับผลหาร"),
            f"{remaining} > 0 → {full} + 1 = {full+1}"))),
        Solution(str(full), (division, (
            t("For a positive remainder, keep only the whole quotient.", "ถ้าเศษมากกว่าศูนย์ให้ใช้ผลหารจำนวนเต็มเท่านั้น"),
            t(f"Discard {remaining}, keep {full}", f"ตัดเศษ {remaining} ออก เหลือ {full}")))),
        t("All units have the same capacity.", "ทุกหน่วยมีความจุเท่ากัน"),
    )
