#!/usr/bin/env python3
"""
guidegen.py - turn any source file into a beginner-friendly, line-by-line guide PDF.

Workflow (an agent can do every step; steps 2-3 can also be automated with the API):

  1. python guidegen.py prompt                      # print the writing rules for the agent
  2. python guidegen.py skeleton SRC -o guide.json  # template listing every non-blank line
  3. EITHER fill guide.json yourself (agent writes the explanations)
     OR     python guidegen.py explain SRC -o guide.json   (needs ANTHROPIC_API_KEY)
  4. python guidegen.py check SRC guide.json        # lists lines still missing an explanation
  5. python guidegen.py build SRC guide.json -o guide.pdf

Requirements: pip install reportlab   (and `pip install anthropic` only for `explain`)
"""
import argparse
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid
from xml.sax.saxutils import escape

# --------------------------------------------------------------------------
# Writing rules for the agent (printed by `prompt`, also used by `explain`)
# --------------------------------------------------------------------------
AGENT_PROMPT = """\
You write beginner-friendly, line-by-line guides to source code. The reader has NO programming
background in this language. Follow these rules exactly.

PROCESS
1. Inspect the project structure before explaining code. Identify the programming languages,
   frameworks, dependencies, entry points, and configuration files. Then read the WHOLE target file
   first and trace how it connects to other files and to a real request/run.
2. Split the file into logical sections (imports, setup, each function/route/class, helpers, data
   types). Each section gets a short title and a 2-3 sentence intro saying what the section does.
3. Explain EVERY non-blank line in order. Never combine lines. Keep original source line numbers,
   but omit blank/whitespace-only lines from the explanation table.
4. Finish with 'notes': real behaviors, risks or bugs you actually verified in the code, plus what
   the code does well. Never invent problems. Give each logical section a short recap, 3-5 questions,
   and a practical exercise based on the actual code.

HOW TO EXPLAIN A LINE
- Keep the original line visible beside its explanation. Explain WHAT it does and WHY it is there.
- For each line, explain the relevant keywords, reserved words, identifiers, values, operators,
  punctuation, and expressions separately. Do not only name a line's general purpose. For example,
  explain what `private` restricts and what `final` prevents in that field declaration; explain what
  `SELECT`, `JOIN`, `UNIQUE`, and `NOT NULL` mean in that specific SQL statement.
- Explain what values enter and leave the line where applicable, what happens when it runs, how it
  connects to nearby lines and other files, and what would change if it were edited or removed.
- Give a concrete MediFind example when the line has meaningful data or behavior. Mark examples as
  illustrative if the value is not present in the code.
- Identify potential problems only when confirmed by the code and surrounding project. If a review
  point cannot be determined from available context, say so instead of guessing.
- Define every piece of jargon the first time it appears (annotation, lambda, CTE, record, etc.),
  and add it to the glossary. Use an everyday analogy when it helps.
- Explain the actual reserved words and language keywords on each line when they appear, in context.
  For example, explain what `private` restricts, what `final` prevents, what `return` sends back,
  and what SQL `UNIQUE` or `NOT NULL` requires. Do not merely say that a line declares a field
  or creates a table; explain the important words that make it behave that way.
- Explain symbols and operators (&&, ||, !, ::, ->, ?, %), not just names.
- Closing braces/brackets: say which block they close.
- Repeated patterns: still explain each line briefly, in terms of what THAT line contributes.
- Be literal and accurate. If you are unsure what project-specific code does, describe what the
  code literally does and do not guess. Never claim a line does something it does not.
- Put code terms in backticks, e.g. `List`. No other markdown. Use plain ASCII punctuation.
- Do not reference other lines by position ('the line above') unless you give the line number.

OVERVIEW
- 'overview': 1-2 paragraphs on what the file does and who uses it.
- 'summary_table' (optional): headers + rows for the file's main entry points (routes, functions,
  classes) with what each needs and returns.
- 'flow': 4-6 short steps following one realistic request/run through the file.
- 'glossary': 10-15 [term, definition] pairs for the terms a beginner will meet.

OUTPUT: a JSON file with keys
  title, subtitle, overview, summary_table{headers,rows}, flow[], glossary[[term,def]],
  sections[{start,end,title,intro,recap,questions[],exercise}],
  lines{"<line number>": {what, breakdown, data, internal, why, connection, example, change, issues}},
  notes[{heading,text}]

Each line explanation must retain its original source line in the PDF and explain only details that
apply to that line. It is acceptable to mark an item as "not applicable" when a line has no runtime
data flow or practical example. Do not fill the format with invented or repeated boilerplate.
"""

