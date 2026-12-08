# Deal Radar — personal clearance monitor

## Scope
Home Depot first, then independently validated retailer adapters. Support all available departments, not just tools or selected brands. Initial department taxonomy: appliances, bath, building materials, electrical, flooring, furniture, hardware, heating and cooling, kitchen, lawn and garden, lighting, outdoor living, paint, plumbing, seasonal, storage, and tools. These are desired categories, not verified retailer identifiers.

## Acceptance gates
1. Establish baseline offline tests without network access.
2. Validate retailer permission and authorized data access before live collection.
3. Resolve category identifiers from an authorized catalog; do not guess identifiers. Make category-only operation independent of brand configuration while preserving existing brand mode.
4. Test category coverage, rotation, missing prices, store identity, stale observations, and incomplete scans using synthetic fixtures. Preserve rate limits, refusal handling, and request budgets.
5. Export minimal timestamped normalized records with store, retailer, product, category, price, observed inventory (nullable), provenance and coverage status. Do not publish credentials, personal settings, raw responses or private price history.
6. Distinguish confirmed observed prices from penny candidates; missing prices never imply a penny price.
7. Build installable iPhone-friendly static interface with local preferences, optional brand filters, category filters and price/discount thresholds. No paid services or dedicated server by default. Public GitHub Pages must not expose private data.

## Current state
Upstream code and MIT license preserved. Existing category-walk support inspected but not yet modified or tested. Live scans and scheduled jobs remain disabled until authorized access is verified. No claim of complete store coverage or actual deals.
