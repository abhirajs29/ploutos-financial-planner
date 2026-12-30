# Personal finance tracker: design plan

Draft, 2026-12-29. Based on Plaid's docs as of that date. Nothing has been built or tested yet.

The detailed backend and database plan, phase by phase, is a doc: https://claude.ai/artifact/KXoWFERttCfehpiSCtrRX8

## Goal

A single-user replacement for Rocket Money that runs on my Mac, with categories, rules and alerts that I control.

**In v1:** account linking, daily sync, categorization with rules and a review inbox, budgets, subscription detection, net worth (Robinhood, 401k, auto loan), alerts.
**Later:** phone access.
**Out:** moving money, bill negotiation, cancelling subscriptions for me, multiple users.

## My accounts

Five accounts are linked through Plaid and two are entered by hand each month. All five linked institutions are in Plaid's coverage table (generated 2026-12-02) [10]. The table is per institution, not per account type, so the "Watch for" column still needs checking when I link.

| Account | Plaid institution | Used for | Link profile | Watch for |
|---|---|---|---|---|
| Bank of America checking | Bank of America | Spending, income | Spending | Consent lasts 12 months |
| SoFi savings | SoFi | Savings, transfers | Spending | |
| Discover card | Capital One | Spending | Spending | Signs in through Capital One. Consent lasts about a year. |
| Amex Blue | American Express | Spending | Spending | Consent lasts 12 months |
| Chase auto loan | Not linked | Debt, in net worth | By hand | I enter the balance owed once a month. |
| Robinhood stocks and crypto | Robinhood | Net worth | Investment | Crypto isn't confirmed. Fallback: enter coin amounts by hand. |
| Jocelyn Pension 401k | Not linked | Net worth | By hand | I enter the balance once a month. |

**Slots:** 5 of 10 used, 5 spare. That fits the free Trial, and either hand-entered account can still be linked later.

**Link profiles.** Link hides banks and accounts that don't support what's in `products`, so one setup doesn't fit both kinds of linked account:

| Profile | `products` | `additional_consented_products` |
|---|---|---|
| Spending | `transactions` (730 days) | `liabilities` |
| Investment | `investments` | none |

**By hand.** The auto loan and the 401k are ordinary accounts with no link behind them. I record each balance once a month, net worth carries it forward until the next entry, and an alert reminds me when an entry is more than 35 days old. Net worth can therefore be up to a month behind for these two.

**Discover card.** Capital One has been moving Discover cards to its own login [11]. Mine already signs in there, so it links under Capital One [12].

## Plaid facts that shape the design

| Fact | Consequence |
|---|---|
| The free **Trial** plan uses real bank data and allows **10 Items** (one Item = one login at one bank). Removing an Item does **not** free a slot. [1] | Build against Sandbox first. Treat each real link as spending a slot. Back up access tokens, since a lost token is a lost slot. |
| Trial is for US/Canada Plaid teams created on or after 2026-04-15. [1] | Check this first if I already have a Plaid account. |
| History defaults to **90 days**, max **730**, and **can't be changed after linking**. [2] | Set `transactions.days_requested: 730` before the first real link. |
| Linking only shows banks that support everything in `products`. [3] | Use a different link profile per type of account (see "My accounts"). |
| `/transactions/sync` returns added, modified and removed changes since a saved cursor. [2] | One sync job per Item, safe to re-run. |
| Plaid checks banks 1-4 times a day. [2] | Syncing a few times a day is enough. No need for the paid refresh endpoint. |
| A pending charge is **removed** and replaced by a posted one with a **new ID**. `pending_transaction_id` links them, but is null at some banks (Capital One, USAA). [4] | My edits must be carried over from pending to posted, with a fallback match. |
| Plaid's category has a confidence level. Its docs mention no custom rules or feedback. [2] | Categorization is my code. Plaid's category is only one input. |
| Bank consent can expire. Update mode repairs an Item and keeps its token. [5] | Show connection health and a "Reconnect" button. Never relink from scratch. |

### Cost

