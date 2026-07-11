# MSME Cash Flow Planning Tool - Presentation Speaking Notes

## Recommended positioning

This is a finance decision-support tool, not an accounting ledger and not a replacement for ERP controls. It converts validated sales, purchase, bank and operating assumptions into a daily cash outlook, identifies liquidity pressure, supports controlled actions, and in V3 extends the same logic into annual planning, manufacturing, treasury and governance.

The three versions demonstrate a deliberate maturity path:

- **V1 - Visibility:** What is the projected cash position and when does a gap occur?
- **V2 - Action:** What approved collection, payment or funding intervention changes that position?
- **V3 - Governance:** How do we integrate annual planning, operations, funding, stress testing and plan approval?

## 12-minute presentation sequence

### 1. Opening - 45 seconds

Say:

> "Cash-flow problems are normally visible in receivables, payables and operating commitments before they appear in the bank balance. This tool brings those signals into one forward-looking decision workflow. I will show the progression from visibility in V1, to action management in V2, and finally enterprise planning and governance in V3."

Emphasize:

- All applications run locally and use the same validated source-data principles.
- No recommendation is applied automatically.
- The approved budget, latest estimate and management actions remain separately identifiable.

### 2. V1 - Daily cash visibility - 2 minutes

Open `V1\MSMECashFlowProjectionApp.exe` and use sample data.

Say:

> "V1 answers the first CFO question: given known receipts, payments and operating assumptions, what will daily cash look like over the next 30 to 120 days?"

Point to:

- **Current cash:** opening unrestricted bank balance.
- **30/60/90-day cash:** closing balance at the corresponding forecast day.
- **Lowest cash:** minimum daily balance, which can be more decision-useful than period-end cash.
- **Funding requirement:** absolute value of the most negative projected balance.
- **First negative date and negative days:** timing and duration of the modeled deficit.

Core calculation:

```text
Daily closing cash
= Opening cash
+ Expected receipts
+ Other inflows
- Expected supplier payments
- Other outflows
```

The next day's opening cash equals the prior day's closing cash.

Explain scenario behavior:

- Expected: receipt dates remain unchanged.
- Conservative: receipts move 10 days later and future-order probability is multiplied by 75%.
- Optimistic: receipts move 5 days earlier, future-order probability is multiplied by 110% but capped at 100%, and eligible non-critical outflows may be deferred by 7 days.
- Probabilistic inflow assumptions are weighted as `amount x probability percentage`; outflows remain at their full amount.

Demo action:

Change the scenario from Expected to Conservative. Explain that annual nominal value may be similar while timing deterioration can still create a short-term funding gap.

### 3. V2 - From gap to approved action - 3 minutes

Open `V2\MSMECashFlowProjectionAppV2.exe`.

Say:

> "V2 preserves the V1 baseline but introduces a controlled action layer. The key principle is that a recommendation is not a forecast adjustment until management approves it."

Show the four chart lines:

- **Base forecast:** source-register receipts and payments before scenario assumptions.
- **Forecast including assumptions:** scenario timing and operating assumptions added.
- **Action-adjusted forecast:** only approved actions applied.
- **Statistical forecast:** model-selected sales, purchase, fixed-cost and seasonal patterns.

Stage one collection or supplier action, then set its approval status to approved.

Explain action computations:

- Collect invoice earlier: moves the approved receipt amount to the revised date.
- Partial collection: puts the revised amount on the revised date and retains the remainder.
- Delay vendor payment: moves the payment date while preserving the approved amount.
- Part-pay vendor: pays the approved amount now and retains/defer the remaining balance.
- Overdraft, working-capital loan, invoice discounting and promoter funding: add approved liquidity on the revised date.
- Only rows with `approval_status = approved` affect the adjusted projection.
- Approved action impact is the sum of modeled cash impacts for approved rows.

Say:

> "The value is not merely the revised chart. The action register retains reference, original date and amount, revised date and amount, reason and approval status, so the liquidity response remains reviewable."

Explain statistical confidence:

- MAE is average absolute forecast error in currency units.
- RMSE gives more weight to large errors.
- MAPE expresses error as a percentage where actual values are non-zero.
- Model selection prefers the available model with lower MAPE, then lower RMSE.
- Confidence is reduced for short history, limited validation observations, high volatility or high MAPE.
- Prediction bands use RMSE as the uncertainty width; they are an error-based range, not a guarantee.

### 4. V3 - CFO planning and governance - 4 minutes

Open `V3\MSMECashFlowProjectionAppV3.exe`.

Say:

> "V3 turns the forecasting engine into a CFO planning workspace. It connects the 12-month outlook, 13-week liquidity, manufacturing drivers, working capital, treasury, stress testing and plan governance."

Start in the CFO cockpit:

- **Lowest forecast cash:** tightest point in the latest estimate.
- **Funding gap:** remaining liquidity shortfall after minimum-cash policy and committed facility.
- **Cash runway:** number of forecast days before cash breaches the minimum buffer; if there is no breach, it reports the modeled horizon.
- **Cash conversion cycle:** `DSO + DIO - DPO`.
- **Covenant headroom:** modeled interest cover less the configured minimum threshold.
- **Forecast confidence:** weakest confidence among the selected model bundles, avoiding false comfort from averaging.

