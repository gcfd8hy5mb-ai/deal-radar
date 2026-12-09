"use strict";
const $=id=>document.getElementById(id);
const money=n=>Number.isInteger(n)?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(n/100):"Unknown";
const key=r=>JSON.stringify([r.retailer,r.store_id,r.item_id]);
const validPrice=n=>Number.isSafeInteger(n)&&n>0;
const fresh=r=>r.stale===false&&Number.isFinite(Date.parse(r.observed_at))&&Date.now()-Date.parse(r.observed_at)<=48*3600000&&Date.parse(r.observed_at)<=Date.now();
const observed=r=>fresh(r)&&r.price_evidence==="observed"&&validPrice(r.price_cents);
const penny=r=>observed(r)&&r.price_cents===1;
const ordinary=r=>["sale","weekly_sale","special_buy","coupon"].includes(String(r.promotion_type||"").toLowerCase());
const extreme=(r,threshold=80)=>observed(r)&&!ordinary(r)&&(penny(r)||(r.clearance_observed===true&&(r.price_cents<500||(Number.isInteger(r.discount_percent)&&r.discount_percent>=threshold))));
const review=r=>observed(r)&&!ordinary(r)&&!extreme(r)&&r.clearance_observed!==true&&Number.isInteger(r.discount_percent)&&r.discount_percent>=90;
const pennyDeal=r=>penny(r)&&!ordinary(r);
const read=(k,fallback)=>{try{return JSON.parse(localStorage.getItem(k))??fallback}catch{return fallback}};
function save(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true}catch{return false}}
function validate(data){
 if(!data||data.schema_version!==1||!Array.isArray(data.records)||data.records.length>50000)throw Error("Unsupported export format or too many records.");
 if(!["local_observations","synthetic_demo"].includes(data.source))throw Error("Unknown data source.");
 const seen=new Set();
 for(const r of data.records){
  if(!r||typeof r!=="object"||!["retailer","store_id","item_id","title"].every(k=>typeof r[k]==="string"&&r[k].length>0)||r.currency!=="USD")throw Error("Invalid product record.");
  if(r.price_cents!==null&&!validPrice(r.price_cents))throw Error("Invalid product price.");
  if(seen.has(key(r)))throw Error("Duplicate store/product record.");
  seen.add(key(r));
 }
 return data;
}
let data=null;
try{const stored=read("dr.data.v1",null);if(stored)data=validate(stored)}catch{}
const oldSaved=read("dr.saved.v1",[]);let saved=new Set(Array.isArray(oldSaved)?oldSaved.filter(x=>typeof x==="string"):[]);
let view="all",limit=50;
function setStatus(message){$("status").textContent=message}
function node(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el}
function optionList(id,field,labelField){
 const select=$(id),previous=select.value,items=new Map();
 for(const r of data?.records||[]){const val=r[field];if(typeof val==="string"&&val)items.set(val,String(r[labelField]||val))}
 select.replaceChildren(new Option({retailer:"All retailers",category:"All regions",store:"All stores"}[id],""));
 for(const [v,label] of [...items].sort((a,b)=>a[1].localeCompare(b[1])))select.add(new Option(label,v));
 if(items.has(previous))select.value=previous;
}
function chooseData(next){
 data=validate(next);const ok=save("dr.data.v1",data);
 optionList("retailer","retailer","retailer");optionList("category","catalog_region","catalog_region");optionList("store","store_id","store_name");
 limit=50;render();
 if(!ok)setStatus($("status").textContent+" Browser storage unavailable; data is temporary.");
}
function render(){
 const rows=data?.records||[],demo=data?.source==="synthetic_demo";
 setStatus(!data?"No price observations imported. Use Settings to explore demo data.":(demo?"SYNTHETIC DEMO — not real deals.":"Imported local observations — verify prices at the retailer.")+" Records: "+rows.length+".");
 $("summary").replaceChildren();
 for(const [n,label] of [[rows.filter(pennyDeal).length,"Penny prices"],[rows.filter(r=>extreme(r)&&r.price_cents<100).length,"Under $1"],[rows.filter(r=>extreme(r)&&r.price_cents<500).length,"Under $5"],[rows.filter(r=>extreme(r)&&r.discount_percent>=90).length,"90%+ off"]]){
 const el=node("div",undefined,"stat");el.append(node("strong",String(n)),node("span",label));$("summary").append(el)}
 $("browse").hidden=view==="settings"||view==="scan"||view==="hunt";$("hunt").hidden=view!=="hunt";if(view==="hunt")renderHunt();$("settings").hidden=view!=="settings";$("scan").hidden=view!=="scan";if(view!=="scan")stopCamera();else lookupBarcode();
 document.querySelectorAll("[data-view]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.view===view)));
 const q=$("search").value.trim().toLowerCase(),ret=$("retailer").value,cat=$("category").value,store=$("store").value;
 const filtered=rows.filter(r=>{
 if(view==="all"&&!extreme(r,$("quick").value==="75pct"?75:80)&&!($("review").checked&&review(r)))return false;
 if(view==="penny"&&!pennyDeal(r))return false;
 if(view==="all"&&$("quick").value==="100"&&(!extreme(r)||r.price_cents>=100))return false;
 if(view==="all"&&$("quick").value==="500"&&(!extreme(r)||r.price_cents>=500))return false;
 if(view==="all"&&$("quick").value==="90"&&(!extreme(r)||!(r.discount_percent>=90)))return false;
 if(view==="saved"&&!saved.has(key(r)))return false;
 if(q&&![r.title,r.brand,r.upc,r.item_id,r.model_number].some(x=>String(x??"").toLowerCase().includes(q)))return false;
 if(ret&&r.retailer!==ret||cat&&r.catalog_region!==cat||store&&r.store_id!==store)return false;
 if($("price").value&&(!observed(r)||r.price_cents>=Number($("price").value)))return false;
 if($("discount").value&&(!observed(r)||!Number.isInteger(r.discount_percent)||r.discount_percent<Number($("discount").value)))return false;
 if($("stock").checked&&(!fresh(r)||r.in_stock!==true))return false;
 if($("clearance").checked&&(!observed(r)||r.clearance_observed!==true))return false;
 return true;
 }).sort((a,b)=>(observed(b)?Number(b.classification?.priority)||0:0)-(observed(a)?Number(a.classification?.priority)||0:0)||(a.price_cents??Infinity)-(b.price_cents??Infinity));
 $("quick").disabled=view!=="all";
 $("count").textContent=filtered.length+" results";$("results").replaceChildren();
 for(const r of filtered.slice(0,limit)){
 const card=node("article");
 const label=!fresh(r)?"Stale or undated":!observed(r)?"Price unknown":penny(r)?"Observed penny price":review(r)?"Deep markdown — clearance unverified":r.clearance_observed?"Reported clearance":"Observed price";
 card.append(node("span",label,"tag"),node("h3",r.title),node("div",money(r.price_cents),"price"));
 if(Number.isInteger(r.discount_percent)&&observed(r))card.append(node("p",r.discount_percent+"% below reported original price"));
 card.append(node("p",[r.brand,r.store_name||r.store_id,r.catalog_region].filter(Boolean).join(" · ")),node("p",r.in_stock===true?"Reported in stock":r.in_stock===false?"Reported out of stock":"Stock unknown"),node("p","Observed: "+(Number.isFinite(Date.parse(r.observed_at))?new Date(r.observed_at).toLocaleString():"Unknown")));
 if(validPrice(r.previous_price_cents)&&validPrice(r.price_cents)){
  const change=r.price_cents-r.previous_price_cents;
  const comparison=node("p",change===0?"Unchanged from previous observation":(change<0?"Price decreased by ":"Price increased by ")+money(Math.abs(change)),"price-change");
  card.append(comparison,node("p","Previous observed price: "+money(r.previous_price_cents)));
 }
 if(r.history&&validPrice(r.history.low_cents)&&validPrice(r.history.high_cents)){
  card.append(node("p","Recorded range: "+money(r.history.low_cents)+" – "+money(r.history.high_cents),"price-history"));
 }
 if(typeof r.source_provider==="string"&&r.source_provider.trim())card.append(node("p","Reported source: "+r.source_provider));
 const b=node("button",saved.has(key(r))?"Remove from watchlist":"Add to watchlist");
 b.addEventListener("click",()=>{if(saved.has(key(r)))saved.delete(key(r));else saved.add(key(r));const ok=save("dr.saved.v1",[...saved]);render();if(!ok)setStatus($("status").textContent+" Watchlist could not be persisted.")});card.append(b);$("results").append(card);
 }
 if(!filtered.length)$("results").append(node("p","No qualifying extreme clearance observations match these filters."));
 $("more").hidden=filtered.length<=limit;
}
const huntStates=["Looking","Found","Purchased","Unavailable"];
let huntStore=read("dr.hunt.store.v1","");
const huntSaved=read("dr.hunt.items.v1",[]);
let huntItems=new Map(Array.isArray(huntSaved)?huntSaved.filter(v=>Array.isArray(v)&&v.length===2&&typeof v[0]==="string"&&huntStates.includes(v[1])):[]);
let huntLimit=50;
const huntStoreKey=r=>JSON.stringify([r.retailer,r.store_id]);
function renderHunt(){
 const rows=data?.records||[],stores=new Map(),select=$("hunt-store");
 for(const r of rows)stores.set(huntStoreKey(r),r.retailer+" · "+(r.store_name||r.store_id)+" · #"+r.store_id);
 select.replaceChildren(new Option("Choose a store",""));
 for(const [id,label] of [...stores].sort((a,b)=>a[1].localeCompare(b[1])))select.add(new Option(label,id));
 if(stores.has(huntStore))select.value=huntStore;
 const threshold=Number($("hunt-threshold").value),out=$("hunt-results");
 out.replaceChildren();
 const stateKey=r=>JSON.stringify([data?.source,key(r)]);
 const state=r=>huntItems.get(stateKey(r))||"Looking";
 const eligible=rows.filter(r=>select.value&&huntStoreKey(r)===select.value&&extreme(r,threshold)&&(threshold===80||r.discount_percent>=threshold)&&(!$("hunt-stock").checked||r.in_stock===true)&&(!$("hunt-pending").checked||!["Purchased","Unavailable"].includes(state(r))));
 const aisle=r=>typeof r.aisle==="string"||typeof r.aisle==="number"?String(r.aisle):"";
 eligible.sort((a,b)=>String(a.catalog_region||"").localeCompare(String(b.catalog_region||""))||(!aisle(a)?1:0)-(!aisle(b)?1:0)||aisle(a).localeCompare(aisle(b),undefined,{numeric:true})||(b.discount_percent||0)-(a.discount_percent||0)||a.price_cents-b.price_cents);
 $("hunt-status").textContent=!select.value?"Choose a store from imported observations.":eligible.length+" qualifying recorded items. Verify prices and stock in store.";
 for(const r of eligible.slice(0,huntLimit)){
  const card=node("article");
  // Only display locally supplied, bounded raster photos; never fetch arbitrary
  // third-party URLs on store selection or transmit shopping activity.
  if(typeof r.image_data==="string"&&r.image_data.length<=350000&&/^data:image\/(?:jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}$/.test(r.image_data)){
   const img=node("img",undefined,"product-photo");img.alt="Supplied product photo";img.loading="lazy";img.decoding="async";img.src=r.image_data;img.onerror=()=>img.remove();card.append(img);
  }
  card.append(node("h3",r.title),node("p",r.catalog_region||"Department unknown"),node("p",aisle(r)?"Aisle "+aisle(r)+(typeof r.bay==="string"||typeof r.bay==="number"?" · Bay "+r.bay:""):"Aisle / bay unknown"),node("div",money(r.price_cents),"price"));
  if(validPrice(r.original_price_cents))card.append(node("p","Reported original: "+money(r.original_price_cents)));
  if(Number.isInteger(r.discount_percent))card.append(node("p",r.discount_percent+"% below reported original price"));
  card.append(node("p",r.in_stock===true?"Reported in stock":r.in_stock===false?"Reported out of stock":"Stock unknown"),node("p","Item: "+r.item_id+(r.upc?" · UPC: "+r.upc:"")),node("p","Observed: "+new Date(r.observed_at).toLocaleString()),node("p","Reported source: "+(r.source_provider||"Unspecified")));
  const label=node("label","Hunt status"),choice=node("select");
  choice.setAttribute("aria-label","Hunt status for "+r.title);
  for(const v of huntStates)choice.add(new Option(v,v));choice.value=state(r);
  choice.onchange=()=>{huntItems.set(stateKey(r),choice.value);const ok=save("dr.hunt.items.v1",[...huntItems]);renderHunt();if(!ok)$("hunt-status").textContent+=" Checklist changes are temporary."};
  label.append(choice);card.append(label);out.append(card);
 }
 $("hunt-more").hidden=eligible.length<=huntLimit;
}
$("hunt-store").onchange=()=>{huntStore=$("hunt-store").value;save("dr.hunt.store.v1",huntStore);huntLimit=50;renderHunt()};
for(const id of ["hunt-threshold","hunt-stock","hunt-pending"])$(id).onchange=()=>{huntLimit=50;renderHunt()};
$("hunt-more").onclick=()=>{huntLimit+=50;renderHunt()};
$("hunt-scan").onclick=()=>{view="scan";render()};
let area=read("dr.area.v1",null);
if(!area||!/^\d{5}$/.test(area.zip)||![10,25,50,100].includes(area.radius))area=null;
function showArea(){
 $("zip").value=area?.zip||"";
 $("radius").value=String(area?.radius||25);
 $("location-button").textContent=area?area.zip+" · "+area.radius+" miles":"Set shopping area";
}
$("toggle-filters").onclick=()=>{
 const expanded=$("filters").hidden;
 $("filters").hidden=!expanded;
 $("toggle-filters").setAttribute("aria-expanded",String(expanded));
};
$("location-button").onclick=()=>{view="settings";render();$("zip").focus()};
$("location-form").onsubmit=e=>{
 e.preventDefault();
 const zip=$("zip").value.trim(),radius=Number($("radius").value);
 if(!/^\d{5}$/.test(zip)||![10,25,50,100].includes(radius)){
  $("location-status").textContent="Enter a valid five-digit ZIP and supported radius.";return;
 }
 area={zip,radius};
 const persisted=save("dr.area.v1",area);
 showArea();
 $("location-status").textContent=persisted?"Shopping area saved on this device.":"Shopping area is temporary; browser storage unavailable.";
};
let cameraStream=null,cameraGeneration=0,cameraControls=null;
function barcodeKey(value){
 const s=String(value??"").trim();
 if(!/^(?:\d{8}|\d{12,14})$/.test(s))return null;
 let sum=0;for(let i=s.length-2,w=3;i>=0;i--,w=4-w)sum+=Number(s[i])*w;
 return (10-sum%10)%10===Number(s.at(-1))?s.padStart(14,"0"):null;
}
function lookupBarcode(){
 const input=$("barcode").value.trim(),code=barcodeKey(input),out=$("barcode-results");
 out.replaceChildren();
 if(!input){$("barcode-status").textContent="Enter or scan a UPC or EAN barcode.";return}
 if(!code){$("barcode-status").textContent="Invalid UPC/EAN digits or checksum.";return}
 const matches=(data?.records||[]).filter(r=>barcodeKey(r.upc)===code).sort((a,b)=>Number(observed(b))-Number(observed(a))||(a.price_cents??Infinity)-(b.price_cents??Infinity));
 $("barcode-status").textContent=matches.length?matches.length+" recorded store matches. No live lookup performed.":"No matching imported product. This does not establish its current price.";
 for(const r of matches.slice(0,100)){
  const card=node("article");card.append(node("h3",r.title),node("p",r.retailer+" · "+(r.store_name||r.store_id)+" · Store "+r.store_id),node("p","UPC: "+r.upc+" · Item: "+r.item_id),node("div",money(r.price_cents),"price"),node("p",observed(r)?"Recent recorded price — checkout unverified":"Stale or unknown price — verify with retailer"),node("p","Observed: "+(Number.isFinite(Date.parse(r.observed_at))?new Date(r.observed_at).toLocaleString():"Unknown")),node("p","Reported source: "+(r.source_provider||"Unspecified")),node("p",r.in_stock===true?"Reported in stock":r.in_stock===false?"Reported out of stock":"Stock unknown"));
  if(observed(r)&&Number.isInteger(r.discount_percent))card.append(node("p",r.discount_percent+"% below reported original price"));
  if(validPrice(r.previous_price_cents))card.append(node("p","Previous recorded price: "+money(r.previous_price_cents)));
  out.append(card);
 }
 if(matches.length>100)out.append(node("p","Showing first 100 matches."));
}
function stopCamera(){
 cameraGeneration++;
 if(cameraControls){cameraControls.stop();cameraControls=null;}
 if(cameraStream)cameraStream.getTracks().forEach(t=>t.stop());
 cameraStream=null;$("camera-preview").srcObject=null;$("camera-preview").hidden=true;$("camera-stop").hidden=true;$("camera-start").disabled=false;
}
let identifyBusy=false,identifyLast=0;
$("identify-product").onclick=async()=>{
 const raw=$("barcode").value.trim(),status=$("identify-status"),out=$("identify-results");
 if(identifyBusy)return;
 out.replaceChildren();
 if(!barcodeKey(raw)){status.textContent="Scan or enter a valid barcode first.";return}
 if(Date.now()-identifyLast<10000){status.textContent="Please allow at least 10 seconds between online lookups.";return}
 identifyBusy=true;identifyLast=Date.now();$("identify-product").disabled=true;
 status.textContent="Checking UPCitemdb product identity…";
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),10000);
 try{
  const url=new URL("https://api.upcitemdb.com/prod/trial/lookup");url.searchParams.set("upc",raw);
  const response=await fetch(url,{signal:controller.signal,credentials:"omit",referrerPolicy:"no-referrer"});
  if(response.status===429){status.textContent="Provider request limit reached. Try again later.";return}
  if(response.status===404){status.textContent="No product found by UPCitemdb.";return}
  if(!response.ok)throw Error("Provider unavailable");
  const result=await response.json();
  if($("barcode").value.trim()!==raw){status.textContent="Barcode changed. Look up the new barcode separately.";return}
  const items=Array.isArray(result.items)?result.items.filter(item=>item&&[item.upc,item.ean,item.gtin].some(code=>barcodeKey(code)===barcodeKey(raw))):[];
  if(!items.length){status.textContent="No exact barcode match returned.";return}
  status.textContent="UPCitemdb product identity only — local clearance price unknown.";
  for(const item of items.slice(0,5)){
   const card=node("article");
   card.append(node("h3",String(item.title||"Unnamed product").slice(0,500)),node("p","Brand: "+String(item.brand||"Unknown").slice(0,200)),node("p","Barcode: "+raw),node("p","Source: UPCitemdb · Not a local price observation"));out.append(card);
  }
 }catch{status.textContent="Online identification unavailable (connection, browser access or provider issue). Use the provider website instead.";
  const link=node("a","Open UPCitemdb product lookup");link.href="https://www.upcitemdb.com/upc/"+encodeURIComponent(raw);link.target="_blank";link.rel="noopener noreferrer";out.append(link);
 }finally{clearTimeout(timer);identifyBusy=false;$("identify-product").disabled=false}
};
$("barcode").addEventListener("input",()=>{$("identify-results").replaceChildren();$("identify-status").textContent=""});
$("barcode-form").onsubmit=e=>{e.preventDefault();lookupBarcode()};
$("camera-stop").onclick=stopCamera;
$("camera-start").onclick=async()=>{
 if(!navigator.mediaDevices?.getUserMedia||(!("BarcodeDetector" in window)&&!window.ZXingBrowser)){$("barcode-status").textContent="Camera barcode recognition is unavailable in this browser. Enter the barcode digits instead.";return}
 const generation=++cameraGeneration;$("camera-start").disabled=true;$("camera-stop").hidden=false;
 try{
  if(!("BarcodeDetector" in window)&&window.ZXingBrowser){
   const video=$("camera-preview");video.hidden=false;
   const reader=new window.ZXingBrowser.BrowserMultiFormatOneDReader();
   const controls=await reader.decodeFromConstraints({video:{facingMode:{ideal:"environment"}},audio:false},video,(result,error,control)=>{
    if(generation!==cameraGeneration){control?.stop();return}
    if(!result)return;
    const raw=result.getText();
    if(!barcodeKey(raw))return;
    control?.stop();$("barcode").value=raw;stopCamera();lookupBarcode();
   });
   if(generation!==cameraGeneration){controls.stop();return}
   cameraControls=controls;return;
  }
  const formats=(await BarcodeDetector.getSupportedFormats()).filter(f=>["ean_13","ean_8","upc_a"].includes(f));
  if(!formats.length)throw Error("No supported UPC/EAN camera formats");
  const detector=new BarcodeDetector({formats});
  const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}},audio:false});
  if(generation!==cameraGeneration){stream.getTracks().forEach(t=>t.stop());return}
  cameraStream=stream;const video=$("camera-preview");video.srcObject=stream;video.hidden=false;await video.play();
  const tick=async()=>{if(generation!==cameraGeneration)return;try{const results=await detector.detect(video);if(generation!==cameraGeneration)return;const hit=results.find(x=>barcodeKey(x.rawValue));if(hit){$("barcode").value=hit.rawValue;stopCamera();lookupBarcode();return}}catch{if(generation===cameraGeneration){stopCamera();$("barcode-status").textContent="Camera recognition failed. Enter barcode digits."}return}requestAnimationFrame(tick)};
  requestAnimationFrame(tick);
 }catch{if(generation===cameraGeneration){stopCamera();$("barcode-status").textContent="Camera unavailable. Enter barcode digits instead."}}
};
document.addEventListener("visibilitychange",()=>{if(document.hidden)stopCamera()});
window.addEventListener("pagehide",stopCamera);
showArea();
$("search").addEventListener("input",()=>{limit=50;render()});
$("import").onclick=()=>$("file").click();
$("file").onchange=async()=>{const f=$("file").files[0];if(!f)return;try{if(f.size>20*1024*1024)throw Error("File exceeds 20 MB.");const imported=validate(JSON.parse(await f.text()));if(imported.source==="synthetic_demo")throw Error("Use the Settings demo button for synthetic data.");chooseData(imported)}catch(e){setStatus("Import rejected: "+e.message)}finally{$("file").value=""}};
document.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>{view=b.dataset.view;limit=50;render()});
document.querySelectorAll(".filters input,.filters select,#quick").forEach(el=>el.addEventListener("input",()=>{limit=50;render()}));
$("more").onclick=()=>{limit+=50;render()};
$("demo").onclick=()=>{if(data?.source==="local_observations"&&!confirm("Replace local imported observations with synthetic demo data?"))return;const now=new Date().toISOString();chooseData({schema_version:1,source:"synthetic_demo",records:[["Demo garden planter",1200,80,"Garden"],["Demo desk lamp",1,99,"Lighting"],["Demo kitchen shelf",499,90,"Storage"]].map(([title,price,discount,region],i)=>({retailer:"demo",store_id:"DEMO",store_name:"Synthetic sample store",item_id:"sample-"+i,title,brand:"Demo",currency:"USD",price_cents:price,discount_percent:discount,catalog_region:region,stale:false,price_evidence:"observed",observed_at:now,in_stock:true,clearance_observed:true,classification:{priority:price===1?100:discount}}))});view="all";render()};
$("clear").onclick=()=>{if(confirm("Remove imported observations from this browser?")){data=null;localStorage.removeItem("dr.data.v1");optionList("retailer","retailer","retailer");optionList("category","catalog_region","catalog_region");optionList("store","store_id","store_name");render()}};
optionList("retailer","retailer","retailer");optionList("category","catalog_region","catalog_region");optionList("store","store_id","store_name");render();
if("serviceWorker" in navigator&&location.protocol==="https:")navigator.serviceWorker.register("sw.js").catch(()=>{});
