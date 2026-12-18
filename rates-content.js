window.addEventListener("linkstudio-read-rates",async()=>{
  const reply=await chrome.runtime.sendMessage("read-tenping");
  window.dispatchEvent(new CustomEvent("linkstudio-rates",{detail:reply||""}));
});
