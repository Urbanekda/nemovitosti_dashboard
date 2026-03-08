"""
Sreality Market Dashboard — Plotly Dash interactive reporting layer.

Reads from the gold PostgreSQL tables and renders an interactive dashboard
with maps, histograms, bar charts, pie charts, and sortable/filterable tables.

Run from project root:
    python -m sreality.dashboard
"""

import logging
import subprocess
import sys

import dash
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Input, Output, State, callback, dash_table, dcc, html
from sreality.helpers.helpers import get_connection

logger = logging.getLogger(__name__)


def load_table(conn, table_name: str) -> pd.DataFrame:
    """Load the most recent snapshot of a gold table."""
    query = f"""
        SELECT * FROM {table_name}
        WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM {table_name})
    """
    return pd.read_sql(query, conn)


# --------------------------------------------------------------------------- #
# Data loading at startup
# --------------------------------------------------------------------------- #

def load_all_data():
    conn = get_connection()
    try:
        data = {
            "map":          load_table(conn, "g_map_data"),
            "best":         load_table(conn, "g_best_deals"),
            "type_prop":    load_table(conn, "g_listing_type_proportions"),
            "disp":         load_table(conn, "g_disposition_distribution"),
            "dist_price":   load_table(conn, "g_district_price_per_sqm"),
            "dist_stats":   load_table(conn, "g_district_stats"),
            "company":      load_table(conn, "g_company_stats"),
        }
    finally:
        conn.close()
    return data


DATA = load_all_data()

df_map        = DATA["map"]
df_best       = DATA["best"]
df_type_prop  = DATA["type_prop"]
df_disp       = DATA["disp"]
df_dist_price = DATA["dist_price"]
df_dist_stats = DATA["dist_stats"]
df_company    = DATA["company"]

# Snapshot date for header
_snap_date = df_map["snapshot_date"].max() if not df_map.empty else "N/A"

# Derived filter options
ALL_TYPES = sorted(df_map["listing_type"].dropna().unique().tolist())
ALL_CITIES = sorted(df_map["city"].dropna().unique().tolist())

PRICE_MIN = float(df_map["price"].min()) if not df_map.empty else 0
PRICE_MAX = float(df_map["price"].max()) if not df_map.empty else 10_000_000

# --------------------------------------------------------------------------- #
# Plotly template & colour palette
# --------------------------------------------------------------------------- #

TEMPLATE  = "plotly_dark"
PALETTE   = px.colors.qualitative.Plotly

# --------------------------------------------------------------------------- #
# Layout helpers
# --------------------------------------------------------------------------- #

def section_card(title: str, caption: str, *children):
    """Wrap content in a dark card with a title and explanatory caption."""
    return dbc.Card(
        dbc.CardBody([
            html.H5(title, className="card-title fw-semibold mb-2"),
            *children,
            html.P(caption, className="text-muted small mt-2 mb-0"),
        ]),
        className="mb-4 bg-dark border-secondary",
    )


def _empty_fig(msg="No data"):
    fig = go.Figure()
    fig.update_layout(
        template=TEMPLATE,
        paper_bgcolor="rgba(0,0,0,0)",
        annotations=[{"text": msg, "showarrow": False, "font": {"size": 16}}],
    )
    return fig


# --------------------------------------------------------------------------- #
# App initialisation
# --------------------------------------------------------------------------- #

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.SLATE, dbc.icons.BOOTSTRAP],
    title="Sreality Dashboard",
)

# --------------------------------------------------------------------------- #
# Layout
# --------------------------------------------------------------------------- #

