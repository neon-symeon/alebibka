// Shows a scaled ingredient amount the way a cook reads it: 1,5 kg, ½ łyżki, 2 szt.

const FRACTIONS: [number, string][] = [
  [1 / 4, '¼'],
  [1 / 3, '⅓'],
  [1 / 2, '½'],
  [2 / 3, '⅔'],
  [3 / 4, '¾'],
]

const number = new Intl.NumberFormat('pl-PL', { maximumFractionDigits: 1 })

export function scaleQuantity(quantity: number, factor: number) {
  return quantity * factor
}

export function formatAmount(quantity: number, unit: string | null) {
  if (unit === 'g' || unit === 'ml') return formatMetric(quantity, unit)
  return [formatCount(quantity), unit].filter(Boolean).join(' ')
}

// grams and millilitres: round to what a kitchen scale shows, switch to kg and l above 1000
function formatMetric(quantity: number, unit: 'g' | 'ml') {
  if (quantity >= 1000) return `${number.format(quantity / 1000)} ${unit === 'g' ? 'kg' : 'l'}`
  const step = quantity >= 100 ? 10 : quantity >= 20 ? 5 : 1
  return `${Math.max(step, Math.round(quantity / step) * step)} ${unit}`
}

// spoons, glasses, pieces: whole numbers and common fractions instead of 0,33
function formatCount(quantity: number) {
  const whole = Math.floor(quantity)
  const rest = quantity - whole
  if (rest < 0.08) return String(whole || number.format(quantity))
  if (rest > 0.92) return String(whole + 1)
  const [, symbol] = FRACTIONS.reduce((best, fraction) =>
    Math.abs(fraction[0] - rest) < Math.abs(best[0] - rest) ? fraction : best,
  )
  return whole ? `${whole} ${symbol}` : symbol
}
