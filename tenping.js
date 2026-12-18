// No campaign text is sent to Streamlit. Only an explicit price selection leaves the browser.
function readRates(text) {
  const entries = [], lines = text.slice(0,400000).replace(/\r/g,"").split("\n").map(x=>x.trim()).filter(Boolean);
  let start = 0;
  for (let i=0;i<lines.length && entries.length<500;i++) {
    const match=lines[i].match(/오늘\s*단가\s*([1-9]\d{0,2}(?:,\d{3})+|[1-9]\d*)\s*원/);
    if (!match) continue;
    const price=Number(match[1].replaceAll(",",""));
    const info=lines.slice(Math.max(start,i-7),i+1);
    const header=info.findLast(x=>/^(?:New\s+)?(?:참여|견적접수완료|부가서비스결제|상담신청|회원가입|구매|설치|클릭)\s+/i.test(x));
    const name=((header && header.trim().split(/\s+/).length>=3 ? header : "")||info.findLast(x=>!/(오늘\s*단가|입력폼 퍼가기|소문내기|랜딩페이지|카카오톡|페이스북|트위터|소문 정보)/.test(x))||"").split(/오늘\s*단가/)[0].trim().slice(0,100);
    const left=lines.slice(i,i+2).join(" ").match(/(?:오늘|전체)?\s*잔여\s*(무제한|[\d,]+\s*건)/);
    start=i+1;
    if (!name || !price || price>10000000 || /01[016789][- ]?\d{3,4}[- ]?\d{4}|@/.test(name)) continue;
    entries.push({name,price,left:left?.[1]||"미표시"});
  }
  return entries;
}

export default function ({parentElement:root, setTriggerValue}) {
  const box=root.querySelector("#panel");
  if(box.dataset.ready) return;
  box.dataset.ready="yes";
  const el=id=>root.querySelector("#"+id);
  const key="linkstudio.tenping.v1";
  let list=[], stamp=0, mode="", timer;
  function render(){
    const now=Date.now();
    if (stamp && now-stamp>=600000) {clear("10분이 지났습니다. 텐핑에서 최신 목록을 다시 가져오세요.");return;}
    const search=el("query").value.trim().toLowerCase();
    const rows=list.filter(x=>x.name.toLowerCase().includes(search));
    el("items").replaceChildren();
    el("tools").hidden=!list.length;
    if(!list.length) return;
    el("status").textContent=mode+" · "+new Date(stamp).toLocaleTimeString("ko-KR",{timeZone:"Asia/Seoul"})+" KST · "+rows.length+" / "+list.length+"건";
    for(const r of rows) {
      const line=document.createElement("div");line.className="item";
      const title=document.createElement("span");title.textContent=r.name;
      const price=document.createElement("b");price.textContent=r.price.toLocaleString("ko-KR")+"원";
      const qty=document.createElement("small");qty.textContent="잔여 "+r.left;
      const use=document.createElement("button");use.textContent="단가 적용";
      use.disabled=/^0\s*건/.test(r.left);
      use.onclick=()=>{
        if(Date.now()-stamp>=600000) return render();
        setTriggerValue("pick",{price:r.price,topic:el("topic").value,stamp});
      };
      line.append(title,price,qty,use);el("items").append(line);
    }
  }
  function clear(message) {
    list=[];stamp=0;sessionStorage.removeItem(key);el("items").replaceChildren();
    el("tools").hidden=true;el("status").textContent=message;
  }
  function load(text,method,time=Date.now()){
    if(method!=="텐핑 탭 로드") stop();
    const next=readRates(text);
    if(!next.length){clear("‘오늘 단가 12,345원’ 형식과 상품명이 있는 목록을 복사하세요.");return;}
    if(mode!==method)el("query").value="";
    list=next;mode=method;stamp=time;
    if(method!=="자동 동기화") sessionStorage.setItem(key,JSON.stringify({list,stamp,mode}));
    render();
  }
  try {
    const saved=JSON.parse(sessionStorage.getItem(key));
    if(saved){list=saved.list;stamp=saved.stamp;mode=saved.mode;render()}
  } catch {clear("목록을 다시 가져오세요.")}
  el("paste").onpaste=e=>{e.preventDefault();load(e.clipboardData.getData("text/plain"),"붙여넣기");};
  el("paste").oninput=e=>{const text=e.target.value;e.target.value="";load(text,"직접 가져오기")};
  el("query").oninput=render;
  el("clear").onclick=()=>{stop();clear("목록을 지웠습니다.")};
  function stop(){clearInterval(timer);timer=null;el("sync").textContent="열린 탭 연결";}
  const request=()=>window.dispatchEvent(new CustomEvent("linkstudio-read-rates"));
  el("sync").onclick=()=>{
    if(timer){stop();return;}
    el("hint").textContent="자동 연결은 전용 Chrome 확장이 필요합니다. 설치 없이 아래에 붙여넣어도 됩니다.";
    request();
  };
  const receive=e=>{
    if(!box.isConnected || typeof e.detail!=="string")return;
    if(!e.detail){stop();clear("텐핑 탭의 목록을 새로고침한 뒤 다시 연결하세요.");return;}
    const msg=JSON.parse(e.detail);
    if(!timer) timer=setInterval(request,60000);
    el("sync").textContent="연결 중지";
    el("hint").textContent="열린 텐핑 탭을 1분마다 확인합니다. 원본 탭을 새로고침해야 가격 변경이 반영됩니다.";
    load(msg.text,"텐핑 탭 로드",msg.time);
  };
  window.addEventListener("linkstudio-rates",receive);
  const native=window.chrome?.webview;
  let desktopTimer, previous="", lastReply=Date.now();
  function receiveNative(event){
    const msg=event.data;
    if(!box.isConnected || msg?.kind!=="linkstudio.rates.v1")return;
    lastReply=Date.now();
    el("sync").parentElement.hidden=true;
    el("sync").parentElement.style.display="none";
    el("clear").hidden=true;
    el("hint").textContent="Windows 개인 연결 · 텐핑 홈 5분 자동 갱신 · 이 창에서만 표시";
    if(msg.state!=="ok"||!msg.text||!Number.isSafeInteger(msg.time)){
      previous="";
      clear(msg.state==="paused"?"자동 동기화가 중지되었습니다.":"텐핑 참여 목록 대기 중 · 왼쪽에서 로그인하거나 텐핑 홈을 여세요.");
      return;
    }
    if(msg.time===stamp && msg.text===previous)return;
    previous=msg.text;
    load(msg.text,"자동 동기화",msg.time);
    sessionStorage.removeItem(key);
  }
  if(native && typeof native.postMessage==="function"){
    native.addEventListener("message",receiveNative);
    const read=()=>{
      if(Date.now()-lastReply>20000 && mode==="자동 동기화")clear("Windows 앱 응답 대기 중");
      native.postMessage("linkstudio.rates.v1");
    };
    read();
    desktopTimer=setInterval(read,5000);
  }
  const expire=setInterval(()=>{if(stamp && Date.now()-stamp>=600000)render()},10000);
  return ()=>{clearInterval(desktopTimer);native?.removeEventListener?.("message",receiveNative);clearInterval(timer);clearInterval(expire);window.removeEventListener("linkstudio-rates",receive);delete box.dataset.ready};
}
