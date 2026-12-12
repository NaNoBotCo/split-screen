// Split Screen's pictures and rows, read from the R2 bucket "split-screen".
//   /img/<sha1>.jpg            a 320-pixel picture, never changes
//   /data/<build>/<wall>.json  every row of a wall, one per line; ?r=<first>-<last> gives those bytes alone.
//                              An address for each piece: a browser asks for pieces of one address one at a time.
//   /data/<build>/<wall>.idx   what the wall sorts and filters by, gzip
//   /data/<build>/<wall>.words, .dir   the headline word index
const OK = /^(img\/[0-9a-f]{40}\.jpg|data\/[0-9]{8}T[0-9]{6}\/(left|right|thing|face)\.(json|idx|words|dir))$/
const TYPE = { jpg: 'image/jpeg', json: 'application/json; charset=utf-8', idx: 'application/octet-stream', words: 'text/plain; charset=utf-8', dir: 'application/json; charset=utf-8' }
const CORS = { 'access-control-allow-origin': '*', 'access-control-allow-headers': 'range', 'access-control-expose-headers': 'content-range, content-length', 'access-control-max-age': '86400' }

export default {
  async fetch(request, env) {
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS })
    if (request.method !== 'GET' && request.method !== 'HEAD') return new Response('GET only', { status: 405, headers: CORS })
    const url = new URL(request.url), key = url.pathname.slice(1)
    if (!OK.test(key)) return new Response('Not found', { status: 404, headers: CORS })
    const ext = key.split('.').pop(), packed = ext === 'idx' || ext === 'dir'
    const piece = /^(\d+)-(\d+)$/.exec(url.searchParams.get('r') || '')
    const r = !packed && (piece || /^bytes=(\d+)-(\d+)$/.exec(request.headers.get('range') || ''))
    const range = r && +r[2] >= +r[1] ? { offset: +r[1], length: +r[2] - +r[1] + 1 } : undefined
    let o
    try { o = request.method === 'HEAD' ? await env.BUCKET.head(key) : await env.BUCKET.get(key, range ? { range } : {}) } catch (e) {
      return new Response('Range not satisfiable', { status: 416, headers: CORS })
    }
    if (!o) return new Response('Not found', { status: 404, headers: { ...CORS, 'cache-control': 'public, max-age=60' } })
    const h = { ...CORS, 'content-type': TYPE[ext], 'cache-control': 'public, max-age=31536000, immutable', etag: o.httpEtag, 'x-content-type-options': 'nosniff' }
    if (packed) h['content-encoding'] = 'gzip'; else h['accept-ranges'] = 'bytes'
    if (request.method === 'HEAD') return new Response(null, { headers: { ...h, 'content-length': String(o.size) } })
    if (range && piece) return new Response(o.body, { headers: { ...CORS, 'content-type': TYPE[ext], 'cache-control': h['cache-control'], 'x-content-type-options': 'nosniff' } })
    if (range) {
      const last = Math.min(range.offset + range.length, o.size) - 1
      return new Response(o.body, { status: 206, headers: { ...h, 'content-range': `bytes ${range.offset}-${last}/${o.size}` } })
    }
    return new Response(o.body, packed ? { headers: h, encodeBody: 'manual' } : { headers: h })
  },
}
