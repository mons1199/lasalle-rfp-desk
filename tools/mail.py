#!/usr/bin/env python3
"""RFP Desk 알림 메일 만들기.
사용법:
  python3 tools/mail.py digest --data data.json --prev prev.json --lang ko --out mail_ko.html
      prev.json = meta/sent 의 items ({id:{stage,result,deadline}})
      표준출력 첫 줄에 제목, 변경이 없으면 'NOCHANGE' 출력
  python3 tools/mail.py welcome --data data.json --lang ko --out welcome_ko.html
  python3 tools/mail.py bye --lang ko --out bye_ko.html
"""
import json, argparse, html, datetime, re

SITE = "https://mons1199.github.io/lasalle-rfp-desk/"
NAVY, INK, MUTE, LINE, BG = "#0b1226", "#14213d", "#66718a", "#e6eaf2", "#f3f5fa"
BLUE, VIO, GRN, ORG = "#3d6bff", "#7b5cff", "#12a150", "#e8741a"
FONT = "-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo','Malgun Gothic','Segoe UI',Roboto,sans-serif"

T = {
 "ko": dict(brand="RFP Desk", tag="국내 기관 부동산 위탁운용사 공고 알림", new="새 공고", sel="선정 결과", chg="변경",
   newH="새로 올라온 공고", selH="선정 결과 발표", chgH="바뀐 내용", wait="결과 대기 중", open="대시보드 열기",
   strat="전략", size="규모", dl="마감", posted="공고일", src="원문 보기", mgr="선정 운용사", ov="해외", dom="국내",
   foot="평일 아침 확인 후, 바뀐 점이 있을 때만 보내드립니다.", unsub="알림 해지: 사이트의 ‘메일 알림’ → ‘알림 해지’",
   lead=lambda a,b,c: " · ".join(x for x in [f"새 공고 {a}건" if a else "", f"선정 결과 {b}건" if b else "", f"변경 {c}건" if c else ""] if x),
   subj=lambda s,d: f"[RFP Desk] {s} ({d})", stage="단계", deadline="마감일", result="결과", none="없음",
   wT="메일 알림이 켜졌어요", wP="평일 아침 확인 후 아래 내용이 바뀌면 이 주소로 알려드립니다.",
   wL=["새 부동산 위탁운용사 공고 — 해외 블라인드 먼저", "선정 결과와 선정 운용사", "마감일·진행 단계 변경"],
   wS="[RFP Desk] 메일 알림이 신청되었습니다", stats="현재 트래킹", tot="전체 공고", done="선정 완료", pend="결과 대기",
   bT="메일 알림이 해지되었어요", bP="더 이상 RFP Desk 알림 메일을 보내지 않습니다. 언제든 사이트에서 다시 신청할 수 있어요.", bS="[RFP Desk] 메일 알림이 해지되었습니다",
   STG={"접수중":"접수중","심사중":"심사중","선정완료":"선정완료","마감":"마감"}),
 "en": dict(brand="RFP Desk", tag="Korean institutional real estate manager RFP alerts", new="New RFPs", sel="Selections", chg="Updates",
   newH="New RFPs", selH="Selection results", chgH="What changed", wait="Awaiting results", open="Open dashboard",
   strat="Strategy", size="Size", dl="Deadline", posted="Posted", src="Source", mgr="Selected", ov="Overseas", dom="Domestic",
   foot="Checked weekday mornings (KST); sent only when something changes.", unsub="Unsubscribe: site → ‘Email alerts’ → ‘Unsubscribe’",
   lead=lambda a,b,c: " · ".join(x for x in [f"{a} new RFP{'s'*(a>1)}" if a else "", f"{b} selection{'s'*(b>1)}" if b else "", f"{c} update{'s'*(c>1)}" if c else ""] if x),
   subj=lambda s,d: f"[RFP Desk] {s} ({d})", stage="Stage", deadline="Deadline", result="Result", none="none",
   wT="Email alerts are on", wP="We check every weekday morning (KST) and email you only when something changes.",
   wL=["New real estate manager RFPs — overseas blind funds first", "Selection results and winning managers", "Deadline and stage changes"],
   wS="[RFP Desk] You're subscribed to email alerts", stats="Now tracking", tot="RFPs", done="Selected", pend="Pending",
   bT="You're unsubscribed", bP="You won't receive RFP Desk emails anymore. You can subscribe again from the site anytime.", bS="[RFP Desk] You're unsubscribed",
   STG={"접수중":"Open","심사중":"Under review","선정완료":"Selected","마감":"Closed"}),
}
E = html.escape