- **Trial:** free. It covers Transactions, Balance, Liabilities and Investments [1]. Recurring Transactions isn't on the list, so I'll detect subscriptions myself.
- **After Trial:** Transactions is billed monthly per Item until the Item is removed [1]. Plaid shows prices only when you apply for Production. One third-party blog says about $0.25 per connected account per month [6], which is unverified.
- **Upgrading** is reportedly one-way [7] and adds a security questionnaire and bank registration steps. My five logins fit on Trial, so I shouldn't need to.

## Architecture

```
launchd (every 6h) ──> sync job ──> Plaid API
                          │
                          v
Browser ──> FastAPI ──> SQLite ──> categorize ──> detect recurring ──> alerts
(React)     127.0.0.1
```

- **Backend:** Python, FastAPI, official Plaid SDK.
- **Database:** one SQLite file. Plenty for one person, and simple to back up.
- **Frontend:** React, TypeScript and Vite, with Plaid Link in the page. Built after the backend.
- **Sync by polling, not webhooks.** Webhooks need a public URL. Plaid's docs are written around webhooks and only describe polling as a fallback, but the limit of 50 sync calls per minute per Item leaves ample room. [8]
- **Security:** bind to 127.0.0.1 only. Keep the Plaid secret and access tokens in macOS Keychain, never in the database, logs or git. Keep FileVault on, and encrypt backups.

## Data model

The key rule: **every column has one writer.** Plaid's sync writes facts, I write decisions, and the app's calculations write derived tables. A sync or a recalculation can therefore never overwrite a decision of mine.

| Layer | Tables |
|---|---|
| Facts, from Plaid | `items`, `accounts`, `sync_runs`, `plaid_events`, `transactions`, `balance_snapshots`, `securities`, `holdings`, `investment_transactions`, `liabilities` |
| Decisions, mine | `categories`, `plaid_category_map`, `annotations`, `splits`, `tags`, `transaction_tags`, `merchants`, `rules`, `budgets`, `alert_settings` |
| Derived, recomputable | `review_items`, `enrichments`, `transfer_pairs`, `recurring_streams`, `recurring_members`, `alerts`, `suggestions`, `llm_requests` |

A pending charge and its posted version share one row in `transactions`, so my edits survive posting. Full column definitions are in the detailed plan's Data model tab.

Store money as integer cents. In Plaid's data a **positive amount means money out**.

## Categorization

First match wins, and each transaction records which step decided it.

1. **My manual choice.** Never overwritten.
2. **Transfer detection.** Matches opposite amounts across my own accounts within a few days, so credit card payments, SoFi savings moves and Robinhood deposits aren't counted as spending.
3. **My rules**, in priority order.
4. **Merchant memory.** What I consistently chose for this merchant before.
5. **Plaid's category**, mapped to mine, only at HIGH or VERY_HIGH confidence.
6. **Review inbox** for everything else, with an LLM suggestion I can accept or change.

Two special cases:
- **Auto loan payment:** counts as spending (Car / Loan), not as a transfer, because it's a real monthly cost. The loan balance is the figure I enter each month.
- **401k contributions:** taken from pay before it reaches checking, so they only show up in net worth.

### What the LLM can and can't do

It is **view-only**: it sees a few fields and returns a suggestion. Nothing changes until I accept it.

- **Sees:** cleaned-up merchant name, amount, Plaid's category, and my category list.
- **Never sees:** account names or numbers, balances, holdings, loan details, or Plaid tokens. Zelle, Venmo and similar payments are skipped because they contain people's names.
- **Can't act:** it's a plain request and response, with no tools and no database access.
- **Is checked:** an answer that isn't in my category list is thrown away.
- **Fades out:** accepting a suggestion teaches merchant memory, so that merchant isn't sent again.
- It can also propose a rule, which goes through the same preview and approval. One setting turns the LLM off.

A rule looks like this:

```yaml
name: Costco gas
when: { merchant: Costco, amount_max: 90, plaid_category: TRANSPORTATION_GAS }
then: { category: Car / Gas, tags: [commute] }
```

- Conditions: merchant, description text, amount range, account, day of month, Plaid category.
- Actions: set category, rename, tag, split by percentage, exclude from budget.
- Before saving, a rule **previews which past transactions it would change**.
- After I make the same correction twice, the app offers to turn it into a rule.

