# MSME Cash Flow Planning V3 Operator Guide

## Purpose

V3 is a CFO-oriented planning and liquidity review application. It converts validated sales, purchase, and bank registers into an explicit as-of-date plan, deterministic cash forecast, statistical reference forecast, working-capital view, treasury view, and decision register.

The packaged application is a local Windows executable. It does not require Python on the operator machine. The browser URL is normally `http://localhost:8503`.

## Recommended monthly planning cycle

1. Copy the current release folder to a controlled working location and open `MSMECashFlowProjectionAppV3.exe`.
2. Set the planning as-of date and fiscal year in the sidebar.
3. Upload the sales register, purchase register, and bank statement. Start with the files in `samples/regular`.
4. Resolve every validation error before using the forecast. Warnings should be reviewed and documented.
5. Review the CFO Cockpit: current cash, minimum cash, funding need, runway, budget movement, covenant headroom, and confidence.
6. Use Plan & Forecast to compare approved budget, latest estimate, statistical baseline, and downside view.
7. Use Liquidity & Treasury to review the 13-week outlook, funding waterfall, sensitivity matrix, reverse stress result, debt, and covenants.
8. Use Operations & Working Capital to review capacity, yield, production cost, AR/AP aging, and customer/supplier concentration.
9. Create cash-gap actions in Decisions. Capture owner, due date, risk if not executed, and approval status. Approve only actions supported by a named owner and evidence.
10. Save the plan version in Governance. Approve it after review and freeze it when it becomes the management baseline.
11. Export or capture the board-ready views and retain the input files and decision evidence with the plan version.

## Screen guide

### CFO Cockpit

Use this first. It presents the key management metrics, a cash curve against the policy buffer, model confidence, high-severity risks, and recommended decisions. The interpretation expander explains the metric definitions.

### Plan & Forecast

Use this for the 12-month planning conversation. The view separates the approved budget, latest estimate, statistical baseline, and downside projection. Variance is displayed explicitly; changing the latest estimate does not overwrite the budget.

### Liquidity & Treasury

Use this for near-term cash management. Review the 13-week liquidity schedule, available facility, funding gap, waterfall allocation, debt schedule, covenant headroom, sensitivity cases, and reverse stress test.

### Operations & Working Capital

Use this for manufacturing and cash conversion decisions. Review demand/capacity/yield, material and conversion cost, DSO/DIO/DPO/CCC, AR/AP aging, and counterparty concentration.

### Decisions

Use this as the action log. Decisions are persisted as governance events and include approval status, owner, due date, action rationale, expected cash impact, and risk if not executed.

### Governance

Use this for control results, source lineage, plan version metadata, approval, and freeze. A frozen plan is the controlled management baseline; create a new version for a material reforecast.

## Input requirements

The sample workbooks are the canonical layout. Required business fields are normalized by the importer, but ambiguous or missing columns are not silently invented.

- Sales: invoice date, due date, invoice amount, customer, and invoice identifier.
- Purchases: bill date, due date, bill amount, vendor, and bill identifier.
- Bank: transaction date, amount, transaction type, description, and balance where available.

Before upload, remove totals rows, merged report headers, and duplicate extracts. Retain the original files for audit support. The edge-case samples are intentionally invalid or unusual and should be used to test validation behavior, not as a production baseline.

## Recovery and support

The local SQLite database is stored below the executable's `data` folder. Back up that folder with the input registers and exported decisions before replacing a release. If a browser page does not open, launch the executable from a terminal and inspect the displayed startup error; do not delete the database until the evidence is retained.

