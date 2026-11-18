# Data Sources Note

This project monitors a travel competitor's offers, hotel rates and campaigns. This note explains where our data comes from and why.

## 1. All competitor data is fictional

The competitor in this project is **SkyNest Holidays**. It is a made-up company. Its hotels, prices, offers and campaigns (for example "Seaside Resort Goa" or "Goa Year-End Escape") were invented by the team. None of them describe a real business, and none of the numbers are real market data. Any resemblance to a real company is a coincidence.

## 2. We used a controlled mock site

Instead of a live website, we built a small mock site that we run ourselves on `localhost`. It has three pages (offers, hotels and campaigns) in two versions: `v1` is the earlier state and `v2` is a later state.

This gives us two things a live site cannot:

- **Repeatable results.** The pages only change when we change them, so the same test gives the same answer every time. That makes it possible to check that the agent is correct.
- **Planted changes.** Between `v1` and `v2` we deliberately change a price, add a hotel, drop an offer or hide a price. We know the right answer in advance, so we can check whether the agent finds each change and handles unclear data (low confidence, "needs review") properly.

The agent is also only allowed to visit pages on the approved list (`localhost`). Anything else is stopped with a `policy_restriction`.

## 3. We did not scrape real travel sites

We chose not to collect data from real travel websites, for these reasons:

- **Terms of service.** Most travel sites forbid automated collection of their content in their terms of service. Ignoring those terms is not acceptable for a project that is about governed, responsible automation.
- **Bot protection.** Real sites use bot detection and blocking. Fighting it would be unreliable and is not the goal of this project.
- **Unstable results.** Real prices change all the time, so we could never tell whether a difference came from the agent or from the site.

The mock site lets us show the full workflow (browse, extract, compare, report) safely, legally and in a way anyone on the team can repeat.
