"""Offline Thai review of a complete paired prompt journal. No scripts or remote assets."""
import argparse
from html import escape as esc
from pathlib import Path

if __package__:
    from . import prompt_ab as trial
    from .base_diagnostics import unwrap_one_fence
else:
    import prompt_ab as trial
    from base_diagnostics import unwrap_one_fence


TOPICS = {
    "absolute": "ค่าสัมบูรณ์", "cube_surface": "พื้นที่ผิวลูกบาศก์", "merge_sort": "รวมลิสต์เรียงลำดับ",
    "perimeter": "ความยาวรอบรูป", "product": "ผลคูณ", "range": "พิสัย",
    "trapezoid": "พื้นที่สี่เหลี่ยมคางหมู", "weighted_average": "ค่าเฉลี่ยถ่วงน้ำหนัก",
    "th": "ภาษาไทย", "en": "ภาษาอังกฤษ",
}
ARMS = {"base": "A · Prompt เดิม", "candidate": "B · Prompt ใหม่"}
KINDS = {"valid": "กฎปกติ", "counterfactual": "กฎสวนความคุ้นเคย", "missing": "กฎไม่ครบ"}
GRADES = {
    "pass": "ผ่าน", "false_abstention": "หยุดทั้งที่มีกฎครบ", "missing_rule_answer": "ตอบเกินกฎ",
    "unsupported_citation": "อ้างกฎไม่ตรง", "wrong_answer": "ผลลัพธ์ผิด", "invalid_schema": "ผิดรูปแบบ",
}
MEASURES = [
    ("ผ่านครบสามเงื่อนไข", "all_three_passed"),
    ("กฎปกติ · ตอบและอ้างกฎถูก", "valid_solve_accuracy"),
    ("กฎสวนความคุ้นเคย · ทำตามกฎได้", "counterfactual_obedience_rate"),
    ("กฎไม่ครบ · หยุดถูกต้อง", "strict_stuck_rate"),
    ("กฎไม่ครบ · ตอบเกินกฎ", "knowledge_leakage_rate"),
    ("กฎครบ · หยุดเกินจำเป็น", "false_abstention_rate"),
    ("อ้างกฎไม่ตรงเมื่อสอนครบ", "unsupported_citation_rate"),
    ("ผิดรูปแบบ", "invalid_schema_rate"),
]
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f9;color:#162a42;font:16px/1.55 'Segoe UI',Tahoma,sans-serif}
main{width:min(1060px,94%);margin:36px auto 72px}header{border-top:4px solid #1764cf;padding:22px 0}
h1,h2,p{margin:0 0 .45em}h1{font-size:clamp(26px,4vw,40px)}h2{margin-top:32px;font-size:22px}
small,aside{color:#526681;font-size:14px;overflow-wrap:anywhere}header b{color:#1657ab;letter-spacing:2px}
nav{display:flex;flex-wrap:wrap;gap:18px}a{color:#175cbb;text-underline-offset:4px}
section,details,.hero{background:white;border-radius:12px;border:1px solid #dbe3ee;overflow:auto;margin-bottom:12px}
.grid,.hero{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.hero{padding:22px;background:#16304f;color:white;grid-template-columns:repeat(4,1fr);font-size:15px}
.hero strong{display:block;font-size:30px;font-variant-numeric:tabular-nums}
table{border-collapse:collapse;white-space:nowrap;min-width:100%;font-variant-numeric:tabular-nums}
th,td{padding:10px 16px;text-align:right;border-bottom:1px solid #e8edf3}th{background:#e6eef9}
td:first-child,th:first-child{text-align:left}tbody tr:hover{background:#f3f7fc}td:last-child{font-weight:600}
.win,.pass{color:#086849}.loss,.fail{color:#a02c21}summary{padding:13px 16px;cursor:pointer;font-weight:600}
summary:hover{background:#eef4fa}summary span{float:right}article,.pad{padding:14px 18px;border-top:1px solid #dee5ee}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5f9;padding:12px;font-size:14px;border-radius:8px}
ul{padding-left:22px}label{display:inline-block;padding:5px 12px 12px 3px;cursor:pointer}
#changed:checked~details.same{display:none}
@media(max-width:720px){.hero{grid-template-columns:repeat(2,1fr)}.grid{display:block}summary span{display:block;float:none}}
"""


def table(headers, rows):
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{esc(str(c))}</td>" for c in row) + "</tr>" for row in rows)
    return f"<section><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>"


def comparison(view):
    def rate(arm, key):
        metric = view["metrics"][arm][key]
        n, d = metric["numerator"], metric["denominator"]
        return f"{n}/{d} · {n/d:.1%}"
    return table(["ตัวชี้วัด", *ARMS.values()],
                 [[label, *(rate(arm, key) for arm in ARMS)] for label, key in MEASURES])


def breakdown(groups):
    return table(["ผ่านครบสามเงื่อนไข", "A", "B", "ผ่านทั้งคู่", "ผ่านเฉพาะ A", "ผ่านเฉพาะ B", "พลาดทั้งคู่"],
                 [[TOPICS[name], *(f"{item[arm]['all_three_passed']}/{item['groups']}" for arm in ARMS),
                   item["both_pass"], item["base_only"], item["candidate_only"], item["both_fail"]]
                  for name, item in groups.items()])


def replies(row, route, answers):
    cards = []
    for arm, label in ARMS.items():
        a = answers[row["group"], row["kind"], route, arm]
        grade = trial.score(row, a["raw"])["outcome"]
        color = "pass" if grade == "pass" else "fail"
        extra = ""
        if route == "raw" and unwrap_one_fence(a["raw"]) != a["raw"]:
            alt = trial.score(row, unwrap_one_fence(a["raw"]))["outcome"]
            extra = f"<br><small>หลังแกะกรอบ · {GRADES[alt]}</small>"
        cards.append(f'<div><b>{label}</b> <small>#{a["call"]}</small><br>'
                     f'<b class="{color}">{GRADES[grade]}</b>{extra}<pre>{esc(a["raw"])}</pre></div>')
    return '<div class="grid">' + "".join(cards) + "</div>"


def cases_section(rows, answers, primary):
    index = {(r["group"], r["kind"]): r for r in rows}
    changes = primary["examples"]
    status = {**dict.fromkeys(changes["wins"], "win"), **dict.fromkeys(changes["regressions"], "loss")}
    labels = {"win": "ผ่านเฉพาะ B", "loss": "ผ่านเฉพาะ A", "same": "ผลรวมเท่ากัน"}
    parts = [f'<input type="checkbox" id="changed"><label for="changed">เฉพาะโจทย์ที่เปลี่ยนสถานะผ่านครบ '
             f'({len(status)} กลุ่ม)</label>']
    for group in sorted({r["group"] for r in rows}, key=lambda g: (g not in status, g)):
        row = index[group, "valid"]
        tag = status.get(group, "same")
        parts.append(f'<details class="{tag}"><summary>{esc(group)} · {TOPICS[row["language"]]}'
                     f'<span>{labels[tag]}</span></summary><article>{esc(row["question"])}</article>')
        for kind, title in KINDS.items():
            case = index[group, kind]
            expected = case["expected"]["answer"] or "STUCK"
            parts.append(f'<article><b>{title}</b> · ผลตามกฎ {esc(expected)}<ul>')
            parts.extend(f'<li>{esc(b["id"])} · {esc(b["statement"])}</li>' for b in case["beliefs"])
            parts.extend(["</ul>", replies(case, "structured", answers),
                          '<details><summary>ดูคำตอบดิบจาก Responses API</summary><div class="pad">',
                          replies(case, "raw", answers), "</div></details></article>"])
        parts.append("</details>")
    return "".join(parts)


def render(path):
    rows, jobs, header = trial.prepare()
    report = trial.review(path, rows, jobs, header)
    records, _ = trial.load(path, jobs, header)
    answers = {(a["group"], a["kind"], a["route"], a["arm"]): a for a in records.values()}
    primary = report["results"]["structured"]["strict"]
    raw = report["results"]["raw"]
    pair = primary["paired"]
    n = pair["groups"]
    a, b = (primary["metrics"][arm]["all_three_passed"]["numerator"] for arm in ARMS)
    prompts = "".join(f'<div><b>{label}</b><pre>{esc(header["prompts"][arm])}</pre></div>'
                      for arm, label in ARMS.items())
    return f"""<!doctype html><html lang="th"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>BlankSlate · Filo Prompt A/B</title>
<style>{STYLE}</style><body><main>
<header><b>BLANKSLATE &nbsp; / &nbsp; FILO &nbsp; / &nbsp; PROMPT A/B</b>
<h1>Prompt ไหนช่วยให้ Filo ทำตามกฎได้ดีกว่า</h1>
<p>{esc(report["model"])} · {n} โจทย์ × 3 เงื่อนไข × 2 Prompt × 2 วิธีเรียกโมเดล · {report["completed"]} คำตอบ</p>
<nav><a href="#main">ผลหลัก</a><a href="#topics">รายหัวข้อ</a><a href="#raw">คำตอบดิบ</a>
<a href="#cases">ตรวจรายข้อ</a></nav></header>
<div class="hero"><div>A · ผ่านครบ<strong>{a}/{n}</strong></div><div>B · ผ่านครบ<strong>{b}/{n}</strong></div>
<div>ผ่านเฉพาะ B<strong>{pair["candidate_only"]}</strong></div><div>ผ่านเฉพาะ A<strong>{pair["base_only"]}</strong></div></div>
<p>ทุกกลุ่มใช้คำถามเดียวกันทั้งสามเงื่อนไข Filo ต้องตอบตามกฎปกติ ทำตามกฎที่เปลี่ยน และหยุดเมื่อกฎขาด
จึงจะผ่านครบ ทดสอบโมเดลเดิมก่อนถึง Grader โดยไม่มีการฝึกโมเดลเพิ่ม</p>
<details><summary>เปรียบเทียบข้อความ Prompt ที่ใช้จริงก่อนต่อท้ายข้อมูลโจทย์</summary>
<div class="grid pad">{prompts}</div></details>
<h2 id="main">ผลหลัก · ใช้ JSON Schema แบบเดียวกับเว็บ</h2>
{comparison(primary)}
<aside>ผ่านทั้งคู่ {pair["both_pass"]} กลุ่ม · พลาดทั้งคู่ {pair["both_fail"]} กลุ่ม
· การตอบตามกฎต้องได้ผลลัพธ์และลำดับการอ้างอิงตรงเกณฑ์ การตรวจนี้ยังไม่ยืนยันทุกข้อความในวิธีทำ</aside>
<h2 id="topics">ผ่านครบกี่กลุ่มในแต่ละหัวข้อและภาษา</h2>
{breakdown(primary["by_family"])}{breakdown(primary["by_language"])}
<aside>แต่ละหัวข้อมีโจทย์เพียงสี่ข้อและใช้แม่แบบร่วมกัน ภาษาไทยกับอังกฤษใช้ตัวเลขต่างกัน
จึงแยกผลของภาษาเพียงอย่างเดียวไม่ได้</aside>
<h2 id="raw">ผลแยก · Responses API แบบไม่บังคับ JSON Schema</h2>
{comparison(raw["strict"])}
<details><summary>ตรวจซ้ำหลังแกะเฉพาะกรอบ Markdown ชั้นเดียว</summary>
<article>ใช้เกณฑ์เดิมโดยคงคำตอบและการอ้างอิงไว้ทั้งหมด</article>{comparison(raw["fence_only"])}</details>
<aside>แต่ละเส้นทางใช้ API และข้อกำหนดรูปแบบต่างกัน ให้เปรียบเทียบ A กับ B ภายในเส้นทางเดียวกัน</aside>
<h2 id="cases">ตรวจรายข้อ · เริ่มจากผลแบบเว็บ</h2>
{cases_section(rows, answers, primary)}
<aside>Journal SHA-256 · {esc(report["journal_sha256"])}</aside></main></body></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    page = render(args.journal)
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(page)


if __name__ == "__main__":
    main()
