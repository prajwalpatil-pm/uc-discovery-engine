# Codebook v1 (generated from schema.py; edit schema.py, not this file)

| Field | Question | Allowed values |
|---|---|---|
| relevant | Is this a first-hand account of the writer using, buying or trying to book Urban Company services or products? Answer yes for praise, complaints, app bugs, availability, support and product issues. Answer no only for ads and deals, generic discussion, advice about other topics, or posts that are not about the writer's own experience. | yes, no |
| reviewer_type | Who is writing? | first_time, repeat, long_term, ex_customer, provider, non_customer, unclear |
| trigger_event | Was the post prompted by a specific incident or routine use? | incident, routine, unclear |
| service_category | Which service? | cleaning, plumbing, electrician, ac_appliance, salon_beauty, painting_carpentry, pest_control, multiple, other, unclear |
| city | Which city? (descriptive only) | bengaluru, delhi_ncr, mumbai, hyderabad, chennai, pune, other_india, unclear |
| household | Household type | family, single, unclear |
| tenure | Housing tenure | renter, owner, unclear |
| discovery_channel | How did they first find Urban Company? (descriptive only) | app_store_or_ad, friend_or_family, search, society_group, social_media, unclear |
| rebook_platform | Did they book (or say they will book) on Urban Company again? | yes, no, intends, unclear |
| rebook_same_pro_offline | Did they hire the same professional again outside the app? | yes, no, unclear |
| rebook_evidence | How explicit is the rebooking evidence? | explicit, implied, none |
| barrier_primary | Main barrier to rebooking (a second barrier is allowed in the model output) | price, quality, no_show_or_delay, trust_or_safety, provider_changes, app_hassle, support_or_refund, took_offline, none, unclear |
| off_app_alternative | What do they use outside the app? | local_pro, neighbour_or_family, other_platform, whatsapp_or_society_group, diy, none, unclear |
| repeat_trigger | What makes them need a service again? (different_service = not the same service as last booking) | recurring_need, problem_came_back, reminder_or_offer, different_service, unclear |
| unmet_need | Missing capability in at most 8 words, or unclear | free text |
| evidence_quote | Exact words from the text proving the labels, at most 25 words | free text |
| confidence | high, med or low | free text |

`barriers` in model output is a list of up to 2 values; the first is the primary barrier.
If `relevant` = no, every other field must be `unclear`.