def F(n, k, lang):
    return (n.get(k + "En") or n.get(k) or "") if lang == "en" else (n.get(k) or "")

def short(inst):
    return re.sub(r"\(.*?\)", "", inst).replace(" 기금운용본부", "").strip()

def instname(n, lang):
    return n.get("instEn") if lang == "en" and n.get("instEn") else short(n.get("inst", ""))

def managers(n, lang):
    r = F(n, "result", lang)
    if not r or n.get("stage") != "선정완료":
        return [], r
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", r)
    main, note = (m.group(1), m.group(2)) if m else (r, "")
    main = re.sub(r"\s*(우선협상대상자|선정|– preferred bidders?|selected)\s*$", "", main, flags=re.I)
    return [x.strip() for x in re.split(r"[·,&]| and ", main) if x.strip()], note

def fd(d):
    return d.replace("-", ".") if d else "–"

def dday(d):
    if not d: return ""
    try:
        k = (datetime.date.fromisoformat(d) - datetime.date.today()).days
    except Exception:
        return ""
    return "D-Day" if k == 0 else (f"D-{k}" if k > 0 else "")

def badge(txt, fg, bg):
    return f'<span style="display:inline-block;font-size:11px;font-weight:700;line-height:18px;padding:0 8px;border-radius:9px;color:{fg};background:{bg};white-space:nowrap">{E(txt)}</span>'

def chip(txt):
    return f'<span style="display:inline-block;margin:0 4px 4px 0;font-size:12.5px;font-weight:700;line-height:24px;padding:0 10px;border-radius:6px;color:#0b5a2e;background:#e3f6ea;border:1px solid #bfe8cd;white-space:nowrap">{E(txt)}</span>'

def shell(lang, title, lead_html, body, stats=None):
    t = T[lang]
    st = ""
    if stats:
        cells = "".join(f'<td align="center" style="padding:10px 4px"><div style="font:700 22px/1 {FONT};color:{c}">{v}</div><div style="font:500 11px/1.4 {FONT};color:{MUTE};margin-top:4px">{E(k)}</div></td>' for k, v, c in stats)
        st = f'<tr><td style="padding:0 28px"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:{BG};border-radius:12px"><tr>{cells}</tr></table></td></tr>'
    return f'''<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>{E(title)}</title></head>
<body style="margin:0;padding:0;background:#e9edf5">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{E(re.sub("<[^>]+>","",lead_html))}</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#e9edf5"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="600" cellspacing="0" cellpadding="0" style="width:100%;max-width:600px;background:#ffffff;border-radius:16px;overflow:hidden;font-family:{FONT};color:{INK}">
<tr><td bgcolor="{NAVY}" style="background:{NAVY};background-image:linear-gradient(135deg,#0b1226 0%,#1a2a6c 60%,#4b3bb8 100%);padding:26px 28px 24px">
 <table role="presentation" cellspacing="0" cellpadding="0"><tr>
  <td style="width:34px;height:34px;border-radius:9px;background:{BLUE};background-image:linear-gradient(135deg,{BLUE},{VIO});color:#fff;font:800 17px/34px {FONT};text-align:center">R</td>
  <td style="padding-left:10px;font:700 15px/1.2 {FONT};color:#fff">{t["brand"]}<div style="font:500 11px/1.4 {FONT};color:#aab6d8">{E(t["tag"])}</div></td></tr></table>
 <div style="font:700 22px/1.35 {FONT};color:#fff;margin-top:20px">{E(title)}</div>
 <div style="font:500 14px/1.5 {FONT};color:#c9d3ee;margin-top:6px">{lead_html}</div>
</td></tr>
<tr><td style="height:20px"></td></tr>
{st}
{body}
<tr><td align="center" style="padding:8px 28px 28px"><a href="{SITE}" style="display:inline-block;background:{BLUE};background-image:linear-gradient(135deg,{BLUE},{VIO});color:#fff;text-decoration:none;font:700 14px/1 {FONT};padding:14px 26px;border-radius:999px">{E(t["open"])} →</a></td></tr>
<tr><td style="padding:16px 28px 22px;border-top:1px solid {LINE};font:400 11.5px/1.6 {FONT};color:#8a94a8">{E(t["foot"])}<br>{E(t["unsub"])}</td></tr>
</table></td></tr></table></body></html>'''

