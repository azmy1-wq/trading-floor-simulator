# AI-Powered Trading Floor Simulator

ESPRIT FinTech project, 2026-2027. FastAPI, React, PostgreSQL.

**Current phase: D5, artificial intelligence.** Users see a prediction for each asset, the reasons behind it, unusual days and the tone of the news. They read technical indicators and company ratios, and test four trading strategies on past prices. They receive virtual money, buy and sell at simulated market prices, follow their portfolio and see its risk. They choose the panels of their own dashboard. They also follow shares, bonds, commodities and currencies on a simulated live market, with charts, company accounts, economic figures and news. Administrators import data, choose what is shown and control the simulated market.

## Start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), started.

1. Open a terminal in this folder.
2. Create your settings file: `cp .env.example .env` (PowerShell accepts this command too).
3. Start everything: `docker compose up --build -V`. The `-V` option refreshes the installed libraries and keeps your data. The first start downloads the images and takes a few minutes.
4. Open <http://localhost:5173>.

The first start then downloads six years of prices, which takes one to three minutes. The *Market* page fills in by itself.

The API documentation is at <http://localhost:8000/api/docs>. Stop with `Ctrl+C`. Your data stays in place. `docker compose down -v` erases it, including the key that decrypts emails and names.

## Create the first administrator

1. Create an account in the application.
2. In a second terminal: `docker compose exec backend python -m app.cli make-admin YOUR_USERNAME`
3. Reload the page. The menu now shows *Users*, *Roles*, *Audit* and *Data*, and the *AI models* page has a *Train again* button.

Later administrators are named from the *Users* screen.

## Check

With the application running, in a second terminal:

| Check | Command |
|---|---|
| Backend tests | `docker compose exec backend pytest` |
| Backend code quality | `docker compose exec backend sh -c "ruff check . && ruff format --check . && mypy"` |
| Frontend tests | `docker compose exec frontend npm test` |
| Frontend code quality and build | `docker compose exec frontend sh -c "npm run lint && npm run build"` |

Backend tests use a separate database, `trading_test`, recreated at each run.

## Market data

