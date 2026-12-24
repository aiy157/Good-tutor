"""Conservative phrase matching for the two local lessons.

Statements are the operations the learner can review and explicitly confirm.
Quotes are literal excerpts and never come from the operation vocabulary.
"""

import re

from .schemas import Belief, Confirmation, Interpretation, Rule, Teaching


OPERATIONS: dict[Rule, tuple[str, ...]] = {
    "equal": ("Add both class averages.", "Divide the sum by two."),
    "weighted": (
        "Multiply each average by its class size.",
        "Add the products and divide by the total number of students.",
    ),
    "concat": ("Put the entire left list before the right list.",),
    "compare": (
        "Compare the first remaining items and take the smaller one each time.",
        "Append the remaining items when one list is empty.",
    ),
    "unknown": (),
}


def _match(pattern: str, text: str) -> str:
    found = re.search(pattern, text, re.IGNORECASE)
    return found[0].strip() if found else ""


def _average(text: str) -> tuple[Rule, tuple[str, ...]]:
    add = _match(
        r"\b(?:add|sum|combine)\b[^.,;!?\n]{0,48}?\b(?:means?|averages?)\b"
        r"|\b(?:add|sum)\s+(?:them|both|the two)(?:\s+(?:together|up))?\b"
        r"|(?:บวก|รวม)[^.,;!?\n]{0,28}?เฉลี่ย|(?:ค่า|คะแนน)?เฉลี่ย[^.,;!?\n]{0,30}?(?:บวก|รวม)กัน"
        r"|(?:บวก|รวม)(?:ทั้ง)?สอง(?:ค่า|ห้อง)?(?:เข้า)?กัน"
        r"|(?<!\w)(?:\(\s*)?(?:[ab]|[0-9]+)\s*\+\s*(?:[ab]|[0-9]+)(?:\s*\))?", text,
    )
    halve = _match(
        r"\b(?:divide(?:d)?(?:\s+(?:it|them|the\s+(?:result|total|sum)))?\s+by\s+|over\s+)(?:two|2)\b"
        r"|หาร\s*(?:ด้วย)?\s*(?:สอง|2)(?![0-9])|[/÷]\s*2(?![0-9])", text,
    )
    simple_mean = _match(
        r"\b(?:average|mean of)\s+(?:the\s+)?(?:(?:two|both|class|group|two class)\s+){0,3}(?:averages|means)\b"
        r"|(?:เฉลี่ย|ค่าเฉลี่ยของ)[^.,;!?\n]{0,18}ค่าเฉลี่ย", text,
    )
    multiply = _match(
        r"\b(?:multiply|times|weight|weighted|scale)\b[^.,;!?\n]{0,76}?"
        r"(?:sizes?|counts?|students?|people|members?|enrol+ment|frequenc(?:y|ies)|weights?)\b"
        r"|\buse group sizes?\b"
        r"|(?:คูณ|ถ่วงน้ำหนัก)[^.,;!?\n]{0,42}?(?:จำนวน(?:นักเรียน|คน|สมาชิก)?|ขนาด|น้ำหนัก)"
        r"|\b(?:means?|averages?)\s*[×*]\s*(?:(?:class|group)\s+)?(?:sizes?|counts?|weights?)\b", text,
    )
    divide_total = _match(
        r"\b(?:divide(?:d)?|over)\b[^.,;!?\n]{0,76}?(?:students?|people|members?|"
        r"(?:combined|total)\s+(?:size|weight|count|population)|sum of (?:the )?weights)\b"
        r"|หาร[^.,;!?\n]{0,30}?(?:จำนวน(?:คน|นักเรียน|สมาชิก)|น้ำหนัก)(?:ทั้งหมด|รวม)?"
        r"|[/÷]\s*(?:total (?:size|students?|count|weight)|จำนวนนักเรียนทั้งหมด)", text,
    )
    # In this vocabulary weighting by a group size is itself an explicit rule.
    by_size = _match(
        r"\bweight(?:ed|ing)?\b[^.,;!?\n]{0,40}?\bby\b[^.,;!?\n]{0,40}?(?:sizes?|students?|counts?|people)\b"
        r"|ถ่วงน้ำหนักตาม(?:ขนาด|จำนวน)(?:ห้อง|กลุ่ม|นักเรียน|คน)?", text,
    )
    if halve and (multiply or divide_total) or _match(
        r"\b(?:if|when)\b[^.,;!?\n]{0,64}?\b(?:same|equal)\b|(?:ถ้า|เมื่อ)[^.,;!?\n]{0,48}?เท่ากัน", text,
    ):
        return "unknown", ()
    if multiply and divide_total:
        return "weighted", (multiply, divide_total)
    if by_size:
        return "weighted", (by_size, by_size)
    if add and halve:
        return "equal", (add, halve)
    if simple_mean and not (multiply or divide_total):
        return "equal", (simple_mean, halve or simple_mean)
    return "unknown", (multiply or add or halve or divide_total,)


