"""
Build the 5-minute project presentation as an editable PowerPoint (.pptx).

The deck covers the six required content areas:
  Problem · Approach · Technologies used · Experiments ·
  Experimental Data and Analysis · Concluding remarks and Future Work.

Each slide includes speaker notes (what to say) so the talk fits ~5 minutes.

Usage:
    pip install python-pptx
    python presentation/build_slides.py

Output:
    presentation/CS460_Slides.pptx
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# ---- palette ----------------------------------------------------------------
NAVY   = RGBColor(0x0F, 0x24, 0x38)   # dark background (title/closing)
BLUE   = RGBColor(0x1F, 0x4E, 0x79)   # primary
GREEN  = RGBColor(0x1F, 0xA9, 0x71)   # success / detection
RED    = RGBColor(0xD9, 0x53, 0x4F)   # bug / alert
MUTED  = RGBColor(0x5B, 0x6B, 0x7A)
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
ICE    = RGBColor(0xCA, 0xDC, 0xFC)
CHIP   = RGBColor(0xEA, 0xF1, 0xF8)
INK    = RGBColor(0x1B, 0x24, 0x30)

HEAD_FONT = "Calibri"
BODY_FONT = "Calibri"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
SW, SH = prs.slide_width, prs.slide_height


# ---- helpers ----------------------------------------------------------------
def slide_bg(slide, color):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


def _noline_noshadow(shp):
    shp.line.fill.background()
    try:
        shp.shadow.inherit = False
    except Exception:
        pass


def box(slide, l, t, w, h, fill=None, line=None, line_w=1.0, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    shp = slide.shapes.add_shape(shape, Inches(l), Inches(t), Inches(w), Inches(h))
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
    try:
        shp.shadow.inherit = False
    except Exception:
        pass
    return shp


def text(slide, l, t, w, h, lines, *, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    """lines: list of dicts {text,size,bold,color,font,space_after,italic} or a string."""
    tb = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    if isinstance(lines, str):
        lines = [{"text": lines}]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = ln.get("align", align)
        p.space_after = Pt(ln.get("space_after", 4))
        p.space_before = Pt(ln.get("space_before", 0))
        run = p.add_run()
        run.text = ln.get("text", "")
        f = run.font
        f.size = Pt(ln.get("size", 16))
        f.bold = ln.get("bold", False)
        f.italic = ln.get("italic", False)
        f.name = ln.get("font", BODY_FONT)
        f.color.rgb = ln.get("color", INK)
    return tb


def fill_text(shp, s, *, size=14, bold=False, color=WHITE, align=PP_ALIGN.CENTER, font=BODY_FONT):
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = align
    for j, part in enumerate(s if isinstance(s, list) else [s]):
        if j > 0:
            p = tf.add_paragraph()
            p.alignment = align
        run = p.add_run()
        run.text = part.get("text", "") if isinstance(part, dict) else part
        f = run.font
        f.size = Pt(part.get("size", size) if isinstance(part, dict) else size)
        f.bold = part.get("bold", bold) if isinstance(part, dict) else bold
        f.color.rgb = part.get("color", color) if isinstance(part, dict) else color
        f.name = font


def badge(slide, n, title, subtitle=None):
    b = box(slide, 0.6, 0.5, 0.62, 0.62, fill=BLUE)
    fill_text(b, str(n), size=24, bold=True, color=WHITE)
    text(slide, 1.4, 0.5, 11.3, 1.0, [
        {"text": title, "size": 30, "bold": True, "color": BLUE, "font": HEAD_FONT},
    ] + ([{"text": subtitle, "size": 15, "color": MUTED, "italic": True, "space_before": 2}] if subtitle else []))


def notes(slide, s):
    slide.notes_slide.notes_text_frame.text = s


def dot_row(slide, l, t, w, lead, body, color=GREEN, lead_size=15, body_size=14):
    box(slide, l, t + 0.06, 0.16, 0.16, fill=color, shape=MSO_SHAPE.OVAL)
    text(slide, l + 0.35, t - 0.04, w - 0.35, 0.9, [
        {"text": lead, "size": lead_size, "bold": True, "color": INK, "space_after": 1},
        {"text": body, "size": body_size, "color": MUTED},
    ])


# =================================================================== SLIDE 1 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, NAVY)
text(s, 0.9, 1.7, 11.5, 2.2, [
    {"text": "Using LLMs for Automated Testing of REST APIs", "size": 40, "bold": True,
     "color": WHITE, "font": HEAD_FONT, "space_after": 8},
    {"text": "An Agentic, Contract-Driven Test Generator & Debugger", "size": 19,
     "italic": True, "color": ICE},
])
pill = box(s, 0.9, 4.15, 5.2, 0.62, fill=GREEN)
fill_text(pill, "8 / 8 bugs detected   ·   2 / 8 for random fuzzing", size=16, bold=True, color=WHITE)
text(s, 0.9, 5.5, 11.5, 1.4, [
    {"text": "Bahar Abit   ·   Arda Biçer", "size": 18, "bold": True, "color": WHITE, "space_after": 4},
    {"text": "CS 460/560 — Automated Debugging   ·   June 2026", "size": 14, "color": ICE},
])
notes(s, "Selamlar. Projemiz: bir API'yi sözleşmesine göre otomatik test eden, LLM tabanlı bir ajan. "
        "Ana sonuç: enjekte ettiğimiz 8 hatanın 8'ini de yakaladık; rastgele fuzzing sadece 2'sini buldu. "
        "5 dakikada problemi, yaklaşımı, teknolojiyi, deneyleri ve sonuçları anlatacağım.")

# =================================================================== SLIDE 2 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, WHITE)
badge(s, 1, "Problem")
dot_row(s, 0.9, 1.9, 7.6, "Manual API testing is slow and misses edge cases.",
        "Hand-written tests are costly to maintain and rarely cover the corner cases.", color=BLUE)
dot_row(s, 0.9, 3.0, 7.6, "Fuzzers find crashes, not meaning.",
        "They catch 5xx and schema mismatches but miss semantic contract violations: "
        "wrong status codes, skipped validation, ignored pagination.", color=RED)
dot_row(s, 0.9, 4.5, 7.6, "Our research question.",
        "Can an LLM generate higher-value API tests and explain the failures it finds?", color=GREEN)
# right visual: contract vs implementation
b1 = box(s, 9.0, 2.1, 3.4, 1.3, fill=CHIP, line=BLUE, line_w=1.5)
fill_text(b1, [{"text": "Intended Contract", "size": 15, "bold": True, "color": BLUE},
               {"text": "what the API should do", "size": 12, "color": MUTED}], align=PP_ALIGN.CENTER)
neq = box(s, 10.35, 3.45, 0.7, 0.6, fill=None)
fill_text(neq, "≠", size=30, bold=True, color=RED)
b2 = box(s, 9.0, 4.1, 3.4, 1.3, fill=CHIP, line=RED, line_w=1.5)
fill_text(b2, [{"text": "Implementation", "size": 15, "bold": True, "color": RED},
               {"text": "what it actually does", "size": 12, "color": MUTED}], align=PP_ALIGN.CENTER)
notes(s, "Problem: API testi elde yavaş ve edge-case'leri kaçırıyor. Fuzzer'lar çökmeleri buluyor ama "
        "anlamsal sözleşme ihlallerini (yanlış status kodu, atlanan doğrulama, yok sayılan pagination) göremiyor. "
        "Sorumuz: LLM daha değerli testler üretip hataları açıklayabilir mi? Test, sözleşme ile gerçekleşmenin uyuşmadığı yerleri bulmaktır.")

# =================================================================== SLIDE 3 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, WHITE)
badge(s, 2, "Approach", "A LangGraph agent with a feedback loop")
stages = ["Generate", "Execute", "Analyse", "Debug", "Refine"]
sub = ["LLM test ideas", "httpx calls", "oracle verdict", "root-cause", "new tests"]
x0, w, gap, top, bh = 0.75, 2.05, 0.30, 2.25, 1.05
for i, st in enumerate(stages):
    lx = x0 + i * (w + gap)
    fillc = GREEN if st in ("Generate", "Debug") else BLUE
    bx = box(s, lx, top, w, bh, fill=fillc)
    fill_text(bx, [{"text": st, "size": 16, "bold": True, "color": WHITE},
                   {"text": sub[i], "size": 11, "color": WHITE}], align=PP_ALIGN.CENTER)
    if i < len(stages) - 1:
        ar = box(s, lx + w + 0.01, top + bh / 2 - 0.16, gap - 0.02, 0.32, fill=MUTED, shape=MSO_SHAPE.RIGHT_ARROW)
loop = box(s, x0 + (w + gap), top + bh + 0.35, 3 * w + 2 * gap, 0.55, fill=CHIP, shape=MSO_SHAPE.LEFT_ARROW)
fill_text(loop, "refine loop — failing tests seed new ones (bounded iterations)", size=12, bold=True, color=BLUE)
text(s, 0.75, 4.85, 11.8, 1.6, [
    {"text": "Two design decisions", "size": 16, "bold": True, "color": BLUE, "space_after": 4},
])
c1 = box(s, 0.75, 5.35, 5.7, 1.25, fill=CHIP)
fill_text(c1, [{"text": "Deterministic oracle", "size": 15, "bold": True, "color": INK},
               {"text": "The LLM generates & explains; pass/fail is decided by the contract → reproducible.",
                "size": 12.5, "color": MUTED}], align=PP_ALIGN.LEFT)
c2 = box(s, 6.85, 5.35, 5.7, 1.25, fill=CHIP)
fill_text(c2, [{"text": "Hybrid generation", "size": 15, "bold": True, "color": INK},
               {"text": "LLM breadth + a deterministic boundary-value safety net (e.g. tests id = 0).",
                "size": 12.5, "color": MUTED}], align=PP_ALIGN.LEFT)
notes(s, "Yaklaşım: LangGraph ile beş aşamalı bir ajan — üret, çalıştır, değerlendir, debug, refine — ve "
        "refine'dan execute'a gerçek bir geri besleme döngüsü. İki kritik karar: (1) Kararı LLM değil "
        "deterministik oracle veriyor, böylece tekrarlanabilir. (2) Hibrit üretim: LLM çeşitliliği + sınır "
        "değer güvenlik ağı. Bu beş kutu birazdan canlı demoda akacak.")

# =================================================================== SLIDE 4 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, WHITE)
badge(s, 3, "Technologies Used")
techs = [
    ("LangGraph", "agent state machine + loop", True),
    ("LangChain", "LLM calls & prompts", True),
    ("Llama-3.3-70B", "free via Groq / Cerebras", False),
    ("FastAPI + uvicorn", "system under test", False),
    ("httpx", "request execution", False),
    ("jsonschema + PyYAML", "deterministic oracle", False),
    ("Schemathesis", "external baseline", False),
    ("pytest", "smoke test", False),
]
cw, ch, gx, gy, x0, y0 = 2.85, 1.25, 0.25, 0.3, 0.75, 2.1
for i, (name, role, req) in enumerate(techs):
    r, c = divmod(i, 4)
    lx = x0 + c * (cw + gx)
    ty = y0 + r * (ch + gy)
    chip = box(s, lx, ty, cw, ch, fill=CHIP, line=(GREEN if req else None), line_w=2.0)
    fill_text(chip, [{"text": name, "size": 15, "bold": True, "color": (GREEN if req else BLUE)},
                     {"text": role, "size": 11.5, "color": MUTED}], align=PP_ALIGN.CENTER)
text(s, 0.75, 5.45, 11.8, 0.6, [
    {"text": "Green = the required frameworks (LangChain / LangGraph). Everything is Python; "
             "no key needed → it falls back to a deterministic mode.", "size": 13, "color": MUTED, "italic": True}])
notes(s, "Teknolojiler: LangGraph ve LangChain (dersin zorunlu kıldığı framework'ler — yeşil işaretli). "
        "Model Llama-3.3-70B, ücretsiz Groq/Cerebras üzerinden. Test edilen servis FastAPI; istekler httpx; "
        "oracle jsonschema; Schemathesis dış baseline; pytest smoke test. Hepsi Python; anahtar yoksa "
        "deterministik moda düşüyor, yani demo her zaman çalışıyor.")

# =================================================================== SLIDE 5 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, WHITE)
badge(s, 4, "Experiments")
left = box(s, 0.75, 2.1, 5.8, 3.6, fill=CHIP)
fill_text(left, [
    {"text": "System Under Test", "size": 17, "bold": True, "color": BLUE},
    {"text": "FastAPI “Users & Items” service", "size": 13.5, "color": INK},
    {"text": "8 operations  ·  8 intentionally injected bugs", "size": 13.5, "color": INK},
    {"text": "documented as ground truth", "size": 12.5, "color": MUTED},
    {"text": " ", "size": 6},
    {"text": "Bug types: wrong status code, missing", "size": 12.5, "color": MUTED},
    {"text": "validation, no-404, crash, ignored pagination", "size": 12.5, "color": MUTED},
], align=PP_ALIGN.LEFT)
text(s, 6.95, 2.0, 5.6, 0.5, [{"text": "Compared against four configurations",
                               "size": 16, "bold": True, "color": BLUE}])
comps = [("Random fuzzing", "blind, schema-unaware", MUTED),
         ("Ours — heuristic (no LLM)", "contract-driven", BLUE),
         ("Ours — LLM + safety net", "Llama-3.3-70B", GREEN),
         ("Schemathesis", "external property fuzzer", MUTED)]
for i, (nm, rl, col) in enumerate(comps):
    dot_row(s, 6.95, 2.65 + i * 0.72, 5.6, nm, rl, color=col, lead_size=14, body_size=12)
text(s, 6.95, 5.7, 5.6, 0.6, [{"text": "Metrics: detection rate · false positives · endpoint coverage",
                               "size": 12.5, "italic": True, "color": MUTED}])
notes(s, "Deney kurulumu: Test edilen servis, içine 8 bilinen hata gömülmüş bir FastAPI uygulaması — bu "
        "bizim ground-truth'umuz. Dört yapılandırmayı karşılaştırıyoruz: rastgele fuzzing, heuristic mod, "
        "LLM modu ve Schemathesis. Ölçtüğümüz metrikler: tespit oranı, false positive ve kapsama.")

# =================================================================== SLIDE 6 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, WHITE)
badge(s, 5, "Experimental Data")
# big stat callouts
text(s, 0.9, 2.2, 3.0, 2.0, [
    {"text": "8 / 8", "size": 72, "bold": True, "color": GREEN, "space_after": 0, "align": PP_ALIGN.CENTER},
    {"text": "our tester", "size": 15, "color": MUTED, "align": PP_ALIGN.CENTER},
])
text(s, 4.0, 2.2, 3.0, 2.0, [
    {"text": "2 / 8", "size": 72, "bold": True, "color": MUTED, "space_after": 0, "align": PP_ALIGN.CENTER},
    {"text": "random fuzzing", "size": 15, "color": MUTED, "align": PP_ALIGN.CENTER},
])
# comparison table
rows = [
    ("Approach", "Bugs", "FP", "Tests"),
    ("Random fuzzing", "2 / 8", "—", "64"),
    ("Ours — heuristic", "8 / 8", "0", "31"),
    ("Ours — LLM + net", "8 / 8", "~5", "~65"),
    ("Schemathesis", "5*", "—", "422"),
]
tl, tt, tw, th = 7.4, 2.05, 5.2, 3.5
gtbl = s.shapes.add_table(len(rows), 4, Inches(tl), Inches(tt), Inches(tw), Inches(th)).table
gtbl.columns[0].width = Inches(2.4)
gtbl.columns[1].width = Inches(1.0)
gtbl.columns[2].width = Inches(0.9)
gtbl.columns[3].width = Inches(0.9)
for ri, row in enumerate(rows):
    for ci, val in enumerate(row):
        cell = gtbl.cell(ri, ci)
        cell.margin_left = Inches(0.08); cell.margin_right = Inches(0.05)
        cell.margin_top = Inches(0.03); cell.margin_bottom = Inches(0.03)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        if ri == 0:
            cell.fill.fore_color.rgb = BLUE
        else:
            cell.fill.fore_color.rgb = CHIP if ri % 2 else WHITE
        tf = cell.text_frame; tf.word_wrap = True
        p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER
        run = p.add_run(); run.text = str(val)
        run.font.size = Pt(13 if ri == 0 else 12.5)
        run.font.bold = (ri == 0)
        run.font.name = BODY_FONT
        run.font.color.rgb = WHITE if ri == 0 else INK
text(s, 0.9, 4.55, 6.0, 1.6, [
    {"text": "Same SUT, very different results", "size": 15, "bold": True, "color": BLUE, "space_after": 3},
    {"text": "Both our modes saturate the ground truth (8/8) at full endpoint coverage; "
             "blind fuzzing reaches only 2/8.", "size": 13, "color": MUTED},
])
text(s, 7.4, 5.75, 5.2, 0.6, [{"text": "*Schemathesis: 5 failures vs. its own auto-generated schema.",
                               "size": 11, "italic": True, "color": MUTED}])
notes(s, "Sonuçlar: Bizim testçimiz 8/8, rastgele fuzzing 2/8. Tablo dört yapılandırmayı gösteriyor — "
        "heuristic 8/8 sıfır false positive; LLM 8/8 yaklaşık 5 FP; Schemathesis kendi şemasına karşı 5 hata. "
        "Aynı API, çok farklı sonuçlar: sözleşme-farkındalığı kör fuzzing'i açık ara geçiyor.")

# =================================================================== SLIDE 7 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, WHITE)
badge(s, 6, "Analysis — Key Findings")
dot_row(s, 0.9, 2.1, 11.6, "Contract-awareness wins on semantic bugs (8/8 vs 2/8).",
        "Blind fuzzing only flags undocumented statuses; it misses not-found, pagination, and validation bugs.",
        color=GREEN, body_size=14)
dot_row(s, 0.9, 3.4, 11.6, "The LLM adds breadth and explanation, not raw detection.",
        "~65 realistic tests and a natural-language root cause per failure; the deterministic oracle keeps "
        "verdicts reproducible.", color=BLUE, body_size=14)
dot_row(s, 0.9, 4.8, 11.6, "Most “false positives” are real extra findings.",
        "Negative ids accepted with 200, weak query validation — beyond our 8 injected bugs. Schemathesis "
        "cannot reach these contract-semantic bugs by construction.", color=RED, body_size=14)
notes(s, "Analiz, üç çıkarım: (1) Sözleşme-farkındalığı anlamsal hatalarda kazanıyor, 8/8'e 2/8. "
        "(2) LLM'in katkısı ham tespit değil, genişlik ve açıklama: ~65 gerçekçi test + her hataya doğal dil "
        "kök-neden; kararı deterministik oracle veriyor. (3) 'False positive'lerin çoğu aslında gerçek ekstra "
        "bulgu — negatif id'ler, zayıf doğrulama. Schemathesis bu sözleşme-semantik hatalara yapısı gereği ulaşamıyor.")

# =================================================================== SLIDE 8 ==
s = prs.slides.add_slide(BLANK)
slide_bg(s, NAVY)
text(s, 0.9, 0.7, 11.5, 0.9, [{"text": "Conclusion & Future Work", "size": 34, "bold": True,
                               "color": WHITE, "font": HEAD_FONT}])
text(s, 0.9, 1.9, 5.7, 0.5, [{"text": "Conclusion", "size": 19, "bold": True, "color": GREEN}])
text(s, 0.9, 2.5, 5.7, 3.4, [
    {"text": "• LLM generation + a deterministic, contract-based oracle detected all 8/8 injected bugs.",
     "size": 15, "color": WHITE, "space_after": 10},
    {"text": "• It clearly beat blind fuzzing (2/8) and complemented schema-only fuzzers.",
     "size": 15, "color": WHITE, "space_after": 10},
    {"text": "• Lesson: let the LLM generate & explain; let the oracle decide.",
     "size": 15, "color": WHITE},
])
text(s, 7.0, 1.9, 5.5, 0.5, [{"text": "Future Work", "size": 19, "bold": True, "color": ICE}])
text(s, 7.0, 2.5, 5.5, 3.6, [
    {"text": "• Stateful sequence & authenticated flows.", "size": 15, "color": ICE, "space_after": 9},
    {"text": "• Code-coverage instrumentation, not just endpoints.", "size": 15, "color": ICE, "space_after": 9},
    {"text": "• LLM-guided mutation in the refine stage.", "size": 15, "color": ICE, "space_after": 9},
    {"text": "• Multi-agent generator/critic (AutoGen).", "size": 15, "color": ICE, "space_after": 9},
    {"text": "• Larger real-world APIs & multiple LLMs.", "size": 15, "color": ICE},
])
pill = box(s, 0.9, 6.4, 7.2, 0.6, fill=GREEN)
fill_text(pill, "Generate with the LLM · decide with the contract", size=15, bold=True, color=WHITE)
notes(s, "Sonuç: LLM üretimi + deterministik sözleşme-temelli oracle ile 8 hatanın 8'ini de yakaladık; "
        "kör fuzzing'i (2/8) açık ara geçtik. Ders: LLM üretsin ve açıklasın, kararı oracle versin. "
        "Gelecek iş: durumlu/auth akışlar, kod-kapsama, LLM-güdümlü mutasyon, çok-ajanlı kurulum, daha büyük "
        "API'ler ve farklı modeller. Teşekkürler, sorular?")

prs.save("presentation/CS460_Slides.pptx")
print("Wrote presentation/CS460_Slides.pptx")
