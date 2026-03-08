# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A data application that ingests real-estate data from a major czech marketplace (sreality.cz), conducts transformations and displays interactive real-time plotly dashboard.

## Data Flow

Data is ingested via a scrapy-based API scraped. Then the data is saved into a PostgreSQL database.

Our bronze table (sreality) holds raw data and implements SCD2 historization. Transformations and cleaning steps are applied between bronze and silver layer. Clean and normalized data is stored in silver tables.

Upon the silver tables, gold reporting data marts are computer. These data marts represent analytical usecases and are later used by the dashborad module to display interactive visualizations in a web application.

## Rationale and usecases

The point of this app is to get a high-level overview of the czech real-estate market. Display real-time data, compute best deals and act upon them quickly.