**How I'll know it's better:** track the share of transactions I have to correct each month. If I can export my Rocket Money history, use it to seed merchant memory and test rules.

## Automations

- Subscriptions: new one found, price went up, expected charge didn't arrive.
- Budgets: on pace to overspend, based on my own past months.
- Cash: balance won't cover the bills due before the next paycheck.
- Unusual: a charge well above my normal for that merchant, or a likely duplicate.
- Weekly summary: spending against my usual, plus anything left to review.
- Connection: a bank needs reconnecting, or hasn't synced for 48 hours.

## Build order

Backend and database first, in 19 phases grouped into five stages. The detailed plan describes each phase: what it teaches, what gets built, and how to check it.

| Stage | Phases | Ends when |
|---|---|---|
| A. Foundations | 0-2: Plaid account and keys, project skeleton, database | Migrations and tests run from one command |
| B. Getting data in | 3-8: Plaid client, linking, sync, pending to posted, reconnects, scheduling | Sandbox data syncs unattended with no duplicates |
| C. Real accounts | 9-10: the four spending accounts, then Robinhood and the hand-entered balances | Balances and one month of totals match the banks |
| D. Making sense of the data | 11-15: categories, transfers, rules, recurring charges, budgets | A month is categorized with few corrections |
| E. Serving and automating | 16-18: full API, alerts, LLM suggestions | The backend is ready for a UI |
| Afterwards | React UI, then phone access | |

Keep Rocket Money running until stage D checks out.

### Sync details to get right

- Save changes and the new cursor in **one database transaction**, only after `has_more` is false.
- On `TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION`, restart from the cursor the loop **began** with.
- An empty cursor on the first sync means "not ready yet", so retry later.
- Before exchanging a public token, compare bank, account name and mask with existing Items to avoid duplicates.

## Risks and unknowns

- **Account-level coverage.** Whether Robinhood's holdings include crypto can only be confirmed by linking it, so it comes after the spending accounts work. A hand-entered account is the fallback.
- **Yearly reconnects.** Bank of America and Amex consent expires every 12 months, and Capital One's after a year. The app should warn me and use update mode, which keeps the slot. [9]
- **Real bank login from a localhost page.** The docs say desktop pop-ups work without a redirect URI, but don't say whether the page itself can be on plain-HTTP localhost. Test this with the first real link, in phase 9. The fallback is Plaid's Hosted Link, which can be polled for the result.
- **Trial terms could change.** Keep Plaid behind a small interface so that another provider or CSV import can replace it.

## Decisions made

- Accounts: the seven above.
- Mac only to start.
- LLM is view-only and suggests; I approve.
- The Discover card links through Capital One.
- The auto loan and the 401k are entered by hand each month, not linked.
- Backend and database first, in detailed phases. This is also a learning project.

## Still open

- Which LLM provider? Decide in phase 18, including how it retains data.

## Sources

1. https://plaid.com/docs/account/billing/
2. https://plaid.com/docs/api/products/transactions/
3. https://plaid.com/docs/link/initializing-products/
4. https://plaid.com/docs/transactions/transactions-data/
5. https://plaid.com/docs/link/update-mode/
6. https://www.activepieces.com/blog/plaid-pricing-2026-cost-per-connection-and-request (third party)
7. https://support.plaid.com/hc/en-us/articles/39994173227159-What-is-the-Plaid-Trial-plan (seen only through search results; the page blocked direct reading)
8. https://plaid.com/docs/errors/rate-limit-exceeded/ and https://plaid.com/docs/api/webhooks/
9. https://plaid.com/docs/link/oauth/ (consent periods) and https://plaid.com/docs/changelog/ (Chase consent, auto loan transactions)
10. https://plaid.com/docs/institutions/ (coverage CSV: https://plaid.com/documents/us_institution_coverage.csv)
11. https://thepointsguy.com/news/discover-capital-one-migration-2026/
12. https://support.nerdwallet.com/en/articles/16446003-what-does-the-capital-one-and-discover-transition-mean-for-my-linked-accounts
