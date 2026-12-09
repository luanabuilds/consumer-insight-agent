"""The insight taxonomy: what we look for in reviews.

Each theme is a list of trigger phrases (regex-friendly, lowercase). These are
generic DTC e-commerce defaults. Edit or extend them for a specific category,
or pass your own via a JSON file with `--taxonomy`.

Three lenses, borrowed from how media buyers actually brief creative:
  * PAIN_POINTS: what went wrong / what customers complain about
  * MOTIVATIONS: why they bought (the "job to be done")
  * OBJECTIONS: what almost stopped them, or what stops others
"""

PAIN_POINTS: dict[str, list[str]] = {
    "Price / value": ["expensive", "overpriced", "pricey", "not worth", "too much money", "cheaper", "price is high", "costly"],
    "Shipping & delivery": ["shipping", "delivery", "arrived late", "took forever", "delayed", "never arrived", "tracking", "slow to arrive"],
    "Quality & durability": ["broke", "broken", "fell apart", "ripped", "tore", "flimsy", "cheaply made", "poor quality", "stopped working", "worn out", "lumpy", "flattened", "lost its shape"],
    "Size & fit": ["too small", "too big", "too firm", "too soft", "too thick", "too thin", "sizing", "didn't fit", "doesn't fit", "runs small", "runs large"],
    "Customer service": ["customer service", "support", "no response", "never responded", "rude", "unhelpful", "ignored my email"],
    "Returns & refunds": ["return", "refund", "exchange", "restocking fee"],
    "Smell / materials": ["smell", "odor", "chemical", "off-gassing", "itchy", "synthetic"],
    "Expectations vs. ads": ["misleading", "not as pictured", "not as advertised", "looks different", "false advertising", "photos"],
    "Setup & ease of use": ["confusing", "hard to use", "instructions", "complicated", "difficult to"],
}

MOTIVATIONS: dict[str, list[str]] = {
    "Pain relief / health": ["neck pain", "back pain", "pain", "ache", "stiff", "chiropractor", "physical therapist", "doctor recommended", "migraine", "headache"],
    "Better sleep / performance": ["sleep better", "sleeping better", "slept", "wake up", "rested", "insomnia", "toss and turn", "deep sleep"],
    "Gifting": ["gift", "present", "birthday", "christmas", "for my mom", "for my dad", "for my husband", "for my wife", "anniversary"],
    "Upgrade / replacement": ["replace", "replacement", "upgrade", "old one", "tried everything", "tried so many", "finally found"],
    "Social proof": ["recommended", "friend told", "saw on", "tiktok", "instagram", "reviews", "influencer", "podcast"],
    "Self-care / treat": ["treat myself", "self care", "self-care", "luxury", "splurge", "deserve"],
    "Values (natural, sustainable)": ["natural", "organic", "sustainable", "eco", "non-toxic", "ethical", "small business"],
}

OBJECTIONS: dict[str, list[str]] = {
    "Price hesitation": ["hesitant", "price", "expensive", "worth it", "worth the money", "investment", "on sale", "discount"],
    "Skepticism / trust": ["skeptical", "sceptical", "doubt", "too good to be true", "gimmick", "scam", "didn't believe", "wasn't sure"],
    "Risk / commitment": ["trial", "risk", "return policy", "guarantee", "money back", "nights to try"],
    "Fit uncertainty": ["side sleeper", "back sleeper", "stomach sleeper", "which size", "which one", "not sure if"],
    "Adjustment period": ["took a few nights", "getting used", "adjust", "first few days", "first week", "break in"],
}

# Messaging territories: how each insight theme translates into an ad angle.
# key -> (territory name, core message, proof that makes it believable, suggested formats)
TERRITORY_PLAYBOOK: dict[str, tuple[str, str, str, str]] = {
    "Pain relief / health": ("Relief you can feel", "Lead with the problem the product solves, in the customer's own words.", "Before/after testimonials, expert or clinician endorsement", "UGC testimonial, problem/solution video"),
    "Better sleep / performance": ("Wake up different", "Sell the outcome (energy, mood, mornings), not the features.", "Customer quotes about mornings, sleep-tracker screenshots", "Morning-routine UGC, day-in-the-life"),
    "Gifting": ("The gift they'll actually use", "Position as a thoughtful, practical gift with an emotional payoff.", "Gift reaction content, gift-wrap/bundle offers", "Seasonal static, gift guide carousel"),
    "Upgrade / replacement": ("The last one you'll buy", "Speak to people who've tried everything; frame it as the end of the search.", "'I tried X, Y, Z' reviews, comparison charts", "Us-vs-them static, founder story"),
    "Social proof": ("Join the people who switched", "Lean on volume and specificity of reviews.", "Review count, star rating, press/influencer quotes", "Review compilation, 'TikTok made me buy it'"),
    "Self-care / treat": ("You deserve better", "Permission to invest in yourself.", "Aspirational lifestyle content, premium unboxing", "Aesthetic static, unboxing video"),
    "Values (natural, sustainable)": ("Good for you, good for the planet", "Make the values tangible: materials, sourcing, certifications.", "Certifications, material close-ups, sourcing story", "Ingredient/material breakdown, founder story"),
    "Price hesitation": ("Worth every penny", "Reframe price as cost-per-use or versus the cost of the problem.", "Cost-per-night math, durability claims, guarantee", "Objection-handling static, FAQ carousel"),
    "Skepticism / trust": ("Don't take our word for it", "Let skeptics-turned-believers do the talking.", "'I was skeptical but...' reviews, third-party ratings", "Skeptic testimonial, review screenshot ads"),
    "Risk / commitment": ("Try it risk-free", "Remove the risk. Make the trial/guarantee the hero.", "Trial length, return stats, guarantee terms", "Offer-led static, guarantee badge"),
    "Fit uncertainty": ("Made for how you sleep", "Help people self-select the right option.", "Quiz, size guide, persona-specific testimonials", "Quiz funnel, 'which one is for you' carousel"),
    "Adjustment period": ("Give it a week", "Set expectations up front to prevent early returns.", "'Night 1 vs night 7' testimonials", "Expectation-setting video, post-purchase email"),
}
