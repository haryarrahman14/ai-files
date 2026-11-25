"""Mock knowledge base for a product demo: eight documents from a fictional bookkeeping firm.

    cd apps/api && uv run --with reportlab python tools/demo_docs.py --out <dir>

Larkspur Ledger Services is made up, as are its address, phone and the reserved .example domain. The documents hold
only the firm's own policies, prices and schedules (no tax law, rates or statutory deadlines), and every fact lives in
one place in FACTS below so the files agree with each other.
"""

import argparse
from datetime import date, timedelta
from pathlib import Path

FIRM = "Larkspur Ledger Services"
LEGAL = "Larkspur Ledger Services Sdn. Bhd."
ADDRESS = "Level 9, Wisma Larkspur, 18 Jalan Teratai Biru, 50450 Kuala Lumpur"
PHONE = "+60 3-2788 1450"
DOMAIN = "larkspurledger.example"
SUPPORT_EMAIL = f"support@{DOMAIN}"
BILLING_EMAIL = f"billing@{DOMAIN}"
ONBOARDING_EMAIL = f"onboarding@{DOMAIN}"
PAYABLES_EMAIL = f"payables@{DOMAIN}"
PORTAL = f"portal.{DOMAIN}"

HOURS_WEEKDAY = "9:00 AM - 6:00 PM"
HOURS_SATURDAY = "9:00 AM - 1:00 PM"
CLOSURE = "Thursday 24 December 2026 to Friday 1 January 2027"
REOPEN = "Monday 4 January 2027"

PAY_DAYS = 14
GRACE_DAYS = 7
LATE_FEE = "1.5% per month"
DISPUTE_DAYS = 10
MEAL_LIMIT = 60

# name, monthly fee RM, transactions included, extra transaction fee RM, users, support level, reconciliation
PLANS = [
    ("Starter", 380, 150, 1.50, 2, "Email, replies within 2 business days", "Monthly"),
    ("Growth", 890, 600, 1.20, 5, "Email and phone, replies next business day", "Weekly"),
    ("Scale", 1950, 2000, 0.90, 15, "Dedicated account manager, same-business-day replies", "Daily (business days)"),
]
ADDONS = [
    ("Payroll run", "per run, up to 10 employees", 150),
    ("Payroll run, extra employee", "per employee per run, above 10", 12),
    ("Year-end pack", "per financial year", 1200),
    ("Extra bank account", "per account per month", 45),
    ("Extra user", "per user per month", 30),
    ("Management report pack", "per month", 250),
    ("Catch-up bookkeeping", "per month of backlog", 420),
    ("Multi-currency ledger", "per month", 90),
]


def support_hours_lines() -> list[str]:
    return [
        f"Monday to Friday: {HOURS_WEEKDAY}",
        f"Saturday: {HOURS_SATURDAY}",
        "Closed on Sundays and public holidays",
    ]


def payment_runs() -> list[tuple[date, date]]:
    """One supplier payment run a month, December 2026 to November 2027: the 20th, or the Friday before when it
    falls on a weekend; invoice cut-off 7 calendar days before the run."""
    runs = []
    for i in range(12):
        year, month = 2026 + (11 + i) // 12, (11 + i) % 12 + 1
        run = date(year, month, 20)
        while run.weekday() >= 5:
            run -= timedelta(days=1)
        runs.append((run, run - timedelta(days=7)))
    return runs


def long_date(d: date) -> str:
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B %Y')}"


# ---------------------------------------------------------------- PDF


