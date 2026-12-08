BUSINESS RULES AND JOIN NOTES (GOLD star schema)

TABLES
- FACT_SALES: transactional sales measures plus surrogate keys to the dimensions. This is the detail table.
- DAILY_SALES_SUMMARY: Dynamic Table, one row per date and store. It holds total orders, total units sold, gross sales, total discounts, net sales and average order value. Use it for daily or store-level totals and trends. It refreshes on a target lag, so it can trail FACT_SALES slightly.
- DIM_DATE: pre-populated date dimension. Use it for calendar attributes such as week, month and day of week.
- DIM_PRODUCT: SCD Type 1. One row per product, history is overwritten, so it always shows current product attributes.
- DIM_STORE: static dimension. One row per store.
- DIM_CUSTOMER: SCD Type 2. One customer can have several rows (versions), each with an effective date range.

JOINS
- FACT_SALES joins to DIM_DATE, DIM_PRODUCT, DIM_STORE and DIM_CUSTOMER on the surrogate key columns shown in the schema above.
- DAILY_SALES_SUMMARY joins to DIM_DATE and DIM_STORE on its date and store columns.
- FACT_SALES carries the DIM_CUSTOMER surrogate key of the version that was valid at sale time, so join on that key directly. Do not filter DIM_CUSTOMER to the current row when analysing historical sales.
- To count customers, count distinct on the customer business (natural) key, not the surrogate key, because one customer can have several versions.
- Some dimension rows may be inferred members (placeholders created for late-arriving records). Their descriptive attributes can be unknown or default values.

AVOID DOUBLE COUNTING
- Never add or join DAILY_SALES_SUMMARY and FACT_SALES in the same query. Pick one: the summary for totals by date and store, FACT_SALES for anything needing product, customer or line-level detail.
- Average order value is already in DAILY_SALES_SUMMARY. Do not average it across rows to get an overall figure. Compute it from total net sales and total orders instead.

DATES
- Never use today's date. Relative periods ("last week", "last month", "recently") are relative to the latest sale date in the data: MAX(FULL_DATE) from DIM_DATE joined to FACT_SALES. If a requested year or period has no data, say so.