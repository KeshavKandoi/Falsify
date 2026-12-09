# Fixture specification review

Each executable contract is paired with the prose in its fixture README. The wallet and development wallet-debit fixtures now both state that a positive amount within the available balance is debited exactly, including when it equals the balance. The same implication applies to both implementations. It expresses the effect of a successful withdrawal, which previously had no documented postcondition.

The remaining fixtures were reviewed for gaps. The right column records behaviors that need a policy decision or a wider model before they become assertions.

| Fixture | Reviewed behavior | Open scope |
| --- | --- | --- |
| wallet, wallet_debit | Exact successful debit and preservation on invalid requests | Currency representation and transaction effects |
| coupon_validation | Positive percentage with inclusive cap | No additional scalar rule identified |
| document_permission | Publish requires editor and publish request | Ownership and role changes |
| invoice_refund | Above-remaining refund preserves funds | Accepted refund decrement and nonpositive refund policy |
| order_workflow | Dispatch cannot advance an unconfirmed order | Full transition table |
| payment_capture | Repeated capture preserves count | Initial capture and other events |
| shipment_retry | Repeated scheduling preserves assigned state | Initial assignment behavior |
| subscription_limit | Exact expiration cutoff including its final day | Negative age |
| transfer_rollback | Rejected transfer preserves funds | Successful transfer and insufficient-funds policy |
| warehouse_stock | Reservations preserve nonnegative inventory | Exact accepted debit and rejected quantity policy |
| allocation_limit | Boolean ceiling check | Negative capacity |
| allocation_request | Repeated allocation preserves state | Initial allocation amount |
| approval_workflow | Completion preserves an unapproved item | Full transition table and approval semantics |
| invoice_guard | Exactly zero raises ValueError | Successful output semantics |
| parcel_size | Positive size and supported status | No additional scalar rule identified |
| rebate_credit | Exact double credit in the nonnegative domain | Negative-points behavior |
| record_visibility | Private records remain hidden from nonowners | Public visibility and owner access |
| refund_ledger | Nonpositive refunds preserve captured funds | Valid refunds and maximum refund amount |
| settlement_rollback | Failed settlement preserves the ledger | Successful settlement arithmetic |
| shelf_restock | Negative input preserves inventory | Exact increment for valid units |
| subscription_activation | Repeated activation preserves active state | Initial activation and deactivation |
| Legacy heldout inventory | Reservations preserve nonnegative inventory | Exact debit and invalid-operation preservation |

Mutation suggestions are hypotheses derived from a behavioral difference in the model. They require review against the underlying product intent.
