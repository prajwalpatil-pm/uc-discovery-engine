# Sources (Urban Company only, public data, no crawlers)

| Source | How it is obtained | Status | Rows |
|---|---|---|---|
| App Store reviews, Urban Company: Home Services (iOS id 1032480595, India) | Apple's public customer-reviews RSS feed, saved JSON | In use | 494 |
| Play Store reviews, `com.urbanclap.urbanclap` (India, English) | `google-play-scraper` reads the public review list | In use | 415 |
| Reddit posts and comments that name Urban Company / Urbanclap | Saved PullPush archive files, whole-word brand match | In use | 1,293 |
| Urban Company shareholder letters, earnings-call transcripts | Public PDFs converted to text (`src/`) | To add (company voice, not customer voice) | - |
| YouTube comments on home-service videos | Official YouTube Data API, needs a free key | Optional | - |
| Trustpilot, MouthShut, complaint forums | Person copies posts by hand into `inbox/*.csv` (column `text`). No automated collection: their rules forbid it. | Optional, check each site's terms | - |

Not used: logged-in Urban Company pages or app, any crawler, other companies' apps.
