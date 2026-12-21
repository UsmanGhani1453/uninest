export function money(value: number) {
  return new Intl.NumberFormat('en-PK', {
    style: 'currency',
    currency: 'PKR',
    maximumFractionDigits: 0,
  }).format(value)
}

export function splitList(value: string) {
  return value.split(',').map((item) => item.trim()).filter(Boolean)
}

export function localDateString() {
  const today = new Date()
  const month = String(today.getMonth() + 1).padStart(2, '0')
  const day = String(today.getDate()).padStart(2, '0')
  return `${today.getFullYear()}-${month}-${day}`
}

export function messageOf(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback
}

/** "1 room", "3 rooms". */
export function plural(count: number, noun: string) {
  return `${count} ${noun}${count === 1 ? '' : 's'}`
}
