const { chromium, webkit } = require("playwright");
const assert = require("node:assert/strict");
(async()=>{
for(const engine of [chromium,webkit]){
 const browser=await engine.launch({headless:true});
 try{
 const page=await browser.newPage({viewport:{width:390,height:844}});
 const errors=[],external=[];
 page.on("pageerror",e=>errors.push(e.message));
 page.on("request",r=>{if(!r.url().startsWith("http://127.0.0.1:8765/"))external.push(r.url())});
 await page.goto("http://127.0.0.1:8765/");
 assert.equal(await page.evaluate(()=>typeof window.ZXingBrowser?.BrowserMultiFormatOneDReader),"function");
 await page.getByRole("button",{name:"Settings",exact:true}).click();
 await page.getByRole("button",{name:"Load synthetic demo data"}).click();
 await page.locator("#status").filter({hasText:"SYNTHETIC DEMO"}).waitFor();
 assert.equal(await page.locator("article").count(),3);
 await page.getByRole("button",{name:"Penny prices",exact:true}).click();
 assert.equal(await page.locator("article").count(),1);
 await page.getByRole("button",{name:"Add to watchlist"}).click();
 await page.reload();
 await page.getByRole("button",{name:"Watchlist",exact:true}).click();
 assert.equal(await page.locator("article").count(),1);
 await page.getByRole("button",{name:"Clearance",exact:true}).click();
 await page.locator("#search").fill("garden");
 assert.equal(await page.locator("article").count(),1);
 await page.locator("#search").fill("");
 assert.equal(await page.locator("#filters").isVisible(),false);
 await page.locator("#toggle-filters").click();
 assert.equal(await page.locator("#filters").isVisible(),true);
 await page.locator("#price").selectOption("500");
 assert.equal(await page.locator("article").count(),2);
 await page.locator("#price").selectOption("");
 await page.locator("#toggle-filters").click();
 await page.locator("#location-button").click();
 await page.locator("#zip").fill("75460");
 await page.locator("#radius").selectOption("50");
 await page.getByRole("button",{name:"Save shopping area"}).click();
 await page.reload();
 assert.equal(await page.locator("#location-button").textContent(),"75460 · 50 miles");
 assert.equal(await page.locator("#filters").isVisible(),false);
 const sample={schema_version:1,source:"local_observations",records:[{retailer:"fixture",store_id:"A",item_id:"1",title:"<script>fixture</script>",currency:"USD",price_cents:100,clearance_observed:true,previous_price_cents:400,history:{low_cents:100,high_cents:400},price_evidence:"observed",stale:false,observed_at:new Date().toISOString()}]};
 sample.records.push(
 {...sample.records[0],item_id:"2",title:"Ordinary weekly sale",promotion_type:"weekly_sale",price_cents:200},
 {...sample.records[0],item_id:"3",title:"Unverified markdown",clearance_observed:false,discount_percent:92,price_cents:800},
 {...sample.records[0],item_id:"4",title:"Regular clearance",upc:"036000291452",price_cents:1500,discount_percent:20},
 {...sample.records[0],item_id:"5",title:"Expired penny",price_cents:1,stale:true});
 await page.locator("#file").setInputFiles({name:"fixture.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(sample))});
 await page.getByText("Imported local observations",{exact:false}).waitFor();
 assert.equal(await page.locator("article h3").textContent(),sample.records[0].title);
 await page.getByText("Price decreased by $3.00",{exact:true}).waitFor();
 await page.locator("#toggle-filters").click();
 await page.locator("#review").check();
 assert.equal(await page.locator("article").count(),2);
 await page.getByText("Deep markdown — clearance unverified",{exact:true}).waitFor();
 await page.locator("#review").uncheck();
 await page.locator("#toggle-filters").click();
 await page.locator("#quick").selectOption("100");
 assert.equal(await page.locator("article").count(),0);
 await page.locator("#quick").selectOption("500");
 assert.equal(await page.locator("article").count(),1);
 await page.locator("#quick").selectOption("");
 await page.getByRole("button",{name:"Scan",exact:true}).click();
 await page.locator("#barcode").fill("036000291452");
 await page.getByRole("button",{name:"Look up barcode"}).click();
 assert.equal(await page.locator("#barcode-results article").count(),1);
 await page.locator("#barcode-results").getByText("Regular clearance",{exact:true}).waitFor();
 await page.locator("#barcode").fill("036000291453");
 await page.getByRole("button",{name:"Look up barcode"}).click();
 assert.equal(await page.locator("#barcode-results article").count(),0);
 await page.getByRole("button",{name:"Clearance",exact:true}).click();
 await page.locator("#file").setInputFiles({name:"invalid.json",mimeType:"application/json",buffer:Buffer.from("{}")});
 await page.getByText("Import rejected:",{exact:false}).waitFor();
 assert.equal(await page.locator("article").count(),1);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log(engine.name()+" mobile smoke passed");
 }finally{await browser.close()}
}
})().catch(e=>{console.error(e);process.exitCode=1});
