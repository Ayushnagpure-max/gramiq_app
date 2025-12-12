# GramIQ — Farm Finance Report App

Simple Flask backend + HTML form that accepts farm finance data and generates a downloadable PDF report.

## Features
- Web form for farmer, crop, expense and income entries
- PDF report generation with header/footer, logo, summary, chart, tables and ledger
- Chart (Income vs Expense) embedded in PDF
- Reports saved to `reports/` folder

## Tech stack
- Python 3.x
- Flask
- ReportLab
- Matplotlib

## Setup (macOS / Linux)
```bash
cd ~/Desktop/gramiq_app
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