def pdf_doc(path: Path, title: str, ref: str, story: list) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.platypus import SimpleDocTemplate

    ink, accent = colors.HexColor("#1f2a37"), colors.HexColor("#2f5d50")

    class NumberedCanvas(canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            for state in self._pages:
                self.__dict__.update(state)
                self._chrome(len(self._pages))
                super().showPage()
            super().save()

        def _chrome(self, total: int) -> None:
            w, h = A4
            self.setFillColor(accent)
            self.rect(0, h - 6 * mm, w, 6 * mm, stroke=0, fill=1)
            self.setFillColor(ink)
            self.setFont("Helvetica-Bold", 15)
            self.drawString(20 * mm, h - 18 * mm, FIRM.upper())
            self.setFont("Helvetica", 8)
            self.drawString(20 * mm, h - 23 * mm, ADDRESS)
            self.drawRightString(w - 20 * mm, h - 18 * mm, f"T {PHONE}")
            self.drawRightString(w - 20 * mm, h - 23 * mm, f"E {SUPPORT_EMAIL}")
            self.setStrokeColor(accent)
            self.setLineWidth(0.8)
            self.line(20 * mm, h - 27 * mm, w - 20 * mm, h - 27 * mm)
            self.setLineWidth(0.4)
            self.line(20 * mm, 18 * mm, w - 20 * mm, 18 * mm)
            self.setFont("Helvetica", 8)
            self.drawString(20 * mm, 13 * mm, f"{LEGAL}  |  {title}  |  Ref. {ref}  |  Effective 1 November 2026")
            self.drawRightString(w - 20 * mm, 13 * mm, f"Page {self._pageNumber} of {total}")

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=34 * mm,
        bottomMargin=24 * mm,
        title=title,
        author=LEGAL,
        subject=title,
    )
    doc.build(story, canvasmaker=NumberedCanvas)


def pdf_kit():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

    base = getSampleStyleSheet()
    ink, accent = colors.HexColor("#1f2a37"), colors.HexColor("#2f5d50")
    s = {
        "title": ParagraphStyle("t", parent=base["Title"], fontSize=20, textColor=ink, alignment=TA_LEFT, spaceAfter=4),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontSize=10, textColor=colors.HexColor("#5b6470")),
        "h1": ParagraphStyle("h1", parent=base["Heading2"], fontSize=13, textColor=accent, spaceBefore=10),
        "h2": ParagraphStyle("h2", parent=base["Heading3"], fontSize=11, textColor=ink, spaceBefore=8, spaceAfter=2),
        "p": ParagraphStyle("p", parent=base["Normal"], fontSize=10, leading=14.5, spaceAfter=5),
        "li": ParagraphStyle("li", parent=base["Normal"], fontSize=10, leading=14, leftIndent=12, bulletIndent=2),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontSize=9, leading=12),
        "head": ParagraphStyle("hd", parent=base["Normal"], fontSize=9, leading=12, textColor=colors.white),
    }

    def table(rows: list[list[str]], widths: list[float]) -> Table:
        data = [[Paragraph(f"<b>{c}</b>", s["head"]) for c in rows[0]]]
        data += [[Paragraph(str(c), s["cell"]) for c in r] for r in rows[1:]]
        t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), accent),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9aa5b1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f3")]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return t

    def bullets(items: list[str]) -> list:
        return [Paragraph(i, s["li"], bulletText="•") for i in items]

    return s, Paragraph, Spacer, table, bullets, mm