def _merge(text: str) -> tuple[Rule, tuple[str, ...]]:
    if _match(r"\bright\s+(?:(?:side|list|array)\s+)?(?:then|first|before)\b|ขวาก่อน", text):
        return "unknown", ()
    join = _match(
        r"\b(?:concatenat(?:e|ing)|append the (?:whole )?right|put (?:the )?left (?:first|before))\b[^.,;!?\n]{0,60}"
        r"|\b(?:join|attach|put|copy|place)\b[^.,;!?\n]{0,34}?\bleft\b[^.,;!?\n]{0,40}?\bright\b"
        r"|\bleft\s*\+\s*right\b|(?:นำ|เอา|เรียง|วาง|ต่อ)?[^.,;!?\n]{0,15}?ซ้าย[^.,;!?\n]{0,30}?(?:ต่อ|ตามด้วย|ก่อน)[^.,;!?\n]{0,16}?ขวา"
        r"|ต่อ(?:อาร์เรย์|สองฝั่ง|สองชุด|สองลิสต์)?(?:เข้า)?กัน(?:โดยวางฝั่งซ้ายก่อน)?", text,
    )
    take = _match(
        r"\b(?:take|pick|choose|move|select|pop|keep|use|append|remove|output|add)\b[^.,;!?\n]{0,38}?"
        r"\b(?:smaller|smallest|lesser|lower|minimum|min)\b"
        r"|(?:หยิบ|เลือก|นำ|เอา|ดึง|ใส่)[^.,;!?\n]{0,24}?(?:น้อยกว่า|เล็กกว่า|ต่ำกว่า|น้อยสุด|น้อยที่สุด)", text,
    )
    heads = _match(
        r"\b(?:heads?|fronts?|first|leading|next|pointers?)\b|(?:ตัวหน้า|ตัวแรก|หัว|หน้าสุด|ตัวถัดไป)", text,
    )
    rest = _match(
        r"\b(?:take|copy|append|add|move|include|attach|use|keep|output|place|put)\b"
        r"(?:\s+(?:all|the|any|what|is|one|items?|values?|other)){0,5}\s+"
        r"(?:remainder|remaining|rest|leftovers?|tail|remains?|left|side)\b"
        r"|(?:ต่อ|เพิ่ม|ใส่|เติม|เอา|นำ|หยิบ)[^.,;!?\n]{0,28}?เหลือ", text,
    )
    if join and take:
        return "unknown", ()
    if join:
        return "concat", (join,)
    if take and heads and rest:
        return "compare", (take, rest)
    return "unknown", (take or heads or rest,)


def interpret(teaching: Teaching) -> Interpretation:
    text = teaching.text
    # Avoid guessing which side of a correction, negation or exception to use.
    if _match(r"\b(?:never|not|don't|don’t|instead of|unless|only if)\b|ไม่ควร|ห้าม|(?:อย่า|ไม่)(?:นำ|หาร|บวก|ต่อ)", text):
        return Interpretation(rule="unknown", beliefs=[])
    rule, spans = _average(text) if teaching.topic == "average" else _merge(text)
    if rule == "unknown":
        fragments = [Belief(id="B1", statement=q, quote=q) for q in spans if q]
        return Interpretation(rule="unknown", beliefs=fragments)
    return _build(rule, spans)


def _build(rule: Rule, quotes: tuple[str, ...] = ()) -> Interpretation:
    beliefs = [
        Belief(id=f"B{i + 1}", statement=statement, quote=quotes[i] if quotes else "")
        for i, statement in enumerate(OPERATIONS[rule])
    ]
    return Interpretation(rule=rule, beliefs=beliefs)


def confirmed(teaching: Confirmation) -> Interpretation:
    suggestion = interpret(teaching)
    if suggestion.rule == teaching.rule:
        return suggestion
    # A deliberate selection is teaching in its own right. Leave its typed
    # evidence blank to prevent falsely highlighting the original statement.
    return _build(teaching.rule)
