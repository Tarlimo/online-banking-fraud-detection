# Defense Speaker Notes (7–10 Minutes Total)

**Strict 3-Speaker Balance:** ~2.5–3 minutes per speaker (4 slides each, 12 slides total).

---

## Speaker 1 — Problem Statement, Architecture & Creational Patterns (Slides 1–4, ~2.5–3 min)

### Slide 1: Title Slide (15 sec)
- Good day, everyone. We are presenting our final project for **SFT6212 Software Design Patterns** — Topic #23: **Online Banking and Fraud Detection System**.
- Our team divided the architecture, code, tests, report, and slides evenly into three modules: I will cover the problem statement, overall architecture, and **Module 1 (Creational Patterns)**; Speaker 2 will cover **Module 2 (Structural Patterns)** and our **Refactoring Case Study**; and Speaker 3 will present **Module 3 (Behavioral Patterns)**, run the **Live Demo**, and conclude.

### Slide 2: Problem Statement & System Overview (45 sec)
- Modern online banking must process instant transfers while defending against Account Takeover, AML limit evasion, high-risk foreign/Tor IPs, and late-night unrecognized device attacks.
- When teams write this in one procedural script, account math, access control, fraud rules, and alerting collapse into nested `if/elif/else` pyramids—violating SRP and OCP.
- We solved this with a modular Python 3.11 + FastAPI system implementing **6 GoF design patterns** (two Creational, two Structural, two Behavioral), verified by 17 automated `pytest` tests and a live single-page web dashboard.

### Slide 3: Overall Architecture & SOLID Principles (50 sec)
- Here is our full UML Class Diagram. Notice the clean separation into 3 modules with zero circular dependencies.
- Every SOLID principle is enforced concretely: **SRP** isolates each rule and account type; **OCP** lets us add new accounts, fraud handlers, or alert channels without modifying existing code; **LSP/ISP** let `AccountAccessProxy` and all three account types share the minimal `AccountInterface`; and **DIP** injects all subsystems into `BankingFacade`.

### Slide 4: Module 1 — Factory Method & Builder (50 sec)
- In Module 1, **Factory Method (`AccountFactory`)** decouples account instantiation from the API. We support `DebitAccount` (0% fee, no overdraft), `CreditAccount` (`$5,000` overdraft with 1% fee), and `MultiCurrencyAccount` (1.5% FX fee on cross-currency transfers). Adding a new account type only requires registering a new factory.
- **Builder (`TransactionBuilder`)** assembles complex `Transaction` objects carrying 12+ financial and fraud-telemetry attributes (IP, geolocation, device fingerprint, night-time flag) through readable fluent steps, validating invariants inside `.build()`.
- I will now hand over to Speaker 2 for Structural Patterns and our Refactoring Showcase.

---

## Speaker 2 — Structural Patterns, Refactoring & Comparative Analysis (Slides 5–8, ~2.5–3 min)

### Slide 5: Module 2 — Facade (`BankingFacade`) (40 sec)
- Thank you. In Module 2, we applied two Structural patterns: **Facade** and **Protection Proxy**.
- `BankingFacade` exposes a single clean method—`execute_transfer()`—to FastAPI. Instead of bloating HTTP routes with repository lookups, proxy wrapping, transaction building, fraud chaining, and notifications, the API makes one call and receives a structured `TransferOutcome`.

### Slide 6: Module 2 — Protection Proxy (`AccountAccessProxy`) (45 sec)
- `AccountAccessProxy` wraps every real `Account` behind the exact same `AccountInterface`.
- Before any balance modification, it enforces two mandatory security gates: **Role-Based Access Control** (blocking read-only `AUDITOR` roles from withdrawing) and **Freeze Enforcement** (immediately blocking frozen accounts like `DEB-9999`).
- Every allowed and denied attempt is logged to `AuditLogger` for PCI-DSS compliance, keeping our `Account` classes completely free of security boilerplate.

### Slide 7: Refactoring Showcase — "Before" vs. "After" (50 sec)
- To prove the practical value of these patterns, we built `legacy/bad_transfer.py`—a 125-line monolithic `process_transfer()` function with 5 levels of nested `if/elif/else` statements, raw dictionaries, and 15+ duplicated alert lines.
- After refactoring into our 6-pattern architecture, peak **Cyclomatic Complexity dropped from 22 to 3–5 (~78% reduction)**, nesting depth dropped to 1–2 levels, duplicated alerting dropped to zero, and every rule became independently unit-testable.

### Slide 8: Comparative Analysis (40 sec)
- Every pattern was chosen over realistic alternatives: for example, we chose **Chain of Responsibility** over Strategy because fraud checks are a sequential conjunctive pipeline with fail-fast tracing; we chose **Protection Proxy** over Decorator because security checks are mandatory architectural gates, not optional client wrappers.
- Now Speaker 3 will present Module 3 and demonstrate the live system.

---

## Speaker 3 — Behavioral Patterns, Live Demo & Conclusion (Slides 9–12, ~3 min)

### Slide 9: Module 3 — Chain of Responsibility (45 sec)
- Thank you. Module 3 handles real-time fraud detection and alerting using **Chain of Responsibility** and **Observer**.
- As shown in our UML Sequence Diagram, once the Proxy approves access, the transfer enters a 4-stage `FraudHandler` pipeline: `BalanceCheckHandler` → `AmountLimitHandler` (`>$10,000`) → `GeoLocationHandler` (Tor/high-risk IP) → `DeviceAndTimeHandler` (night-time + unrecognized device ≥ `$500`).
- If any handler blocks, the chain short-circuits immediately and returns the exact step-by-step execution trace.

### Slide 10: Module 3 — Observer (35 sec)
- Whether a transfer is approved or blocked, `TransactionEventManager` broadcasts a `TransactionEvent` to three decoupled observers:
  - `SMSNotificationObserver` sends instant mobile alerts;
  - `EmailNotificationObserver` sends receipts or security warnings;
  - `SecurityTeamObserver` reacts **only** to blocked transfers, opening a `CRITICAL` SOC ticket with the IP, risk score, and blocking handler.

### Slide 11: Live System Demonstration (75–90 sec)
- *(Switch to browser at `http://127.0.0.1:8000`)*
- Let's demonstrate live:
  1. **Factory Method:** Create a new Credit or MultiCurrency account in the Accounts Panel.
  2. **Normal Transfer (`$450`):** Click the Normal preset → Execute → all 4 handlers turn green **PASS**, balances update, and SMS + Email cards appear.
  3. **Fraudulent Transfer (Night + New Device `$1,200`):** Click preset → Execute → first 3 handlers PASS, Step 4 (`DeviceAndTimeHandler`) turns red **BLOCKED**, balance is untouched, and a **CRITICAL SOC Ticket** appears.
  4. **Protection Proxy (Frozen Account `DEB-9999`):** Click preset → Execute → blocked immediately by `AccountAccessProxy`, and switch to the **Proxy Audit Log** tab to show the `DENIED` audit entry.

### Slide 12: Conclusion, Key Results & Q&A (25 sec)
- In summary, we delivered a clean, SOLID, 6-pattern banking and fraud detection system with ~78% lower complexity, 17/17 passing tests, and a clear roadmap for production scaling (PostgreSQL ACID locking, Kafka event streaming, Redis velocity checks, and OAuth2 JWTs).
- Thank you for your attention—we are ready for your questions!
