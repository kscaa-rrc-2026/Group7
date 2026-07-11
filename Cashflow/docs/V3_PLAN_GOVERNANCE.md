# V3 Plan Governance and Control Standard

## Version lifecycle

`Draft` is an editable working calculation. `Approved` is the reviewed management version. `Frozen` is the locked baseline used for variance reporting. A material change requires a new version; operators should not overwrite a frozen version.

The application records the actor and timestamp for approval and freeze events. The local database is an operational persistence store, not a replacement for the company's records-management platform.

## Maker-checker procedure

1. The preparer uploads source files, reviews validation, and saves a draft with a named owner and source label.
2. The reviewer checks cash roll-forward, sales/purchases reconciliation, bank exclusivity, minimum-cash policy, funding waterfall, covenant headroom, confidence, and material assumptions.
3. The CFO or delegated approver approves the plan and associated actions.
4. The plan is frozen after approval. Any later change is a new version with a documented reason.

## Minimum controls before approval

- All required input columns exist and date/amount fields are parseable.
- Bank movements reconcile to the reported balance where balance data is supplied.
- Sales, purchase, and bank sources are identified in lineage metadata.
- Receipts and payments do not duplicate one another through the bank overlay.
- The one-year horizon is covered, or the exception is documented.
- Minimum cash buffer, facility limits, and funding gap are understood.
- All high-severity risks have an owner and mitigation.
- Confidence is visible and limitations in historical data are accepted explicitly.

## Audit and evidence

Retain the input workbooks, validation output, assumptions, approved plan version, action register, decision evidence, and exported management pack together. Record the reason for manual assumption changes and identify whether the value is a budget, latest estimate, scenario, or statistical baseline.

## Production hardening required before enterprise deployment

The current packaged demo is local and single-user. Production deployment should add authenticated identity, role-based access control, segregation of duties enforced by the server, encrypted database and backups, immutable audit storage, retention policies, centrally managed secrets, concurrent-user handling, and formal release controls. Connectors to ERP, GL, banking, MRP, payroll, tax, and debt systems should be reconciled and monitored before automated refresh is enabled.