JSON_SCHEMA_HELP = """\
Return ONLY valid JSON (no markdown fences, no commentary)."""

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def read_lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().replace("\t", "    ").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def auto_sections(lines, target=45):
    """Split into chunks of roughly `target` non-blank lines, breaking at blank lines."""
    secs, start, count = [], 1, 0
    for n, t in enumerate(lines, 1):
        if t.strip():
            count += 1
        elif count >= target:
            secs.append({"start": start, "end": n, "title": f"Lines {start}-{n}", "intro": ""})
            start, count = n + 1, 0
    if start <= len(lines):
        secs.append({"start": start, "end": len(lines), "title": f"Lines {start}-{len(lines)}", "intro": ""})
    return secs


def numbered(lines, a=1, b=None):
    b = b or len(lines)
    return "\n".join(f"{n}: {lines[n - 1]}" for n in range(a, b + 1))


def validate(lines, data):
    expl = {int(k): v for k, v in data.get("lines", {}).items()}
    missing = [n for n, t in enumerate(lines, 1) if t.strip() and not explanation_has_content(expl.get(n))]
    extra = [n for n in expl if n < 1 or n > len(lines)]
    covered = set()
    for s in data.get("sections", []):
        covered.update(range(int(s["start"]), int(s["end"]) + 1))
    uncovered = [n for n in range(1, len(lines) + 1) if n not in covered]
    return missing, extra, uncovered


def explanation_has_content(value):
    """Require the complete teaching fields for every source line."""
    if isinstance(value, dict):
        required = ("what", "breakdown", "data", "internal", "why", "connection", "example", "change", "issues")
        return all(str(value.get(field, "")).strip() for field in required)
    return False


def blank_line_explanation(lines, line_number):
    """Explain a blank source line without pretending that it runs code."""
    previous = line_number > 1 and bool(lines[line_number - 2].strip())
    following = line_number < len(lines) and bool(lines[line_number].strip())
    if previous and following:
        return "This blank line separates the surrounding code visually. It is for readability and has no effect when the program runs."
    return "This blank line adds spacing at the edge of a code section. It is for readability and has no effect when the program runs."


def explanation_parts(value):
    """Return labeled parts so the PDF can show the learning structure clearly."""
    labels = {
        "what": "What it does",
        "breakdown": "Breakdown of every element",
        "data": "Data entering and leaving",
        "internal": "How it works internally",
        "why": "Why it is necessary",
        "connection": "Connection to other code",
        "example": "Practical example",
        "change": "What if it changes or is removed?",
        "issues": "Potential issues",
    }
    if isinstance(value, dict):
        return [(labels[key], str(value[key])) for key in labels if str(value.get(key, "")).strip()]
    text = str(value or "")
    if "Syntax details:" in text:
        what, breakdown = text.split("Syntax details:", 1)
        parts = [(labels["what"], what.strip())]
        if breakdown.strip():
            parts.append((labels["breakdown"], breakdown.strip()))
        return parts
    return [(labels["what"], text)]


def parse_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    a, b = text.find("{"), text.rfind("}")
    return json.loads(text[a:b + 1])


def latin(s):
    """Built-in PDF fonts only cover Latin-1; swap common symbols, replace the rest."""
    for k, v in {"\u2192": "->", "\u2190": "<-", "\u2026": "...", "\u2713": "ok", "\u2022": "-",
                 "\u2264": "<=", "\u2265": ">=", "\u00d7": "x"}.items():
        s = s.replace(k, v)
    return s.encode("cp1252", "replace").decode("cp1252")


