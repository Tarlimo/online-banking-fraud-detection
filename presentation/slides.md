---
marp: true
theme: default
paginate: true
size: 16:9
style: |
  section {
    font-family: 'Segoe UI', Inter, -apple-system, BlinkMacSystemFont, sans-serif;
    background: #0f172a;
    color: #f8fafc;
    padding: 42px 54px;
    font-size: 22px;
  }
  h1 {
    color: #38bdf8;
    font-size: 38px;
    margin-bottom: 12px;
    border-bottom: 2px solid #1e293b;
    padding-bottom: 8px;
  }
  h2 {
    color: #a5b4fc;
    font-size: 24px;
    margin-top: 8px;
    margin-bottom: 10px;
  }
  strong {
    color: #f8fafc;
  }
  code {
    background: #1e293b;
    color: #7dd3fc;
    padding: 2px 6px;
    border-radius: 4px;
    font-size: 0.88em;
  }
  pre {
    background: #020617;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 14px;
    font-size: 15px;
    line-height: 1.35;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 17px;
    margin-top: 10px;
  }
  th {
    background: #1e293b;
    color: #38bdf8;
    padding: 8px 10px;
    border: 1px solid #334155;
    text-align: left;
  }
  td {
    background: #0f172a;
    padding: 7px 10px;
    border: 1px solid #334155;
  }
  .cols {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
    align-items: start;
  }
  .card {
    background: #1e293b;
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 16px 20px;
  }
  .badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 14px;
    font-weight: 700;
    background: #312e81;
    color: #c7d2fe;
    margin-bottom: 10px;
  }
  .pass { color: #4ade80; font-weight: 700; }
  .block { color: #f87171; font-weight: 700; }
  section.title-slide {
    display: flex;
    flex-direction: column;
    justify-content: center;
    background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
  }
  section.title-slide h1 {
    border: none;
    font-size: 46px;
    color: #ffffff;
    margin-bottom: 8px;
  }
  footer {
    color: #64748b;
    font-size: 14px;
  }
---

<!-- _class: title-slide -->
<!-- _paginate: false -->

<div class="badge">SFT6212 Software Design Patterns &bull; IITU 2026 &bull; Topic #23</div>

# Online Banking and Fraud Detection System

**Modular Python & FastAPI Architecture Applying Six GoF Design Patterns**

<div class="card" style="margin-top: 28px; max-width: 760px;">

- **Group:** `SIS-2414 CS`
- **Speaker 1 (Creational):** ``
- **Speaker 2 (Structural & Refactoring):** ``
- **Speaker 3 (Behavioral & Live Demo):** ``
- **Instructor:** `BAIMURATOV O. A.`

</div>

---

<!-- Speaker 1 — Slide 2 -->
<div class="badge">Speaker 1 &bull; Problem Statement & Overview</div>

# Problem Statement & System Overview

<div class="cols">
<div class="card">

## The Engineering Challenge
- Real-time digital banking faces **Account Takeover (ATO)**, **AML limit evasion**, **Tor/foreign IP anomalies**, and **late-night unrecognized device** attacks.
- Monolithic transfer scripts mix **account math**, **RBAC security**, **fraud rules**, and **notifications** into rigid `if/elif/else` pyramids.
- Every new account product or fraud rule risks breaking core ledger logic (**SRP & OCP violations**).

</div>
<div class="card">

## Our Solution (6 GoF Patterns)
- **Tech Stack:** Python 3.11+, FastAPI, Pydantic, Tailwind CSS + Vanilla JS UI, `pytest` (17 tests, 100% pass).
- **Module 1 (Creational):** `AccountFactory` + `TransactionBuilder`
- **Module 2 (Structural):** `BankingFacade` + `AccountAccessProxy`
- **Module 3 (Behavioral):** `FraudHandler` Chain + `Observer` Alerts

</div>
</div>

---

<!-- Speaker 1 — Slide 3 -->
<div class="badge">Speaker 1 &bull; Architecture & SOLID</div>

# Overall Architecture & SOLID Principles

<div style="text-align:center; background:#ffffff; padding:10px; border-radius:10px; margin-bottom:14px;">
  <img src="../diagrams/class_diagram.png" style="max-height: 295px; width: auto;" />
</div>

- **SRP:** Accounts, Proxy, each FraudHandler, and each Observer have one cohesive responsibility.
- **OCP:** Extend account types, fraud handlers, or alert channels via registration/chaining—zero edits to core code.
- **LSP & ISP:** `AccountAccessProxy` and all 3 `Account` types honor the narrow `AccountInterface` contract.
- **DIP:** `BankingFacade` depends on abstract interfaces injected via its constructor.

---

<!-- Speaker 1 — Slide 4 -->
<div class="badge">Speaker 1 &bull; Module 1 (Creational Patterns)</div>

# Module 1: Factory Method & Builder

<div class="cols">
<div class="card">

## 1. Factory Method (`AccountFactory`)
- Abstract `AccountFactory.create_account()` + template `open_account()` with product prefixes (`DEB-`, `CRD-`, `MCY-`).
- **DebitAccount:** No overdraft, 0% fee.
- **CreditAccount:** `$5,000` overdraft, 1% overdraft fee.
- **MultiCurrencyAccount:** USD/EUR/KZT/GBP, 1.5% FX fee.
- Registry `register_account_factory()` enforces **OCP**.

</div>
<div class="card">

## 2. Builder (`TransactionBuilder`)
- Eliminates telescoping constructors for 12+ transfer & telemetry fields.
- Validates invariants inside `.build()` (distinct accounts, amount > 0).

```python
tx = (TransactionBuilder()
  .with_accounts("DEB-1001", "CRD-2001")
  .with_amount(1200.0, "USD")
  .with_network_context("192.168.1.42", "Almaty, KZ")
  .with_device_context(is_new_device=True, is_night_time=True)
  .build())
```

</div>
</div>

---

<!-- Speaker 2 — Slide 5 -->
<div class="badge">Speaker 2 &bull; Module 2 (Structural Patterns)</div>

# Module 2: Facade (`BankingFacade`)

<div class="cols">
<div class="card">

## Simplifying Complex Workflows
- Shields FastAPI routes from coordinating 5 internal subsystems.
- Single entry point: `facade.execute_transfer(...)` returns a structured `TransferOutcome`.
- **4-Stage Orchestration:**
  1. Wrap accounts in `AccountAccessProxy`
  2. Build `Transaction` via `TransactionBuilder`
  3. Run 4-stage `FraudHandler` Chain
  4. Mutate balances & notify `Observer`s

</div>
<div class="card">

## Clean FastAPI Controller

```python
@app.post("/api/transfers")
def execute_transfer(payload: TransferRequest):
    outcome = banking_facade.execute_transfer(
        sender_id=payload.sender_id,
        receiver_id=payload.receiver_id,
        amount=payload.amount,
        currency=payload.currency,
        ip_address=payload.ip_address,
        geolocation=payload.geolocation,
        is_new_device=payload.is_new_device,
        is_night_time=payload.is_night_time,
        actor_role=payload.actor_role,
    )
    return outcome.to_dict()
```

</div>
</div>

---

<!-- Speaker 2 — Slide 6 -->
<div class="badge">Speaker 2 &bull; Module 2 (Structural Patterns)</div>

# Module 2: Protection Proxy (`AccountAccessProxy`)

<div class="cols">
<div class="card">

## Non-Bypassable Security Gate
- Implements identical `AccountInterface` (**LSP**) and wraps any real `Account`.
- **RBAC Check:** Only `CUSTOMER`, `ADMIN`, `SYSTEM` may withdraw/deposit; `AUDITOR` is read-only.
- **Freeze Check:** Immediately blocks frozen accounts (`DEB-9999`) before fraud or ledger code runs.
- **Compliance Audit Trail:** Logs every <span class="pass">ALLOWED</span> and <span class="block">DENIED</span> access to `AuditLogger` (PCI-DSS Req. 10).

</div>
<div class="card">

## Security Enforcement Flow

```python
def _check_write_access(self, op: str, amount: float):
    if self._actor_role not in self.WRITE_ROLES:
        self._audit_logger.record(..., allowed=False)
        raise AccountAccessDeniedError("Unauthorized role")

    if self._real_account.is_frozen:
        self._audit_logger.record(..., allowed=False)
        raise AccountAccessDeniedError("Account is FROZEN")
```

- Keeps `DebitAccount`, `CreditAccount`, and `MultiCurrencyAccount` **100% pure** of security & logging code.

</div>
</div>

---

<!-- Speaker 2 — Slide 7 -->
<div class="badge">Speaker 2 &bull; Refactoring Case Study</div>

# Refactoring Showcase: "Before" vs. "After"

<div class="cols">
<div class="card">

## Before (`legacy/bad_transfer.py`)
- Single **125-line God Function** `process_transfer()`.
- **5 levels** of nested `if/elif/else` pyramids.
- Raw mutable dictionaries; **15+ duplicated** `[SMS]/[EMAIL]/[SOC]` lines.
- Peak Cyclomatic Complexity: **22**.

</div>
<div class="card">

## After (6-Pattern `app/` Architecture)
- Cohesive classes (**15–35 lines/method**).
- Maximum nesting depth: **1–2 levels**.
- **Zero** duplicated alert logic (Observer).
- Peak Cyclomatic Complexity: **3–5 (~78% drop)**.

</div>
</div>

| Metric | Before (`bad_transfer.py`) | After (`app/`) | Improvement |
| :--- | :---: | :---: | :--- |
| Cyclomatic Complexity | 22 | 3–5 | **~78% reduction** |
| Add New Fraud Rule | Edit core monolith (OCP violation) | Add 1 `FraudHandler` + `set_next()` | **Zero core edits** |
| Unit Test Isolation | Impossible without full DB | 17 isolated tests (**100% pass**) | **Fast regression safety** |

---

<!-- Speaker 2 — Slide 8 -->
<div class="badge">Speaker 2 &bull; Comparative Analysis</div>

# Comparative Analysis: Why These Patterns?

| Chosen Pattern | Alternative Considered | Why Chosen Pattern Wins in Online Banking |
| :--- | :--- | :--- |
| **Factory Method** | Simple Factory (`if/elif`) / Abstract Factory | Satisfies **OCP** for single-product expansion without Abstract Factory overhead. |
| **Builder** | Telescoping Constructor / Raw Dict | Type-safe, readable assembly & invariant checks for 12+ telemetry fields. |
| **Facade** | Direct Controller Logic / Mediator | Top-down orchestration cleanly decouples FastAPI from 5 internal subsystems. |
| **Protection Proxy** | Decorator / Inline Checks | Models mandatory, non-bypassable RBAC, freeze checks, and PCI-DSS auditing. |
| **Chain of Responsibility** | Strategy / Nested `if/else` | Conjunctive multi-stage pipeline with fail-fast blocking & step-by-step trace. |
| **Observer** | Direct Calls / Heavy Broker | Decouples ledger from SMS/Email/SOC; maps 1-to-1 to Kafka in production. |

---

<!-- Speaker 3 — Slide 9 -->
<div class="badge">Speaker 3 &bull; Module 3 (Behavioral Patterns)</div>

# Module 3: Chain of Responsibility (Fraud Pipeline)

<div class="cols">
<div>

## 4 Sequential Handlers
1. **`BalanceCheckHandler`** — funds & overdraft (+40 risk)
2. **`AmountLimitHandler`** — AML cap > `$10,000` (+75 risk)
3. **`GeoLocationHandler`** — Tor / high-risk IP (+85 risk)
4. **`DeviceAndTimeHandler`** — Night + New Device ≥ `$500` (+90 risk)

- **Short-circuits** immediately on first <span class="block">BLOCKED</span> handler.
- Returns full `steps[]` trace for live UI badges.

</div>
<div style="text-align:center; background:#ffffff; padding:8px; border-radius:10px;">
  <img src="../diagrams/sequence_diagram.png" style="max-height: 390px; width: auto;" />
</div>
</div>

---

<!-- Speaker 3 — Slide 10 -->
<div class="badge">Speaker 3 &bull; Module 3 (Behavioral Patterns)</div>

# Module 3: Observer (Real-Time Multi-Channel Alerts)

<div class="cols">
<div class="card">

## Publisher (`TransactionEventManager`)
- Maintains dynamic subscriber list (`subscribe` / `unsubscribe`).
- Broadcasts immutable `TransactionEvent` on both `TRANSACTION_APPROVED` and `TRANSACTION_BLOCKED`.
- Adding a new channel (e.g., Push / Telegram) requires **zero changes** to `BankingFacade`.

</div>
<div class="card">

## Independent Subscribers
- **`SMSNotificationObserver`**
  Instant mobile confirmation or fraud warning.
- **`EmailNotificationObserver`**
  Digital receipt (with fees) or security notice.
- **`SecurityTeamObserver`**
  Filters exclusively for **BLOCKED** transfers and opens a <span class="block">CRITICAL</span> `SOC-XXXXXX` ticket with IP & risk score.

</div>
</div>

---

<!-- Speaker 3 — Slide 11 -->
<div class="badge">Speaker 3 &bull; Live System Demonstration</div>

# Live System Demonstration (`static/index.html`)

<div class="cols">
<div class="card">

## Interactive Dashboard Features
- **Accounts Panel:** View Debit, Credit, MultiCurrency, and Frozen accounts; create new accounts live (**Factory Method**) and Freeze/Unfreeze (**Proxy**).
- **Transfer & Fraud Simulator:** Interactive toggles for **New Device**, **Night Time (02:00 AM)**, **Foreign IP**, and **Actor Role**.
- **Live Trace & Event Feed:** Real-time <span class="pass">PASS</span> / <span class="block">BLOCKED</span> badges, Observer cards, and Proxy Audit Log.

</div>
<div class="card">

## Live Demo Scenarios
1. **Normal Transfer (`$450`)**
   All 4 handlers <span class="pass">PASS</span> &rarr; SMS + Email receipt.
2. **AML Violation (`$12,500`)**
   <span class="block">BLOCKED</span> at Step 2 (`AmountLimitHandler`) &rarr; SOC ticket.
3. **Night + New Device (`$1,200`)**
   <span class="block">BLOCKED</span> at Step 4 (`DeviceAndTimeHandler`) &rarr; SOC ticket.
4. **Frozen Account (`DEB-9999`)**
   <span class="block">BLOCKED</span> immediately by `AccountAccessProxy`.

</div>
</div>

---

<!-- Speaker 3 — Slide 12 -->
<div class="badge">Speaker 3 &bull; Conclusion & Q&A</div>

# Conclusion, Key Results & Q&A

<div class="cols">
<div class="card">

## Key Achievements
- **6 GoF Patterns** across Creational, Structural, and Behavioral categories in 3 balanced modules.
- **100% SOLID Compliance** verified through static UML and runtime sequence architecture.
- **~78% Complexity Reduction** proven via `legacy/bad_transfer.py` refactoring study.
- **17/17 Pytest Tests Passing** across unit and FastAPI integration suites.

</div>
<div class="card">

## Future Production Roadmap
- PostgreSQL ACID storage with optimistic row locking.
- Apache Kafka async event streaming for Observers.
- Redis `VelocityCheckHandler` + ML risk scoring handler.
- OAuth2/OIDC JWT verification in `AccountAccessProxy`.

<div style="margin-top: 18px; text-align: center; font-size: 26px; font-weight: 700; color: #38bdf8;">
Thank You! Questions?
</div>

</div>
</div>
