# Features and fixes to implement

## Dockerization and orchestration
We need to add our dashboard module as a docker service so that its initialized with the db and pgadmin. Also we need to create some orchestration to connect our pipeline steps. The dashboard should now include a button that will trigger pipeline rerun (including the scraping ingest).

## Records Historization
We will implement the SCD2 technique with start_date and end_date columns to track changes in listings. The idea is that the ingest will be run periodically, each time assessing the difference between our data and the new ingest. Records no longer present will receive end_date the date of the ingest (approximation since our api does not provide this information). Newly ingested record will have a start_date (date of ingest) and end_date will be null until it get’s overwritten.

This historization will be implemented in the bronze table with raw data (sreality table). The bronze data will further continue with transformations into the silver layer. Historization will be kept in the silver layer.

## Gold layer and reporting upgrade
Since our silver layer tables are now separated into sale and rental, we need to update our reporting tables to reflect that. For now we will only focus on sales listings, not rental.

## Code base organization changes
This code base is a little messy and could use with some refactoring/cleaning so as to follow best software development practices. Be careful with the reorganization and ensure that everything does not break in the process.