Treasury computations:

```text
Weekly net cash movement
= Receipts + Other inflows - Payments - Other outflows

Liquidity gap
= MAX(0, Minimum cash buffer - Weekly closing cash)

Unfunded gap
= MAX(0, Liquidity gap - Available committed facility)
```

Funding waterfall:

- Sources are sorted by management priority and then cost.
- Draw from each source is `MIN(source available, remaining need)`.
- Remaining need rolls to the next source.

Working-capital computations:

```text
DSO = Accounts receivable / estimated monthly revenue x 30
DIO = Inventory value / estimated monthly COGS x 30
DPO = Accounts payable / estimated monthly COGS x 30
Cash conversion cycle = DSO + DIO - DPO
Net working capital = AR + Inventory - AP
Cash release versus prior month = negative change in net working capital
```

Manufacturing computations:

```text
Required good output = MAX(Demand + Safety stock - Opening inventory, 0)
Planned gross production = MIN(Required good output / Yield, Monthly capacity)
Good output = Gross production x Yield
Scrap = Gross production - Good output
Material cost = Gross production x Material cost per unit
Conversion cost = Good output x (Labour + Overhead per good unit)
```

Stress testing:

- Sensitivity combines receipt delays of 0, 7, 15 and 30 days with payment inflation of 0%, 5%, 10% and 20%.
- Each combination recalculates minimum cash and funding gap versus the policy buffer.
- Reverse stress increments receipt delay from zero until the first buffer breach is found, up to 90 days.

Governance close:

> "A plan is saved as draft with control results and source lineage. Approval records management acceptance. Freeze locks the selected version as the formal comparison baseline. Latest estimates and scenarios remain separate, so management can update the outlook without rewriting the approved budget."

### 5. Close - 45 seconds

Say:

> "The design principle across all three versions is traceable progression: validated data becomes a forecast, a forecast exception becomes an owned action, and approved actions and assumptions become a governed plan. The tool makes liquidity timing visible and decisions explicit; it does not conceal uncertainty or automate management judgment."

## Input-change explanations

| Input or action | What changes | What does not automatically change |
|---|---|---|
| Opening bank balance | Every projected closing balance shifts from day one | Invoice and bill schedules |
| Conservative scenario | Receipts move later and future-order probability reduces | Source invoice values |
| Projection horizon | Number of daily forecast rows and endpoint metrics | Historical source data |
| Minimum cash buffer | Breach threshold, runway and liquidity gap | Underlying operating cash generation |
| Committed facility | Unfunded gap and funding waterfall | EBITDA or operating performance |
| Collection action | Timing/amount of selected receipt after approval | Other customer receipts |
| Payment action | Timing/amount of selected supplier payment after approval | Original audit reference |
| Manufacturing yield | Gross production, scrap, cost and capacity pressure | Demand itself |
| Safety stock | Required production, closing inventory and cash tied up | Customer demand |
| Plan freeze | Locks the saved plan baseline | Latest-estimate and scenario calculations |

## Likely questions and answers

### Is this an ERP or accounting system?

No. It is a planning and management workflow. Production use requires agreed ERP/GL mappings, master-data ownership, access control, audit policy and integration design.

### Does statistical confidence mean the forecast will be correct?

No. Confidence summarizes history length, validation depth, volatility and observed error. It communicates model evidence; it does not eliminate commercial uncertainty.

### Can management actions manipulate the approved budget?

V2 actions adjust a separate forecast view, and V3 separates approved budget, latest estimate and scenarios. In V3, a frozen version is locked as the formal baseline.

### Why can a profitable business show a cash gap?

Profit recognition and cash timing differ. Receivable delays, inventory build, supplier terms, debt service, capex and tax can create a liquidity requirement despite positive accounting earnings.

### Why is the lowest cash balance more important than year-end cash?

A company can end the period cash-positive but breach liquidity in an earlier week. Lowest cash identifies the peak financing need and decision date.

### What should be completed before production deployment?

Authentication and role-based access, ERP/bank connectors, multi-user concurrency design, encrypted secrets, backup/recovery, approved model governance, data reconciliation, statutory/tax review and user-acceptance testing.

## Presentation safeguards

- Start with sample data; use uploaded edge cases only if time permits.
- Keep only one executable of each version open. Ports are V1 `8501`, V2 `8502`, V3 `8503`.
- Do not describe recommendations as automated decisions.
- Do not describe prediction bands as guaranteed confidence intervals.
- If challenged on a number, open the projection detail or Excel logic companion and show the roll-forward formula.
- If time is short, demonstrate V1 metrics, one V2 action and the V3 cockpit/treasury/governance sequence.

## Seven-minute fallback agenda

1. 45 seconds: business problem and three-version maturity path.
2. 75 seconds: V1 lowest cash, funding requirement and conservative scenario.
3. 120 seconds: V2 stage/approve one action and compare chart lines.
4. 180 seconds: V3 cockpit, 13-week liquidity, manufacturing/working capital and freeze workflow.
5. 60 seconds: controls, limitations and closing message.
