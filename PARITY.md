# Feature parity

What each platform has. **Generated from [`parity/features.json`](parity/features.json) by `just parity`: edit that file, not this one.**
`just check-parity` (and CI) fails when this file is stale, when a status has no evidence, or when a web page or API endpoint is not claimed by a feature.

Key: ✅ done · 🟡 partial · ❌ missing · ➖ n/a (deliberately not on this platform) · 🗓 planned

## At a glance

| | Web | Android | iOS |
|---|---:|---:|---:|
| ✅ done | 80 | 76 | 73 |
| 🟡 partial | 3 | 3 | 1 |
| ❌ missing | 3 | 4 | 7 |
| ➖ n/a | 4 | 7 | 8 |
| 🗓 planned | 1 | 1 | 2 |

## Still to build on Web (7)

- 🟡 **Bank ledger** (Accounts and cards). Stage 1: BML current and savings accounts read every 3 hours or with Read now (in the background), everything the bank keeps (about a year) or from a chosen day, holds kept and released, the review fed from the ledger, imported rows matched and left-out ones ignored, notifications, and an imported transaction's drawer showing what the bank sent (its ledger row) while its note stays short. A linked or numbered account's page shows the ledger ("From BML": the bank's balance beside Maalu's, what explains a difference, and every row the bank reported with what became of it, to leave out or bring back). Today's rows are read from BML's `today` list, so a payment comes in the same day instead of once BML settles it. A linked account's rows import themselves, settling planned transactions and pairing transfers between your accounts. Not built: matching to hand-entered transactions, and reconciliation (settled amounts, released holds, the balance gap).
- 🟡 **Lock bank-linked accounts** (Accounts and cards). Linking and unlinking in Settings > Bank connections (to an account you have, or one made from the bank's details; from a day, or everything the bank has), the automatic import (the review's suggestions, planned transactions settled by their row, transfers between your accounts paired, an empty account started at the bank's opening balance), and the lock: linked accounts are greyed out in the pickers unless the transaction is planned, marked "Linked to BML" on the Accounts list and the account page (which has no Add transaction or Adjust balance), their starting balance, bank, number and currency are locked in Edit account, a bank row's amount, day and account are locked in the form, Delete is Leave out, and the API refuses anything else by hand.
- 🟡 **Fetch rows from a connected bank** (Transactions). BML current and savings accounts, connected from Settings through BML's own sign-in in the browser (open it, paste back the address it ends on), or with the device id and refresh token `just bml-link` prints; rows come through the bank ledger. MIB, Fahipay and BML cards are not built.
- 🗓 **Search limits and goals** (Budget, goals and planning). Waits for search in the API: GET /budget and GET /goals take only the period. Once the API has it, a search on the budget's first part (and the web's budget page) finds a limit or goal by its name or the categories it counts.
- ❌ **Day timeline** (Transactions).
- ❌ **Category history** (Categories, tags and vendors).
- ❌ **Search places** (Dashboard and reports).

## Still to build on Android (8)

- 🟡 **Bank ledger** (Accounts and cards). An account's page shows its bank ledger ("From BML") under the balance history: the bank's balance beside Maalu's, a line explaining the difference, All / Waiting / Left out / Not settled chips with counts, and the bank's rows with In Maalu / Waiting / Left out, Leave out or Bring back, and Show more paging. A row in Maalu opens its transaction, and a bank row's detail sheet shows what BML sent. Settings > Bank connections has Read now, Change start and Remove. Not on Android: connecting BML and linking or unlinking accounts (web only), and the import review (web).
- 🟡 **Lock bank-linked accounts** (Accounts and cards). The lock is on Android; linking and unlinking stay on the web: linked accounts are greyed out in the pickers unless the transaction is planned, marked "Linked to BML" on the Accounts list and the account page (which has no Add transaction or Adjust balance), Edit account locks their starting balance, bank, number and currency, a bank row's form locks amount, day, account, type, Planned and the bank's time, Refund and Duplicate are hidden, Delete is Leave out, and the API still refuses anything else by hand.
- 🟡 **Fetch rows from a connected bank** (Transactions). Connecting and reconnecting BML and linking accounts stay on the web; the phones have the sync actions: Read now (with its result message), Change start and Remove in Settings > Bank connections. The automatic import is the server's; reviewing waiting rows stays on the web, like importing a statement.
- 🗓 **Search limits and goals** (Budget, goals and planning). Waits for search in the API: GET /budget and GET /goals take only the period. Once the API has it, a search on the budget's first part (and the web's budget page) finds a limit or goal by its name or the categories it counts.
- ❌ **Export to Excel** (Transactions).
- ❌ **Category history** (Categories, tags and vendors).
- ❌ **Push notifications** (Notifications). Needs a push channel in the API first.
- ❌ **Backup and restore** (Settings and the rest).

