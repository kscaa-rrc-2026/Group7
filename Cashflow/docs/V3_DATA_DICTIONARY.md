# V3 Data Dictionary

## Planning controls

| Field | Meaning | Control |
| --- | --- | --- |
| `as_of_date` | Date at which the plan is prepared | Required for every forecast horizon |
| `fiscal_year` | Management reporting year selected by the user | Drives the annual review context |
| `plan_version` | Named budget, latest estimate, baseline, or scenario | Stored independently; no silent overwrite |
| `source_name` | Uploaded file or source lineage label | Included in governance controls |

## Sales register

| Field | Meaning |
| --- | --- |
| `invoice_number` | Unique sales invoice reference |
| `invoice_date` | Invoice issue date |
| `due_date` | Contractual expected collection date |
| `customer_name` | Customer or counterparty |
| `invoice_amount` | Gross invoice amount used for receipts |
| `outstanding_amount` | Open receivable amount used in aging and concentration |

## Purchase register

| Field | Meaning |
| --- | --- |
| `bill_number` | Unique supplier bill reference |
| `bill_date` | Bill date |
| `due_date` | Contractual expected payment date |
| `vendor_name` | Supplier or counterparty |
| `bill_amount` | Gross bill amount used for payments |
| `outstanding_amount` | Open payable amount used in aging and concentration |

## Bank statement

| Field | Meaning |
| --- | --- |
| `transaction_date` | Bank value or posting date |
| `amount` | Signed transaction movement |
| `transaction_type` | Receipt, payment, transfer, or other movement classification |
| `description` | Bank narrative used for review and reconciliation |
| `balance` | Reported closing balance used in roll-forward checks |

## Forecast outputs

| Field | Meaning |
| --- | --- |
| `opening_balance` | Opening cash carried from the prior period |
| `expected_receipts` | Receipts scheduled from sales and collection assumptions |
| `expected_payments` | Payments scheduled from purchases and operating assumptions |
| `other_inflows` | Supplemental inflow assumptions |
| `other_outflows` | Supplemental outflow assumptions |
| `closing_balance` | Opening balance plus inflows less outflows |
| `funding_gap` | Amount required to restore the configured minimum cash buffer |
| `confidence` | Model confidence based on history, validation, and error metrics |

## Governance fields

Plan versions include version name/type, as-of date, horizon, status, owner, source, notes, created timestamp, approval timestamp, freeze timestamp, and lock status. Action records include action type, original amount, revised amount, action date, approval status, owner, due date, rationale, and risk if not executed.

