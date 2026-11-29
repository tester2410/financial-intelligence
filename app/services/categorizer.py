"""Keyword rules that assign a spending category before any model is involved.

First matching rule wins. Matching looks at the merchant and the description
together so a card descriptor like "NETFLIX.COM" still categorizes when the
merchant field is a generic processor name.
"""

from dataclasses import dataclass

CATEGORIES = (
    "income",
    "housing",
    "groceries",
    "dining",
    "transport",
    "utilities",
    "shopping",
    "subscriptions",
    "healthcare",
    "transfer",
    "other",
)


@dataclass(frozen=True)
class CategoryMatch:
    category: str
    source: str


@dataclass(frozen=True)
class Rule:
    needle: str
    category: str


RULES: tuple[Rule, ...] = (
    Rule("payroll", "income"),
    Rule("salary", "income"),
    Rule("direct dep", "income"),
    Rule("rent", "housing"),
    Rule("landlord", "housing"),
    Rule("whole foods", "groceries"),
    Rule("kroger", "groceries"),
    Rule("trader joe", "groceries"),
    Rule("starbucks", "dining"),
    Rule("chipotle", "dining"),
    Rule("doordash", "dining"),
    Rule("uber", "transport"),
    Rule("lyft", "transport"),
    Rule("shell", "transport"),
    Rule("exxon", "transport"),
    Rule("con ed", "utilities"),
    Rule("coned", "utilities"),
    Rule("national grid", "utilities"),
    Rule("netflix", "subscriptions"),
    Rule("spotify", "subscriptions"),
    Rule("hulu", "subscriptions"),
    Rule("amazon", "shopping"),
    Rule("target", "shopping"),
    Rule("walmart", "shopping"),
    Rule("cvs", "healthcare"),
    Rule("walgreens", "healthcare"),
    Rule("pharmacy", "healthcare"),
    Rule("venmo", "transfer"),
    Rule("zelle", "transfer"),
)


def categorize(merchant: str, description: str = "") -> CategoryMatch:
    text = f"{merchant} {description}".casefold()
    for rule in RULES:
        if rule.needle in text:
            return CategoryMatch(category=rule.category, source="rule")
    return CategoryMatch(category="other", source="fallback")
