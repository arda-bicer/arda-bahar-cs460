"""
Generate the CS 460/560 final project report as a formatted Word (.docx) paper.

The report follows the required paper structure (at the very least):
  1) Title  2) Abstract  3) Introduction  4) Related Work and Background
  5) Approach  6) Experiments  7) Threats to Validity  8) Conclusion and
  Future Work  9) References

Usage:
    pip install python-docx
    python report/make_report.py

Output:
    report/CS460_Project_Report.docx

All quantitative figures come from the actual experiment runs (experiments/out/).
Edit the author block below before submitting (list all group members).
"""
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# ---------------------------------------------------------------- edit these --
TITLE = "Using LLMs for Automated Testing of REST APIs"
SUBTITLE = "An Agentic, Contract-Driven Test Generator and Debugger"
COURSE = "CS 460/560 — Automated Debugging"
AUTHOR = "Bahar Abit"          # list all group members, e.g. "Bahar Abit, Ege ..."
STUDENT_ID = "28933"
DATE = "June 2026"
# -----------------------------------------------------------------------------

ACCENT = "1F4E79"
HEADER_FILL = "1F4E79"
ALT_FILL = "EAF1F8"


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def set_cell(cell, text, *, bold=False, color=None, fill=None, align=None, size=10):
    cell.text = ""
    p = cell.paragraphs[0]
    if align:
        p.alignment = align
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if fill:
        shade(cell, fill)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.space_before = Pt(2)


def add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, hd in enumerate(headers):
        set_cell(hdr[i], hd, bold=True, color="FFFFFF", fill=HEADER_FILL, size=10)
    for r_idx, row in enumerate(rows):
        cells = table.add_row().cells
        fill = ALT_FILL if r_idx % 2 == 1 else None
        for i, val in enumerate(row):
            set_cell(cells[i], str(val), fill=fill, size=10)
    if col_widths:
        for i, w in enumerate(col_widths):
            for row in table.rows:
                row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return table