def build_with_edge(output_path, title, body_html):
    """Use the already-installed Edge browser when ReportLab is unavailable."""
    edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if not edge.exists():
        sys.exit("PDF creation needs ReportLab or Microsoft Edge. Install ReportLab with `python -m pip install reportlab`.")

    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_html = output_path.with_name("." + output_path.stem + ".guidegen.html")
    profile = Path(tempfile.gettempdir()) / ("medifind-guidegen-" + uuid.uuid4().hex)
    page_html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@page {{ size: Letter; margin: 0.62in 0.58in 0.7in; @bottom-left {{ content: "{html.escape(latin(title))} - explained for beginners"; color:#777; font:8pt Arial; }} @bottom-right {{ content: "Page " counter(page); color:#777; font:8pt Arial; }} }}
body {{ color:#26352b; font:9pt/1.4 Arial,sans-serif; }} h1,h2,h3 {{ color:#1f3a5f; break-after:avoid; }} h1 {{ font-size:23pt; }} h2 {{ font-size:15pt; margin-top:18px; }} h3 {{ color:#2a7f8e; font-size:11pt; }}
p {{ margin:6px 0 9px; }} table {{ width:100%; border-collapse:collapse; table-layout:fixed; margin:8px 0 14px; }} th {{ background:#1f3a5f; color:white; text-align:left; }} th,td {{ border:1px solid #d5dbe3; vertical-align:top; padding:5px; overflow-wrap:anywhere; }} tbody tr:nth-child(even) {{ background:#f4f7fa; }}
.code {{ font:7pt/1.25 Consolas,monospace; white-space:pre-wrap; overflow-wrap:anywhere; color:#174f32; }} .number {{ width:6%; text-align:right; color:#1f3a5f; font-weight:bold; }} .source {{ width:42%; }} .meaning {{ width:52%; font-size:7.8pt; }} .section-intro {{ margin-top:-3px; }} ul {{ padding-left:20px; }} li {{ margin:4px 0; }} .new-section {{ break-before:page; }}
</style></head><body>{body_html}</body></html>'''
    temporary_html.write_text(page_html, encoding="utf-8")
    try:
        subprocess.run([
            str(edge), "--headless", "--disable-gpu", "--no-sandbox",
            f"--user-data-dir={profile}", f"--print-to-pdf={output_path}",
            "--no-pdf-header-footer", temporary_html.resolve().as_uri(),
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        temporary_html.unlink(missing_ok=True)
        if profile.exists():
            import shutil
            shutil.rmtree(profile, ignore_errors=True)
    print("Built", output_path)


def inline_html(value):
    """Escape guide text and show backtick-marked code terms in a code font."""
    parts = str(value).split("`")
    safe_parts = [html.escape(latin(part)) for part in parts]
    return "".join(
        f"<code>{part}</code>" if index % 2 else part
        for index, part in enumerate(safe_parts)
    )


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

def cmd_prompt(_):
    print(AGENT_PROMPT)


def cmd_skeleton(a):
    lines = read_lines(a.src)
    data = {
        "title": os.path.basename(a.src),
        "subtitle": "A beginner-friendly, line-by-line explanation",
        "overview": "",
        "summary_table": {"headers": [], "rows": []},
        "flow": [],
        "glossary": [],
        "sections": auto_sections(lines),
        "lines": {str(n): "" for n in range(1, len(lines) + 1)},
        "notes": [],
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Wrote {a.out}: {len(data['lines'])} source lines to explain in {len(data['sections'])} sections.")


def cmd_check(a):
    lines = read_lines(a.src)
    data = json.load(open(a.json, encoding="utf-8"))
    missing, extra, uncovered = validate(lines, data)
    print(f"missing explanations : {missing or 'none'}")
    print(f"unknown line numbers : {extra or 'none'}")
    print(f"outside any section  : {uncovered or 'none'}")
    sys.exit(1 if (missing or extra or uncovered) else 0)


def cmd_explain(a):
    try:
        import anthropic
    except ImportError:
        sys.exit("Install the SDK first: pip install anthropic")
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    lines = read_lines(a.src)
    system = AGENT_PROMPT + "\n" + JSON_SCHEMA_HELP

    def ask(user, max_tokens=8000):
        r = client.messages.create(model=a.model, max_tokens=max_tokens, system=system,
                                   messages=[{"role": "user", "content": user}])
        return parse_json("".join(b.text for b in r.content if b.type == "text"))

    full = numbered(lines)
    context = full if len(full) <= 60000 else None

    print("Step 1/2: outline, overview, glossary, sections ...")
    outline = ask(
        "Here is the file with line numbers:\n\n" + (context or numbered(lines[:1500])) +
        "\n\nProduce JSON with keys: title, subtitle, overview, summary_table{headers,rows}, flow[], "
        "glossary[[term,definition]], sections[{start,end,title,intro,recap,questions[],exercise}], "
        "notes[{heading,text}]. Sections must cover every non-blank source line with no gaps, in order, "
        "each at most 60 lines. Skip blank/whitespace-only lines. Give each section a short recap, 3-5 code-specific questions, "
        "and one small practical exercise.")
    data = {"lines": {}}
    data.update(outline)

    print("Step 2/2: explaining lines ...")
    for s in data["sections"]:
        s0, s1 = int(s["start"]), int(s["end"])
        ctx = context or numbered(lines, max(1, s0 - 40), min(len(lines), s1 + 40))
        got = ask(f"File with line numbers (for context):\n\n{ctx}\n\nExplain ONLY lines {s0}-{s1} "
                  f"(section '{s.get('title', '')}'), skipping blank lines. Return JSON "
                  '{"lines": {"<number>": {"what":"...","breakdown":"...","data":"...","internal":"...",'
                  '"why":"...","connection":"...","example":"...",'
                  '"change":"...","issues":"..."}}}. For a blank line, explain spacing briefly.')
        data["lines"].update({str(k): v for k, v in got.get("lines", {}).items()})
        print(f"  lines {s0}-{s1} done")

    for attempt in range(2):  # retry any gaps
        missing, _, _ = validate(lines, data)
        if not missing:
            break
        print(f"Retrying {len(missing)} missing lines ...")
        got = ask("File with line numbers:\n\n" + (context or full[:60000]) +
                  f"\n\nExplain ONLY these non-blank lines: {missing}. Return JSON "
                  '{"lines": {"<number>": {"what":"...","breakdown":"...","data":"...",'
                  '"internal":"...","why":"...","connection":"...",'
                  '"example":"...","change":"...","issues":"..."}}}.')
        data["lines"].update({str(k): v for k, v in got.get("lines", {}).items()})

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    missing, _, uncovered = validate(lines, data)
    print(f"Wrote {a.out}. Still missing: {missing or 'none'}; outside sections: {uncovered or 'none'}")


def cmd_build(a):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                        Spacer, Table, TableStyle)
        reportlab_available = True
    except ImportError:
        reportlab_available = False

    lines = read_lines(a.src)
    data = json.load(open(a.json, encoding="utf-8"))
    if not data.get("sections"):
        data["sections"] = auto_sections(lines)
    missing, extra, uncovered = validate(lines, data)
    if (missing or uncovered) and not a.force:
        sys.exit(f"Refusing to build: missing explanations {missing[:20]}, outside sections "
                 f"{uncovered[:20]}. Fix them (see `check`) or pass --force.")
    expl = {int(k): v for k, v in data["lines"].items()}
    title_text = a.title or data.get("title") or os.path.basename(a.src)

    def section_learning(section):
        title = str(section.get("title", "this section"))
        recap = section.get("recap") or section.get("intro") or f"This section explains {title.lower()} in this file."
        section_start = int(section.get("start", 1))
        section_end = min(int(section.get("end", len(lines))), len(lines))
        example_line = next((number for number in range(section_start, section_end + 1)
                             if lines[number - 1].strip() and not lines[number - 1].lstrip().startswith(("//", "#", "--", "*"))), section_start)
        example_code = lines[example_line - 1].strip() if lines else ""
        questions = section.get("questions") or [
            f"What MediFind behavior is explained by the '{title}' section?",
            f"Explain the source text on line {example_line}: `{example_code}`. What does it do here?",
            f"Which keyword, symbol, or value in line {example_line} controls its meaning? Explain it.",
            f"What project behavior would change if line {example_line} were edited or removed?",
        ]
        exercise = section.get("exercise") or f"Trace line {example_line} (`{example_code}`) through this section. Explain its purpose, the value or behavior it affects, and one safe change you could test in a separate copy."
        return recap, questions, exercise

    def explanation_html(value):
        return "<br/>".join(
            f"<b>{inline_html(label)}:</b> {inline_html(text)}"
            for label, text in explanation_parts(value)
        )

    if not reportlab_available:
        body = [f"<h1>{html.escape(latin(title_text))}</h1>"]
        if data.get("subtitle"):
            body.append(f"<p>{inline_html(data['subtitle'])}</p>")
        if data.get("overview"):
            body.append("<h2>What this file does</h2>")
            for paragraph_text in str(data["overview"]).split("\n\n"):
                body.append(f"<p>{inline_html(paragraph_text)}</p>")
        summary = data.get("summary_table") or {}
        if summary.get("headers") and summary.get("rows"):
            body.append("<table><thead><tr>")
            body.extend(f"<th>{inline_html(value)}</th>" for value in summary["headers"])
            body.append("</tr></thead><tbody>")
            for row in summary["rows"]:
                body.append("<tr>" + "".join(f"<td>{inline_html(value)}</td>" for value in row) + "</tr>")
            body.append("</tbody></table>")
        if data.get("flow"):
            body.append("<h2>The journey of one request</h2><ol>")
            body.extend(f"<li>{inline_html(step)}</li>" for step in data["flow"])
            body.append("</ol>")
        if data.get("glossary"):
            body.append("<h2>Quick glossary</h2><table><tbody>")
            for term, definition in data["glossary"]:
                body.append(f"<tr><th>{inline_html(term)}</th><td>{inline_html(definition)}</td></tr>")
            body.append("</tbody></table>")
        body.append("<h2>Line-by-line explanation</h2>")
        for section in data["sections"]:
            body.append("<section class='new-section'>")
            body.append(f"<h2>{inline_html(section.get('title', ''))}</h2>")
            if section.get("intro"):
                body.append(f"<p class='section-intro'>{inline_html(section['intro'])}</p>")
            body.append("<table><thead><tr><th class='number'>Line</th><th class='source'>Source code</th><th class='meaning'>What it means</th></tr></thead><tbody>")
            start, end = int(section["start"]), int(section["end"])
            for line_number in range(start, end + 1):
                code_line = lines[line_number - 1]
                if not code_line.strip():
                    continue
                body.append(
                    f"<tr><td class='number'>{line_number}</td>"
                    f"<td class='code'>{html.escape(latin(code_line)) or '&nbsp;'}</td>"
                    f"<td class='meaning'>{explanation_html(expl.get(line_number, '(no explanation)'))}</td></tr>"
                )
            body.append("</tbody></table></section>")
            recap, questions, exercise = section_learning(section)
            body.append(f"<h3>Section recap</h3><p>{inline_html(recap)}</p>")
            body.append("<h3>Check your understanding</h3><ol>")
            body.extend(f"<li>{inline_html(question)}</li>" for question in questions[:5])
            body.append("</ol><h3>Practice exercise</h3>")
            body.append(f"<p>{inline_html(exercise)}</p>")
        if data.get("notes"):
            body.append("<section class='new-section'><h2>Things worth knowing about this code</h2>")
            for note in data["notes"]:
                body.append(f"<h3>{inline_html(note.get('heading', ''))}</h3><p>{inline_html(note.get('text', ''))}</p>")
            body.append("</section>")
        build_with_edge(a.out, title_text, "\n".join(body))
        return

    NAVY, TEAL = colors.HexColor("#1F3A5F"), colors.HexColor("#2A7F8E")
    GRID, BAND = colors.HexColor("#D5DBE3"), colors.HexColor("#F4F7FA")
    ss = getSampleStyleSheet()
    title = ParagraphStyle("t", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=24,
                           textColor=NAVY, alignment=0, spaceAfter=4, leading=28)
    subtitle = ParagraphStyle("st", parent=ss["Normal"], fontSize=11, textColor=colors.HexColor("#555555"),
                              spaceAfter=14, leading=15)
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontName="Helvetica-Bold", fontSize=15,
                        textColor=NAVY, spaceBefore=6, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=11.5,
                        textColor=TEAL, spaceBefore=8, spaceAfter=3)
    body = ParagraphStyle("b", parent=ss["Normal"], fontName="Helvetica", fontSize=9.6, leading=13.6,
                          spaceAfter=5)
    bullet = ParagraphStyle("bl", parent=body, leftIndent=14, firstLineIndent=-10, spaceAfter=3)
    c_code = ParagraphStyle("cc", fontName="Courier", fontSize=7.4, leading=9.2,
                            textColor=colors.HexColor("#111111"))
    c_exp = ParagraphStyle("ce", fontName="Helvetica", fontSize=8.3, leading=10.6)
    c_num = ParagraphStyle("cn", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=NAVY, alignment=1)
    c_head = ParagraphStyle("ch", fontName="Helvetica-Bold", fontSize=8.6, leading=10.5, textColor=colors.white)

    def fmt(t):
        t = escape(latin(str(t)))
        return re.sub(r"`([^`]+)`", r'<font name="Courier" size="8">\1</font>', t)

    def code_par(src):
        stripped = src.lstrip(" ")
        indent = min((len(src) - len(stripped)) // 4 * 2, 12)
        body_txt = re.sub(" {2,}", lambda m: "&nbsp;" * len(m.group()), escape(latin(stripped)))
        return Paragraph("&nbsp;" * indent + body_txt, c_code)

    def table(rows, widths, head=True):
        t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
        st = [("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("ROWBACKGROUNDS", (0, 1 if head else 0), (-1, -1), [colors.white, BAND]),
              ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
              ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
        if head:
            st.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
        t.setStyle(TableStyle(st))
        return t

    W = 7.3 * inch
    story = [Paragraph(escape(latin(title_text)), title),
             Paragraph(fmt(data.get("subtitle", "")), subtitle)]

    if data.get("overview"):
        story.append(Paragraph("What this file does", h1))
        for para in str(data["overview"]).split("\n\n"):
            story.append(Paragraph(fmt(para), body))
    st = data.get("summary_table") or {}
    if st.get("headers") and st.get("rows"):
        n = len(st["headers"])
        rows = [[Paragraph(fmt(h), c_head) for h in st["headers"]]]
        rows += [[Paragraph(fmt(c), c_exp) for c in r] for r in st["rows"]]
        story += [Spacer(1, 4), table(rows, [W / n] * n), Spacer(1, 8)]
    if data.get("flow"):
        story.append(Paragraph("The journey of one request", h2))
        story += [Paragraph("&bull;&nbsp;&nbsp;" + fmt(s), bullet) for s in data["flow"]]
    story.append(Paragraph("How to read the tables", h2))
    story.append(Paragraph(
        "Each row shows one source line in its original order and its explanation. Blank lines are included "
        "with a short note that they are for spacing and do not execute.", body))
    if data.get("glossary"):
        story.append(Paragraph("Quick glossary", h1))
        rows = [[Paragraph("<b>%s</b>" % escape(latin(g[0])), c_exp), Paragraph(fmt(g[1]), c_exp)]
                for g in data["glossary"]]
        story.append(table(rows, [1.8 * inch, W - 1.8 * inch], head=False))
    story.append(PageBreak())

    for s in data["sections"]:
        a0, b0 = int(s["start"]), int(s["end"])
        rows = [[Paragraph("Line", c_head), Paragraph("Source code", c_head), Paragraph("What it means", c_head)]]
        for n in range(a0, b0 + 1):
            if not lines[n - 1].strip():
                continue
            parts = explanation_parts(expl.get(n, "(no explanation)"))
            explanation_cell = "<br/>".join(f"<b>{escape(label)}:</b> {fmt(text)}" for label, text in parts)
            rows.append([Paragraph(str(n), c_num), code_par(lines[n - 1]), Paragraph(explanation_cell, c_exp)])
        if len(rows) == 1:
            continue
        head = [Paragraph(fmt(s.get("title", "")), h1)]
        if s.get("intro"):
            head.append(Paragraph(fmt(s["intro"]), body))
        story.append(KeepTogether(head))
        story += [table(rows, [0.42 * inch, 2.85 * inch, W - 3.27 * inch]), Spacer(1, 12)]
        recap, questions, exercise = section_learning(s)
        story.append(Paragraph("Section recap", h2))
        story.append(Paragraph(fmt(recap), body))
        story.append(Paragraph("Check your understanding", h2))
        for index, question in enumerate(questions[:5], 1):
            story.append(Paragraph(f"{index}. {fmt(question)}", bullet))
        story.append(Paragraph("Practice exercise", h2))
        story.append(Paragraph(fmt(exercise), body))

    if data.get("notes"):
        story += [PageBreak(), Paragraph("Things worth knowing about this code", h1)]
        for n in data["notes"]:
            story.append(Paragraph(fmt(n.get("heading", "")), h2))
            story.append(Paragraph(fmt(n.get("text", "")), body))

    def deco(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(0.6 * inch, 0.4 * inch, latin(f"{title_text} - explained line by line"))
        canvas.drawRightString(letter[0] - 0.6 * inch, 0.4 * inch, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(a.out, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.7 * inch, title=latin(title_text))
    doc.build(story, onFirstPage=deco, onLaterPages=deco)
    print("Built", a.out)


def cmd_document(a):
    """Build a narrative guide from sections, without pretending its prose is source code."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
        reportlab_available = True
    except ImportError:
        reportlab_available = False

    data = json.load(open(a.json, encoding="utf-8"))
    title_text = a.title or data.get("title") or os.path.basename(a.json)

    if not reportlab_available:
        body = [f"<h1>{html.escape(latin(title_text))}</h1>"]
        if data.get("subtitle"):
            body.append(f"<p>{inline_html(data['subtitle'])}</p>")
        if data.get("overview"):
            body.append("<h2>About this guide</h2>")
            for paragraph_text in str(data["overview"]).split("\n\n"):
                body.append(f"<p>{inline_html(paragraph_text)}</p>")
        summary = data.get("summary_table") or {}
        if summary.get("headers") and summary.get("rows"):
            body.append("<table><thead><tr>")
            body.extend(f"<th>{inline_html(value)}</th>" for value in summary["headers"])
            body.append("</tr></thead><tbody>")
            for row in summary["rows"]:
                body.append("<tr>" + "".join(f"<td>{inline_html(value)}</td>" for value in row) + "</tr>")
            body.append("</tbody></table>")
        if data.get("flow"):
            body.append("<h2>The journey through this topic</h2><ol>")
            body.extend(f"<li>{inline_html(step)}</li>" for step in data["flow"])
            body.append("</ol>")
        if data.get("glossary"):
            body.append("<h2>Quick glossary</h2><table><tbody>")
            for term, definition in data["glossary"]:
                body.append(f"<tr><th>{inline_html(term)}</th><td>{inline_html(definition)}</td></tr>")
            body.append("</tbody></table>")
        for section in data.get("sections", []):
            if section.get("heading"):
                body.append(f"<h2>{inline_html(section['heading'])}</h2>")
            for paragraph_text in section.get("paragraphs", []):
                body.append(f"<p>{inline_html(paragraph_text)}</p>")
            if section.get("bullets"):
                body.append("<ul>")
                body.extend(f"<li>{inline_html(item)}</li>" for item in section["bullets"])
                body.append("</ul>")
        build_with_edge(a.out, title_text, "\n".join(body))
        return
    navy = colors.HexColor("#1F3A5F")
    teal = colors.HexColor("#2A7F8E")
    styles = getSampleStyleSheet()
    title = ParagraphStyle("guide-title", parent=styles["Title"], fontName="Helvetica-Bold",
                           fontSize=24, textColor=navy, alignment=0, spaceAfter=4, leading=28)
    subtitle = ParagraphStyle("guide-subtitle", parent=styles["Normal"], fontSize=11,
                              textColor=colors.HexColor("#555555"), spaceAfter=14, leading=15)
    heading = ParagraphStyle("guide-heading", parent=styles["Heading1"], fontName="Helvetica-Bold",
                             fontSize=15, textColor=navy, spaceBefore=14, spaceAfter=6)
    paragraph = ParagraphStyle("guide-body", parent=styles["Normal"], fontName="Helvetica",
                               fontSize=10, leading=14, spaceAfter=7)

    def safe_text(value):
        return escape(latin(str(value))).replace("\n", "<br/>")

    story = [Paragraph(escape(latin(title_text)), title)]
    if data.get("subtitle"):
        story.append(Paragraph(safe_text(data["subtitle"]), subtitle))
    if data.get("overview"):
        story.append(Paragraph("About this guide", heading))
        for text in str(data["overview"]).split("\n\n"):
            if text.strip():
                story.append(Paragraph(safe_text(text), paragraph))

    summary = data.get("summary_table") or {}
    if summary.get("headers") and summary.get("rows"):
        story.append(Paragraph("Quick reference", heading))
        table_rows = [[Paragraph(safe_text(value), paragraph) for value in summary["headers"]]]
        table_rows.extend([[Paragraph(safe_text(value), paragraph) for value in row] for row in summary["rows"]])
        quick_reference = Table(table_rows, repeatRows=1)
        quick_reference.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DBE3")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FA")]),
        ]))
        story.append(quick_reference)
        story.append(Spacer(1, 8))

    if data.get("flow"):
        story.append(Paragraph("The journey through this topic", heading))
        for index, step in enumerate(data["flow"], 1):
            story.append(Paragraph(f"{index}. {safe_text(step)}", paragraph))

    if data.get("glossary"):
        story.append(Paragraph("Quick glossary", heading))
        glossary_rows = [[Paragraph(f"<b>{safe_text(term)}</b>", paragraph),
                          Paragraph(safe_text(definition), paragraph)]
                         for term, definition in data["glossary"]]
        glossary_table = Table(glossary_rows, colWidths=[1.75 * inch, 5.05 * inch])
        glossary_table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DBE3")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#F4F7FA")]),
        ]))
        story.append(glossary_table)

    for section in data.get("sections", []):
        section_heading = section.get("heading", "")
        if section_heading:
            story.append(Paragraph(safe_text(section_heading), heading))
        for text in section.get("paragraphs", []):
            if str(text).strip():
                story.append(Paragraph(safe_text(text), paragraph))
        for item in section.get("bullets", []):
            story.append(Paragraph("&#8226;&nbsp;&nbsp;" + safe_text(item), paragraph))

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(teal)
        canvas.drawString(0.6 * inch, 0.4 * inch, "MediFind beginner guide")
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawRightString(letter[0] - 0.6 * inch, 0.4 * inch, f"Page {doc.page}")
        canvas.restoreState()

    output = SimpleDocTemplate(a.out, pagesize=letter, leftMargin=0.7 * inch,
                               rightMargin=0.7 * inch, topMargin=0.65 * inch,
                               bottomMargin=0.7 * inch, title=latin(title_text))
    output.build(story, onFirstPage=decorate, onLaterPages=decorate)
    print("Built", a.out)


def main():
    p = argparse.ArgumentParser(description="Line-by-line code guide PDF generator")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prompt", help="print the writing rules for an agent").set_defaults(fn=cmd_prompt)

    s = sub.add_parser("skeleton", help="create an empty guide.json for a source file")
    s.add_argument("src"); s.add_argument("-o", "--out", default="guide.json"); s.set_defaults(fn=cmd_skeleton)

    s = sub.add_parser("check", help="report lines missing an explanation")
    s.add_argument("src"); s.add_argument("json"); s.set_defaults(fn=cmd_check)

    s = sub.add_parser("explain", help="generate guide.json with the Anthropic API")
    s.add_argument("src"); s.add_argument("-o", "--out", default="guide.json")
    s.add_argument("--model", default=os.environ.get("GUIDEGEN_MODEL", "claude-sonnet-5-5"))
    s.set_defaults(fn=cmd_explain)

    s = sub.add_parser("build", help="build the PDF from source + guide.json")
    s.add_argument("src"); s.add_argument("json"); s.add_argument("-o", "--out", default="guide.pdf")
    s.add_argument("--title"); s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser("document", help="build a narrative guide from a sections JSON file")
    s.add_argument("json", help="JSON file containing title, overview, and guide sections")
    s.add_argument("-o", "--out", default="guide.pdf")
    s.add_argument("--title")
    s.set_defaults(fn=cmd_document)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
