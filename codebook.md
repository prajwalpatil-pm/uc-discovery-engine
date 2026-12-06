# Codebook v0 (DRAFT by Claude, to be reviewed and edited by you)

Every field allows `unclear` = the text does not say. Never guess.
Fields map to the metric: share of customers who book again within 90 days.

| Field | Question | Allowed values |
|---|---|---|
| service_category | What service is discussed? | cleaning, plumbing, electrician, ac_appliance, salon_beauty, painting_carpentry, pest_control, multiple, other, unclear |
| city | Which city? | bengaluru, delhi_ncr, mumbai, hyderabad, chennai, pune, other_india, unclear |
| household_type | Who lives there? | family, single_or_bachelor, renter, owner, unclear |
| discovery_channel | How did they first find the service? | app_store_or_ad, friend_or_family, search, society_group, social_media, unclear |
| rebook_outcome | Did they book the service provider/platform again? | rebooked, did_not_rebook, undecided, unclear |
| repeat_trigger | What made them need a service again? | recurring_need, problem_came_back, reminder_or_offer, new_need, unclear |
| barrier | What stopped or would stop a rebooking? | price, quality, no_show_or_delay, trust_or_safety, provider_changes, app_hassle, support_or_refund, took_offline, none, unclear |
| off_app_alternative | What do they use outside the app? | local_pro, neighbour_or_family, other_platform, whatsapp_or_society_group, diy, none, unclear |
| unmet_need | What is missing, in at most 8 words? | free text, or unclear |
| evidence_quote | Exact words from the post that prove the labels | copied word for word, max 25 words |

Design notes
- `took_offline` and `local_pro` capture customers moving off the platform to the same provider, the key leakage risk for repeat bookings.
- `rebook_outcome` is the only field that maps directly to the target metric; the rest explain it.
