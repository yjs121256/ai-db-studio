import {test} from "node:test";
import assert from "node:assert/strict";
import {timingSafeEqual} from "node:crypto";
import worker,{normalize} from "./rates.js";

const csv = (stamp,price=5000) => 'campaign_id,name,id,price,updated_at,change,remaining\n' +
  'test,"견적, 테스트",home,'+price+','+new Date(stamp).toISOString()+',,24';

test("exclude future, stale, duplicate or malformed rows and contact data",()=>{
  const now=Date.now(), good=csv(now);
  for (const input of [csv(now+1),csv(now-600000),csv(now,0),good.replace("견적","010-1234-5678"),
    good+"\n"+good.split("\n")[1],"<html>login</html>"])
    assert.throws(()=>normalize(input,now));
});

test("two five-minute ticks, authenticated read, source failure and expiry",async t=>{
  t.mock.timers.enable({apis:["Date"],now:Date.now()});
  crypto.subtle.timingSafeEqual=timingSafeEqual;
  let value,price=5000;
  const env={FEED_URL:"https://example.org/",READ_TOKEN:"b".repeat(64),
    RATES:{put:async(k,v,opts)=>{assert.equal(opts.expirationTtl,600);value=JSON.parse(v)},get:async()=>value}};
  const read = (token=env.READ_TOKEN)=>worker.fetch(new Request("https://example.org/rates",
    {headers:{Authorization:"Bearer "+token}}),env);
  t.mock.method(globalThis,"fetch",async()=>new Response(csv(Date.now(),price)));
  assert.equal((await read()).status,503);
  for(let i=0;i<3;i++){
    await worker.scheduled({scheduledTime:Date.now()},env);
    assert.equal((await read("a".repeat(64))).status,404);
    const res=await read();
    assert.equal(res.headers.get("X-Synced-At"),new Date().toISOString());
    assert.equal(normalize(await res.text(),Date.now())[0].price,String(price));
    t.mock.timers.tick(300000);
    price+=1000;
  }
  price=0;
  await assert.rejects(worker.scheduled({},env));
  assert.equal((await read()).status,200);
  t.mock.timers.tick(300000);
  assert.equal((await read()).status,503);
});
