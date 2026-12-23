"""Prepared answers, used when no model is connected. No database here."""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    # Words in English and French, without accents. Longer phrases count more.
    keywords: tuple[str, ...]
    text: str


TOPICS = (
    Topic(
        ("limit or market", "limit vs market", "market vs limit", "limit order", "market order",
         "order types", "type of order", "types of order", "ordre limite", "ordre au marche",
         "ordre", "limit"),
        "A **market order** trades now, at the best price available. You are sure to trade, but "
        "not of the exact price.\n\nA **limit order** trades only at your price or better. You "
        "are sure of the price, but the trade may never happen.\n\n- Choose Market when being in "
        "the trade matters more than a few cents.\n- Choose Limit when the price matters most, "
        "or when few orders wait in the book.",
    ),
    Topic(
        ("stop loss", "stop-loss", "take profit", "take-profit", "tp/sl", "tp", "sl", "stop",
         "protective"),
        "A **stop-loss** sells when the price falls to your level: it limits a loss. A "
        "**take-profit** sells when the price rises to your level: it secures a gain.\n\n"
        "Example: you buy at $100, with a stop at $95 and a target at $110. You risk 5 to win "
        "10, a ratio of 1 to 2.\n\nHere, you set both on an open position, from the Portfolio "
        "page. The price can jump over a stop, so the loss may be a little larger than planned.",
    ),
    Topic(
        ("cross vs isolated", "cross or isolated", "isolated margin", "cross margin", "isolated",
         "cross", "marge isolee", "marge croisee"),
        "**Isolated margin**: only the money given to one position can be lost. The rest of the "
        "account is safe.\n\n**Cross margin**: the whole account supports the position. It "
        "survives larger swings, but one bad trade can empty everything.\n\nBeginners who use "
        "leverage usually start with isolated margin. This simulator has no margin at all: you "
        "buy with the cash you have.",
    ),
    Topic(
        ("leverage", "liquidation", "liquidated", "margin", "futures", "levier", "marge"),
        "**Leverage** lets you control more than your own money. At 10 times, a move of 1% "
        "changes your capital by 10%, and a move of 10% against you takes all of it.\n\nWhen the "
        "margin no longer covers the loss, the platform closes the position: this is a "
        "**liquidation**.\n\nThis simulator has no leverage and no short selling, so you can "
        "never lose more than you invest.",
    ),
    Topic(
        ("position size", "how much should i buy", "how much to buy", "1% rule", "size", "sizing",
         "taille", "combien acheter"),
        "Start from the loss you accept, often 1% of your capital.\n\n**Quantity = money at risk "
        "/ (entry price - stop price)**\n\nWith $10,000, a risk of 1% is $100. If you buy at $50 "
        "with a stop at $45, you risk $5 per share, so you can buy 20 shares.",
    ),
    Topic(
        ("manage risk", "manage my risk", "risk management", "value at risk", "var", "drawdown",
         "diversification", "diversify", "risk", "risque", "diversifier"),
        "Three habits protect most beginners:\n\n- Risk a small part of your capital on each "
        "trade, about 1%.\n- Decide the stop-loss before you buy.\n- Own assets that react to "
        "different causes: ten technology shares are one single bet.\n\nThe Portfolio risk page "
        "shows your **Value at Risk**: the loss that you should "
        "exceed only on a few bad days.",
    ),
    Topic(
        ("candle", "candlestick", "candles", "wick", "chandelier", "bougie", "read a chart",
         "chart", "graphique"),
        "A **candle** sums up a period with four prices: open, high, low and close.\n\n- The body "
        "goes from the open to the close: green when the price rose, red when it fell.\n- The "
        "wicks reach the highest and lowest prices.\n\nA long upper wick means that buyers could "
        "not hold the higher price. One candle describes the past, it does not predict what "
        "comes next.",
    ),
    Topic(
        ("support and resistance", "support", "resistance", "breakout"),
        "A **support** is a price zone where buyers have often stopped a fall. A **resistance** "
        "is a zone where sellers have often stopped a rise.\n\nThey are zones, not exact lines. "
        "The more people watch a level, the more orders wait around it, and the faster the price "
        "moves when it breaks.",
    ),
    Topic(
        ("rsi", "overbought", "oversold", "surachat", "survente"),
        "The **RSI** compares recent gains with recent losses, from 0 to 100. Above 70 is called "
        "overbought, below 30 oversold.\n\nThe words describe a fast move, not a mistake of the "
        "market: in a strong rise, the RSI can stay above 70 for weeks. Never use it alone.",
    ),
    Topic(
        ("moving average", "macd", "golden cross", "trend", "moyenne mobile", "tendance"),
        "A **moving average** is the mean of the last closing prices. It smooths the noise, but "
        "always reacts late.\n\nA short average rising above a long one is often read as the "
        "start of a rise. The **MACD** follows the gap between two averages. Without a clear "
        "trend, both give many false signals. You can check this on the Strategy tests page.",
    ),
    Topic(
        ("order book", "spread", "slippage", "depth", "bid", "ask price", "carnet d'ordres"),
        "The **order book** lists the limit orders that wait: buyers (bids) in green, sellers "
        "(asks) in red. The gap between the best two prices is the **spread**.\n\nA large market "
        "order uses several levels, so its average price gets worse: this is **slippage**. On "
        "this platform the book is simulated from the replayed price.",
    ),
    Topic(
        ("streak", "points", "level", "reward", "prize", "card", "claim", "serie", "carte",
         "recompense", "niveau"),
        "Each video gives 20 points, each of its quizzes 30, and each course quiz 50. Streaks of "
        "3, 7, 14 and 30 days give a bonus.\n\nAt 1,000 points you reach **Master** and can claim "
        "$100 on your demo card. An administrator approves the claim. It is a promotional demo "
        "balance, not money.\n\nA **streak freeze** covers one missed day. You start with one, "
        "and earn another every 7 days.",
    ),
    Topic(
        ("bitcoin", "crypto", "blockchain", "stablecoin", "wallet", "token"),
        "A **blockchain** is a ledger kept by many computers at once. A coin such as bitcoin has "
        "its own chain, a token uses an existing one, and a **stablecoin** aims to stay at one "
        "dollar thanks to a reserve.\n\nWhoever has the private key controls the asset, so never "
        "share a recovery phrase. The simulator does not trade crypto assets, but the Crypto "
        "Basics lessons explain them.",
    ),
    Topic(
        ("prediction", "ai model", "trading agent", "overfitting", "artificial intelligence",
         "automated", "bot", "agent"),
        "The models of this platform give a **probability**, not a certainty, and show how they "
        "scored on days they had never seen.\n\nThe trading agent has its own portfolio, follows "
        "the limits you set, and writes the reason of each decision in a journal. When you judge "
        "any model, compare it with a very simple answer first.",
    ),
    Topic(
        ("bond", "bonds", "yield", "interest rate", "obligation", "taux"),
        "A **bond** is a loan with a calendar: it pays coupons, then gives the money back.\n\nWhen "
        "interest rates rise, new bonds pay more, so the price of existing ones falls. The longer "
        "the bond, the stronger the effect: this is its **duration**.",
    ),
)  # fmt: skip