## Still to build on iOS (10)

- 🟡 **Your name** (Sign in and security). Shows the name in the Dashboard greeting; it is set on the web, as the app has no sign-up and no profile edit yet.
- 🗓 **Search limits and goals** (Budget, goals and planning). Waits for search in the API: GET /budget and GET /goals take only the period. Once the API has it, a search on the budget's first part (and the web's budget page) finds a limit or goal by its name or the categories it counts.
- 🗓 **Siri** (Settings and the rest). Waits for a stable iOS 27.3, to build with App Intents tool intents (ToolIntent) and an app skill.
- ❌ **Bank ledger** (Accounts and cards). Nothing on the phones yet: the ledger is read by the server and reviewed on the web, and a transaction's What BML sent (what the bank sent for it) is in the web's drawer only.
- ❌ **Lock bank-linked accounts** (Accounts and cards). Linking is on the web; the automatic import and the lock are the server's, so the transactions show and hand changes are refused already, but Delete on a bank row only shows the refusal: no Leave out, and the form does not lock the bank's fields.
- ❌ **Export to Excel** (Transactions).
- ❌ **Fetch rows from a connected bank** (Transactions). Connecting and reconnecting a bank comes to the phones after the web; reviewing the rows stays on the web, like importing a statement.
- ❌ **Notifications** (Notifications).
- ❌ **Push notifications** (Notifications). Needs a push channel in the API first.
- ❌ **Backup and restore** (Settings and the rest).