app.layout = dbc.Container(
    fluid=True,
    className="px-4 py-3",
    children=[

        # ── Header ──────────────────────────────────────────────────────────
        dbc.Row(
            [
                dbc.Col(
                    html.Div([
                        html.H2(
                            [html.I(className="bi bi-house-door-fill me-2"),
                             "Sreality Market Dashboard"],
                            className="mb-0 fw-bold",
                        ),
                        html.Small(
                            f"Data snapshot: {_snap_date}",
                            className="text-muted",
                        ),
                    ]),
                    width=8,
                ),
                dbc.Col(
                    html.Div([
                        dbc.Button(
                            [html.I(className="bi bi-arrow-repeat me-2"), "Run Pipeline"],
                            id="btn-run-pipeline",
                            color="primary",
                            className="mb-1",
                        ),
                        html.Div(id="pipeline-status-text", className="text-muted small"),
                    ], className="text-end"),
                    width=4,
                ),
            ],
            className="mb-4 mt-2",
        ),

        # ── Global Filters ───────────────────────────────────────────────────
        dbc.Card(
            dbc.CardBody(
                dbc.Row([
                    dbc.Col([
                        html.Label("Listing type", className="form-label fw-semibold"),
                        dcc.Checklist(
                            id="filter-type",
                            options=[{"label": f"  {t}", "value": t} for t in ALL_TYPES],
                            value=ALL_TYPES,
                            inline=True,
                            inputStyle={"marginRight": "4px"},
                            labelStyle={"marginRight": "16px", "cursor": "pointer"},
                        ),
                    ], md=3),
                    dbc.Col([
                        html.Label("City", className="form-label fw-semibold"),
                        dcc.Dropdown(
                            id="filter-city",
                            options=[{"label": c, "value": c} for c in ALL_CITIES],
                            placeholder="All cities",
                            multi=True,
                            clearable=True,
                        ),
                    ], md=3),
                    dbc.Col([
                        html.Label("Price range (CZK)", className="form-label fw-semibold"),
                        dcc.RangeSlider(
                            id="filter-price",
                            min=PRICE_MIN,
                            max=PRICE_MAX,
                            value=[PRICE_MIN, PRICE_MAX],
                            marks=None,
                            tooltip={"placement": "bottom", "always_visible": True},
                            step=(PRICE_MAX - PRICE_MIN) / 100,
                        ),
                    ], md=4),
                    dbc.Col([
                        html.Label("Price display", className="form-label fw-semibold"),
                        dbc.RadioItems(
                            id="filter-price-type",
                            options=[
                                {"label": "Absolute", "value": "abs"},
                                {"label": "Per m²",  "value": "sqm"},
                            ],
                            value="abs",
                            inline=True,
                        ),
                    ], md=2),
                ]),
            ),
            className="mb-4 bg-dark border-secondary",
        ),

        # ── Map ──────────────────────────────────────────────────────────────
        section_card(
            "Listing Map",
            "Each point is a listing. Colour indicates price. Hover for details; "
            "click the link in the tooltip to open the full listing on sreality.cz.",
            dcc.Graph(id="chart-map", style={"height": "520px"}),
        ),

        # ── Price histogram + Disposition distribution ─────────────────────
        dbc.Row([
            dbc.Col(
                section_card(
                    "Price Distribution",
                    "Distribution of listing prices across the selected filters. "
                    "Toggle 'Per m²' above to compare size-normalised prices.",
                    dcc.Graph(id="chart-price-hist", style={"height": "380px"}),
                ),
                md=6,
            ),
            dbc.Col(
                section_card(
                    "Disposition Distribution",
                    "Number of listings per room layout (1+1, 2+kk, …). "
                    "Reveals which flat types dominate the market.",
                    dcc.Graph(id="chart-disp", style={"height": "380px"}),
                ),
                md=6,
            ),
        ]),

        # ── Median price per district ──────────────────────────────────────
        section_card(
            "Median Price per m² by District",
            "Median price per square metre grouped by city district. "
            "Use the listing-type filter to compare sale vs. rental markets.",
            dcc.Graph(id="chart-dist-price", style={"height": "420px"}),
        ),

        # ── District stats ────────────────────────────────────────────────
        section_card(
            "District Listing & Size Metrics",
            "Total number of listings and average flat size (m²) per district. "
            "Helps identify high-supply areas and typical flat sizes.",
            dcc.Graph(id="chart-dist-stats", style={"height": "420px"}),
        ),

        # ── Pie charts ────────────────────────────────────────────────────
        dbc.Row([
            dbc.Col(
                section_card(
                    "Listing Type Breakdown",
                    "Share of Prodej / Pronájem / Aukce in the current selection.",
                    dcc.Graph(id="chart-pie-type", style={"height": "360px"}),
                ),
                md=6,
            ),
            dbc.Col(
                section_card(
                    "Disposition Mix",
                    "Proportion of each room layout across the filtered listings.",
                    dcc.Graph(id="chart-pie-disp", style={"height": "360px"}),
                ),
                md=6,
            ),
        ]),

        # ── Company stats ─────────────────────────────────────────────────
        section_card(
            "Real-Estate Company Statistics",
            "Number of active listings per agency. Click column headers to sort.",
            dash_table.DataTable(
                id="table-company",
                columns=[
                    {"name": "Agency",          "id": "company_name"},
                    {"name": "Total",           "id": "total_listings",  "type": "numeric"},
                    {"name": "For sale",        "id": "sale_count",      "type": "numeric"},
                    {"name": "For rent",        "id": "rental_count",    "type": "numeric"},
                    {"name": "Auction",         "id": "auction_count",   "type": "numeric"},
                ],
                sort_action="native",
                page_size=20,
                style_table={"overflowX": "auto"},
                style_header={
                    "backgroundColor": "#2b3035",
                    "color": "#dee2e6",
                    "fontWeight": "bold",
                    "borderBottom": "1px solid #495057",
                },
                style_data={
                    "backgroundColor": "#1e2329",
                    "color": "#dee2e6",
                    "borderBottom": "1px solid #2b3035",
                },
                style_data_conditional=[
                    {"if": {"row_index": "odd"}, "backgroundColor": "#232a30"},
                ],
            ),
        ),

        # ── Best deals ────────────────────────────────────────────────────
        section_card(
            "Best Deals",
            "Sale listings ranked by deal score — the percentage below the district "
            "median price/m². Positive score = below median = better deal. "
            "Click a link to view the listing on sreality.cz.",
            dash_table.DataTable(
                id="table-best",
                columns=[
                    {"name": "Rank",            "id": "rank_in_district",               "type": "numeric"},
                    {"name": "City",            "id": "city"},
                    {"name": "District",        "id": "district"},
                    {"name": "Type",            "id": "disposition"},
                    {"name": "Size m²",         "id": "size_m2",                        "type": "numeric"},
                    {"name": "Price CZK",       "id": "price",                          "type": "numeric"},
                    {"name": "Price/m²",        "id": "price_per_sqm",                  "type": "numeric"},
                    {"name": "Dist. median/m²", "id": "district_median_price_per_sqm",  "type": "numeric"},
                    {"name": "Deal score %",    "id": "deal_score",                     "type": "numeric"},
                    {"name": "Link",            "id": "listing_url",                    "presentation": "markdown"},
                ],
                sort_action="native",
                page_size=20,
                style_table={"overflowX": "auto"},
                style_header={
                    "backgroundColor": "#2b3035",
                    "color": "#dee2e6",
                    "fontWeight": "bold",
                    "borderBottom": "1px solid #495057",
                },
                style_data={
                    "backgroundColor": "#1e2329",
                    "color": "#dee2e6",
                    "borderBottom": "1px solid #2b3035",
                },
                style_data_conditional=[
                    {"if": {"row_index": "odd"}, "backgroundColor": "#232a30"},
                    {
                        "if": {"filter_query": "{deal_score} > 10"},
                        "backgroundColor": "#1a3320",
                        "color": "#57d98f",
                    },
                ],
            ),
        ),

        # ── Full data table ───────────────────────────────────────────────
        section_card(
            "All Listings",
            "Complete listing dataset for the selected filters. "
            "Use the filter row (≡) to narrow down by any column.",
            dash_table.DataTable(
                id="table-all",
                columns=[
                    {"name": "City",        "id": "city"},
                    {"name": "District",    "id": "district"},
                    {"name": "Type",        "id": "listing_type"},
                    {"name": "Disposition", "id": "disposition"},
                    {"name": "Size m²",     "id": "size_m2",        "type": "numeric"},
                    {"name": "Price",       "id": "price",          "type": "numeric"},
                    {"name": "Price/m²",    "id": "price_per_sqm",  "type": "numeric"},
                    {"name": "Link",        "id": "listing_url",    "presentation": "markdown"},
                ],
                filter_action="native",
                sort_action="native",
                page_size=25,
                style_table={"overflowX": "auto"},
                style_header={
                    "backgroundColor": "#2b3035",
                    "color": "#dee2e6",
                    "fontWeight": "bold",
                    "borderBottom": "1px solid #495057",
                },
                style_data={
                    "backgroundColor": "#1e2329",
                    "color": "#dee2e6",
                    "borderBottom": "1px solid #2b3035",
                },
                style_data_conditional=[
                    {"if": {"row_index": "odd"}, "backgroundColor": "#232a30"},
                ],
            ),
        ),

        # Spacer
        html.Div(style={"height": "32px"}),
    ],
)

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _apply_filters(df: pd.DataFrame, types, cities, price_range) -> pd.DataFrame:
    """Apply the global filter selections to df_map (or similar per-listing DF)."""
    if types:
        df = df[df["listing_type"].isin(types)]
    if cities:
        df = df[df["city"].isin(cities)]
    p_min, p_max = price_range
    df = df[df["price"].between(p_min, p_max, inclusive="both")]
    return df