def onboarding_pdf(path: Path) -> None:
    from reportlab.platypus import PageBreak

    s, P, Sp, table, bullets, mm = pdf_kit()
    story = [
        P("Client Onboarding Guide", s["title"]),
        P("For new bookkeeping clients on the Starter, Growth and Scale plans", s["sub"]),
        Sp(1, 6 * mm),
        P("1. Welcome", s["h1"]),
        P(
            f"Thank you for choosing {FIRM}. This guide explains how your first four weeks with us work: the "
            "documents we need from you, what happens each week, how to use your client portal, and who to contact. "
            "Most clients are fully onboarded within 4 weeks of signing their engagement letter.",
            s["p"],
        ),
        P(
            "Your onboarding is led by our Onboarding Team. Once onboarding is complete, your file moves to your "
            "regular bookkeeping team, and you will receive a short handover email confirming the change.",
            s["p"],
        ),
        P("2. What we need from you", s["h1"]),
        P(
            "Please upload the following to the client portal within 5 business days of signing. "
            "Items marked Required must be received before we can start your first month-end close.",
            s["p"],
        ),
        table(
            [
                ["#", "Document", "Format we accept", "Status"],
                ["2.1", "Signed engagement letter", "PDF", "Required"],
                ["2.2", "Company registration documents", "PDF or image", "Required"],
                ["2.3", "Bank statements for the last 3 months, every business account", "CSV, OFX or PDF", "Required"],
                ["2.4", "Opening trial balance or last closed accounts", "Excel or PDF", "Required"],
                ["2.5", "List of regular suppliers and customers", "Excel or CSV", "Required"],
                ["2.6", "Open sales invoices and unpaid supplier bills", "PDF or Excel", "Required"],
                ["2.7", "Loan, lease and hire-purchase agreements", "PDF", "If applicable"],
                ["2.8", "Fixed asset register", "Excel", "If applicable"],
                ["2.9", "Payroll summary for the last 3 months", "Excel or PDF", "If you use our payroll add-on"],
                [
                    "2.10",
                    "Read-only access to your accounting software",
                    "Invitation to " + ONBOARDING_EMAIL,
                    "If applicable",
                ],
            ],
            [12, 78, 45, 35],
        ),
        Sp(1, 3 * mm),
        P(
            "If a document is not available, tell us in the portal comment box on that item. We will agree an "
            "alternative with you rather than hold up your onboarding.",
            s["p"],
        ),
        PageBreak(),
        P("3. Your onboarding timeline", s["h1"]),
        P("The timeline below starts on the day we receive your signed engagement letter.", s["p"]),
        table(
            [
                ["Week", "What we do", "What you do"],
                [
                    "Week 1",
                    "Kick-off call (45 minutes). Create your portal account and users. Send the document request list.",
                    "Attend the kick-off call. Log in to the portal and upload the Required documents.",
                ],
                [
                    "Week 2",
                    "Review your documents. Set up your chart of accounts, bank feeds and supplier and customer lists.",
                    "Answer our setup questions in the portal within 2 business days.",
                ],
                [
                    "Week 3",
                    "Post opening balances. Reconcile the last 3 months of bank statements. Raise any unmatched items.",
                    "Explain unmatched transactions in the portal under Needs your input.",
                ],
                [
                    "Week 4",
                    "Run a trial month-end close and send you the first management summary. Handover call.",
                    "Review the summary and confirm sign-off of onboarding in the portal.",
                ],
            ],
            [20, 80, 70],
        ),
        Sp(1, 3 * mm),
        P(
            "If Required documents arrive late, each week of the timeline moves back by the same number of days. "
            "Your first regular month-end close starts in the month after onboarding sign-off.",
            s["p"],
        ),
        P("4. Your portal access", s["h1"]),
        P("4.1 Logging in", s["h2"]),
        P(
            f"Your portal address is {PORTAL}. Your account owner receives an invitation email in Week 1; "
            "the invitation is valid for 72 hours. Every login uses two-step verification with an authenticator app.",
            s["p"],
        ),
        P("4.2 Users", s["h2"]),
        P(
            "The number of portal users depends on your plan: Starter includes 2 users, Growth includes 5 users and "
            "Scale includes 15 users. Extra users cost RM 30 per user per month (see the Service Price List 2026).",
            s["p"],
        ),
        P("4.3 What you can do in the portal", s["h2"]),
        *bullets(
            [
                "Upload bank statements, invoices and receipts (up to 20 MB per file).",
                "Answer questions from your bookkeeper under Needs your input.",
                "Download your monthly management summary and invoices from us.",
                "Add or remove users, if you are the account owner.",
            ]
        ),
        PageBreak(),
        P("5. Who to contact", s["h1"]),
        table(
            [
                ["Topic", "Contact", "When"],
                ["Onboarding questions and documents", ONBOARDING_EMAIL, "During onboarding (Weeks 1 to 4)"],
                ["Day-to-day bookkeeping and portal help", f"{SUPPORT_EMAIL} or {PHONE}", "Support hours (below)"],
                ["Invoices from us and payments", BILLING_EMAIL, "Support hours (below)"],
                ["Supplier invoices for payment runs", PAYABLES_EMAIL, "Before the cut-off date for each run"],
            ],
            [60, 60, 50],
        ),
        P("5.1 Support hours", s["h2"]),
        *bullets(support_hours_lines()),
        Sp(1, 2 * mm),
        P(
            f"Year-end closure: our office and support lines are closed from {CLOSURE}. We reopen on {REOPEN}.",
            s["p"],
        ),
        P("6. Related documents", s["h1"]),
        *bullets(
            [
                "Invoice and Payment Terms",
                "Bank Reconciliation FAQ",
                "Month-End Close Checklist",
                "Service Price List 2026",
                "Supplier Payment Schedule",
            ]
        ),
    ]
    pdf_doc(path, "Client Onboarding Guide", "LLS-ONB-2026-11", story)