LESSON_WORDS = (
    "this lesson", "the lesson", "this video", "lesson", "summarise", "summarize", "summary",
    "takeaway", "cette lecon", "lecon", "resume",
)  # fmt: skip
QUOTE_WORDS = ("price", "quote", "prix", "cours", "this asset")

FALLBACK = (
    "I have no prepared answer for this question. Without an AI key, I can explain:\n\n"
    "- **Orders**: limit, market, stop-loss and take-profit, cross and isolated margin\n"
    "- **Risk**: position size, diversification, Value at Risk\n"
    "- **Charts**: candles, support and resistance, RSI, moving averages\n"
    "- **Learning**: streaks, levels and the card prize\n\n"
    "Try one of these words, or open a lesson and ask me to summarise it."
)


def _normalise(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.lower())
    return "".join(letter for letter in plain if not unicodedata.combining(letter))


def _score(question: str, keywords: Sequence[str]) -> int:
    """Total length of the keywords found as whole words."""
    return sum(
        len(word) for word in keywords if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", question)
    )


def answer(
    question: str,
    lesson_title: str | None = None,
    takeaways: Sequence[str] = (),
    quote: str | None = None,
) -> str:
    text = _normalise(question)
    best = max(TOPICS, key=lambda topic: _score(text, topic.keywords))
    score = _score(text, best.keywords)
    if lesson_title and _score(text, LESSON_WORDS) >= max(score, 1):
        points = "\n".join(f"- {point}" for point in takeaways)
        return f"**{lesson_title}** comes down to this:\n\n{points}\n\nThe quiz is under the video."
    if quote and score == 0 and _score(text, QUOTE_WORDS):
        return f"{quote}\n\nI can explain what moves a price, but I cannot say where it goes next."
    return best.text if score else FALLBACK
