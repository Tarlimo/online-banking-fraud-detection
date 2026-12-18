# Online Banking and Fraud Detection System

Final course project for **SFT6212 Software Design Patterns** (IITU, 2026 — Topic #23).

A modular online banking and real-time fraud detection system built with Python, FastAPI, Pydantic, and a single-page Tailwind CSS / vanilla JavaScript dashboard. The codebase demonstrates Object-Oriented Programming pillars, SOLID principles, and six Gang of Four (GoF) design patterns divided across three equal modules.

## Architecture & Design Patterns

| Module | Category | Patterns | Key Components |
| :--- | :--- | :--- | :--- |
| **Module 1** (`app/module1_creational/`) | Creational | **Factory Method**, **Builder** | `AccountFactory` (`DebitAccount`, `CreditAccount`, `MultiCurrencyAccount`), `TransactionBuilder` |
| **Module 2** (`app/module2_structural/`) | Structural | **Facade**, **Protection Proxy** | `BankingFacade`, `AccountAccessProxy`, `AuditLogger`, in-memory repositories |
| **Module 3** (`app/module3_behavioral/`) | Behavioral | **Chain of Responsibility**, **Observer** | `FraudHandler` pipeline (`BalanceCheck` → `AmountLimit` → `GeoLocation` → `DeviceAndTime`), `TransactionEventManager` (`SMS`, `Email`, `SecurityTeam` observers) |

A legacy monolithic implementation (`legacy/bad_transfer.py`) is also included for Before-vs.-After refactoring comparison.

## Project Structure

```text
├── app/
│   ├── main.py                  # FastAPI app & REST endpoints
│   ├── schemas.py               # Pydantic request models
│   ├── module1_creational/      # Factory Method & Builder
│   ├── module2_structural/      # Facade, Protection Proxy & repositories
│   └── module3_behavioral/      # Chain of Responsibility & Observer
├── legacy/
│   └── bad_transfer.py          # Monolithic "Before" refactoring showcase
├── static/
│   └── index.html               # Single-page live demo dashboard
├── tests/                       # Pytest unit & API integration tests (17 tests)
├── diagrams/                    # Mermaid (.mmd) & rendered PNG UML diagrams
├── scripts/
│   └── generate_report.py       # Academic Word report generator
├── report/
│   └── Final_Report_Online_Banking.docx
└── presentation/
    ├── slides.md                # Marp 12-slide presentation
    ├── Final_Presentation.pdf
    └── speaker_notes.md
```

## Quick Start

1. **Create and activate a virtual environment, then install dependencies:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Run the FastAPI server:**
   ```bash
   uvicorn app.main:app --reload
   ```
   Open `http://127.0.0.1:8000` in your browser for the dashboard (Swagger API docs are at `http://127.0.0.1:8000/docs`).

3. **Run the test suite:**
   ```bash
   python -m pytest -v
   ```

## Regenerating Documentation (Optional)

- **Word report:**
  ```bash
  python scripts/generate_report.py
  ```
- **UML diagrams & PDF presentation** (requires `npm install`):
  ```bash
  npx mmdc -i diagrams/class_diagram.mmd -o diagrams/class_diagram.png -w 2400 -s 2 -b white
  npx mmdc -i diagrams/sequence_diagram.mmd -o diagrams/sequence_diagram.png -w 2200 -s 2 -b white
  npx marp --pdf --allow-local-files presentation/slides.md -o presentation/Final_Presentation.pdf
  ```
