# Retailer integration access gates

Goal: store-specific clearance at 80–99% off, with penny finds as a bonus.
No paid subscriptions or automated live scans are authorized by this document.

## Best Buy
- Official documentation: https://bestbuyapis.github.io/api-documentation/#buying-options-api
- Terms: https://developers.bestbuy.com/legal
- Buying Options supports open-box offers, not guaranteed store-specific clearance.
- Terms restrict temporary caching to 72 hours solely for display performance.
- Preserve attribution and links; do not add provider content to permanent price history.
- Status: blocked pending credentials and confirmation of permitted use.
- Do not initiate requests or enable recurring collection at this stage.

## Walmart / Waltrack
- Marketplace history is not local clearance.
- Existing client is read-only, opt-in, local credentials only.
- Status: pending API key and actual response validation; mocked tests do not establish connectivity.

## Home Depot / Lowe's
- Home Depot live access permission remains unverified.
- Lowe's official partner credentials and eligibility remain unresolved.
- Imported store observations are not proof of live retailer connectivity.

## Acceptance gates
1. Confirm intended access, usage and retention are permitted.
2. Validate exact response schema with a permitted sample.
3. Preserve retailer, store, product, timestamp and source attribution.
4. Never infer local prices from marketplace or neighboring-store offers.
5. Keep credentials out of public Pages assets.
6. Verify cost and limits before enabling recurring calls.
7. Demonstrate real store-specific clearance results before claiming live coverage.