def invoice_terms_pdf(path: Path) -> None:
    s, P, Sp, table, bullets, mm = pdf_kit()
    story = [
        P("Invoice and Payment Terms", s["title"]),
        P("How we invoice our clients, and how and when to pay", s["sub"]),
        Sp(1, 6 * mm),
        P("1. Invoicing cycle", s["h1"]),
        P(
            "We invoice the monthly plan fee in advance on the 1st day of each month. Usage charges for the previous "
            "month (extra transactions above your plan allowance, and add-ons such as payroll runs) are added to the "
            "same invoice. Invoices are emailed to your account owner and are also available in the client portal.",
            s["p"],
        ),
        P("2. Payment due date", s["h1"]),
        P(
            f"Payment is due within {PAY_DAYS} days of the invoice date. For example, an invoice dated 1 March is "
            "due on 15 March. Please quote the invoice number as the payment reference.",
            s["p"],
        ),
        P("3. Accepted payment methods", s["h1"]),
        table(
            [
                ["Method", "Details", "Fee charged by us"],
                ["DuitNow transfer", "To the account shown on the invoice", "None"],
                ["FPX online banking", "Pay now link in the client portal", "None"],
                ["Bank transfer (IBG)", "To the account shown on the invoice", "None"],
                ["Credit or debit card", "Visa or Mastercard, in the client portal", "None"],
                ["Direct debit", "Monthly, set up through the portal", "None"],
            ],
            [45, 85, 40],
        ),
        Sp(1, 2 * mm),
        P("We do not accept cash or cheques.", s["p"]),
        P("4. Late payment", s["h1"]),
        P(
            f"If an invoice is not paid by its due date, we allow a grace period of {GRACE_DAYS} days. After the "
            f"grace period, a late fee of {LATE_FEE} is charged on the overdue balance until it is paid in full. "
            "We send a reminder on the due date and again when the grace period ends.",
            s["p"],
        ),
        P(
            "If an invoice is still unpaid 30 days after its due date, we may pause work on your file until the "
            "balance is cleared. We will always email you before pausing any work.",
            s["p"],
        ),
        P("5. Disputes", s["h1"]),
        P(
            f"If you disagree with any item on an invoice, email {BILLING_EMAIL} within {DISPUTE_DAYS} days of the "
            "invoice date, quoting the invoice number and the item in question. You only need to pay the undisputed "
            "part by the due date, and no late fee is charged on the disputed amount while we review it. We reply "
            "to every dispute within 5 business days.",
            s["p"],
        ),
        P("6. Refunds", s["h1"]),
        *bullets(
            [
                "Plan fees are not refunded for a month that has already started.",
                "If you cancel, give 30 days' notice in writing; you pay for the notice period only.",
                "If we charge you in error, we refund the full amount within 10 business days of confirming the error.",
                "Refunds go back to the original payment method.",
                "Credit balances can be kept on account and used against your next invoice instead.",
            ]
        ),
        P("7. Contact", s["h1"]),
        P(
            f"Billing questions: {BILLING_EMAIL} or {PHONE}, during support hours: Monday to Friday {HOURS_WEEKDAY}, "
            f"Saturday {HOURS_SATURDAY}, closed on Sundays and public holidays.",
            s["p"],
        ),
    ]
    pdf_doc(path, "Invoice and Payment Terms", "LLS-FIN-2026-03", story)