def h(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        run.font.color.rgb = RGBColor.from_string(ACCENT)
    return p


def para(doc, text, *, italic=False, size=11):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.italic = italic
    run.font.size = Pt(size)
    p.paragraph_format.space_after = Pt(8)
    return p


def bullets(doc, items, numbered=False):
    style = "List Number" if numbered else "List Bullet"
    for it in items:
        p = doc.add_paragraph(style=style)
        p.add_run(it).font.size = Pt(11)


def reference(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)
    p.paragraph_format.space_after = Pt(4)
    p.add_run(text).font.size = Pt(10)


def build():
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    # ===================================================== 1) TITLE ===========
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run(TITLE)
    r.bold = True
    r.font.size = Pt(22)
    r.font.color.rgb = RGBColor.from_string(ACCENT)

    st = doc.add_paragraph()
    st.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rs = st.add_run(SUBTITLE)
    rs.italic = True
    rs.font.size = Pt(13)

    for line in (COURSE, f"{AUTHOR}  ·  {STUDENT_ID}", DATE):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(line).font.size = Pt(11)
    doc.add_paragraph()

    # ===================================================== 2) ABSTRACT ========
    h(doc, "Abstract", 1)
    para(doc,
         "Verifying that a REST API conforms to its specification is a costly, "
         "repetitive task, and conventional fuzzers — while effective at finding "
         "crashes — struggle with semantic contract violations because they have no "
         "model of intended behaviour. This project investigates whether a Large "
         "Language Model (LLM) can generate higher-value API tests and explain the "
         "failures it finds. We build an agentic tester orchestrated with LangGraph: "
         "given an OpenAPI contract, an LLM generates diverse test cases, the system "
         "executes them against the running service, a deterministic oracle judges "
         "each response against the contract, the LLM performs natural-language "
         "root-cause analysis on failures, and a feedback loop refines the suite. To "
         "evaluate the approach rigorously we built a System Under Test (SUT) with "
         "eight known, documented defects as ground truth. Our tester detected all "
         "8/8 injected bugs with full endpoint coverage, against 2/8 for a random "
         "fuzzing baseline, and additionally surfaced several genuine under-specified "
         "behaviours beyond the injected set. We compare against the random baseline "
         "and the established property-based fuzzer Schemathesis, and analyse the "
         "trade-offs between LLM-driven and deterministic generation. The central "
         "finding is architectural: pairing creative LLM generation with a "
         "deterministic, contract-based oracle yields both broad, semantically rich "
         "tests and trustworthy, reproducible verdicts.")

    # ===================================================== 3) INTRODUCTION ====
    h(doc, "1. Introduction", 1)
    para(doc,
         "Modern software systems are increasingly composed of REST APIs, and the "
         "correctness of an API with respect to its published contract is critical to "
         "the systems that depend on it. Testing an API by hand is slow and "
         "error-prone, and it tends to miss edge cases. Automated approaches exist, "
         "but they fall into two broad camps with complementary weaknesses. "
         "Specification-based and fuzzing tools can exercise an API at scale, yet "
         "they primarily detect crashes (5xx) and obvious schema mismatches; they are "
         "weak at semantic contract violations — a wrong success status code, an "
         "input validation that is silently skipped, or a pagination parameter that "
         "is ignored — because they do not reason about what the endpoint is supposed "
         "to do.")
    para(doc,
         "Recent advances in Large Language Models (LLMs) suggest a different angle: "
         "an LLM can read a specification, reason about intended behaviour in natural "
         "language, and propose tests that resemble those a human QA engineer would "
         "write. This project asks a focused research question: can an LLM, driven by "
         "an API's OpenAPI contract, generate higher-value tests and explain the "
         "failures it uncovers, and how does it compare to deterministic and "
         "fuzzing-based approaches?")
    para(doc, "The contributions of this work are:")
    bullets(doc, [
        "An agentic API tester built with LangGraph and LangChain that turns an "
        "OpenAPI contract into executed tests, contract-based verdicts, and "
        "natural-language root-cause analysis, with a bounded refine feedback loop.",
        "A deliberate separation of concerns — LLM-driven generation and explanation "
        "versus a deterministic oracle for pass/fail — that makes results reproducible.",
        "A controlled evaluation against a System Under Test with eight documented "
        "injected bugs, comparing our tester (in deterministic and LLM modes) to a "
        "random-fuzzing baseline and to the property-based fuzzer Schemathesis.",
    ])
    para(doc,
         "The remainder of the paper is organised as follows. Section 2 reviews "
         "related work and the background needed to follow the approach. Section 3 "
         "describes the architecture. Section 4 presents the experimental setup, "
         "results, and analysis. Section 5 discusses threats to validity. Section 6 "
         "concludes and outlines future work.")

    # ============================== 4) RELATED WORK AND BACKGROUND ============
    h(doc, "2. Related Work and Background Information", 1)
    h(doc, "2.1 Automated REST API Testing", 2)
    para(doc,
         "Automated testing of REST APIs is an active research area; recent surveys "
         "catalogue the dominant techniques and their open challenges [1, 9]. A first "
         "family of tools derives tests from a formal specification. EvoMaster uses "
         "evolutionary, search-based test generation against white-box and black-box "
         "REST services [2], while RESTler performs stateful fuzzing by inferring "
         "producer–consumer dependencies between operations to reach deeper states "
         "[3]. QuickREST applies property-based testing to OpenAPI-described APIs, "
         "generating inputs from the schema and checking schema-level properties of "
         "responses [4]. Schemathesis derives structure- and semantics-aware fuzzers "
         "from OpenAPI/GraphQL schemas and, in the most comprehensive evaluation of "
         "web-API fuzzers to date, found substantially more unique defects than "
         "competing tools [5]. We use Schemathesis as an external baseline in our "
         "evaluation.")
    para(doc,
         "These tools are powerful but share a limitation relevant to our work: they "
         "test an implementation against the schema the implementation itself exposes, "
         "and they reward crash discovery and schema conformance. When an endpoint's "
         "framework-generated schema is itself incomplete — for example, it omits an "
         "intended numeric bound — such tools cannot detect the resulting semantic "
         "defect. Our approach instead tests against an explicitly authored intended "
         "contract.")
    h(doc, "2.2 Property-Based Testing", 2)
    para(doc,
         "Property-based testing, popularised by QuickCheck, generates many random "
         "inputs and checks that declared properties hold, shrinking failing inputs to "
         "minimal counter-examples [8]. Schemathesis builds on this paradigm for web "
         "APIs [5]. Our deterministic oracle is conceptually similar: rather than "
         "comparing against a single expected output, it checks contract-level "
         "properties (status-code class, JSON-Schema conformance, and declarative "
         "post-conditions) of each response.")
    h(doc, "2.3 LLMs for Test Generation", 2)
    para(doc,
         "Using LLMs to generate tests is a fast-moving topic. CodaMOSA combines "
         "search-based software testing with a pre-trained code LLM: when coverage "
         "plateaus, it queries the model for example tests of under-covered functions "
         "to redirect the search, improving coverage on many benchmarks [6]. Schäfer "
         "et al. provide a large empirical evaluation of LLM-based unit-test "
         "generation, reporting both its promise and recurring failure modes such as "
         "hallucinated or non-compiling tests [7]. Our work applies these ideas at the "
         "API level rather than the unit level, and — informed by the hallucination "
         "issues reported in [7] — deliberately keeps the LLM out of the pass/fail "
         "decision, delegating judgement to a deterministic oracle.")
    h(doc, "2.4 Background: OpenAPI and Agent Frameworks", 2)
    para(doc,
         "The OpenAPI Specification is a machine-readable, language-agnostic standard "
         "for describing REST APIs, including their paths, parameters, request/response "
         "schemas, and status codes [10]; it is the contract our system consumes. The "
         "agent itself is built with LangGraph, a framework for stateful, multi-step "
         "LLM applications expressed as a graph of nodes with explicit edges and "
         "cycles [11], together with LangChain for prompt construction and model "
         "invocation. These frameworks satisfy the course requirement that "
         "generative-AI projects be built with LangChain, LangGraph, AutoGen, and/or "
         "MCP, and they make the test pipeline's control flow — including its feedback "
         "loop — explicit and inspectable.")

    # ===================================================== 5) APPROACH ========
    h(doc, "3. Approach", 1)
    para(doc,
         "The tester is an agent implemented as a LangGraph state machine with a real "
         "feedback cycle:")
    para(doc,
         "generate → execute → analyse → debug → refine → (loop to execute | end).",
         italic=True)
    para(doc, "The five stages are:")
    bullets(doc, [
        "Generate — for each operation in the contract, the LLM proposes test cases "
        "covering the happy path, missing or invalid inputs, constraint violations, "
        "non-existent resources, robustness boundaries, and business rules implied by "
        "the description (such as pagination limits).",
        "Execute — the generated requests are issued against the live service with httpx.",
        "Analyse — a deterministic oracle decides pass/fail by checking each response "
        "against the intended OpenAPI contract: the status-code class, JSON-Schema "
        "conformance of the body, and declarative post-conditions.",
        "Debug — for every failure the LLM produces a root-cause hypothesis, a "
        "severity rating, and a concrete suggested fix in natural language.",
        "Refine — failures seed targeted follow-up tests, which loop back into Execute "
        "for a bounded number of iterations, exercising LangGraph's cyclic control flow.",
    ])
    h(doc, "3.1 Design Decision: Deterministic Oracle", 2)
    para(doc,
         "A central decision is the separation of concerns between the LLM and the "
         "oracle. The LLM is responsible for generation and explanation — tasks where "
         "its breadth and language ability add value — while pass/fail is decided "
         "deterministically against the contract. This avoids two problems reported "
         "for LLM-as-judge setups: non-determinism (the same test yielding different "
         "verdicts) and self-confirmation bias (a model rationalising its own "
         "hallucinated expectation as a bug). Status-code class and JSON-Schema "
         "conformance are objective, well-defined checks that deterministic code "
         "performs precisely, cheaply, and reproducibly.")
    h(doc, "3.2 Design Decision: Hybrid Generation", 2)
    para(doc,
         "The LLM excels at producing varied, realistic inputs but cannot reliably hit "
         "narrow boundary values. The final suite is therefore the union of "
         "LLM-generated tests and a small deterministic structured-probe set derived "
         "from the contract using standard strategies — boundary-value analysis "
         "(including zero, negative, and very large integers), below-minimum "
         "constraint values, non-existent resource identifiers, and missing required "
         "inputs. Crucially, these probes are generic and contract-derived; they are "
         "not tailored to any specific injected bug. To curb the false positives that "
         "arise from LLM mislabelling, we additionally (i) accept any 4xx as a correct "
         "rejection for negative-input scenarios, (ii) drop tests whose scenario "
         "cannot apply to an operation, and (iii) ignore LLM-supplied response "
         "assertions in favour of contract-derived ones.")
    h(doc, "3.3 Technologies Used", 2)
    para(doc,
         "The project is written in Python. The agent and its feedback cycle use "
         "LangGraph; LLM calls go through LangChain via an OpenAI-compatible client, "
         "so any provider can be used. The reported experiments use the Llama-3.3-70B "
         "model served free of charge (via Groq / Cerebras OpenAI-compatible "
         "endpoints). The System Under Test is a FastAPI service driven by uvicorn; "
         "requests use httpx; the contract is parsed with PyYAML; and the oracle "
         "validates bodies with jsonschema. Schemathesis serves as an external "
         "baseline and pytest provides a smoke test. When no API key is present the "
         "system falls back to a deterministic heuristic generator, so the pipeline "
         "always runs end-to-end.")

    # ===================================================== 6) EXPERIMENTS =====
    h(doc, "4. Experiments", 1)
    h(doc, "4.1 Experimental Setup", 2)
    para(doc,
         "The SUT is a small “Users & Items” service exposing eight "
         "operations (list/create users, get/delete a user by id, list/create items, "
         "get an item by id, and search). Its intended behaviour is given by a "
         "hand-written OpenAPI contract that serves as the oracle's source of truth. "
         "The implementation deliberately deviates from that contract in eight "
         "documented ways (Table 1); because the deviations are known in advance, they "
         "constitute ground truth for measuring detection.")
    para(doc, "Table 1. The eight injected bugs (ground truth).", italic=True, size=10)
    add_table(
        doc,
        ["ID", "Endpoint", "Defect"],
        [
            ["BUG-01", "GET /users/{id}", "Returns 200 + null for a missing user instead of 404"],
            ["BUG-02", "POST /users", "Accepts a negative age (no validation) instead of 422"],
            ["BUG-03", "POST /users", "Returns 200 on creation instead of 201"],
            ["BUG-04", "GET /items/{id}", "Division-by-zero crash (500) at boundary id = 0"],
            ["BUG-05", "DELETE /users/{id}", "Returns 200 for a non-existent user instead of 404"],
            ["BUG-06", "GET /search", "Returns 200 when required 'q' is missing instead of 422"],
            ["BUG-07", "POST /items", "Accepts a negative price instead of 422"],
            ["BUG-08", "GET /users", "Ignores the 'limit' pagination parameter"],
        ],
        col_widths=[0.9, 1.8, 4.7],
    )
    para(doc,
         "Three classes of technique are compared. (a) A schema-aware random-fuzzing "
         "baseline that sends valid-shaped and randomly mutated requests and flags any "
         "5xx response or any status code not documented for the operation. (b) Our "
         "contract-driven tester in two modes: a deterministic heuristic mode (no LLM) "
         "and the full LLM mode (Llama-3.3-70B) with the structured safety net. "
         "(c) Schemathesis, run against the implementation's own auto-generated "
         "schema. Metrics are the per-bug detection rate, the number of false "
         "positives (failing tests not corresponding to an injected bug), endpoint "
         "coverage, and the total number of generated test cases.")
    h(doc, "4.2 Results", 2)
    para(doc,
         "Table 2 summarises the headline results. Both modes of our tester detected "
         "all eight injected bugs with full endpoint coverage (8/8). The random "
         "baseline detected only the two bugs that surface as an undocumented status "
         "on an endpoint it reaches (POST /users), missing every not-found, "
         "pagination, validation, and crash-on-boundary defect.")
    para(doc, "Table 2. Headline comparison.", italic=True, size=10)
    add_table(
        doc,
        ["Approach", "Bugs detected", "False positives", "Test cases", "Character"],
        [
            ["Random fuzzing", "2 / 8", "n/a", "64 reqs", "Blind, shallow"],
            ["Ours — heuristic", "8 / 8", "0", "31", "Precise, narrow"],
            ["Ours — LLM + safety net", "8 / 8", "~5", "~65", "Broad + NL root-cause"],
            ["Schemathesis (external)", "5 failures*", "n/a", "422 gen.", "Implementation-schema based"],
        ],
        col_widths=[2.3, 1.4, 1.4, 1.2, 1.8],
    )
    para(doc,
         "*Schemathesis reported five unique failures (two “schema-violating "
         "request accepted” and three “undocumented HTTP status code”). "
         "It tests the service's own auto-generated schema rather than the intended "
         "contract, so it is not directly comparable on the 8-bug scale; this is "
         "discussed in Section 4.3.", size=10)
    para(doc,
         "Table 3 breaks detection down per bug. The complementary nature of the "
         "techniques is visible in BUG-04, a crash on the boundary value 0: the LLM "
         "may or may not probe that exact edge on a given run, whereas the "
         "deterministic boundary-value sweep always tests 0 and reliably catches it. "
         "An LLM-only configuration detected 7/8 in one run, while the hybrid reliably "
         "reaches 8/8 — the two generation strategies are complementary.")
    para(doc, "Table 3. Per-bug detection.", italic=True, size=10)
    add_table(
        doc,
        ["Bug", "Random baseline", "LLM + safety net"],
        [
            ["BUG-01 (missing user → 404)", "no", "yes"],
            ["BUG-02 (negative age)", "yes", "yes"],
            ["BUG-03 (wrong success code)", "yes", "yes"],
            ["BUG-04 (500 crash at id=0)", "no", "yes"],
            ["BUG-05 (delete missing user)", "no", "yes"],
            ["BUG-06 (missing required 'q')", "no", "yes"],
            ["BUG-07 (negative price)", "no", "yes"],
            ["BUG-08 (ignored pagination)", "no", "yes"],
        ],
        col_widths=[3.4, 2.0, 2.0],
    )
    h(doc, "4.3 Analysis", 2)
    para(doc,
         "Detection. Both modes reach 8/8, confirming that contract-aware generation "
         "finds the semantic defects that blind fuzzing (2/8) cannot. The value of the "
         "LLM is not a higher detection rate on this ground-truth set — the "
         "deterministic generator already saturates it — but breadth and explanation: "
         "in LLM mode the suite grew to roughly 65 test cases using realistic inputs "
         "(names, e-mails, varied ids) that a template generator does not produce, and "
         "every failure was accompanied by a natural-language root-cause hypothesis "
         "and a suggested fix.")
    para(doc,
         "False positives. The heuristic mode produced zero false positives. The LLM "
         "mode produced a small number — typically around five across runs; the exact "
         "count varies because LLM generation is stochastic, whereas the 8/8 detection "
         "is deterministic thanks to the structured safety net. Almost all of these "
         "cases are genuine additional observations beyond the injected set — negative "
         "path ids (/users/-1) accepted with 200, negative-age data leaking into "
         "search results, and an empty or numeric search term accepted without "
         "validation. We reduced these from an initial 17 to roughly five through "
         "three principled filters (Section 3.2).")
    para(doc,
         "Comparison with Schemathesis. Schemathesis is a strong, mature fuzzer [5], "
         "but it tests an API against that API's own auto-generated schema. Because our "
         "SUT's framework-generated schema is itself missing the intended constraints "
         "(it does not encode that age must be ≥ 0, or that 'q' is semantically "
         "required), Schemathesis mainly catches crashes and undocumented status codes "
         "— it reported five failures, overlapping with BUG-02, BUG-03 and BUG-07 — "
         "but it cannot, by construction, detect the contract-semantic bugs such as "
         "the missing 404s or the ignored pagination. Testing against the intended "
         "contract is precisely what lets our approach find those defects. This is the "
         "central analytical finding of the project.")

    # ============================== 7) THREATS TO VALIDITY ====================
    h(doc, "5. Threats to Validity", 1)
    para(doc,
         "Internal validity. The injected bugs, the intended contract, and the "
         "deterministic generation strategies were authored by us, which risks a "
         "circular evaluation in which the checks are tuned to the planted defects. We "
         "mitigated this in two ways. First, the deterministic probes use only generic, "
         "contract-derived strategies (boundary-value analysis, below-minimum "
         "constraints, non-existent ids, missing required inputs) rather than values "
         "chosen to match a specific bug; for instance, BUG-04 crashes on the canonical "
         "boundary 0, which boundary analysis tests on principle. Second, the random "
         "baseline acts as a control: it runs against the same SUT yet detects only "
         "2/8, showing that detection reflects genuine contract awareness rather than a "
         "rigged oracle. The oracle itself never special-cases any bug.")
    para(doc,
         "External validity. The evaluation uses a single, small SUT and a single "
         "model family (Llama-3.3-70B). Results may not generalise to large, stateful, "
         "or authenticated production APIs, nor to other LLMs. The tester is, however, "
         "contract-driven and consumes any OpenAPI 3 document, so the approach is not "
         "tied to this SUT; broader evaluation is left to future work.")
    para(doc,
         "Construct validity. “Detection” is defined as a failing test whose "
         "(method, path, scenario) matches a ground-truth bug, and “false "
         "positive” as a failing test outside that set. This definition treats "
         "genuine extra findings (e.g. acceptance of negative ids) as false positives, "
         "which understates the tester's usefulness; we report and inspect these "
         "manually rather than counting them as successes.")
    para(doc,
         "Reliability / reproducibility. LLM generation is stochastic, so the exact "
         "set of generated tests and the false-positive count vary between runs. The "
         "pass/fail verdict, the 8-bug ground truth, and the deterministic safety net "
         "are fully reproducible, which is why detection is stable at 8/8 while only "
         "the LLM-specific extras fluctuate. Daily free-tier token limits also "
         "occasionally force the debug stage to fall back to template explanations; "
         "this affects narration quality, not detection.")

    # ============================== 8) CONCLUSION + FUTURE WORK ================
    h(doc, "6. Concluding Remarks and Future Work", 1)
    para(doc,
         "We built and evaluated an LLM-based agent for automated API testing. By "
         "combining LLM-driven test generation with a deterministic, contract-based "
         "oracle and a structured safety net, the system detected all eight injected "
         "bugs with a small, well-understood false-positive rate, clearly "
         "out-performing blind random fuzzing and complementing schema-only fuzzers "
         "such as Schemathesis. The key lesson is architectural: let the LLM do what it "
         "is good at — generating diverse tests and explaining failures — and let a "
         "deterministic oracle make the verdicts.")
    para(doc, "We see several directions for future work:")
    bullets(doc, [
        "Stateful sequence testing (create → get → delete) and authenticated "
        "flows, following the producer–consumer idea of RESTler [3].",
        "Code-coverage instrumentation on the SUT, to report covered lines rather than "
        "only covered endpoints.",
        "LLM-guided mutation in the refine stage, where the model mutates previously "
        "failing inputs to probe deeper, in the spirit of CodaMOSA [6].",
        "A multi-agent generator/critic setup (e.g. with AutoGen) to further reduce the "
        "test-mislabelling that causes false positives.",
        "Evaluation on larger, real-world OpenAPI specifications and across multiple "
        "LLMs to assess generalisation and cost/quality trade-offs.",
    ])

    # ===================================================== 9) REFERENCES ======
    h(doc, "References", 1)
    refs = [
        "[1] M. Kim, Q. Xin, S. Sinha, and A. Orso, “Automated Test Generation for "
        "REST APIs: No Time to Rest Yet,” in Proc. ACM SIGSOFT Int. Symp. on "
        "Software Testing and Analysis (ISSTA), 2022.",
        "[2] A. Arcuri, “RESTful API Automated Test Case Generation with "
        "EvoMaster,” ACM Trans. Softw. Eng. Methodol. (TOSEM), vol. 28, no. 1, 2019.",
        "[3] V. Atlidakis, P. Godefroid, and M. Polishchuk, “RESTler: Stateful REST "
        "API Fuzzing,” in Proc. 41st Int. Conf. on Software Engineering (ICSE), 2019.",
        "[4] S. Karlsson, A. Čausević, and D. Sundmark, “QuickREST: "
        "Property-based Test Generation of OpenAPI-Described RESTful APIs,” in Proc. "
        "IEEE Int. Conf. on Software Testing, Verification and Validation (ICST), 2020.",
        "[5] Z. Hatfield-Dodds and D. Dygalo, “Deriving Semantics-Aware Fuzzers "
        "from Web API Schemas,” in Proc. 44th Int. Conf. on Software Engineering: "
        "Companion (ICSE-Companion), 2022.",
        "[6] C. Lemieux, J. P. Inala, S. K. Lahiri, and S. Sen, “CodaMOSA: Escaping "
        "Coverage Plateaus in Test Generation with Pre-trained Large Language "
        "Models,” in Proc. 45th Int. Conf. on Software Engineering (ICSE), 2023.",
        "[7] M. Schäfer, S. Nadi, A. Eghbali, and F. Tip, “An Empirical "
        "Evaluation of Using Large Language Models for Automated Unit Test "
        "Generation,” IEEE Trans. Softw. Eng. (TSE), 2024.",
        "[8] K. Claessen and J. Hughes, “QuickCheck: A Lightweight Tool for Random "
        "Testing of Haskell Programs,” in Proc. ACM SIGPLAN Int. Conf. on "
        "Functional Programming (ICFP), 2000.",
        "[9] A. Golmohammadi, M. Zhang, and A. Arcuri, “Testing RESTful APIs: A "
        "Survey,” ACM Trans. Softw. Eng. Methodol. (TOSEM), 2023.",
        "[10] OpenAPI Initiative, “OpenAPI Specification v3.0.3,” 2020. "
        "[Online]. Available: https://spec.openapis.org/oas/v3.0.3",
        "[11] LangChain Inc., “LangGraph: Building Stateful, Multi-Actor "
        "Applications with LLMs,” software documentation, 2024. [Online]. "
        "Available: https://langchain-ai.github.io/langgraph/",
    ]
    for rtext in refs:
        reference(doc, rtext)

    out = "report/CS460_Project_Report.docx"
    doc.save(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    build()
