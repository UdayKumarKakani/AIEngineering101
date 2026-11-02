# Triage evaluation

- Models: `local`
- Intent accuracy: **90%**
- Priority accuracy: **70%**
- Escalations to a stronger model: 0 / 20
- Median latency: 1.13 s
- Total cost for 20 tickets: ₹0.0000

| # | Subject | Intent | Expected | Priority | Expected | Model | Latency (s) | Cost (₹) |
|---|---|---|---|---|---|---|---|---|
| 1 | Where is my order? | track_order | track_order | medium | medium | qwen3:4b-instruct | 1.28 | 0.0 |
| 2 | Cancel please | cancel_order | cancel_order | high | medium | qwen3:4b-instruct | 1.08 | 0.0 |
| 3 | Money deducted twice!! | payment_issue | payment_issue | high | high | qwen3:4b-instruct | 1.4 | 0.0 |
| 4 | Refund status | track_refund | track_refund | medium | medium | qwen3:4b-instruct | 1.18 | 0.0 |
| 5 | Received broken mixer | complaint | complaint | high | high | qwen3:4b-instruct | 1.14 | 0.0 |
| 6 | Change address | change_shipping_address | change_shipping_address | medium | medium | qwen3:4b-instruct | 1.21 | 0.0 |
| 7 | GST invoice | check_invoice | get_invoice | medium | medium | qwen3:4b-instruct | 1.04 | 0.0 |
| 8 | Payment options | check_payment_methods | check_payment_methods | low | low | qwen3:4b-instruct | 1.13 | 0.0 |
| 9 | Forgot password | recover_password | recover_password | low | low | qwen3:4b-instruct | 1.05 | 0.0 |
| 10 | Delete my account | delete_account | delete_account | medium | low | qwen3:4b-instruct | 1.11 | 0.0 |
| 11 | How long for delivery to Guwahati? | delivery_period | delivery_period | medium | low | qwen3:4b-instruct | 1.15 | 0.0 |
| 12 | Return policy | check_refund_policy | check_refund_policy | medium | low | qwen3:4b-instruct | 1.2 | 0.0 |
| 13 | Talk to a human | contact_human_agent | contact_human_agent | high | high | qwen3:4b-instruct | 1.13 | 0.0 |
| 14 | Stop emails | newsletter_subscription | newsletter_subscription | low | low | qwen3:4b-instruct | 1.03 | 0.0 |
| 15 | Wrong size | change_order | change_order | medium | medium | qwen3:4b-instruct | 1.3 | 0.0 |
| 16 | Cancellation charges? | check_cancellation_fee | check_cancellation_fee | medium | low | qwen3:4b-instruct | 1.11 | 0.0 |
| 17 | Want my money back | complaint | get_refund | high | high | qwen3:4b-instruct | 1.15 | 0.0 |
| 18 | Cannot sign up | registration_problems | registration_problems | medium | medium | qwen3:4b-instruct | 1.08 | 0.0 |
| 19 | Loved the cricket bat! | review | review | low | low | qwen3:4b-instruct | 1.19 | 0.0 |
| 20 | Delivery options | delivery_options | delivery_options | medium | low | qwen3:4b-instruct | 1.11 | 0.0 |