def bank_rec_pdf(path: Path) -> None:
    s, P, Sp, table, bullets, mm = pdf_kit()

    def qa(q: str, *answer) -> list:
        return [P(q, s["h2"]), *[a if not isinstance(a, str) else P(a, s["p"]) for a in answer]]

    story = [
        P("Bank Reconciliation FAQ", s["title"]),
        P("Common questions about how we reconcile your bank accounts", s["sub"]),
        Sp(1, 4 * mm),
        P("General", s["h1"]),
        *qa(
            "Q1. How often do you reconcile my bank accounts?",
            "It depends on your plan:",
            table([["Plan", "Reconciliation frequency"], *[[p[0], p[6]] for p in PLANS]], [50, 120]),
        ),
        *qa(
            "Q2. Which bank accounts are included?",
            "Each plan includes 1 business bank account. Every extra bank account is RM 45 per account per month "
            "(see the Service Price List 2026). Credit card and e-wallet accounts count as bank accounts.",
        ),
        P("Statements", s["h1"]),
        *qa(
            "Q3. What statement formats do you accept?",
            *bullets(
                [
                    "CSV export from your online banking (preferred).",
                    "OFX or QFX files.",
                    "PDF statements downloaded from your bank. Scanned or photographed statements are accepted but "
                    "take longer to process.",
                    "Automatic bank feeds, where your bank supports them. Set these up in the portal under Banking.",
                ]
            ),
            "We do not accept statements sent as screenshots in chat apps.",
        ),
        *qa(
            "Q4. How do I upload statements?",
            *bullets(
                [
                    f"Log in to the client portal at {PORTAL}.",
                    "Go to Banking, then Upload statement.",
                    "Choose the bank account and the statement period.",
                    "Drag in the file (up to 20 MB per file) and press Upload.",
                ]
            ),
            "You will see the statement under Received within a few minutes. If a statement overlaps a period we "
            "already have, the portal asks you to confirm before replacing it.",
        ),
        *qa(
            "Q5. What is the cut-off for statements each month?",
            "Statements uploaded by 5:00 PM on the 3rd business day of the following month are included in that "
            "month's close. Statements received after the cut-off are reconciled in the next month's close, and the "
            "month-end summary will show the account as not yet reconciled.",
        ),
        P("Unmatched transactions", s["h1"]),
        *qa(
            "Q6. What happens with transactions you cannot match?",
            "We list them in the portal under Needs your input, with the date, amount and description from your "
            "statement. Please explain each one or upload the supporting document within 5 business days.",
            "If we have no answer after 5 business days, we post the transaction to a suspense account so the "
            "month can close, and we keep the question open. Items stay in suspense until you answer them; we "
            "never guess what a transaction is for.",
        ),
        *qa(
            "Q7. Will unmatched items delay my month-end summary?",
            "No. The summary is sent on time and lists the open items and their total, so you can see what is "
            "still waiting for you.",
        ),
        *qa(
            "Q8. Do bank charges and interest need my input?",
            "No. Bank charges, interest and other items clearly described by the bank are posted automatically.",
        ),
        P("Help", s["h1"]),
        *qa(
            "Q9. Who do I contact about bank reconciliation?",
            f"Email {SUPPORT_EMAIL} or call {PHONE}. Support hours: Monday to Friday {HOURS_WEEKDAY}, Saturday "
            f"{HOURS_SATURDAY}, closed on Sundays and public holidays.",
        ),
    ]
    pdf_doc(path, "Bank Reconciliation FAQ", "LLS-BNK-2026-07", story)


# ---------------------------------------------------------------- DOCX


def docx_base(title: str, subtitle: str):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    section = doc.sections[0]
    head = section.header.paragraphs[0]
    run = head.add_run(FIRM.upper())
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = RGBColor(0x2F, 0x5D, 0x50)
    sub = section.header.add_paragraph(f"{ADDRESS}  |  {PHONE}  |  {SUPPORT_EMAIL}")
    sub.runs[0].font.size = Pt(8)
    foot = section.footer.paragraphs[0]
    foot.text = f"{LEGAL}  |  {title}  |  Internal policy, effective 1 November 2026"
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    foot.runs[0].font.size = Pt(8)
    doc.add_heading(title, level=0)
    doc.add_paragraph(subtitle).runs[0].italic = True
    return doc