## Sign in and security

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Sign in and sign out**<br>Email and password sign-in, signing out, the first-run server screen on the app. | ✅ done | ✅ done | ✅ done |
| **Create the first account**<br>Sign-up on a new install (open only while no account exists, unless REGISTRATION=open). | ✅ done | ➖ n/a | ➖ n/a |
| **Two-factor sign-in**<br>The second step at sign-in: an authenticator code or a recovery code. | ✅ done | ✅ done | ✅ done |
| **Set up and manage two-factor**<br>Turn it on with a QR code, new recovery codes, turn it off. | ✅ done | ✅ done | ✅ done |
| **Where you are signed in**<br>List of devices, sign one out, sign out all the others. | ✅ done | ✅ done | ✅ done |
| **Change password**<br>Current password, a new one twice, and a code when two-factor is on. | ✅ done | ✅ done | ✅ done |
| **Sign-in alerts**<br>The switch for the email sent at every sign-in. | ✅ done | ✅ done | ✅ done |
| **API keys**<br>Keys for bots, scripts and agents with chosen permissions, an end date and rotation. | ✅ done | ➖ n/a | ➖ n/a |
| **Approving what an API key asks to change**<br>Every change made with an API key (an AI agent, a script) waits on the Pending screen until you approve, edit or reject it; the key can list what it asked for, and change it while it waits (a new request takes the old one's place). | ✅ done | ✅ done | ✅ done |
| **Your name**<br>An optional name (up to 80 characters) set at sign-up or in Profile, kept on the server; the Dashboard greets you with it. | ✅ done | ✅ done | 🟡 partial |

- **Create the first account** (Android): The app has no Create account: an account is made on the web or with just seed.
- **Create the first account** (iOS): Same as Android: the app has no Create account.
- **API keys** (Android): Web only, by choice: API keys are managed on the web.
- **API keys** (iOS): Web only, by choice: API keys are managed on the web.
- **Approving what an API key asks to change** (Web): Edit (the transaction form on a waiting new transaction) is on the web and iOS.
- **Your name** (Android): Greets at the top of Home, under the period pill, and sets or clears the name in Settings. The app has no sign-up (see Create the first account), so it is never asked there.
- **Your name** (iOS): Shows the name in the Dashboard greeting; it is set on the web, as the app has no sign-up and no profile edit yet.

## Accounts and cards

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Accounts list**<br>Accounts by group with balances, credit use, small balance lines, the net worth summary, a bank filter and grouping by bank. | ✅ done | ✅ done | ✅ done |
| **Bank chip with logo beside the account name**<br>The bank an account is with shows as a chip next to its name: MIB and BML with their logo and the bank's colour, any other bank as a plain grey chip. On the web the bank filter chips carry the logos too. | ✅ done | ✅ done | ✅ done |
| **Add and edit an account**<br>Group, bank and number, currency and rate, credit limit, statement days, spendable switch, exclude from stats. | ✅ done | ✅ done | ✅ done |
| **Archive and unarchive an account**<br>Hide an account without losing its history. | ✅ done | ✅ done | ✅ done |
| **Adjust balance**<br>Set the balance to what the bank shows, or add or take away, as a transaction that reports ignore. | ✅ done | ✅ done | ✅ done |
| **An account's page**<br>Balance, this month, its own transactions, balance over time and the balance after each row. | ✅ done | ✅ done | ✅ done |
| **Market exchange rates**<br>A suggested rate for a foreign amount on a date, and the currency list. | ✅ done | ✅ done | ✅ done |
| **Rate history**<br>How the market rate of a foreign account's currency moved, 30 days to a year. | ✅ done | ✅ done | ✅ done |
| **Cards**<br>Debit cards on a bank account and credit cards with a repayment account; a Card field on a purchase and a card filter. | ✅ done | ✅ done | ✅ done |
| **Credit card statements and due dates**<br>The statement balance, what is left, the due date and a Repay button, worked out each time. | ✅ done | ✅ done | ✅ done |
| **Bank ledger**<br>What the bank reported, read in the background and kept beside the transactions (what happened), so Maalu can tell what the bank settled from what was recorded: booked rows and holds, waiting for review, matched to the transactions they explain. | 🟡 partial | 🟡 partial | ❌ missing |
| **Lock bank-linked accounts**<br>An account linked to a bank takes its transactions from the bank ledger: from the link date its new rows import themselves after each read, and adding, deleting or changing the amount, date or account of a transaction there is refused (planned ones, and your own category, vendor, notes and splits, stay free). | 🟡 partial | 🟡 partial | ❌ missing |

- **Accounts list** (Android): A deck of full-stage parts, as on Home: net worth first, with a row for each account that takes you to it, then one account a part (its bank, its full number, which a tap copies, a sentence on what it holds and how it moved in 30 days or the goal it follows, its 30-day line, up to three facts such as a card's limit or a foreign balance in your currency, Open for its page, and its exact balance, to the cent, as the big figure), and the archived accounts last with Unarchive and Delete. Each account has its own light: coral when overdrawn or near a card's limit, amber for cash and what you owe, the accent for savings. Back from an account's page shows that account again.
- **Bank chip with logo beside the account name** (Android): On the Accounts list a bank with a logo shows it on a circle of the bank's colour in place of the initial, with no chip.
- **An account's page** (Android): One calm page that scrolls under the account's own light, dimmed: its bank and full number (a tap copies it), the exact balance as the big figure, its line over 30 days, 90 days or a year; then what went in and out this period, where it went (every category in a sheet), a goal that follows the account, a card's statement with Repay, its cards, the latest transactions with the balance after each (All transactions opens the whole list with search and the type filter), and the details with every action. A section with nothing to show is left out.
- **Bank ledger** (Web): Stage 1: BML current and savings accounts read every 3 hours or with Read now (in the background), everything the bank keeps (about a year) or from a chosen day, holds kept and released, the review fed from the ledger, imported rows matched and left-out ones ignored, notifications, and an imported transaction's drawer showing what the bank sent (its ledger row) while its note stays short. A linked or numbered account's page shows the ledger ("From BML": the bank's balance beside Maalu's, what explains a difference, and every row the bank reported with what became of it, to leave out or bring back). Today's rows are read from BML's `today` list, so a payment comes in the same day instead of once BML settles it. A linked account's rows import themselves, settling planned transactions and pairing transfers between your accounts. Not built: matching to hand-entered transactions, and reconciliation (settled amounts, released holds, the balance gap).
- **Bank ledger** (Android): An account's page shows its bank ledger ("From BML") under the balance history: the bank's balance beside Maalu's, a line explaining the difference, All / Waiting / Left out / Not settled chips with counts, and the bank's rows with In Maalu / Waiting / Left out, Leave out or Bring back, and Show more paging. A row in Maalu opens its transaction, and a bank row's detail sheet shows what BML sent. Settings > Bank connections has Read now, Change start and Remove. Not on Android: connecting BML and linking or unlinking accounts (web only), and the import review (web).
- **Lock bank-linked accounts** (Web): Linking and unlinking in Settings > Bank connections (to an account you have, or one made from the bank's details; from a day, or everything the bank has), the automatic import (the review's suggestions, planned transactions settled by their row, transfers between your accounts paired, an empty account started at the bank's opening balance), and the lock: linked accounts are greyed out in the pickers unless the transaction is planned, marked "Linked to BML" on the Accounts list and the account page (which has no Add transaction or Adjust balance), their starting balance, bank, number and currency are locked in Edit account, a bank row's amount, day and account are locked in the form, Delete is Leave out, and the API refuses anything else by hand.
- **Lock bank-linked accounts** (Android): The lock is on Android; linking and unlinking stay on the web: linked accounts are greyed out in the pickers unless the transaction is planned, marked "Linked to BML" on the Accounts list and the account page (which has no Add transaction or Adjust balance), Edit account locks their starting balance, bank, number and currency, a bank row's form locks amount, day, account, type, Planned and the bank's time, Refund and Duplicate are hidden, Delete is Leave out, and the API still refuses anything else by hand.

## Transactions

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Quiet list and detail sheet**<br>Rows show only the title, category and method and the amount, grouped by day; everything else and the actions are in a detail sheet. | ✅ done | ✅ done | ✅ done |
| **Transactions list**<br>The list by day with search, the type chips, paging and the totals line. | ✅ done | ✅ done | ✅ done |
| **Day timeline**<br>A second look for the list, chosen in Settings: one day picked from a strip, its spending and income, and its transactions in order of time. | ❌ missing | ✅ done | ✅ done |
| **Filters**<br>Dates, account, card, category, tags with any or all, payment method, need or want and an amount range. | ✅ done | ✅ done | ✅ done |
| **Add and edit a transaction**<br>Expense, income or transfer with account, rate, category, vendor, date and time, way of paying, tags, note and planned. | ✅ done | ✅ done | ✅ done |
| **Save and add another, and duplicate**<br>Keep the form open for the next entry, or copy a transaction. | ✅ done | ✅ done | ✅ done |
| **Templates**<br>Start from a saved template and save a form as one; the Templates page to rename and delete them. | ✅ done | ✅ done | ✅ done |
| **Bulk actions on selected rows**<br>Select rows, then change category, tags, vendor or payment method, or delete them; select all that match. | ✅ done | ✅ done | ✅ done |
| **Trash**<br>Deleted transactions wait to be restored or deleted for good, singly or in bulk. | ✅ done | ✅ done | ✅ done |
| **Planned transactions and Mark as paid**<br>Something coming up that counts toward nothing until it is paid with the real day and amount. | ✅ done | ✅ done | ✅ done |
| **Refunds**<br>Give money back for a purchase (whole or by item), or link existing income to a purchase. | ✅ done | ✅ done | ✅ done |
| **Split a purchase into items**<br>Items with quantity, category and tax (GST included or excluded) that add up to the amount. | ✅ done | ✅ done | ✅ done |
| **Receipts and web links**<br>Photos and PDFs and web links on a transaction. | ✅ done | ✅ done | ✅ done |
| **Mark a transaction on the map**<br>A pin and an optional place name, with place search by name. | ✅ done | ✅ done | ✅ done |
| **Merge two entries into one transfer**<br>A suggestion card for pairs entered twice, and a manual merge when an entry has an exact match. | ✅ done | ✅ done | ✅ done |
| **Transaction groups**<br>Bundle related transactions under a name and see what they add up to. | ✅ done | ✅ done | ✅ done |
| **Export to Excel**<br>Download what the filters show as a workbook with a summary and a sheet by category. | ✅ done | ❌ missing | ❌ missing |
| **Import a bank statement**<br>Read a bank's CSV, review the rows, assign vendors and categories, import as one undoable batch. | ✅ done | ➖ n/a | ➖ n/a |
| **Fetch rows from a connected bank**<br>Connect a bank and fetch an account's new rows into the import review, instead of downloading a statement. Maalu keeps only what reading needs, never a password or an authenticator secret. | 🟡 partial | 🟡 partial | ❌ missing |
| **Transfer as two slabs**<br>A transfer is entered as two slabs, what you send and what arrives, with an arrow that swaps the accounts and a slab that grows into the account list. | ✅ done | ✅ done | ✅ done |

- **Transactions list** (Android): Search, filters and totals sit in one card, as on iOS: the type is chosen in the Filters sheet, not with chips under the search.
- **Day timeline** (Android): Chosen in Settings > Transactions: one day at a time on the stage, picked on Home's day wheel run down the right side, the day's spending in a sentence, then an hour ruler (night at the top, on the twelve-hour clock) whose line bows out to a dot of each transaction's type colour beside its time badge, the one place its time is shown, with cards washed in that colour, hatched rest bands for empty hours, and runs of them folded into one quiet break.
- **Add and edit a transaction** (Android): Adding from the bar's + draws the form on the stage, named on the dial and in Transactions' own quiet light whatever its type, so adding one doesn't change the colour, with Cancel, Add another and Save on the bar (it rides above the keyboard); Edit on a transaction's sheet opens the same form on the stage; a duplicate, adding from an account or a template, and every other form a page opens (an account, a limit, a goal, a subscription, a category, a tag, a vendor and the rest) take the stage the same way, with Cancel and the form's own Save on the bar; only two-factor keeps its own window, which is kept out of screenshots.
- **Trash** (iOS): Restore and delete for good one by one; bulk actions wait for tx-bulk.
- **Import a bank statement** (Android): Web only, by choice: importing a statement is done on the web, where the rows are easier to review.
- **Import a bank statement** (iOS): Web only, by choice: importing a statement is done on the web, where the rows are easier to review.
- **Fetch rows from a connected bank** (Web): BML current and savings accounts, connected from Settings through BML's own sign-in in the browser (open it, paste back the address it ends on), or with the device id and refresh token `just bml-link` prints; rows come through the bank ledger. MIB, Fahipay and BML cards are not built.
- **Fetch rows from a connected bank** (Android): Connecting and reconnecting BML and linking accounts stay on the web; the phones have the sync actions: Read now (with its result message), Change start and Remove in Settings > Bank connections. The automatic import is the server's; reviewing waiting rows stays on the web, like importing a statement.

## Categories, tags and vendors

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Categories**<br>Colours, one level of sub-categories, need or want, merge, and the default Salary category. | ✅ done | ✅ done | ✅ done |
| **Sort every category into need or want**<br>One dialog to sort all categories (or only the unsorted ones) at once. | ✅ done | ✅ done | ✅ done |
| **Spent this month and limit per category**<br>The Categories table shows what each category spent in the month you pick (a parent with its sub-categories), a donut for the limit that covers it (its own colour, red when close or over), and a summary of the month's spending. | ✅ done | ✅ done | ✅ done |
| **Category history**<br>A category's last twelve budget periods against its limit, with the transactions of the period picked. | ❌ missing | ❌ missing | ✅ done |
| **Tags**<br>Coloured labels that cut across categories, with merge. | ✅ done | ✅ done | ✅ done |
| **Vendors**<br>Address, contact, local or foreign, currency, usual category and tags, merge. | ✅ done | ✅ done | ✅ done |
| **A vendor's usual place**<br>A usual pin that a new transaction picks up. | ✅ done | ✅ done | ✅ done |

## Bills and subscriptions

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Subscriptions and recurring bills**<br>Plans with a next payment, pay-from account, installments, reminders and varying amounts. | ✅ done | ✅ done | ✅ done |
| **Suggested subscriptions**<br>Recurring spending found in your transactions, accepted into a subscription in one tap. | ✅ done | ✅ done | ✅ done |
| **Make a subscription from a transaction**<br>Turn a payment you already made into a recurring plan. | ✅ done | ✅ done | ✅ done |

## Budget, goals and planning

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Budget limits**<br>Per-period limits for categories with a warning percent, rollover and the summary by kind. | ✅ done | ✅ done | ✅ done |
| **Limits for set dates**<br>One total for a stretch of dates, a monthly limit that runs between two dates, and repeating a finished one. | ✅ done | ✅ done | ✅ done |
| **Move money between limits**<br>Move what is left in one limit to another for one period, undo it, and see the history. | ✅ done | ✅ done | ✅ done |
| **Savings goals**<br>A target that follows a savings account or a log of amounts set aside by hand. | ✅ done | ✅ done | ✅ done |
| **Search limits and goals**<br>Find a limit or a savings goal by its name or the categories it counts, for a budget with many of them. | 🗓 planned | 🗓 planned | 🗓 planned |
| **Month plan**<br>What you have, the bills still to pay by day and where the money runs out. | ✅ done | ✅ done | ✅ done |
| **Salary split rules**<br>Rules that divide a salary between accounts and goals, each one manual or automatic. | ✅ done | ✅ done | ✅ done |
| **Split a salary and the Pending screen**<br>Review, edit, approve or dismiss waiting salary splits; undo one. | ✅ done | ✅ done | ✅ done |

- **Budget limits** (Android): A deck of full-stage parts, as on Accounts: the whole budget first (what is over or left with the days to go, and a stack of overlapping tiles, one per limit, in its status' colour, filled for what was used over a half tone for what is left and striped red past the limit, with its percent and ↗ to open it), then one monthly limit a part (spent against it, an even pace through the period marked, what is left), and a limit's own page with what it counted this period, its moves and its details. The bar's + adds a limit or a goal; the settings open from a pill on the first part.
- **Limits for set dates** (Android): Each running in the period is a part of the Budget deck, one total over its stretch; Open shows its sheet (edit, repeat for the next stretch, delete).
- **Savings goals** (Android): The goals together as a stack of tiles in the accent, then one goal a part, saying what it needs a month to be full by its date; a tile or Open shows its page: the months still to go, the account it follows or Add or take out money, and its details.
- **Search limits and goals** (Web): Waits for search in the API: GET /budget and GET /goals take only the period. Once the API has it, a search on the budget's first part (and the web's budget page) finds a limit or goal by its name or the categories it counts.
- **Search limits and goals** (Android): Waits for search in the API: GET /budget and GET /goals take only the period. Once the API has it, a search on the budget's first part (and the web's budget page) finds a limit or goal by its name or the categories it counts.
- **Search limits and goals** (iOS): Waits for search in the API: GET /budget and GET /goals take only the period. Once the API has it, a search on the budget's first part (and the web's budget page) finds a limit or goal by its name or the categories it counts.

## Dashboard and reports

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Dashboard**<br>Available to spend, the month strip, spending by category, net worth, cash flow, budget and goals, coming up and latest. | ✅ done | ✅ done | ✅ done |
| **Reports by budget period, and a custom range on the Dashboard**<br>The Dashboard, Categories, Trends, Compare and the account page follow periods that start on the chosen day; the Dashboard can also show a custom range of dates, and the day can be changed from Settings. | ✅ done | ✅ done | ✅ done |
| **Spending by month, stacked by category**<br>A Dashboard card of spending per month for the last 6 or 12 months, stacked by the biggest categories; press along the bars to pick a month, hold a category to follow it. | ✅ done | ✅ done | ✅ done |
| **Dashboard summaries**<br>The Dashboard opens on Available to spend and Kept this month, the latter with a donut of income kept against spent. On the apps they are drawn flat on the page, and net worth, with a donut of assets against liabilities, is on Accounts. | ✅ done | ✅ done | ✅ done |
| **Arrange the dashboard**<br>Drag the dashboard's cards, or move them with arrows or a move menu, into your own order; kept on the device, one per app. | ✅ done | ✅ done | ✅ done |
| **Hide dashboard cards**<br>Switch off the dashboard cards you do not want, from the arrange sheet. Kept on the device, not on the server. | ✅ done | ✅ done | ✅ done |
| **Hide dashboard cards, kept on the server**<br>Keep which dashboard cards are off on the server, one list per platform (a key each for web, Android and iOS), so a platform keeps its own choice across devices and reinstalls without changing what another platform shows. Decided against: each app keeps its own on the device. | ➖ n/a | ➖ n/a | ➖ n/a |
| **Budget and goals card**<br>Per-period limits and goals with a meter, and the running limits for set dates. | ✅ done | ✅ done | ✅ done |
| **Needs and wants, and 50/30/20**<br>Spending split by kind, and the shares of income against the 50/30/20 rule. | ✅ done | ✅ done | ✅ done |
| **Money flow**<br>A Sankey of income into one total and out to spending and what was saved. | ✅ done | ✅ done | ✅ done |
| **Money flow by group**<br>The money flow splits each spending group into its sub-categories as a fourth column, like a tree. | ✅ done | ✅ done | ✅ done |
| **Credit used**<br>What is owed against each credit limit. | ✅ done | ✅ done | ✅ done |
| **Cash flow**<br>Income and expenses per month, what was kept each month and kept in total, over 6 or 12 months. | ✅ done | ✅ done | ✅ done |
| **Compare**<br>One period against another: income, spending, what was kept and every category. | ✅ done | ✅ done | ✅ done |
| **Trends**<br>Category by month, spending or income over 6, 12 or 24 months, as a table or stacked columns. | ✅ done | ✅ done | ✅ done |
| **Net worth and what moved it**<br>How net worth changed over a period and the drivers that explain it. | ✅ done | ✅ done | ✅ done |
| **Places map**<br>Where spending went, as circles on a map sized by spend. | ✅ done | ✅ done | ✅ done |
| **Search places**<br>Narrow the Places list and map by a place's name. | ❌ missing | ✅ done | ✅ done |

- **Dashboard summaries** (Android): An experiment: Home is a deck of full-stage parts (Available, Kept, Where it went, Budget, Goals, Six months, Spending by month, Needs and wants, Credit used, Coming up, Latest) in the arranged order, that fade into one another on a vertical swipe, each on its own gradient; a calm last page holds the cards with no part yet (Money flow). Holding a part or the dots beside them opens Arrange the dashboard. Available's day wheel picks a day of the period to show what was spent on it or is due on it. A part that sums up a fuller report opens it in a sheet (every category, limit and goal, the cash flow and spending month by month, the 50/30/20 split). Net worth is the first part of the Accounts deck, with a row for each account in place of the donut.
- **Arrange the dashboard** (Android): Opened by holding any part of Home's deck, or the dots beside them; the list takes Home's place on the stage, with Cancel and Done on the bar.
- **Hide dashboard cards, kept on the server** (Web): Decided: which cards are hidden stays on each device (localStorage), per app, and is not kept on the server. The hiding itself is done: see "Hide dashboard cards".
- **Hide dashboard cards, kept on the server** (Android): Decided: hidden cards stay on the device; see the web note.
- **Hide dashboard cards, kept on the server** (iOS): Decided: hidden cards stay on the device; see the web note.

## Notifications

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Notifications**<br>The bell, the list, read and dismiss, and the switches for payments, budget and goals. | ✅ done | ✅ done | ❌ missing |
| **Email digest**<br>The switch to be emailed a digest of notifications, and a test email. | ✅ done | ✅ done | ✅ done |
| **Push notifications**<br>Notifications delivered to the phone when something needs a look. | ➖ n/a | ❌ missing | ❌ missing |

- **Push notifications** (Web): Web has none; the API has no push channel yet.

## Settings and the rest

| Feature | Web | Android | iOS |
|---|:---:|:---:|:---:|
| **Page backdrop**<br>A fine grain over the app's solid, neutral page colour; green stays on the cards and never tints the page. | ➖ n/a | ✅ done | ✅ done |
| **Theme**<br>Follow the system's light or dark appearance, or pick one. | ✅ done | ✅ done | ➖ n/a |
| **Settings**<br>Account details, numbers display, templates switch, default account and the notification and security cards. | ✅ done | ✅ done | ✅ done |
| **Short numbers**<br>Show large amounts as 1.23K with the exact amount a tap away. | ✅ done | ✅ done | ✅ done |
| **Backup and restore**<br>Download everything you own as one file and restore it into an empty account. | ✅ done | ❌ missing | ❌ missing |
| **Guides**<br>The in-app guides with search; on the app they are generated from the web's. | ✅ done | ✅ done | ✅ done |
| **Install the app**<br>Add to home screen (web), or the app itself. | ✅ done | ➖ n/a | ➖ n/a |
| **Offline page and cached app files**<br>A service worker keeps only static files; data is never cached. | ✅ done | ➖ n/a | ➖ n/a |
| **Health check**<br>An unauthenticated endpoint for monitoring. | ✅ done | ✅ done | ➖ n/a |
| **Siri**<br>Ask Siri in your own words to add an expense, or what is available to spend, was spent (in all or on a category), and how the budget and savings goals stand. | ➖ n/a | ➖ n/a | 🗓 planned |

- **Page backdrop** (Web): The web opens every page with a plain header; its gradient banners were removed.
- **Page backdrop** (iOS): Still the grainy sky blue (midnight blue in dark mode) of the old look; the redesign's plain neutral page is to follow.
- **Theme** (iOS): Deliberately follows the device's light or dark appearance; no switcher.
- **Install the app** (Android): This is the app.
- **Install the app** (iOS): This is the app.
- **Offline page and cached app files** (Android): Native app.
- **Offline page and cached app files** (iOS): Native app.
- **Health check** (iOS): The app does not probe /health: it checks a server address with GET /api/v1/server (ServerAddress.check), which says it is Maalu, and which also answers behind the web address.
- **Siri** (Web): iOS only.
- **Siri** (Android): iOS only.
- **Siri** (iOS): Waits for a stable iOS 27.3, to build with App Intents tool intents (ToolIntent) and an app skill.

