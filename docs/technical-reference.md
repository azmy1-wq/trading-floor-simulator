# Technical reference

Data sources, business rules, models and code organisation. Installation is in the [README](../README.md), in French.

## Accounts and forgotten passwords

Passwords are stored as Argon2 hashes, never in readable form. A session lasts until the browser closes, or seven days with *Remember me*. Emails and full names are encrypted in the database.

A forgotten password is replaced through a link sent by email. It works once, for 30 minutes, and signs out the other sessions. In this installation the message goes to a small local mailbox, included in Docker: open <http://localhost:8025> to read it. Nothing is sent on the Internet. To use a real email service, fill in the `SMTP_` lines of `.env`.

## Save and restore

**Save.** `docker compose run --rm backup` writes one file in the `backups` folder. It holds the database and the secret that decrypts emails and names, so keep it in a safe place and never publish it.

**Restore.** This replaces all the current data.

1. `docker compose stop backend worker`
2. `docker compose run --rm backup restore FILE`, with the name of a file of the `backups` folder.
3. `docker compose up -V`

The current data is replaced only once the backup is entirely loaded, so a damaged file changes nothing. The version of the application must be the one that made the backup, or a later one. To move to another computer, copy the application with its `.env` and the backup, then restore: the containers do not need to exist before.

## Public server

`deploy/setup.sh ADDRESS` installs Docker, writes `.env` with a random database password, creates the master secret, starts the platform and adds a nightly backup, kept seven days. `deploy/update.sh` saves, reads the last version and rebuilds. The steps for Oracle Cloud are in [mise-en-ligne.md](mise-en-ligne.md), in French.

`docker-compose.prod.yml` puts Caddy in front of nginx, for HTTPS. Only ports 80 and 443 are open, the API documentation and the local mailbox are off, and nginx takes the address of the visitor from Caddy (`deploy/visitor-address.conf`), so that each visitor has their own limit of attempts.

| Setting | Computer | Public server | Effect |
|---|---|---|---|
| `YAHOO_DATA` | `true` | `false` | `false` never asks Yahoo Finance. Prices and accounts that are not stored yet are simulated, and there is no news. Real prices already stored stay, for example after restoring a backup |
| `REPLAY_LOOP` | `false` | `true` | `true` starts the replay again after its last day, like the *Restart* button |

## Market data