def docx_table(doc, rows: list[list[str]], widths_cm: list[float]) -> None:
    from docx.shared import Cm

    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = t.cell(i, j)
            cell.text = str(value)
            cell.width = Cm(widths_cm[j])
            if i == 0:
                cell.paragraphs[0].runs[0].bold = True
    doc.add_paragraph()


def checklist_docx(path: Path) -> None:
    doc = docx_base(
        "Month-End Close Checklist",
        "The steps our bookkeeping team follows to close each client's month. Day N means the Nth business day "
        "of the following month.",
    )
    doc.add_heading("1. Purpose", level=1)
    doc.add_paragraph(
        "Every client month is closed with the same checklist, so that the monthly management summary is sent by "
        "Business Day 7 of the following month. Owners tick each task in the practice system when it is done."
    )
    doc.add_heading("2. Roles", level=1)
    for role, text in [
        ("Bookkeeper", "prepares the entries and reconciliations."),
        ("Reviewer", "a senior bookkeeper who checks the work before it is released."),
        ("Client Manager", "the client's main contact; sends the summary and follows up open items."),
        ("Client", "the business we keep the books for; supplies documents and answers questions."),
    ]:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(role).bold = True
        p.add_run(f" - {text}")
    doc.add_heading("3. Checklist", level=1)
    docx_table(
        doc,
        [
            ["#", "Task", "Owner", "Due"],
            ["1", "Upload all bank statements for the month (cut-off 5:00 PM)", "Client", "Business Day 3"],
            ["2", "Import bank feeds and uploaded statements", "Bookkeeper", "Business Day 3"],
            ["3", "Record sales invoices and supplier bills received", "Bookkeeper", "Business Day 3"],
            ["4", "Reconcile every bank, card and e-wallet account", "Bookkeeper", "Business Day 4"],
            ["5", "Post unmatched items to Needs your input in the portal", "Bookkeeper", "Business Day 4"],
            ["6", "Post payroll journals (clients with the payroll add-on)", "Bookkeeper", "Business Day 4"],
            ["7", "Post accruals, prepayments and depreciation", "Bookkeeper", "Business Day 5"],
            ["8", "Review receivables and payables ageing", "Reviewer", "Business Day 5"],
            ["9", "Review the trial balance and variances against last month", "Reviewer", "Business Day 6"],
            ["10", "Lock the period in the accounting software", "Reviewer", "Business Day 6"],
            ["11", "Prepare the monthly management summary", "Bookkeeper", "Business Day 6"],
            ["12", "Send the summary and list of open items to the client", "Client Manager", "Business Day 7"],
            ["13", "Follow up open items not answered within 5 business days", "Client Manager", "Business Day 12"],
        ],
        [1.0, 9.5, 3.0, 3.0],
    )
    doc.add_heading("4. Rules", level=1)
    for rule in [
        "A period is only locked after the Reviewer has signed off tasks 8 and 9.",
        "Unanswered items are posted to the suspense account so the month can close; they are never guessed.",
        "Statements received after the Business Day 3 cut-off are reconciled in the next month's close.",
        "If a task will miss its due day, the owner tells the Client Manager the same day.",
    ]:
        doc.add_paragraph(rule, style="List Bullet")
    doc.add_heading("5. Year-end closure", level=1)
    doc.add_paragraph(
        f"The office is closed from {CLOSURE}. The November 2026 close follows the normal timeline; the December "
        f"2026 close starts when we reopen on {REOPEN}."
    )
    doc.save(path)


