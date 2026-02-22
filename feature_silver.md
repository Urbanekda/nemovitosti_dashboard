## Implementing data processing pipeline

First we will start with cleaning and transformations. Think of it a silver layer in terms of medallion architecture. In the file sample.csv you will find the structure of our raw data.

Create a new feature branch and once we are finished with the changes we will merge the branches together.

In our silver table we will need to extract:
- size of the apartment/house (in m2) from the "name" column + the disposition (1+kk, etc.)
- Break up the "locality" column into 3 more cols capturing more details. We are mainly focusing on Prague
  - We will add additional columns "city", "district" and "street" (example: city="Prague", district="Prague 3", street="Lucemburská") all this information shall be extracted from the locality column
- create column "listing_type" which will capture the type of the listing ("Pronájem" or "Prodej") - this information can be extracted from the string in the "name" column
- create sreality_url column with the constructed url of the listing
  - format: https://www.sreality.cz/detail/{listing_type}/{listing_disposition}/{seo_locality}/{hash_id}
  - example: https://www.sreality.cz/detail/pronajem/byt/4+1/praha-nove-mesto-senovazne-namesti/2063827788

In the final form, the silver table will contain the following cols:
 - hash_id
 - city
 - district
 - street
 - disposition
 - size
 - listing_type
 - listing_url
 - price
 - price_unit
 - gps_lat
 - gps_lon
 - company_name
 - date_added

Also we should perform other common transformations that usually take place during the transition from bronze to silver layer such as null handling (count and keep), deduplication, primary key uniqueness check and others.
Use the pandas library for data manipulation. The new table shall be saved as s_listings. New scraped listings will be appended to the table. The data transformation logic should be separate from the scraping logic. Query our current postgres database, the raw data table name is "sreality"