## Gold layer implementation

Now your goal will be to create aggregate tables for our gold layer and their transformations from silver to gold.

Aggregations:
 - Median sale prices for different city districts - absolute price (only listing_type="Prodej")
 - Proportion of listing types (Prodej/Pronájem/etc.)
 - Number and size of listings per city districts
 - Average number of listings per city districts
 - Average size of listed properties per city districts
 - Median prices for different city districts - price per squared meter
 - Number of listings per company 
 - Distribution of frequency of dispositions per districts
 - preparation for a map-based visualization
 - Ordered "best-deals" listings

Other types of aggregations you feel would be useful you can add as well. Our next step will be to create a reporting dashboard layer of top of these gold tables so design them with this in mind.

Gold load should use the same processing logic as our silver load. Also create a feature branch which we will merge later.