"""Single source of truth for the codebook. `python schema.py` regenerates codebook.md."""
UNCLEAR = "unclear"
# field -> (question, allowed values). Every field allows "unclear".
FIELDS = {
    "relevant": ("Is this a first-hand account of the writer using, buying or trying to book Urban Company services or products? Answer yes for praise, complaints, app bugs, availability, support and product issues. Answer no only for ads and deals, generic discussion, advice about other topics, or posts that are not about the writer's own experience.", ["yes", "no"]),
    "reviewer_type": ("Who is writing?", ["first_time", "repeat", "long_term", "ex_customer", "provider", "non_customer", UNCLEAR]),
    "trigger_event": ("Was the post prompted by a specific incident or routine use?", ["incident", "routine", UNCLEAR]),
    "service_category": ("Which service?", ["cleaning", "plumbing", "electrician", "ac_appliance", "salon_beauty", "painting_carpentry", "pest_control", "multiple", "other", UNCLEAR]),
    "city": ("Which city? (descriptive only)", ["bengaluru", "delhi_ncr", "mumbai", "hyderabad", "chennai", "pune", "other_india", UNCLEAR]),
    "household": ("Household type", ["family", "single", UNCLEAR]),
    "tenure": ("Housing tenure", ["renter", "owner", UNCLEAR]),
    "discovery_channel": ("How did they first find Urban Company? (descriptive only)", ["app_store_or_ad", "friend_or_family", "search", "society_group", "social_media", UNCLEAR]),
    "rebook_platform": ("Did they book (or say they will book) on Urban Company again?", ["yes", "no", "intends", UNCLEAR]),
    "rebook_same_pro_offline": ("Did they hire the same professional again outside the app?", ["yes", "no", UNCLEAR]),
    "rebook_evidence": ("How explicit is the rebooking evidence?", ["explicit", "implied", "none"]),
    "barrier_primary": ("Main barrier to rebooking (a second barrier is allowed in the model output)", ["price", "quality", "no_show_or_delay", "trust_or_safety", "provider_changes", "app_hassle", "support_or_refund", "took_offline", "none", UNCLEAR]),
    "off_app_alternative": ("What do they use outside the app?", ["local_pro", "neighbour_or_family", "other_platform", "whatsapp_or_society_group", "diy", "none", UNCLEAR]),
    "repeat_trigger": ("What makes them need a service again? (different_service = not the same service as last booking)", ["recurring_need", "problem_came_back", "reminder_or_offer", "different_service", UNCLEAR]),
}
FREE = {"unmet_need": "Missing capability in at most 8 words, or unclear",
        "evidence_quote": "Exact words from the text proving the labels, at most 25 words",
        "confidence": "high, med or low"}
HOLDOUT_FIELDS_SKIP = {"city", "discovery_channel"}  # descriptive only: no kappa reported

if __name__ == "__main__":
    lines = ["# Codebook v1 (generated from schema.py; edit schema.py, not this file)", "",
             "| Field | Question | Allowed values |", "|---|---|---|"]
    lines += [f"| {k} | {q} | {', '.join(v)} |" for k, (q, v) in FIELDS.items()]
    lines += [f"| {k} | {q} | free text |" for k, q in FREE.items()]
    lines += ["", "`barriers` in model output is a list of up to 2 values; the first is the primary barrier.",
              "If `relevant` = no, every other field must be `unclear`."]
    open("codebook.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("codebook.md written")