def expense_docx(path: Path) -> None:
    doc = docx_base(
        "Expense Claim Policy",
        f"How {FIRM} staff claim back work expenses: limits, receipts, approval and payment.",
    )
    doc.add_heading("1. Who this policy covers", level=1)
    doc.add_paragraph(
        "All permanent and contract staff of the firm. Claims are made in the expense module of the staff portal, "
        "in Malaysian ringgit (RM)."
    )
    doc.add_heading("2. Claim limits per category", level=1)
    docx_table(
        doc,
        [
            ["Category", "Limit (RM)", "Notes"],
            ["Meals", f"{MEAL_LIMIT} per day", "Only when working away from the office or past 8:00 PM"],
            ["Client entertainment", "250 per event", "Approval from your Head of Department before the event"],
            ["Local travel (taxi, e-hailing, train)", "150 per day", "Office to client site and back"],
            ["Mileage, own car", "0.70 per km", "Log the start and end address of each trip"],
            ["Parking and tolls", "80 per day", "Receipt or e-statement required"],
            ["Hotel, outstation", "350 per night", "Booked through the office manager where possible"],
            ["Mobile phone and internet", "120 per month", "Only for roles listed in your contract"],
            ["Training and courses", "1,500 per year", "Pre-approval needed before booking"],
            ["Office supplies", "100 per month", "Larger items are bought by the office manager"],
        ],
        [5.5, 3.0, 8.0],
    )
    doc.add_paragraph(
        "Amounts above a limit are not reimbursed unless the Finance Manager approves an exception in writing "
        "before the expense is incurred."
    )
    doc.add_heading("3. Receipt rules", level=1)
    for rule in [
        "Every claim line needs an itemised receipt or tax invoice showing the date, supplier and amount.",
        "A clear photo or PDF of the receipt is enough; keep the original for 3 months after reimbursement.",
        "Card slips without item details are not accepted on their own.",
        "Claims must be submitted within 30 days of the expense date. Later claims are not reimbursed.",
        "If a receipt is lost, complete the Missing Receipt Declaration in the staff portal (limit RM 50 per claim).",
    ]:
        doc.add_paragraph(rule, style="List Bullet")
    doc.add_heading("4. Approval flow", level=1)
    for step in [
        "You submit the claim with receipts in the staff portal.",
        "Your line manager approves or returns it within 3 business days.",
        "Claims above RM 1,000 in total also need approval from the Head of Department.",
        "Finance checks the receipts against this policy and approves for payment.",
    ]:
        doc.add_paragraph(step, style="List Number")
    doc.add_heading("5. Reimbursement timing", level=1)
    doc.add_paragraph(
        "Claims fully approved by the 20th of the month are paid with that month's salary. Claims approved after "
        "the 20th are paid with the following month's salary. Payment is made to the bank account on your payroll "
        "record."
    )
    doc.add_heading("6. Questions", level=1)
    doc.add_paragraph(f"Email finance@{DOMAIN}.")
    doc.save(path)


# ---------------------------------------------------------------- XLSX


def xlsx_style(sheet, widths: list[int]) -> None:
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    thin = Side(style="thin", color="9AA5B1")
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="2F5D50")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for row in sheet.iter_rows():
        for cell in row:
            cell.border = Border(top=thin, bottom=thin, left=thin, right=thin)
            if cell.row > 1:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    for i, w in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(i)].width = w
    sheet.row_dimensions[1].height = 30
    sheet.freeze_panes = "A2"


def price_list_xlsx(path: Path) -> None:
    from openpyxl import Workbook

    rm = '"RM "#,##0.00'
    book = Workbook()
    plans = book.active
    plans.title = "Plans"
    plans.append(
        [
            "Plan",
            "Monthly fee (RM)",
            "Transactions included per month",
            "Extra transaction fee (RM each)",
            "Users included",
            "Support level",
            "Bank reconciliation",
        ]
    )
    for name, fee, tx, extra, users, support, rec in PLANS:
        plans.append([name, fee, tx, extra, users, support, rec])
    for row in plans.iter_rows(min_row=2):
        row[1].number_format = rm
        row[2].number_format = "#,##0"
        row[3].number_format = rm
    xlsx_style(plans, [12, 18, 18, 18, 10, 44, 22])
    plans.append([])
    plans.append(["Prices exclude any applicable taxes. Each plan includes 1 business bank account. Effective 2026."])

    addons = book.create_sheet("Add-ons")
    addons.append(["Add-on", "Unit", "Price (RM)"])
    for name, unit, price in ADDONS:
        addons.append([name, unit, price])
    for row in addons.iter_rows(min_row=2):
        row[2].number_format = rm
    xlsx_style(addons, [32, 34, 14])
    book.properties.creator = LEGAL
    book.properties.title = "Service Price List 2026"
    book.save(path)


