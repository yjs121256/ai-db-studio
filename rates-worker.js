chrome.runtime.onMessage.addListener((action,sender,respond)=>{
  if(action!=="read-tenping"||sender.origin!=="https://ai-db-studio.streamlit.app")return;
  (async()=>{
    const tabs=await chrome.tabs.query({url:"https://tenping.kr/*",currentWindow:true});
    const home=tabs.find(t=>new URL(t.url).pathname==="/");
    if(!home)return "";
    const [result]=await chrome.scripting.executeScript({target:{tabId:home.id},func:()=>{
      if(location.origin!=="https://tenping.kr"||location.pathname!=="/")return "";
      const rows=[];
      for(const link of document.querySelectorAll("ul.list-type > li > a")){
        if(!link.getClientRects().length)continue;
        const name=link.querySelector(".txt-name")?.innerText.trim() || link.querySelector("h3")?.innerText.trim();
        const rate=link.innerText.match(/오늘\s*단가\s*[\d,]+\s*원/);
        const qty=link.innerText.match(/잔여\s*(무제한|[\d,]+\s*건)/);
        if(name&&rate)rows.push(name+"\n"+rate[0]+" "+(qty?.[0]||""));
      }
      return rows.length?JSON.stringify({text:rows.join("\n"),time:Math.floor(performance.timeOrigin)}):"";
    }});
    return result.result;
  })().then(respond).catch(()=>respond(""));
  return true;
});