| Data | Source | Note |
|---|---|---|
| Prices, yearly accounts, news | Yahoo Finance, through the `yfinance` library | Unofficial access, for personal and educational use. Do not redistribute the data |
| Yields, inflation, unemployment, growth, volatility | [FRED](https://fred.stlouisfed.org), Federal Reserve Bank of St. Louis | No key needed |
| Bonds | Calculated | Reference bonds with invented coupons, valued each day from real US yields |

**Simulated data.** When a download fails and nothing real is stored yet, the application invents values and labels them "Simulated". The next successful import replaces them. Simulated values never replace real ones, and news is never invented.

**Market replay.** Prices are not real-time quotes. The worker plays past days as if they were live: 24 updates per market day, from the open to the close, passing through the real high and low. The path between these four prices is invented. A market day lasts two minutes by default. The *Parameters* page changes the speed and the number of days, and the *Data* page pauses or restarts the replay.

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

Costs and limits are on the *Parameters* page. A sale is never refused for risk reasons. After a restart of the replay, positions and cash stay, values follow the prices of the first day, and performance curves start again.

**Risk.** Value at Risk and expected shortfall are historical: the last 250 daily changes of prices are applied to what is held today, at the 95% level, for one day. The formulas are those of Excel: `PERCENTILE.INC` and `STDEV.S`.

**Simplifications.** No short selling, no borrowing, no dividends, no taxes. Orders always find a counterpart, whatever their size. Everything is in US dollars, and holding euros counts as exposure to the euro. The Sharpe ratio needs 20 market days.

## Analysis and strategies

**Indicators.** Moving averages, RSI and average true range (Wilder), MACD (12, 26, 9), Bollinger bands (20 days, 2 deviations). The tests compare them with TA-Lib. They include the price of the current day, still in progress.

**Ratios.** They use the last yearly accounts already published at the market date. A ratio is left out when a figure is missing, or when its denominator is not positive.

**Strategy tests.**

| Rule | Detail |
|---|---|
| Timing | The decision uses the closes up to a day. The trade takes place at the opening of the next day |
| Same conditions | All strategies share the asset, the days, the starting cash and the costs of the *Parameters* page |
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
| Is an article positive or negative? | List of financial words, with negations | Not measured on articles labelled by people |

**No view of the future.** A variable uses only what was known at the close of its day. Economic figures count from their publication. The models learn only from results known before the first day of the replay, so every day of the simulation is new to them. The tests are of the walk-forward kind: learn from the past, test on the following months, move forward, five times.

**Reading the quality.** Prices are close to unpredictable over a few days. A ROC-AUC between 0.50 and 0.55 is normal, and the interface shows a warning when the model does not beat a constant answer. Do not hide this result: it is the honest one.

**Explanations.** SHAP values start from the average answer of the model and add the effect of each variable, up to the prediction. The effects are shown in points of probability, the largest first. They explain the model, not the causes of price moves. The *AI models* page shows the variables that count most in general, with a second method as a check.

**Versions.** Each training makes a new version, with its settings, its results and the fingerprint of its data. The same data gives the same results. An administrator can go back to an earlier version. The trained models are stored in the database, encrypted: the application only loads models that it wrote itself.

**Limits.** Bonds have no prediction, because their prices are calculated from interest rates. The tone of the news is not a variable of the model: articles from past years are missing, so it could not learn from them. The word list reads English only and misses irony and context.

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
    explanations/    SHAP values: why a model gave its answer
    sentiment/       tone of the news
    news/            articles linked to assets
    jobs/            long tasks, run by the worker
  alembic/versions/  database changes, in order
  tests/             one folder per module
frontend/src/
  lib/api.ts         the only place that calls the API
  layout/            page frame and menu
  features/          one folder per module
  routes.tsx         screens
  navigation.ts      menu entries
```

A module contains `models.py` (tables), `schemas.py` (API input and output), `service.py` (business rules) and `router.py` (addresses). Rules stay in `service.py`, so that the API, the worker and the trading agent share them.

## Security rules

- Passwords are hashed with Argon2id. Emails and full names are encrypted with AES-256-GCM.
- The master secret lives in the `app_keys` volume, apart from the database. In production, set `APP_SECRET` instead.
- The access token lasts 15 minutes and stays in memory. The refresh token is in a cookie that scripts cannot read, and works once.
- Five wrong passwords block sign-in for 15 minutes.
- Every address requires an account, except those listed as `PUBLIC` in `tests/users/test_access.py`. That test fails when a new address is left unprotected.
- A service calls `audit.record(...)` before it commits an important operation. Never record passwords, tokens, emails or full names.

## Add a module

1. Create `backend/app/modules/<name>/` with the four files.
2. Add its router to `registry.py` and its tables to `models.py`.
3. Create the migration: `docker compose exec backend alembic revision --autogenerate --rev-id 0007 -m "add name"`. Read the file, then apply it with `docker compose exec backend alembic upgrade head`.
4. Protect each address with `require(Permission.X)`. A new permission goes in `app/core/permissions.py` and in the migration.
5. Create `frontend/src/features/<name>/`, then add it to `routes.tsx` and `navigation.ts`.
6. Write its tests.

For a long calculation, add a job: write a function that receives a session and parameters, list it in `HANDLERS` in `app/worker.py`, and call `jobs.service.enqueue(...)`. Restart the worker after changing its code: `docker compose restart worker`.

Every change of cash is a line in `cash_movements`, and the balance is their sum. The database refuses to change or delete these lines and the transactions.

Amounts of money use `Decimal` in Python and `NUMERIC` or text in the database, never floating point. Statistical models may use floating point and are rounded when stored.
