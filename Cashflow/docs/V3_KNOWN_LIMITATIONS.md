# V3 Known Limitations

- The application uses uploaded workbooks and local SQLite persistence. It has no live ERP, general-ledger, banking, MRP, payroll, tax, or debt-system connector.
- Authentication, enterprise RBAC, SSO/OIDC, server-side segregation of duties, and multi-user concurrency are not implemented in the desktop package.
- Manufacturing planning is a planning model with configurable demand, capacity, yield, material, and conversion drivers; it is not a full BOM, routing, finite-scheduling, or inventory-valuation engine.
- Accounting treatment for tax, credit notes, returns, foreign exchange, intercompany movements, accruals, provisions, and statutory close remains subject to company policy and source-system reconciliation.
- Statistical forecasts are decision support. They should be backtested against the company's actual history and not used as an unattended funding or trading instruction.
- The Excel workbook is a transparent demonstration of selected calculations, not a replacement for the application database or an audited financial model.
- The local package should be backed up and virus-scanned under the company's endpoint and records-management standards.

