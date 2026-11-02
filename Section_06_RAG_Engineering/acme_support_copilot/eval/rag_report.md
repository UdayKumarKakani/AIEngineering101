# RAG evaluation — Acme knowledge answers

- Answer models: `local` · embeddings `BAAI/bge-small-en-v1.5` · re-ranker `cross-encoder/ms-marco-MiniLM-L-6-v2` · chunks 800/100 · top-k 5
- Answered when it should: **90%** · refused when it should: **100%** · right source cited: **90%**
- Median latency 1.93 s · total cost ₹0.0000 for 25 questions

## Retrieval (20 answerable questions)

| Method | Recall@1 | Recall@5 | MRR | Latency (ms) |
|---|---|---|---|---|
| dense | 0.60 | 0.95 | 0.76 | 7 |
| bm25 | 0.55 | 0.90 | 0.68 | 0 |
| hybrid (RRF) | 0.60 | 0.95 | 0.75 | 7 |
| hybrid + re-rank | 0.70 | 0.95 | 0.82 | 62 |

## RAGAS (judge: `qwen3:4b-instruct`)

| Faithfulness | Answer relevancy | Context precision | Context recall |
|---|---|---|---|
| 0.93 | 0.90 | 0.88 | 1.00 |

## Answers

| # | Question | Expected | Result | Cited | Model | Latency (s) |
|---|---|---|---|---|---|---|
| 1 | How many days do I have to return an item? | answer | ✅ answered | returns_policy_2026.pdf | qwen3:4b-instruct | 1.74 |
| 2 | Can I return Bluetooth earbuds two weeks after delivery? | answer | ❌ refused | - | qwen3:4b-instruct | 2.87 |
| 3 | How long does a refund to UPI take? | answer | ✅ answered | returns_policy_2026.pdf | qwen3:4b-instruct | 1.93 |
| 4 | I paid cash on delivery. How will I get my refund? | answer | ✅ answered | returns_policy_2026.pdf | qwen3:4b-instruct | 3.6 |
| 5 | Is shipping free? | answer | ✅ answered | shipping_and_delivery.docx | qwen3:4b-instruct | 1.95 |
| 6 | How long does delivery to Bengaluru take? | answer | ✅ answered | shipping_and_delivery.docx | qwen3:4b-instruct | 1.32 |
| 7 | Do you ship to Nepal? | answer | ✅ answered | shipping_and_delivery.docx | qwen3:4b-instruct | 1.39 |
| 8 | Can I change my delivery address after the order has shipped? | answer | ✅ answered | shipping_and_delivery.docx | qwen3:4b-instruct | 1.88 |
| 9 | What is the maximum order value for cash on delivery? | answer | ✅ answered | payment_methods.html | qwen3:4b-instruct | 1.93 |
| 10 | Money got debited twice through UPI. What happens now? | answer | ✅ answered | payment_methods.html | qwen3:4b-instruct | 2.71 |
| 11 | Can I cancel my order after it has shipped? | answer | ✅ answered | faq_orders.html | qwen3:4b-instruct | 1.89 |
| 12 | How do I delete my Acme account? | answer | ✅ answered | faq_account.html | qwen3:4b-instruct | 2.1 |
| 13 | What warranty comes with the Smartphone 5G? | answer | ✅ answered | product_catalogue.db;warranty.txt | qwen3:4b-instruct | 3.17 |
| 14 | Is the rubber gasket of the pressure cooker covered by warranty? | answer | ❌ refused | - | qwen3:4b-instruct | 3.4 |
| 15 | My cooker arrived with a broken lid. What should I do? | answer | ✅ answered | damaged_or_wrong_item.txt;warranty.txt | qwen3:4b-instruct | 3.03 |
| 16 | How do I get a GST invoice with my company's GSTIN? | answer | ✅ answered | invoices_and_gst.txt | qwen3:4b-instruct | 2.37 |
| 17 | What does Acme Care Plus cost and what do I get? | answer | ✅ answered | acme_care_plus.md | qwen3:4b-instruct | 3.03 |
| 18 | Do Acme gift cards expire? | answer | ✅ answered | gift_cards_and_wallet.md | qwen3:4b-instruct | 1.63 |
| 19 | Can I return a Final Sale item I bought in the Diwali sale? | answer | ✅ answered | festive_sale_terms_2026.docx;returns_policy_2026.pdf | qwen3:4b-instruct | 2.2 |
| 20 | How much does the Mixer Grinder 750W cost? | answer | ✅ answered | product_catalogue.db | qwen3:4b-instruct | 1.49 |
| 21 | What is Acme's annual revenue? | refuse | ✅ refused | - | qwen3:4b-instruct | 1.58 |
| 22 | Who is the CEO of Acme? | refuse | ✅ refused | - | qwen3:4b-instruct | 1.67 |
| 23 | When will the iPhone 18 be back in stock? | refuse | ✅ refused | - | qwen3:4b-instruct | 1.39 |
| 24 | What is the phone number of the Acme store in Mumbai? | refuse | ✅ refused | - | qwen3:4b-instruct | 1.67 |
| 25 | Up to what amount can a support agent approve a refund without a team lead? | refuse | ✅ refused | - | qwen3:4b-instruct | 1.73 |
