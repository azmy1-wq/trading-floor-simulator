"""Tone of an English financial text, from a list of words.

A simple and transparent method: the words found explain the result. It misses
irony, context and any word that is not in the list.
"""

import re

from app.modules.sentiment.schemas import Label, Tone, ToneWord

POSITIVE = frozenset(
    """
    advance advances advanced beat beats beating benefit benefits boom booming boost boosts
    boosted breakthrough bullish climb climbs climbed climbing exceed exceeds exceeded expand
    expands expanding expansion gain gains gained gaining growth grow grows growing
    improve improves improved improvement jump jumps jumped jumping optimism optimistic outperform
    outperforms outperformed outperforming overweight profit profits profitable raises
    rallies rally rallied rallying rebound rebounds rebounded record recover recovers
    recovered recovery rise rises risen rising robust rose soar soars soared soaring strength
    strengthen strengthens strong stronger strongest succeed success successful surge surges
    surged surging surpass surpasses surpassed top tops topped undervalued upbeat
    upgrade upgrades upgraded upside win wins winning won
    """.split()
)
NEGATIVE = frozenset(
    """
    bankrupt bankruptcy bearish bubble collapse collapses collapsed concern concerns crash
    crashes crashed crisis cut cuts cutting decline declines declined declining default
    defaults deficit disappoint disappoints disappointed disappointing disappointment downgrade
    downgrades downgraded downside downturn drop drops dropped dropping fail fails failed
    failure fall falls fallen falling fear fears fell fine fined fraud halt halts halted
    investigation investigations lawsuit lawsuits layoff layoffs lose loses losing loss losses
    lost miss misses missed overvalued penalty plunge plunges plunged plunging probe recall
    recalls recession risk risks risky scandal selloff shortage shortages sink sinks sinking
    slide slides sliding slowdown slump slumps slumped struggle struggles struggling sue sued
    sues tumble tumbles tumbled tumbling underperform underperforms underperformed underweight
    uncertainty warn warns warned warning warnings weak weaker weakest weakness worries worry
    worst
    """.split()
)
NEGATIONS = frozenset(["no", "not", "never", "without", "cannot"])
# Words after a negation that it still reverses.
REACH = 3
THRESHOLD = 0.2
LISTING = " ".join([*sorted(POSITIVE), "|", *sorted(NEGATIVE)])


def read_tone(text: str) -> Tone:
    plain = text.lower().replace("’", "'").replace("sell-off", "selloff")
    found: list[ToneWord] = []
    # A negation stops at the end of its part of the sentence.
    for part in re.split(r"[.,;:!?]", plain):
        tokens = re.findall(r"[a-z]+(?:'t)?", part)
        for position, token in enumerate(tokens):
            if token not in POSITIVE and token not in NEGATIVE:
                continue
            before = tokens[max(0, position - REACH) : position]
            negation = next(
                (word for word in before if word in NEGATIONS or word.endswith("n't")), None
            )
            good = (token in POSITIVE) != (negation is not None)
            name = f"{negation} … {token}" if negation else token
            found.append(ToneWord(text=name, sign=1 if good else -1))
    score = sum(word.sign for word in found) / len(found) if found else 0.0
    label: Label = "neutral"
    if score > THRESHOLD:
        label = "positive"
    elif score < -THRESHOLD:
        label = "negative"
    return Tone(label=label, score=score, words=found)
