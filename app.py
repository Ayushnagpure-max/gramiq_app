import matplotlib
matplotlib.use("Agg")

from flask import Flask, render_template, request, session, send_file, url_for, redirect
from datetime import datetime
from io import BytesIO
import os
import uuid
import matplotlib.pyplot as plt

# ReportLab imports
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib import colors
from reportlab.lib.units import cm, inch
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image as RLImage,
                                Table, TableStyle, PageBreak)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

# ----- CONFIG -----
app = Flask(__name__)
app.secret_key = "gramiq_secret_key_123"  # keep this secret for production
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(PROJECT_ROOT, "static")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")
LOGO_PATH = os.path.join(STATIC_DIR, "gramiq_logo.png")  # EXACT file name required

# ensure reports folder exists
os.makedirs(REPORTS_DIR, exist_ok=True)

# ----- ROUTES -----
@app.route("/", methods=["GET"])
def index():
    return render_template("form.html")

@app.route("/generate-report", methods=["POST"])
def generate_report():
    form = request.form

    # Farmer & crop details
    farmer_name = form.get("farmer_name", "")
    crop_name = form.get("crop_name", "")
    season = form.get("season", "")
    total_acres = float(form.get("total_acres") or 0)
    date_sowing = form.get("date_sowing", "")
    date_harvest = form.get("date_harvest", "")
    location = form.get("location", "")
    total_production = float(form.get("total_production") or 0)

    # Read expense rows
    expense_categories = form.getlist("expense_category[]")
    expense_amounts = form.getlist("expense_amount[]")
    expense_dates = form.getlist("expense_date[]")
    expense_descs = form.getlist("expense_desc[]")

    expenses = []
    for cat, amt, dt, desc in zip(expense_categories, expense_amounts, expense_dates, expense_descs):
        if (cat and cat.strip()) or (amt and amt.strip()) or (dt and dt.strip()):
            try:
                amount_val = float(amt) if amt else 0.0
            except:
                amount_val = 0.0
            expenses.append({
                "category": cat or "",
                "amount": amount_val,
                "date": dt or "",
                "description": desc or ""
            })

    # Read income rows
    income_categories = form.getlist("income_category[]")
    income_amounts = form.getlist("income_amount[]")
    income_dates = form.getlist("income_date[]")
    income_descs = form.getlist("income_desc[]")

    incomes = []
    for cat, amt, dt, desc in zip(income_categories, income_amounts, income_dates, income_descs):
        if (cat and cat.strip()) or (amt and amt.strip()) or (dt and dt.strip()):
            try:
                amount_val = float(amt) if amt else 0.0
            except:
                amount_val = 0.0
            incomes.append({
                "category": cat or "",
                "amount": amount_val,
                "date": dt or "",
                "description": desc or ""
            })

    # Compute summary values
    total_expense = sum(e["amount"] for e in expenses)
    total_income = sum(i["amount"] for i in incomes)
    profit_or_loss = total_income - total_expense
    cost_per_acre = (total_expense / total_acres) if total_acres and total_acres > 0 else 0

    # Save summary to session for later PDF generation
    session["summary_data"] = {
        "farmer_name": farmer_name,
        "crop_name": crop_name,
        "season": season,
        "total_acres": total_acres,
        "date_sowing": date_sowing,
        "date_harvest": date_harvest,
        "location": location,
        "total_production": total_production,
        "expenses": expenses,
        "incomes": incomes,
        "total_expense": round(total_expense, 2),
        "total_income": round(total_income, 2),
        "profit_or_loss": round(profit_or_loss, 2),
        "cost_per_acre": round(cost_per_acre, 2),
        "generated_on": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    # Render the summary page
    return render_template(
        "summary.html",
        farmer_name=farmer_name,
        crop_name=crop_name,
        season=season,
        total_acres=total_acres,
        date_sowing=date_sowing,
        date_harvest=date_harvest,
        location=location,
        total_production=total_production,
        expenses=expenses,
        incomes=incomes,
        total_expense=round(total_expense, 2),
        total_income=round(total_income, 2),
        profit_or_loss=round(profit_or_loss, 2),
        cost_per_acre=round(cost_per_acre, 2)
    )

# Helper to create a small chart (static) and return path
def create_chart_png(summary_data):
    categories = ["Total Income", "Total Expense"]
    values = [summary_data.get("total_income", 0), summary_data.get("total_expense", 0)]
    fig, ax = plt.subplots(figsize=(4,3))
    ax.bar(categories, values)
    ax.set_title("Income vs Expense")
    ax.set_ylabel("Amount")
    plt.tight_layout()
    chart_filename = f"chart_{uuid.uuid4().hex}.png"
    chart_path = os.path.join(REPORTS_DIR, chart_filename)
    fig.savefig(chart_path)
    plt.close(fig)
    return chart_path

# Format date string safely for sorting and display
def parse_date_for_sort(d):
    # Accepts YYYY-MM-DD (from the form). If empty, returns a far-Future placeholder so empty dates come last.
    try:
        if not d:
            return datetime(9999,12,31)
        return datetime.strptime(d, "%Y-%m-%d")
    except:
        return datetime(9999,12,31)

# PDF generation using ReportLab Platypus
def build_pdf(summary_data, output_path):
    # Document setup
    doc = SimpleDocTemplate(output_path, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=110, bottomMargin=50)
    styles = getSampleStyleSheet()
    story = []

    # Header/Footer drawing will be done with onPage functions below
    # Section: Title (also appears in header)
    title_text = f"{summary_data.get('crop_name', '')}_{summary_data.get('total_acres', '')}_{summary_data.get('season','')}_{datetime.now().year}"
    story.append(Paragraph("<b>Section 1: Finance Summary</b>", styles["Heading2"]))
    story.append(Spacer(1, 6))

    # Summary details
    summary_html = f"""
    <b>Total Income:</b> {summary_data.get('total_income',0)}<br/>
    <b>Total Expense:</b> {summary_data.get('total_expense',0)}<br/>
    <b>Total Production:</b> {summary_data.get('total_production',0)}<br/>
    <b>Profit / (Loss):</b> {summary_data.get('profit_or_loss',0)}<br/>
    <b>Cost of cultivation per acre:</b> {summary_data.get('cost_per_acre',0)}
    """
    story.append(Paragraph(summary_html, styles["Normal"]))
    story.append(Spacer(1, 12))

    # Chart (create and include)
    chart_path = create_chart_png(summary_data)
    story.append(Paragraph("<b>Expense vs Income Chart</b>", styles["Heading3"]))
    story.append(Spacer(1,6))
    story.append(RLImage(chart_path, width=4*inch, height=3*inch))
    story.append(PageBreak())

    # Expense Table
    story.append(Paragraph("<b>Section 3: Expense Breakdown</b>", styles["Heading2"]))
    expense_data = [["Category", "Amount", "Date", "Description"]]
    for e in summary_data.get("expenses", []):
        expense_data.append([e.get("category",""), f"{e.get('amount',0)}", e.get("date",""), e.get("description","")])
    exp_table = Table(expense_data, colWidths=[100,80,80,180])
    exp_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#d9edf7")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("ALIGN", (1,1), (1,-1), "RIGHT")
    ]))
    story.append(exp_table)
    story.append(PageBreak())

    # Income Table
    story.append(Paragraph("<b>Section 4: Income Breakdown</b>", styles["Heading2"]))
    income_data = [["Category", "Amount", "Date", "Description"]]
    for i in summary_data.get("incomes", []):
        income_data.append([i.get("category",""), f"{i.get('amount',0)}", i.get("date",""), i.get("description","")])
    inc_table = Table(income_data, colWidths=[100,80,80,180])
    inc_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#dff0d8")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("ALIGN", (1,1), (1,-1), "RIGHT")
    ]))
    story.append(inc_table)
    story.append(PageBreak())

    # Ledger (merged income + expense sorted by date)
    story.append(Paragraph("<b>Section 5: Ledger</b>", styles["Heading2"]))
    ledger_rows = []
    # Build ledger entries
    for e in summary_data.get("expenses", []):
        ledger_rows.append({
            "date": e.get("date",""),
            "particulars": e.get("category",""),
            "type": "Expense",
            "description": e.get("description",""),
            "amount": e.get("amount",0)
        })
    for i in summary_data.get("incomes", []):
        ledger_rows.append({
            "date": i.get("date",""),
            "particulars": i.get("category",""),
            "type": "Income",
            "description": i.get("description",""),
            "amount": i.get("amount",0)
        })

    # Sort by date (empty dates go last)
    ledger_rows.sort(key=lambda r: parse_date_for_sort(r.get("date","")))

    ledger_table_data = [["Date", "Particulars", "Type", "Description", "Amount"]]
    for r in ledger_rows:
        ledger_table_data.append([r.get("date",""), r.get("particulars",""), r.get("type",""), r.get("description",""), f"{r.get('amount',0)}"])

    ledger_table = Table(ledger_table_data, colWidths=[80,110,70,160,80])
    ledger_table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#f5f5f5")),
        ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
        ("ALIGN", (4,1), (4,-1), "RIGHT")
    ]))
    story.append(ledger_table)

    # Header/footer drawing: use onFirstPage and onLaterPages
    def draw_header_footer(canvas, doc):
        # Header
        canvas.saveState()
        width, height = A4
        # logo (left)
        try:
            if os.path.exists(LOGO_PATH):
                canvas.drawImage(LOGO_PATH, 36, height - 70, width=70, height=70, preserveAspectRatio=True, mask='auto')
            else:
                canvas.setFont("Helvetica-Bold", 12)
                canvas.drawString(36, height - 40, "GramIQ")
        except Exception:
            canvas.setFont("Helvetica-Bold", 12)
            canvas.drawString(36, height - 40, "GramIQ")

        # Title (right/top)
        title = title_text
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawRightString(width - 36, height - 36, title)

        # timestamp and farmer
        canvas.setFont("Helvetica", 8)
        ts = summary_data.get("generated_on", "")
        canvas.drawRightString(width - 36, height - 50, f"Generated on: {ts}")
        canvas.drawString(36 + 80 + 8, height - 50, f"Farmer: {summary_data.get('farmer_name','')}")

        # Footer (center)
        footer_text = "Proudly maintained accounting with GramIQ"
        canvas.setFont("Helvetica-Oblique", 9)
        canvas.drawCentredString(width / 2.0, 30, footer_text)

        canvas.restoreState()

    doc.build(story, onFirstPage=draw_header_footer, onLaterPages=draw_header_footer)

# Route to generate and download PDF
@app.route("/download-pdf")
def download_pdf():
    data = session.get("summary_data")
    if not data:
        return "No report data available. Please submit the form first."

    # Build unique filename
    safe_crop = data.get("crop_name", "report").replace(" ", "_")
    acres = str(data.get("total_acres", "0"))
    season = data.get("season", "")
    year = datetime.now().year
    filename = f"{safe_crop}_{acres}_{season}_{year}.pdf"
    output_path = os.path.join(REPORTS_DIR, filename)

    # Build PDF
    try:
        build_pdf(data, output_path)
    except Exception as e:
        return f"Error generating PDF: {e}"

    # Send file to user (download)
    return send_file(output_path, as_attachment=True, download_name=filename)

if __name__ == "__main__":
    app.run(debug=True)