def _link_md(url: str) -> str:
    return f"[Open]({url})" if url else ""


# --------------------------------------------------------------------------- #
# Callback
# --------------------------------------------------------------------------- #

@callback(
    Output("chart-map",        "figure"),
    Output("chart-price-hist", "figure"),
    Output("chart-disp",       "figure"),
    Output("chart-dist-price", "figure"),
    Output("chart-dist-stats", "figure"),
    Output("chart-pie-type",   "figure"),
    Output("chart-pie-disp",   "figure"),
    Output("table-company",    "data"),
    Output("table-best",       "data"),
    Output("table-all",        "data"),
    Input("filter-type",       "value"),
    Input("filter-city",       "value"),
    Input("filter-price",      "value"),
    Input("filter-price-type", "value"),
)
def update_all(types, cities, price_range, price_type):
    types      = types or ALL_TYPES
    cities     = cities or []
    price_range = price_range or [PRICE_MIN, PRICE_MAX]

    fmap = _apply_filters(df_map.copy(), types, cities, price_range)

    # ── Map ──────────────────────────────────────────────────────────────
    has_gps = fmap.dropna(subset=["gps_lat", "gps_lon"])
    if has_gps.empty:
        fig_map = _empty_fig("No listings with GPS coordinates in selection")
    else:
        color_col  = "price_per_sqm" if price_type == "sqm" else "price"
        color_label = "Price/m²" if price_type == "sqm" else "Price (CZK)"
        hover_data = {
            "city":         True,
            "district":     True,
            "disposition":  True,
            "size_m2":      True,
            "listing_type": True,
            color_col:      True,
            "listing_url":  False,
            "gps_lat":      False,
            "gps_lon":      False,
        }
        fig_map = px.scatter_mapbox(
            has_gps,
            lat="gps_lat",
            lon="gps_lon",
            color=color_col,
            color_continuous_scale="RdYlGn_r",
            hover_data=hover_data,
            custom_data=["listing_url"],
            zoom=7,
            mapbox_style="open-street-map",
            template=TEMPLATE,
            labels={color_col: color_label},
            opacity=0.75,
        )
        fig_map.update_traces(
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "City: %{hovertext}<br>"
                "<extra></extra>"
            ),
        )
        fig_map.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            margin={"l": 0, "r": 0, "t": 0, "b": 0},
            coloraxis_colorbar={"title": color_label, "tickformat": ",.0f"},
        )

    # ── Price histogram ───────────────────────────────────────────────────
    price_col   = "price_per_sqm" if price_type == "sqm" else "price"
    price_label = "Price per m² (CZK)" if price_type == "sqm" else "Price (CZK)"
    ph = fmap.dropna(subset=[price_col])
    if ph.empty:
        fig_hist = _empty_fig("No price data in selection")
    else:
        fig_hist = px.histogram(
            ph,
            x=price_col,
            color="listing_type",
            nbins=60,
            template=TEMPLATE,
            labels={price_col: price_label, "listing_type": "Type"},
            color_discrete_sequence=PALETTE,
            barmode="overlay",
            opacity=0.75,
        )
        fig_hist.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"t": 20, "b": 40},
            legend_title_text="Listing type",
            xaxis_title=price_label,
            yaxis_title="Count",
        )

    # ── Disposition bar ───────────────────────────────────────────────────
    disp_agg = (
        fmap.dropna(subset=["disposition"])
        .groupby(["disposition", "listing_type"], as_index=False)
        .agg(count=("hash_id", "count"))
        .sort_values("count", ascending=False)
    )
    if disp_agg.empty:
        fig_disp = _empty_fig("No disposition data in selection")
    else:
        fig_disp = px.bar(
            disp_agg,
            x="disposition",
            y="count",
            color="listing_type",
            template=TEMPLATE,
            labels={"disposition": "Disposition", "count": "Listings", "listing_type": "Type"},
            color_discrete_sequence=PALETTE,
            barmode="group",
        )
        fig_disp.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"t": 20, "b": 40},
            xaxis_tickangle=-30,
        )

    # ── Median price per district ─────────────────────────────────────────
    # Re-filter the district price table
    dp = df_dist_price.copy()
    if types:
        dp = dp[dp["listing_type"].isin(types)]
    if cities:
        dp = dp[dp["city"].isin(cities)]
    dp = dp.sort_values("median_price_per_sqm", ascending=False).head(40)
    if dp.empty:
        fig_dp = _empty_fig("No district price data in selection")
    else:
        dp["label"] = dp["district"] + " (" + dp["city"] + ")"
        fig_dp = px.bar(
            dp,
            x="label",
            y="median_price_per_sqm",
            color="listing_type",
            template=TEMPLATE,
            labels={
                "label": "District",
                "median_price_per_sqm": "Median price/m² (CZK)",
                "listing_type": "Type",
            },
            color_discrete_sequence=PALETTE,
            barmode="group",
        )
        fig_dp.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"t": 20, "b": 80},
            xaxis_tickangle=-40,
        )

    # ── District stats ────────────────────────────────────────────────────
    ds = df_dist_stats.copy()
    if cities:
        ds = ds[ds["city"].isin(cities)]
    ds = ds.sort_values("total_listings", ascending=False).head(30)
    if ds.empty:
        fig_ds = _empty_fig("No district stats in selection")
    else:
        ds["label"] = ds["district"] + " (" + ds["city"] + ")"
        fig_ds = go.Figure()
        fig_ds.add_trace(go.Bar(
            x=ds["label"],
            y=ds["total_listings"],
            name="Listings",
            marker_color=PALETTE[0],
        ))
        fig_ds.add_trace(go.Scatter(
            x=ds["label"],
            y=ds["avg_size_m2"],
            name="Avg size m²",
            yaxis="y2",
            mode="lines+markers",
            marker_color=PALETTE[2],
            line={"width": 2},
        ))
        fig_ds.update_layout(
            template=TEMPLATE,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin={"t": 20, "b": 80},
            xaxis_tickangle=-40,
            yaxis={"title": "Total listings"},
            yaxis2={"title": "Avg size (m²)", "overlaying": "y", "side": "right", "showgrid": False},
            legend={"orientation": "h", "y": 1.05},
        )

    # ── Pie – listing type ────────────────────────────────────────────────
    pie_type_df = (
        fmap.dropna(subset=["listing_type"])
        .groupby("listing_type", as_index=False)
        .agg(count=("hash_id", "count"))
    )
    if pie_type_df.empty:
        fig_pie_type = _empty_fig("No data")
    else:
        fig_pie_type = px.pie(
            pie_type_df,
            names="listing_type",
            values="count",
            template=TEMPLATE,
            color_discrete_sequence=PALETTE,
            hole=0.35,
        )
        fig_pie_type.update_traces(textposition="inside", textinfo="percent+label")
        fig_pie_type.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            margin={"t": 20, "b": 0},
            showlegend=True,
        )

    # ── Pie – disposition ─────────────────────────────────────────────────
    pie_disp_df = (
        fmap.dropna(subset=["disposition"])
        .groupby("disposition", as_index=False)
        .agg(count=("hash_id", "count"))
        .sort_values("count", ascending=False)
        .head(10)
    )
    if pie_disp_df.empty:
        fig_pie_disp = _empty_fig("No data")
    else:
        fig_pie_disp = px.pie(
            pie_disp_df,
            names="disposition",
            values="count",
            template=TEMPLATE,
            color_discrete_sequence=PALETTE,
            hole=0.35,
        )
        fig_pie_disp.update_traces(textposition="inside", textinfo="percent+label")
        fig_pie_disp.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            margin={"t": 20, "b": 0},
        )

    # ── Company table ─────────────────────────────────────────────────────
    company_records = df_company.sort_values("total_listings", ascending=False).to_dict("records")

    # ── Best deals table ──────────────────────────────────────────────────
    bd = df_best.copy()
    if types:
        # best deals are Prodej only, but respect city filter
        pass
    if cities:
        bd = bd[bd["city"].isin(cities)]
    bd = bd.sort_values("deal_score", ascending=False).head(50)
    bd["listing_url"] = bd["listing_url"].apply(_link_md)
    bd["price"]                       = bd["price"].apply(lambda v: round(v) if pd.notna(v) else None)
    bd["price_per_sqm"]               = bd["price_per_sqm"].apply(lambda v: round(v) if pd.notna(v) else None)
    bd["district_median_price_per_sqm"] = bd["district_median_price_per_sqm"].apply(lambda v: round(v) if pd.notna(v) else None)
    best_records = bd[[
        "rank_in_district", "city", "district", "disposition", "size_m2",
        "price", "price_per_sqm", "district_median_price_per_sqm",
        "deal_score", "listing_url",
    ]].to_dict("records")

    # ── All listings table ────────────────────────────────────────────────
    all_df = fmap[
        ["city", "district", "listing_type", "disposition",
         "size_m2", "price", "price_per_sqm", "listing_url"]
    ].copy()
    all_df["price"]         = all_df["price"].apply(lambda v: round(v) if pd.notna(v) else None)
    all_df["price_per_sqm"] = all_df["price_per_sqm"].apply(lambda v: round(v) if pd.notna(v) else None)
    all_df["listing_url"]   = all_df["listing_url"].apply(_link_md)
    all_records = all_df.to_dict("records")

    return (
        fig_map,
        fig_hist,
        fig_disp,
        fig_dp,
        fig_ds,
        fig_pie_type,
        fig_pie_disp,
        company_records,
        best_records,
        all_records,
    )


# --------------------------------------------------------------------------- #
# Pipeline trigger callback
# --------------------------------------------------------------------------- #

@callback(
    Output("pipeline-status-text", "children"),
    Input("btn-run-pipeline", "n_clicks"),
    prevent_initial_call=True,
)
def trigger_pipeline(n_clicks):
    try:
        subprocess.run(
            [sys.executable, "-m", "sreality.orchestration"],
            check=True,
            capture_output=True,
            text=True,
        )
        return "Pipeline completed. Refresh the page to see updated data."
    except subprocess.CalledProcessError as e:
        logger.error("Pipeline failed: %s", e.stderr)
        return f"Pipeline failed: {e.returncode}. Check server logs for details."


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    app.run(debug=True, host="0.0.0.0", port=8050)
