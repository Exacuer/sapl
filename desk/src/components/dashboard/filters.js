// Drop empty values so the API only receives filters that are actually set
export function cleanFilters(obj) {
  const out = {}
  for (const [k, v] of Object.entries(obj || {})) {
    if (Array.isArray(v)) {
      const list = v.filter((x) => x !== null && x !== undefined && String(x).trim() !== '')
      if (list.length) out[k] = list
      continue
    }
    if (v !== null && v !== undefined && String(v).trim() !== '') out[k] = v
  }
  return out
}