| Data | Source | Note |
|---|---|---|
| Prices, yearly accounts, news | Yahoo Finance, through the `yfinance` library | Unofficial access, for personal and educational use. Do not redistribute the data |
| Yields, inflation, unemployment, growth, volatility | [FRED](https://fred.stlouisfed.org), Federal Reserve Bank of St. Louis | No key needed |
| Growth, unemployment, lending rates and bad loans of all countries, by year | [World Bank](https://data.worldbank.org) | No key needed. Used only to train the model of bad loans |
| 678,013 motor insurance contracts and their claims (freMTPL2) | [OpenML](https://www.openml.org), data sets 41214 and 41215 | No key needed. Downloaded once. Free of rights (CC0). Published with the book *Computational Actuarial Science with R* (A. Charpentier) |
| Accounts of four Tunisian banks | Published accounts and annual reports, copied by hand | Sources and estimates are shown on the pages of *Banking & Risk* |
| Bonds | Calculated | Reference bonds with invented coupons, valued each day from real US yields |

**Simulated data.** When a download fails and nothing real is stored yet, the application invents values and labels them "Simulated". The next successful import replaces them. Simulated values never replace real ones, and news is never invented.

**Market replay.** Prices are not real-time quotes. The worker plays past days as if they were live: 24 updates per market day, from the open to the close, passing through the real high and low. The path between these four prices is invented. A market day lasts two minutes by default. The *Settings* page (*Administration*) changes the speed and the number of days, and the *Market data* page pauses or restarts the replay, and shows the days and the time left. When all stored days were played, prices stop and every page says so.

**No view of the future.** The API only gives prices up to the simulated date. Accounts appear 90 days after the end of the year, and economic figures after their usual publication delay. Two limits remain: economic figures include later revisions, and news keeps its real date.

## Trading rules

The browser never sends a price. The server uses its own, inside one database transaction that locks the portfolio.

| Rule | Detail |
|---|---|
| Price paid | Last price, plus half the spread and the slippage for a purchase, minus them for a sale. Commission is added |
| Limit order | Carried out when the price including the spread reaches the limit. No slippage. The risk is checked again at that moment |
| Stop-loss, take-profit | Checked at each market update. The sale uses the price of that moment, which can be worse than the stop-loss |
| Refused purchase | Not enough cash, or a limit exceeded: 25% in one asset, 60% in one class, 5% of daily Value at Risk. A warning appears from 80% of a limit |
| Average cost | Includes commissions. A sale takes out its share of the cost |
| Bonds | The buyer pays the accrued interest and receives the coupons. The price shown leaves out this interest, the value and the average cost include it |
| Reset | Archives the portfolio and opens a new one. Past trades are never erased |

Costs and limits are on the *Settings* page (*Administration*). A sale is never refused for risk reasons. After a restart of the replay, positions and cash stay, values follow the prices of the first day, and performance curves start again.

**Risk.** Value at Risk and expected shortfall are historical: the last 250 daily changes of prices are applied to what is held today, at the 95% level, for one day. The formulas are those of Excel: `PERCENTILE.INC` and `STDEV.S`.

**Simplifications.** No short selling, no borrowing, no dividends, no taxes. Orders always find a counterpart, whatever their size. Everything is in US dollars, and holding euros counts as exposure to the euro. The Sharpe ratio needs 20 market days.

**Virtual deposit.** The *Deposit* button adds virtual money to a personal portfolio, up to `trading.max_initial_cash` in total. The starting capital and the past values rise by the same amount, so a deposit is never shown as a gain.

**Order book.** Past order books are not public. The book on the Trading page is generated around the replayed price, with the spread used by the orders and the usual volume of the asset. The same moment always gives the same book, and it is marked “Simulated”. It does not change the price of an order.

## Analysis and strategies

**Indicators.** Moving averages, RSI and average true range (Wilder), MACD (12, 26, 9), Bollinger bands (20 days, 2 deviations). The tests compare them with TA-Lib. They include the price of the current day, still in progress.

**Ratios.** They use the last yearly accounts already published at the market date. A ratio is left out when a figure is missing, or when its denominator is not positive.

**Strategy tests.**

| Rule | Detail |
|---|---|
| Timing | The decision uses the closes up to a day. The trade takes place at the opening of the next day |
| Same conditions | All strategies share the asset, the days, the starting cash and the costs of the *Settings* page (*Administration*) |
| Investment | All the cash or none, one asset per test. What is held at the end is valued at the last close |
| Period | Ends before the market date, so a test never shows the future of the replay |
| Saved result | Never changes, even if costs or prices change later |

| Strategy | Holds the asset |
|---|---|
| Buy and hold | From the first day to the last. The reference for the others |
| Moving average crossover | While the short average is above the long one |
| RSI reversal | From a fall under the low level to a rise over the high level |
| Momentum | While the price is higher than a chosen number of days ago |

**Limits.** Dividends are not counted. Bonds cannot be tested, because their stored prices leave out the coupons. Trying many settings until one wins gives a result that will probably not repeat.

## Artificial intelligence

The worker trains the models after the first import, in about a minute. No external AI service is called, and nothing leaves your computer.

| Task | Method | Compared with |
|---|---|---|
| Will the asset be higher five trading days later? | Gradient boosting on 15 variables: past changes, volatility, indicators, S&P 500, interest rate, fear index | Always the same answer, and logistic regression |
| Which days are unusual? | Isolation Forest on the size of the move, the volume and the distance from low to high, against the 60 days before | Moves above three standard deviations |
| How do bad loans change with the economy? | Linear regression on about a hundred countries, with signs that make economic sense | No change, and gradient boosting |
| Is an article positive or negative? | List of financial words, with negations | Not measured on articles labelled by people |

**No view of the future.** A variable uses only what was known at the close of its day. Economic figures count from their publication. The models learn only from results known before the first day of the replay, so every day of the simulation is new to them. An asset hidden by an administrator is left out of the next training, but keeps its predictions, ready for when it is shown again. The tests are of the walk-forward kind: learn from the past, test on the following months, move forward, five times.

**Reading the quality.** Prices are close to unpredictable over a few days. A ROC-AUC between 0.50 and 0.55 is normal, and the interface shows a warning when the model does not beat a constant answer. Do not hide this result: it is the honest one.

**Explanations.** SHAP values start from the average answer of the model and add the effect of each variable, up to the prediction. The effects are shown in points of probability, the largest first. They explain the model, not the causes of price moves. The *Explainable AI* page shows them for each asset, and the variables that count most in general, with a second method as a check.

**Versions.** Each training makes a new version, with its settings, its results and the fingerprint of its data. The same data gives the same results. An administrator can go back to an earlier version. The trained models are stored in the database, encrypted: the application only loads models that it wrote itself.

**Limits.** Bonds have no prediction, because their prices are calculated from interest rates. The tone of the news is not a variable of the model: articles from past years are missing, so it could not learn from them. The word list reads English only and misses irony and context.

## Trading agent and recommendations

**The agent** has a portfolio of its own, filled with virtual money. The worker runs it once at the start of each market day, with what was known at the close of the day before. `agent/policy.py` holds the rules, shared by the live agent and by the test on past prices.

| State of the S&P 500 | Strategy | To buy an asset |
|---|---|---|
| Volatility under 25% a year, above its 200-day average | Follow the rise | Strong prediction, price above its 50-day average |
| Volatility under 25%, below its 200-day average | Buy rebounds | Strong prediction, RSI under 40, half the usual amount |
| Volatility of 25% or more | Protect the money | No purchase, sells sooner |

- **Strong prediction**: the probability given by the trend model is above the usual share of rises by the margin chosen in the settings. It sells when the probability is below the usual share by the same margin.
- It also refuses an asset after an unusual day, with a negative tone in its articles of the last seven days, or sold less than seven days ago.
- Each purchase receives a stop-loss. This level is watched by the usual rules, even when the agent is stopped.
- **Every order goes through the same risk check as a user's order.** A refused order stays in the journal, with the reason.
- The journal keeps every decision, including the choice to do nothing: conditions, SHAP explanation, order, change of the price five days later, and the user's rating.
- Bonds have no prediction, so the agent leaves them out.

**Test on past prices.** Each day uses a prediction from a model trained only on earlier days (walk-forward), and the orders take place at the next opening, with commission, spread and slippage. News is left out, because old articles are missing. The page compares the agent with two portfolios that never sell. An agent that uses a weak model can lose against them: this is a result, not an error.

**Recommendations** use the method of Markowitz: the split with the least risk, tilted by the predictions, for a chosen part invested (50%, 75% or 90%).

- Risk: covariance of the last 250 daily returns. A fifth of it is replaced by a diagonal matrix, because past links between assets are partly chance.
- Expected gain: the probability is turned into a return, as if returns were normal, and only a tenth of it is counted. Believed fully, a model barely better than chance would put all the money in three or four assets.
- Limits: 95% of the platform's limits for an asset and for a class, no borrowing, no short sale. Changes under 1% of the portfolio are left out.
- Nothing is traded before the user accepts, on the same market day. Orders then go through the risk check, sales first.

Installing this version over D8 trains the trend model's past predictions by itself, in the first minute.

## Bank stress tests

A test puts banks through scenarios of three years. It shows each indicator today, after three years without shocks, and after three years with them.

**Shocks.** Seven, alone or together: interest rates, share prices, unemployment, growth, defaults, value of guarantees, income of the bank. The sizes of the ready-made scenarios are choices of this project. The severe crisis takes its loss of growth and its rise of unemployment close to those of the European Banking Authority's 2025 test. *Start from past crises* fills a scenario with the average of the worst years of the World Bank data.

**The calculation, year after year.** The balance sheet does not grow. Without shocks, each year repeats the published one.

| Step | Rule |
|---|---|
| Bad loans | The trained model turns growth, unemployment and interest rates into a bad loan ratio. The default shock adds to it |
| Credit losses | New bad loans × share never repaid (45%). Weaker guarantees raise this share, for old bad loans too. Provisions are never released |
| Bonds | Loss = duration × rise in rates × value, as if all bonds were sold at market price |
| Shares held | Follow the fall of the market |
| Margin | What the bank pays more on deposits, minus what it earns more. A gain is not counted |
| Capital | Previous capital + profit kept, or minus the loss. Half of a profit is paid to shareholders, and a loss is not taxed |
| Ratios | Capital / risk-weighted assets, which stay constant. Minimum: 7% for Tier 1 and 10% in total, as in Tunisia |

**Non-conventional banks.** The *Islamic banking* page shows them, and *Conventional banking* shows the others. The specification gives no definition. The project reads it as banks that work without interest: sales with a margin, leases, partnerships, and accounts that share profits and losses.

| Difference | Effect in the calculation |
|---|---|
| Fixed sale margins | Few contracts follow interest rates: borrowers feel a rise less, and the bank earns no more |
| Investment accounts | They bear the losses of what they finance, up to their yearly profit, minus the share *alpha* (30%) that the bank takes to keep its clients |
| Rates higher elsewhere | The bank gives up income to keep these depositors, also for the share alpha |
| Reserves | One for profits and one for losses. They pay first, once |
| Partnerships | The bank loses with its client when share prices fall |
| Second capital ratio | "With shared risk": only the share alpha of the assets financed by investment accounts is counted. It is shown apart, because the published ratios of the Tunisian banks do not use it |

The two example banks are invented and have the same balance sheet, so that only the business model separates them.

**Explanations.** Exact Shapley values share the result between the shocks: the test is calculated for each of the 128 combinations. The same method explains why two banks, or two categories, react differently: their characteristics are exchanged one group at a time. The business model has three groups of its own, because their effects can cancel out: in a crisis, depositors who share the losses protect a bank, and partnerships expose it. The *No shocks* column is the ratio after three normal years: the effect of a scenario is the difference with it, not with today. *Multiplied by* is a reverse stress test: how much stronger or weaker the scenario must be to bring the bank to its minimum.

**Quality of the model of bad loans.** On the World Bank figures downloaded in December 2026 (102 countries, 1,326 country-years), its usual error one year ahead is 2.16 points, against 2.12 for "bad loans do not change". It is therefore not a good forecast, and the interface says so. It does better only on some periods, shown on the *Models* page. In 2020 and 2021, many countries let borrowers pause their payments, which may have hidden bad loans while the economy fell. The model still gives a direction and a size to the effect of the economy, learned from data and not chosen by hand. Adding the growth of the year before, or a method less sensitive to extreme values, did not change this conclusion.

**Limits.** This is a student exercise, not an opinion on real banks. Risk-weighted assets, the split of the securities, durations and links to interest rates are partly estimated, and marked with a star. BIAT's published capital may cover the whole group while its accounts cover the bank alone. Al Baraka's capital ratio is one year older than its accounts. One model of bad loans serves both categories, because the World Bank does not separate them. There is no run of depositors, no reaction of the bank, and no link with the trading simulator.

The assumptions are on the *Settings* page (*Administration*). A saved test keeps those it used.

## Insurance

One line of business: motor third-party liability, the damage a driver causes to others.

**Two models, chosen by the user.** A Poisson model gives the number of claims per year, and a Gamma model gives the cost of a claim. It is the usual method for motor insurance: each class of a variable multiplies the result, so the price can be read line by line. The user chooses the variables. Training takes a fraction of a second, because the contracts are first grouped by class.

| Step | Rule |
|---|---|
| Data | 80% of the contracts to learn, 20% kept apart to judge the model |
| Claims without payment | Left out: 9,116 contracts of the source report claims with no amount |
| Very large claims | Counted up to €50,000 to compare drivers. The rest is shared between all contracts, so the total is respected |
| Probability of a claim | 1 − exp(−claims per year × duration) |
| Payment | Claim up to the limit, minus the deductible. The spread of the amounts comes from the real claims |
| Expected claims | Expected number of claims × average payment |
| Premium | (Expected claims + safety loading) / (1 − expenses − profit) |
| Margin | Premiums − claims: the expected ones, and those that really happened on the 20% kept apart |

**Explanation.** The premium starts from the average driver, and each variable multiplies the cost. For this kind of model, the logarithm of each factor is the exact SHAP value, so no approximation is needed.

**Simulation.** The contract is played 5,000 times on many similar drivers, with amounts drawn among real claims. The result gives the risk of a loss and the capital needed to survive the worst case in 200, the level of the European rule Solvency II.

**Reserves.** The Chain Ladder method, with the margin of error of Mack (1993). The test finds again the published example of Taylor and Ashe: 18,680,856 to keep, with a standard error of 2,447,095. The triangles are not linked to the motor contracts, because that data has no dates.

**Quality on the real data, with all variables.** On 135,633 contracts not seen by the model, it expects 5,276 claims and 5,281 happened. The cost is 10% below what was paid: a few very large claims decide this total.

**Limits.** The contracts are French and old, so the prices are not those of today. Each variable acts alone: the effect of age is the same for all vehicles. Very large claims are rare, so the capital is only an order of magnitude. Inflation, reinsurance and investment income are left out.

## Learning

**Courses.** Seven short courses explain trading, shares, bonds, commodities, currencies, risk and strategies. A lesson can contain a small calculator. The quiz is marked by the server: the answers are never sent to the browser before it is submitted. A quiz is passed with 75% of right answers, and the best score counts.

**Exercises.** An exercise opens a separate portfolio with virtual money. The server grades it from the real content of this portfolio: number of positions, classes of assets, part invested, largest position, Value at Risk, stop-loss. The portfolio is closed once the exercise is passed or abandoned.

**Market scenarios.** The user shares money between a share fund, bonds, gold and cash before each week, then sees the news and the prices. Three stories are invented. Two take real weeks from the stored prices: those in which the shares fell, and rose, the most. When the platform runs on simulated prices, these two are marked “Simulated”. They all end before the replay begins, so they say nothing about its future. The weeks to come stay on the server. The goal is simple: lose at most half of what the shares lost, or earn at least half of what they earned.

**Challenges.** Everybody starts with the same money in a separate portfolio, which cannot be reset. The ranking uses the return since the start, and equal results share a rank (1, 1, 3). At the end, the worker stores the final ranking and closes the portfolios. Dates are real ones, while prices follow the simulated market. A participant who joins later has seen fewer market days.

**Content.** Administrators write courses, quizzes, exercises, scenarios and challenges from the *Learning content* page. Lesson texts accept simple Markdown and never HTML. A change to a scenario does not touch the games already started.

**Limits.** The weekly changes of the invented scenarios are examples chosen by hand, not estimates. One scenario is a single path: success can be luck.

**Video lessons.** Twenty short lessons in eight topics, each with a text, key points and a quiz of three questions. Administrators add a video from the *Video lessons* page: YouTube, Vimeo, or an https address of an .mp4 or .webm file. Other addresses are refused, because the page shows them in a frame. Without a video, the text plays as slides, and a voice of the browser can read it.

**Points and levels.** A video gives 20 points, its quiz 30, the quiz of a course 50. Each one counts once. Streaks of 3, 7, 14 and 30 days add 50, 100, 150 and 200 points. The levels start at 0, 150, 400, 700 and 1,000 points. Courses passed before this version already count.

**Streak.** A day counts when the user finishes a lesson or passes a quiz. Days end at midnight in `TIME_ZONE` (Africa/Tunis). A freeze is used by itself when a day is missed. Everybody starts with one, and wins another every 7 days, with two at most.

**Reward.** At 1,000 points, the user can ask for $100 of promotional credit. The request waits until an administrator approves or refuses it in *Reward claims*. The payment goes through the `PayoutProvider` interface of `rewards/payouts.py`. The only one that exists, `DemoPayout`, credits the demo card.

## Interactive guide

New accounts start with the screens of `features/onboarding`, then the guide of `features/guide`. The guide never calls the API of a business module: it only looks at the page and waits for the user.

- **Steps** are data, in `missions.ts`: a text in French and in English, the element to frame, and the condition that proves that the action is done. A test checks that no sentence has more than 15 words.
- **Elements** are found by their `data-guide` attribute, never by their text or their CSS class. Keep these attributes when you change a page.
- **Results** of the server reach the guide through `report()` of `signals.ts`: order filled, refused, asset closed, connection lost.
- **The bubble** is drawn inside the open window when there is one, because a modal window hides everything else. `place()` in `Bubble.tsx` chooses a side that does not cover the target, inside the part of the screen that the keyboard leaves free.
- **The progress** is one row per account in `guide_progress`: status, mission, step, language, trader, medals. An account without a row never met the guide and sees nothing.
- **A purchase is never repeated.** After a reload, the guide looks at the position before it asks again. After a lost connection, the same confirmation keeps its idempotency key, so the server counts it once.

## Demo card

Each user has one card, opened with $25 of demo credit. Its number is calculated from the master secret and is never stored. It starts with 5 but its check digit is wrong on purpose, so no payment form accepts it. Each reading of the full number is written in the audit log. Freeze, contactless, monthly limit, purchases and rewards are stored by the server, which refuses a purchase when the card is frozen, the limit is reached or the credit is too low. The shops are imaginary.

## Assistant

The panel of the header answers questions about orders, risk, charts and the current lesson. `assistant/providers.py` holds two sources of answers with the same interface:

- `RulesProvider`: prepared texts, used when no key is set. It needs no Internet.
- `ClaudeProvider`: the Claude API, used when `ANTHROPIC_API_KEY` is set in `.env`. The model is `claude-opus-5-6` unless `ASSISTANT_MODEL` names another one. If the model declines a question, another Claude model can answer it in the same request. If the API fails, the prepared text replaces it.

The key stays on the server. The API receives the last messages, and the lesson or the price on the screen, never the name, the email or the portfolios. Each user can ask 60 questions in 24 hours. Claude Opus 5.6 requires that Anthropic keeps requests for 30 days.

## Before real money

Nothing on the platform moves money. These steps come before a real card or a real payment. They are a starting point for a lawyer, not legal advice.

| Subject | What is needed |
|---|---|
| Licence | A bank or a payment institution approved by the Central Bank of Tunisia (law 2016-48, circular 2018-16). That circular lets payment institutions distribute prepaid products issued by banks or the Post, in dinars and inside Tunisia. A card in dollars also falls under exchange control. |
| Card network | A Mastercard licence as a principal member, or a sponsor that already has one. The name and the logo need its approval. |
| Identity and money laundering | Identity checks before a card is opened, sanctions lists, limits by level of identification, and monitoring of unusual operations. |
| Card data | PCI DSS. Card numbers and codes stay with the issuer or its processor: the application should only receive a token and the last four digits. Remove `cards/numbers.py`. |
| Rewards | Written rules of the promotion, budget, tax, minimum age, one account per person, and protection against robots. Quiz answers are easy to share, so points alone are not proof enough. |
| Client money | Separate accounts, a double-entry ledger, daily reconciliation, refunds and disputes. |
| Personal data | Declaration to the INPDP (law 2004-63). Sending data abroad, which includes a hosted AI model, needs its authorisation and the consent of the user. |
| Code | A `PayoutProvider` for the partner, with a unique key for each payment, signed notifications of the result, two people to approve, and a second factor at sign-in. |

## Supervision

The *Supervision* page is for administrators.

- **Statistics**: accounts, activity of each day, use of each feature, state of the worker, prices, models and long tasks.
- **Performance of users**: value and return of the personal portfolios, orders, learning. Emails and full names are never shown.
- **Simulation results**: strategy tests, stress tests, insurance premiums, market scenarios and recommendations of all users. An administrator can delete them, except recommendations. The deletion is recorded in the audit log.

An account counts as active when it opened or renewed a session in the last seven days. Values are sorted in memory, which suits a school or a small company, not thousands of accounts.

## Organisation

```
backend/
  app/core/          settings, database, errors: shared by all modules
  app/cli.py         commands for the installer
  app/worker.py      background process: imports, market replay
  app/modules/       one folder per business module
    registry.py      list of active modules
    models.py        list of tables, read by Alembic
    system/          health of the platform
    auth/            registration, sign-in, sessions
    users/           profiles, roles, permissions
    admin/           supervision: statistics, performance of users, saved simulations
    audit/           record of important operations
    parameters/      simulation settings
    market/          assets, prices, economy, replay, live quotes
      providers/     one file per data source
    portfolio/       cash, positions, daily values
    orders/          orders, costs, executions, automatic sales
    risk/            limits and indicators
    analysis/        technical indicators, company ratios
    backtests/       strategies and their tests on past prices
    ml/              variables, training, tests and versions of the models
    predictions/     predictions of trend, unusual days
    explanations/    SHAP and Shapley values: why a model gave its answer
    sentiment/       tone of the news
    recommendations/ split of a portfolio: least risk, tilted by the predictions
    agent/           trading agent: rules, daily decisions, journal, test on past prices
    stress/          banks, scenarios, calculation for each category, model of bad loans
    actuarial/       insurance: pricing models, products, simulation, reserves
    learning/        courses, quizzes, exercises, progress
    scenarios/       market scenarios played week by week
    challenges/      contests between users and their ranking
    academy/         video lessons and their quizzes
    guide/           progress of the interactive guide, medals
    rewards/         streak, points, levels, claims, payout interface
    cards/           demo card: settings, credit, purchases
    assistant/       answers of the assistant: prepared texts or Claude
    news/            articles linked to assets
    jobs/            long tasks, run by the worker
  alembic/versions/  database changes, in order
  tests/             one folder per module
frontend/src/
  lib/api.ts         the only place that calls the API
  lib/ui.tsx         shared parts: page, panel, figures, window, confirmation
  brand.ts           name of the platform
  styles/            colours of the two themes, common styles, one file for each large feature
  layout/            page frame and menu
  features/          one folder per module
  routes.tsx         screens
  navigation.ts      menu entries
deploy/              installation of a public server
scripts/backup.sh    save and restore
docs/                user guide in French, this reference, images
```

A module contains `models.py` (tables), `schemas.py` (API input and output), `service.py` (business rules) and `router.py` (addresses). Rules stay in `service.py`, so that the API, the worker and the trading agent share them.

## Security rules

- Passwords are hashed with Argon2id. Emails and full names are encrypted with AES-256-GCM.
- The master secret lives in the `app_keys` volume, apart from the database. In production, the application never creates it: `deploy/setup.sh` does, or set `APP_SECRET`.
- The access token lasts 15 minutes and stays in memory. The refresh token is in a cookie that scripts cannot read, and works once.
- The access token names its session, and each request checks that this session is still open. A sign-out, a password change or a locked account therefore takes effect at once.
- Five wrong passwords block sign-in to an account for 15 minutes. One network address may fail 30 times in 10 minutes, create 30 accounts and ask for 20 reset emails in an hour. These counts are in memory (`app/core/rate_limit.py`), so a restart clears them, and several API processes would each have their own. With Docker Desktop, every visitor of the same computer has the same address.
- A new password is refused when the zxcvbn estimate is below 2 out of 4. Older passwords keep working.
- Nobody can give a role, or change an account whose role, has permissions that they do not have. Whoever holds `roles.manage` can still give themselves any permission: keep it for administrators.
- nginx is the only door. It serves the built pages, adds the security headers (`frontend/nginx/security-headers.conf`) and replaces `X-Forwarded-For`. The backend has no port of its own; `localhost:8000` is nginx too. A new outside source of videos, pictures or scripts must be added to the Content Security Policy.
- The API and the worker run as the user `app`, without any Linux capability. `backend/start.sh` starts as root only to hand over the `/keys` folder.
- The automatic checks look for known vulnerabilities in the packages, with `pip-audit` and `npm audit`.
- Every address requires an account, except those listed as `PUBLIC` in `tests/users/test_access.py`. That test fails when a new address is left unprotected.
- A service calls `audit.record(...)` before it commits an important operation. Never record passwords, tokens, emails or full names.

## Change the code

The normal start runs finished files, so a change needs `docker compose up --build -V`. To see changes while you work, start with `docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -V`. This mode is for development only: it serves the source code.

## Add a module

1. Create `backend/app/modules/<name>/` with the four files.
2. Add its router to `registry.py` and its tables to `models.py`.
3. In development mode, create the migration: `docker compose exec backend alembic revision --autogenerate --rev-id 0014 -m "add name"`. Read the file, then apply it with `docker compose exec backend alembic upgrade head`.
4. Protect each address with `require(Permission.X)`. A new permission goes in `app/core/permissions.py` and in the migration.
5. Create `frontend/src/features/<name>/`, then add it to `routes.tsx` and `navigation.ts`.
6. Write its tests.

For a long calculation, add a job: write a function that receives a session and parameters, list it in `HANDLERS` in `app/worker.py`, and call `jobs.service.enqueue(...)`. Restart the worker after changing its code: `docker compose restart worker`.

Every change of cash is a line in `cash_movements`, and the balance is their sum. The database refuses to change or delete these lines and the transactions.

Amounts of money use `Decimal` in Python and `NUMERIC` or text in the database, never floating point. Statistical models may use floating point and are rounded when stored.