def section(title, color, inner):
    return f'''<tr><td style="padding:14px 28px 4px"><table role="presentation" cellspacing="0" cellpadding="0"><tr><td style="width:4px;background:{color};border-radius:2px"></td><td style="padding-left:9px;font:700 15px/1.3 {FONT};color:{INK}">{E(title)}</td></tr></table></td></tr>
<tr><td style="padding:6px 28px 6px">{inner}</td></tr>'''

def card(n, lang, extra="", accent=LINE):
    t = T[lang]
    ov = n.get("region") == "해외"
    rg = badge(t["ov"] if ov else t["dom"], "#5a3fd6" if ov else "#2457d6", "#efeaff" if ov else "#e8efff")
    url = n.get("url") or ""
    tt = E(F(n, "title", lang))
    tt = f'<a href="{E(url)}" style="color:{INK};text-decoration:none">{tt}</a>' if url.startswith("http") else tt
    dd = dday(n.get("deadline", ""))
    meta = []
    if F(n, "strategy", lang): meta.append((t["strat"], E(F(n, "strategy", lang))))
    if F(n, "size", lang): meta.append((t["size"], E(F(n, "size", lang))))
    meta.append((t["dl"], fd(n.get("deadline", "")) + (f' <b style="color:{ORG}">{dd}</b>' if dd else "")))
    rows = "".join(f'<tr><td style="font:500 12px/1.6 {FONT};color:{MUTE};width:56px;vertical-align:top">{k}</td><td style="font:500 12.5px/1.6 {FONT};color:{INK}">{v}</td></tr>' for k, v in meta)
    src = f'<a href="{E(url)}" style="font:600 12px {FONT};color:{BLUE};text-decoration:none">{E(t["src"])} ↗</a>' if url.startswith("http") else ""
    return f'''<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 10px;border:1px solid {LINE};border-left:3px solid {accent};border-radius:10px"><tr><td style="padding:14px 16px">
<div style="margin-bottom:6px">{rg} <span style="font:600 12px {FONT};color:{MUTE};margin-left:4px">{E(instname(n, lang))}</span></div>
<div style="font:700 15px/1.45 {FONT};color:{INK};margin-bottom:8px">{tt}</div>
{extra}
<table role="presentation" cellspacing="0" cellpadding="0" width="100%">{rows}</table>
<div style="margin-top:8px">{src}</div></td></tr></table>'''

def load(p):
    d = json.load(open(p, encoding="utf-8"))
    return d.get("rows", d) if isinstance(d, dict) else d