def supplier_schedule_xlsx(path: Path) -> None:
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "Payment runs"
    sheet.append(
        [
            "Payment run month",
            "Payment run date",
            "Cut-off for invoice submission (5:00 PM)",
            "Payment method",
            "Notes",
        ]
    )
    for run, cutoff in payment_runs():
        note = ""
        if run.month == 12:
            note = f"Last run before the year-end closure ({CLOSURE})."
        elif run.month == 1:
            note = f"First run after we reopen on {REOPEN}."
        elif run.day != 20:
            note = "The 20th falls on a weekend, so the run moves to the Friday before."
        # written as text so every reader (and the chatbot's extractor) shows the same date, not a serial number
        sheet.append([run.strftime("%B %Y"), long_date(run), long_date(cutoff), "DuitNow / IBG bank transfer", note])
    xlsx_style(sheet, [20, 28, 30, 26, 60])
    sheet.append([])
    for line in [
        "How it works: supplier invoices approved in the client portal by the cut-off are paid in that month's run.",
        "Invoices received after the cut-off are paid in the next month's run.",
        f"Send supplier invoices to {PAYABLES_EMAIL} or upload them in the portal under Payables.",
        "Urgent payments outside a run: RM 35 per payment, requested at least 2 business days ahead.",
    ]:
        sheet.append([line])
    book.properties.creator = LEGAL
    book.properties.title = "Supplier Payment Schedule"
    book.save(path)


# ---------------------------------------------------------------- PNG


def support_png(path: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    def font(size: int, bold: bool = False):
        names = ["Arial Bold.ttf", "Arial.ttf"] if bold else ["Arial.ttf"]
        for name in names + ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]:
            for folder in ["/System/Library/Fonts/Supplemental/", "/Library/Fonts/", ""]:
                try:
                    return ImageFont.truetype(folder + name, size)
                except OSError:
                    continue
        return ImageFont.load_default(size)

    w, h = 1400, 1000
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    ink, accent, muted = (24, 32, 44), (47, 93, 80), (70, 78, 90)
    d.rectangle([0, 0, w, 18], fill=accent)
    d.text((90, 70), FIRM, font=font(44, bold=True), fill=accent)
    d.text((90, 150), "Support hours", font=font(80, bold=True), fill=ink)
    d.line([90, 260, w - 90, 260], fill=accent, width=4)
    y = 300
    for line in support_hours_lines():
        d.text((90, y), line, font=font(50), fill=ink)
        y += 85
    y += 15
    d.text((90, y), f"Email: {SUPPORT_EMAIL}", font=font(42), fill=ink)
    d.text((90, y + 65), f"Phone: {PHONE}", font=font(42), fill=ink)
    d.line([90, y + 150, w - 90, y + 150], fill=(200, 205, 210), width=2)
    d.text((90, y + 180), "Year-end closure: 24 December 2026 to 1 January 2027.", font=font(38), fill=muted)
    d.text((90, y + 235), f"We reopen on {REOPEN}.", font=font(38), fill=muted)
    img.save(path, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path, help="folder to write the documents into")
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    builders = {
        "Client-Onboarding-Guide.pdf": onboarding_pdf,
        "Invoice-and-Payment-Terms.pdf": invoice_terms_pdf,
        "Bank-Reconciliation-FAQ.pdf": bank_rec_pdf,
        "Month-End-Close-Checklist.docx": checklist_docx,
        "Expense-Claim-Policy.docx": expense_docx,
        "Service-Price-List-2026.xlsx": price_list_xlsx,
        "Supplier-Payment-Schedule.xlsx": supplier_schedule_xlsx,
        "Support-Hours-Notice.png": support_png,
    }
    for name, build in builders.items():
        build(out / name)
        print(f"{(out / name).stat().st_size:>9,} B  {out / name}")


if __name__ == "__main__":
    main()
