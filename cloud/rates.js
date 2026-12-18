import Papa from "papaparse";

const key = "tenping-v1";
const fresh = (time, now) => time <= now && now - time < 600000;
const validToken = token => /^[a-f0-9]{64}$/.test(token || "");

export function normalize(csv, now) {
  const {data, errors} = Papa.parse(csv, {header:true, delimiter:",", skipEmptyLines:true});
  if (errors.length || data.length > 500) throw Error("invalid CSV");
  const rows = [], seen = new Set();
  for (const r of data) {
    const updated = Date.parse(r.updated_at);
    if (!/(Z|[+-]\d\d:\d\d)$/.test(r.updated_at) || !fresh(updated, now)) continue;
    const name = r.name?.trim(), code = r.campaign_id?.trim(), left = r.remaining || "";
    if (!code || !/^[\w-]{1,80}$/.test(code) || seen.has(code) ||
        !name || name.length > 100 || /[\r\n@]|01[016789][- ]?\d{3,4}[- ]?\d{4}/.test(name+ " " +code) ||
        !/^[1-9]\d{0,7}$/.test(r.price) || Number(r.price)>10000000 ||
        !/^(home|dental|car|water|law)?$/.test(r.id ?? "") ||
        !/^(무제한|[\d,]{1,12}건?)?$/.test(left) || !/^(-?\d{1,8})?$/.test(r.change||""))
      throw Error("invalid row");
    seen.add(code);
    rows.push({campaign_id:code,name,id:r.id||"",price:r.price,remaining:left,
      change:r.change||"",updated_at:new Date(updated).toISOString()});
  }
  if (!rows.length) throw Error("empty");
  return rows;
}

export default {
  async scheduled(event, env) {
    if (!validToken(env.READ_TOKEN) || !env.FEED_URL) throw Error("configuration missing");
    let rows;
    try {
      const url = new URL(env.FEED_URL);
      if (url.protocol !== "https:" || url.username || url.password) throw Error();
      const res = await fetch(url,{redirect:"error",cache:"no-store",signal:AbortSignal.timeout(12000),
        headers:{Accept:"text/csv",...(env.FEED_TOKEN ? {Authorization:"Bearer "+env.FEED_TOKEN} : {})}});
      if (!res.ok) throw Error();
      const reader = res.body.getReader(), decoder = new TextDecoder("utf-8",{fatal:true});
      let csv = "", size = 0;
      for (;;) {
        const {done,value} = await reader.read();
        if (done) break;
        size += value.length;
        if (size > 250000) {await reader.cancel(); throw Error();}
        csv += decoder.decode(value,{stream:true});
      }
      rows = normalize(csv+decoder.decode(),Date.now());
    } catch {
      throw Error("feed unavailable or invalid");
    }
    const at = Date.now();
    await env.RATES.put(key,JSON.stringify({at,rows}),{expirationTtl:600});
    console.log(JSON.stringify({scheduled:event.scheduledTime,at,count:rows.length}));
  },
  async fetch(req,env) {
    const headers = {"Cache-Control":"private, no-store","Content-Type":"text/csv; charset=utf-8"};
    const auth = req.headers.get("Authorization") || "";
    const encode = s => new TextEncoder().encode(s);
    if (req.method !== "GET" || new URL(req.url).pathname !== "/rates" ||
        !validToken(env.READ_TOKEN) || !/^Bearer [a-f0-9]{64}$/.test(auth) ||
        !crypto.subtle.timingSafeEqual(encode(auth.slice(7)),encode(env.READ_TOKEN)))
      return new Response(null,{status:404,headers});
    const data = await env.RATES.get(key,"json"), now = Date.now();
    const rows = data?.rows.filter(r=>fresh(Date.parse(r.updated_at),now));
    if (!rows?.length || !fresh(data.at,now)) return new Response(null,{status:503,headers});
    headers["X-Synced-At"] = new Date(data.at).toISOString();
    return new Response(Papa.unparse(rows),{headers});
  }
};
