// 5-stop color scale: cheap (green) → expensive (red)
export const COLOR_STOPS = [
  '#1a7a1a', // p0–p20  dark green
  '#57a818', // p20–p40 yellow-green
  '#a8c400', // p40–p60 lime
  '#e06000', // p60–p80 orange
  '#e02020', // p80–p100 red
] as const

/**
 * Returns the MapLibre GL `step` paint expression for circle-color.
 * quantiles must be [p20, p40, p60, p80].
 */
export function buildColorExpression(quantiles: number[]): unknown {
  if (quantiles.length < 4 || quantiles.every((q) => q === 0)) {
    return COLOR_STOPS[2]
  }
  return [
    'step',
    ['get', 'price_per_sqm'],
    COLOR_STOPS[0],
    quantiles[0], COLOR_STOPS[1],
    quantiles[1], COLOR_STOPS[2],
    quantiles[2], COLOR_STOPS[3],
    quantiles[3], COLOR_STOPS[4],
  ]
}
