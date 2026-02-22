## Implementing interactive dashboard layer

On top of our gold tables we will now build a reporting layer. The layer will be a plotly Dash interactive dashboard with visualizations.

Filtering options: listing type (Pronájem, Prodej, etc.), city, price, pricing type (absolute or price per m2)

All visualizations and tables should be filterable where possible

## Visualizations

- Map visualization with the location of listings, higlighting the price in colour, filtera
- Histogram of price distributions and disposition distributions (1+1, 1+KK and such)
- Median price comparison per city districts.
- City district metrics comparison (possibly barchart)
- Pie chart that compares various listing counts (could be counts per city, listing type, disposition, etc.)
- Company statistics comparisons (table g_company_stats).

Other additions that make sense are welcome as well. The dashboard will be for me to get a high-level overview of the real-estate market and to identify best deals. There should also be a way of reaching the url of the best deals.

Also include a stylized and filterable dataframe containing our key data.

The dashboard should be aesthetically pleasing, clear, usable. Include short captions under each part for better clarity.