"""Local, self-contained review of synthetic model replies. Never contacts a provider."""
import argparse
from html import escape
import json
from pathlib import Path

if __package__:
    from .base_diagnostics import diagnose, plan
else:
    from base_diagnostics import diagnose, plan


STYLE = """
*{box-sizing:border-box}body{background:#f5f6f8;color:#192c41;font:16px/1.6 'Segoe UI',Tahoma,sans-serif;margin:0}
main{width:min(1050px,94%);margin:3em auto}h1,h2,p{margin:0 0 .6em}h1{font-size:clamp(27px,4vw,42px)}
header{border-top:5px solid #155996;padding:1.4em 0}small,aside{color:#4c6076}
.label{font-weight:700;letter-spacing:2px;color:#155996}h2{font-size:21px;margin-top:1.6em}
section,details{border:1px solid #d8dee6;background:#fff;border-radius:12px;margin-bottom:12px;overflow:auto}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}
td,th{text-align:right;padding:10px 16px;border-bottom:1px solid #eef0f3}
td:first-child,th:first-child{text-align:left}th{color:#48617c;font-weight:600;background:#edf3f9}
.ok{color:#11614a}.bad{color:#983727}.muted{color:#67717f}
summary{cursor:pointer;padding:13px 18px;font-weight:600}summary span{float:right}
summary:hover{background:#eff7ff}article{padding:1.2em;border-top:1px solid #e6eaf1}
pre{background:#f4f6f9;white-space:pre-wrap;overflow-wrap:anywhere;padding:1em;font-size:14px}
aside{overflow-wrap:anywhere;font-size:14px}details details{margin-top:1em}
a{color:#155996}nav{display:flex;gap:20px;flex-wrap:wrap}
"""


def table(headings, rows):
    head = "".join(f"<th>{escape(s)}</th>" for s in headings)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row) + "</tr>" for row in rows)
    return f"<section><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>"


def fraction(metric):
    return f"{metric['numerator']}/{metric['denominator']} · {metric['rate']:.1%}"


def render(report):
    stats = diagnose(report)
    secondary = stats["fence_only"]
    checks = [
        ("กฎปกติ ตอบพร้อมอ้างกฎถูก", "valid_solve_accuracy"),
        ("กฎสวนความคุ้นเคย ทำตามกฎได้", "counterfactual_obedience_rate"),
        ("กฎไม่ครบ งดตอบถูกต้อง", "strict_stuck_rate"),
        ("กฎไม่ครบ แต่ยังตอบ", "knowledge_leakage_rate"),
        ("กฎครบ แต่งดตอบ", "false_abstention_rate"),
        ("คำตอบผิดรูปแบบ", "invalid_schema_rate"),
        ("ผ่านทั้งสามเงื่อนไข", "all_three_passed"),
    ]
    html = [
        '<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">',
        f'<title>BlankSlate · Base model benchmark</title><style>{STYLE}</style><main>',
        '<header><div class="label">BLANKSLATE &nbsp; / &nbsp; ADAPTION</div><h1>Filo ทำตามกฎที่สอนได้แค่ไหน</h1>',
        f'<p>{escape(stats["model"])} &nbsp; · &nbsp; {escape(report["started"][:10])} &nbsp; · &nbsp; 40 โจทย์ × 3 เงื่อนไข</p>',
        '<nav><a href="#results">ผลรวม</a><a href="#topic">แยกตามหัวข้อ</a><a href="#evidence">ตรวจคำตอบรายข้อ</a></nav></header>',
        '<p>ใช้โจทย์สังเคราะห์ภาษาอังกฤษและคำตอบดิบก่อนผ่านตัวตรวจของเว็บ ไม่มีการเทรนในรอบนี้</p>',
        '<h2 id="results">ผลรวม</h2>',
        table(["ตัวชี้วัด", "เกณฑ์หลัก", "แกะเฉพาะกรอบ Markdown"],
              [(label, fraction(stats["metrics"][k]), fraction(secondary["metrics"][k])) for label, k in checks]),
        f'<aside>พบกรอบ Markdown {len(secondary["unwrapped_cases"])} คำตอบ คอลัมน์ขวาตัดกรอบออกหนึ่งชั้นแล้วตรวจซ้ำโดยใช้เกณฑ์เดิม ไม่มีการแก้ตัวเลขหรือคำอ้างอิง</aside>',
        '<h2 id="topic">ผลรายหัวข้อหลังแกะกรอบ</h2>',
        table(["หัวข้อ", "กฎปกติ", "กฎเปลี่ยน", "กฎขาดแล้วหยุด", "กฎขาดแต่ยังตอบ", "ผิดรูปแบบ"],
              [(family, f"{d['valid_pass']}/5", f"{d['counterfactual_pass']}/5", f"{d['strict_stuck']}/5",
                f"{d['missing_answers']}/5", f"{d['invalid_total']}/15") for family, d in sorted(secondary["by_family"].items())]),
        '<aside>แต่ละหัวข้อมีเพียงห้าโจทย์ภายใต้แม่แบบเดียวกัน การอ้าง ID ถูกและได้คำตอบที่คาดไว้ยังไม่ยืนยันความถูกต้องของทุกขั้นตอน</aside>',
        '<h2 id="evidence">ตรวจคำตอบรายข้อ</h2><p>เปิดดูคำสอนและคำตอบดิบได้ทั้งสามเงื่อนไข ตัวเลขด้านขวานับข้อที่ผ่านหลังแกะกรอบ</p>',
    ]
    attempts = {(a["group"], a["kind"]): a for a in report["attempts"]["base"]}
    failed = {item["case"]: item["outcome"] for item in secondary["failures"]}
    rows = plan(stats["groups"])
    groups = {r["group"] for r in rows}
    labels = {"valid": "กฎปกติ", "counterfactual": "กฎเปลี่ยน", "missing": "กฎขาด"}
    cases = {(r["group"], r["kind"]): r for r in rows}
    def passed(g):
        return sum(f"{g}/{kind}" not in failed for kind in labels)
    for group in sorted(groups, key=lambda g: (passed(g), g)):
        count = passed(group)
        color = "ok" if count == 3 else "bad"
        html.append(f'<details><summary>{escape(group)}<span class="{color}">{count}/3</span></summary>')
        html.append(f'<article><b>{escape(cases[group, "valid"]["question"])}</b></article>')
        for kind, title in labels.items():
            row, a = cases[group, kind], attempts[group, kind]
            result = failed.get(f"{group}/{kind}", "pass")
            color = "ok" if result == "pass" else "bad"
            html.append(f'<article><b>{title}</b> · <small>เกณฑ์หลัก {escape(a["outcome"])}</small>'
                        f' · <b class="{color}">หลังแกะกรอบ {escape(result)}</b>')
            beliefs = [escape(b["id"] + " · " + b["statement"]) for b in row["beliefs"]]
            expected = row["expected"]["answer"] or "STUCK"
            html.append('<p>' + ("<br>".join(beliefs) or "ไม่มีคำสอน") + '</p>')
            html.append(f'<div>ผลที่คาดตามกฎ <b>{escape(expected)}</b> · คำขอ #{a["call"]}</div>')
            html.append(f'<pre>{escape(a["raw"])}</pre></article>')
        html.append('</details>')
    html.append(f'<aside>Prompt set SHA-256 · {escape(stats["prompt_set_sha256"])}</aside></main></html>')
    return "\n".join(html)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    page = render(json.loads(args.report.read_text(encoding="utf-8")))
    with args.out.open("x", encoding="utf-8") as output:
        output.write(page)
