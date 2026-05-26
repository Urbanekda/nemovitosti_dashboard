import 'maplibre-gl/dist/maplibre-gl.css'
import { useState, useMemo, useCallback } from 'react'
import Map, {
  Source,
  Layer,
  Popup,
  NavigationControl,
  type MapLayerMouseEvent,
} from 'react-map-gl/maplibre'
import maplibregl from 'maplibre-gl'
import type { FeatureCollection, GeoJsonProperties, Geometry } from 'geojson'
import { buildColorExpression } from './priceColorScale'
import MapTooltip from './MapTooltip'
import type { ListingPoint } from '../../types/listing'

const MAP_STYLE = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json'

interface Props {
  listings: ListingPoint[]
}

/**
 * Computes [p20, p40, p60, p80] from the price_per_sqm values in the
 * current listing set so the color scale always reflects the filtered
 * distribution rather than a global average.
 */
function computeQuantiles(listings: ListingPoint[]): number[] {
  const prices = listings
    .map((l) => l.price_per_sqm)
    .filter((p): p is number => p != null && p > 0)
    .sort((a, b) => a - b)

  if (prices.length < 5) return []

  const pctile = (p: number) => {
    const idx = (prices.length - 1) * p
    const lo = Math.floor(idx)
    const hi = Math.min(lo + 1, prices.length - 1)
    return prices[lo] + (prices[hi] - prices[lo]) * (idx - lo)
  }

  return [pctile(0.2), pctile(0.4), pctile(0.6), pctile(0.8)]
}

export default function ListingMap({ listings }: Props) {
  const [popup, setPopup] = useState<ListingPoint | null>(null)
  const [cursor, setCursor] = useState('grab')

  const geojson = useMemo<FeatureCollection<Geometry, GeoJsonProperties>>(() => ({
    type: 'FeatureCollection',
    features: listings
      .filter((l) => l.gps_lat != null && l.gps_lon != null)
      .map((l) => ({
        type: 'Feature',
        geometry: {
          type: 'Point',
          coordinates: [l.gps_lon!, l.gps_lat!],
        },
        properties: {
          hash_id: l.hash_id,
          price_per_sqm: l.price_per_sqm,
          city: l.city,
          district: l.district,
          disposition: l.disposition,
          size_m2: l.size_m2,
          listing_type: l.listing_type,
          price: l.price,
          listing_url: l.listing_url,
          gps_lat: l.gps_lat,
          gps_lon: l.gps_lon,
        },
      })),
  }), [listings])

  // Quantiles re-computed whenever the listing set changes — the color scale
  // always calibrates to the current filtered distribution.
  const quantiles = useMemo(() => computeQuantiles(listings), [listings])
  const circleColor = useMemo(() => buildColorExpression(quantiles), [quantiles])

  const handleClick = useCallback((e: MapLayerMouseEvent) => {
    const feature = e.features?.[0]
    if (feature?.properties) {
      setPopup(feature.properties as ListingPoint)
    }
  }, [])

  const handleMouseEnter = useCallback(() => setCursor('pointer'), [])
  const handleMouseLeave = useCallback(() => setCursor('grab'), [])

  return (
    <Map
      mapLib={maplibregl}
      mapStyle={MAP_STYLE}
      initialViewState={{ longitude: 15.47, latitude: 49.8, zoom: 6.8 }}
      style={{ width: '100%', height: '100%' }}
      interactiveLayerIds={['listings-circles']}
      onClick={handleClick}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      cursor={cursor}
    >
      <NavigationControl position="top-right" />

      <Source id="listings" type="geojson" data={geojson}>
        <Layer
          id="listings-circles"
          type="circle"
          paint={{
            'circle-color': circleColor as maplibregl.ExpressionSpecification,
            'circle-radius': [
              'interpolate',
              ['linear'],
              ['zoom'],
              5, 3,
              10, 6,
              14, 9,
            ],
            'circle-opacity': 0.85,
            'circle-stroke-width': 0.5,
            'circle-stroke-color': '#0a0a0a',
          }}
        />
      </Source>

      {popup?.gps_lat != null && popup?.gps_lon != null && (
        <Popup
          longitude={popup.gps_lon}
          latitude={popup.gps_lat}
          onClose={() => setPopup(null)}
          closeButton
          closeOnClick={false}
        >
          <MapTooltip listing={popup} />
        </Popup>
      )}
    </Map>
  )
}