def digest(a):
    rows = load(a.data); prev = json.load(open(a.prev, encoding="utf-8"))
    prev = prev.get("items", prev)
    t = T[a.lang]
    new, sel, chg = [], [], []
    for n in rows:
        p = prev.get(n["id"])
        if p is None: new.append(n); continue
        if n.get("stage") == "선정완료" and (p.get("stage") != "선정완료" or p.get("result") != n.get("result")):
            sel.append(n); continue
        diffs = []
        if p.get("stage") != n.get("stage"): diffs.append((t["stage"], t["STG"].get(p.get("stage"), p.get("stage") or t["none"]), t["STG"].get(n.get("stage"), n.get("stage"))))
        if p.get("deadline") != n.get("deadline"): diffs.append((t["deadline"], fd(p.get("deadline")), fd(n.get("deadline"))))
        if p.get("result") != n.get("result"): diffs.append((t["result"], "", F(n, "result", a.lang)))
        if diffs: chg.append((n, diffs))
    if not (new or sel or chg):
        print("NOCHANGE"); return
    new.sort(key=lambda n: (n.get("region") != "해외", n.get("deadline") or "9999"))
    body = ""
    if new:
        body += section(f'{t["newH"]} · {len(new)}', BLUE, "".join(card(n, a.lang, accent=BLUE) for n in new))
    if sel:
        def ex(n):
            ms, note = managers(n, a.lang)
            return f'<div style="background:#f3fbf6;border-radius:8px;padding:10px 12px 6px;margin-bottom:10px"><div style="font:700 11px/1 {FONT};color:{GRN};margin-bottom:8px;letter-spacing:.3px">{E(t["mgr"])}</div>{"".join(chip(m) for m in ms)}{f"<div style=\"font:500 11.5px/1.5 {FONT};color:{MUTE};margin-top:2px\">{E(note)}</div>" if note else ""}</div>'
        body += section(f'{t["selH"]} · {len(sel)}', GRN, "".join(card(n, a.lang, ex(n), GRN) for n in sel))
    if chg:
        def cx(ds):
            return "".join(f'<div style="font:500 12.5px/1.6 {FONT};margin-bottom:6px"><span style="color:{MUTE}">{E(k)}</span> &nbsp;{f"<s style=\"color:#9aa3b5\">{E(o)}</s> → " if o else ""}<b style="color:{ORG}">{E(v)}</b></div>' for k, o, v in ds)
        body += section(f'{t["chgH"]} · {len(chg)}', ORG, "".join(card(n, a.lang, cx(d), ORG) for n, d in chg))
    pend = [n for n in rows if n.get("stage") in ("심사중", "마감") and not (n.get("stage") == "선정완료")]
    if pend:
        li = "".join(f'<tr><td style="padding:7px 0;border-top:1px solid {LINE};font:600 12.5px/1.45 {FONT};color:{INK}">{E(instname(n, a.lang))}<div style="font:400 12px/1.45 {FONT};color:{MUTE}">{E(F(n, "title", a.lang))}</div></td><td align="right" style="padding:7px 0 7px 8px;border-top:1px solid {LINE};vertical-align:top">{badge(t["STG"].get(n.get("stage")), ORG, "#fff1e5")}</td></tr>' for n in pend)
        body += section(f'{t["wait"]} · {len(pend)}', "#c3cad8", f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0">{li}</table>')
    body += '<tr><td style="height:14px"></td></tr>'
    lead = t["lead"](len(new), len(sel), len(chg))
    today = datetime.date.today().isoformat()
    open(a.out, "w", encoding="utf-8").write(shell(a.lang, lead, ("오늘 확인된 소식입니다" if a.lang == "ko" else "Here's what changed") + f" · {today}", body))
    print(t["subj"](lead, today))

def stats(rows, t):
    return [(t["tot"], len(rows), INK), (t["done"], sum(n.get("stage") == "선정완료" for n in rows), GRN),
            (t["pend"], sum(n.get("stage") in ("심사중", "마감") for n in rows), ORG)]

def welcome(a):
    t = T[a.lang]; rows = load(a.data)
    li = "".join(f'<tr><td style="width:26px;vertical-align:top"><div style="width:18px;height:18px;border-radius:9px;background:#e3f6ea;color:{GRN};font:800 11px/18px {FONT};text-align:center">✓</div></td><td style="font:500 14px/1.5 {FONT};color:{INK};padding-bottom:8px">{E(x)}</td></tr>' for x in t["wL"])
    body = f'<tr><td style="padding:18px 28px 6px"><table role="presentation" cellspacing="0" cellpadding="0">{li}</table></td></tr>'
    pend = [n for n in rows if n.get("stage") in ("심사중", "마감")]
    if pend:
        lis = "".join(f'<tr><td style="padding:7px 0;border-top:1px solid {LINE};font:600 12.5px/1.45 {FONT};color:{INK}">{E(instname(n, a.lang))}<div style="font:400 12px/1.45 {FONT};color:{MUTE}">{E(F(n, "title", a.lang))}</div></td><td align="right" style="padding:7px 0 7px 8px;border-top:1px solid {LINE};vertical-align:top">{badge(t["STG"].get(n.get("stage")), ORG, "#fff1e5")}</td></tr>' for n in pend)
        body += section(f'{t["wait"]} · {len(pend)}', "#c3cad8", f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0">{lis}</table>')
    body += '<tr><td style="height:14px"></td></tr>'
    open(a.out, "w", encoding="utf-8").write(shell(a.lang, t["wT"], E(t["wP"]), body, stats(rows, t)))
    print(t["wS"])

def bye(a):
    t = T[a.lang]
    open(a.out, "w", encoding="utf-8").write(shell(a.lang, t["bT"], E(t["bP"]), '<tr><td style="height:8px"></td></tr>'))
    print(t["bS"])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["digest", "welcome", "bye"])
    ap.add_argument("--data", default="data.json"); ap.add_argument("--prev")
    ap.add_argument("--lang", default="ko", choices=["ko", "en"]); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    {"digest": digest, "welcome": welcome, "bye": bye}[a.kind](a)
