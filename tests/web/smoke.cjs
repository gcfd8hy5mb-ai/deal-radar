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
 await page.getByRole("button",{name:"All deals",exact:true}).click();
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
 const sample={schema_version:1,source:"local_observations",records:[{retailer:"fixture",store_id:"A",item_id:"1",title:"<script>fixture</script>",currency:"USD",price_cents:100,price_evidence:"observed",stale:false,observed_at:new Date().toISOString()}]};
 await page.locator("#file").setInputFiles({name:"fixture.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(sample))});
 await page.getByText("Imported local observations",{exact:false}).waitFor();
 assert.equal(await page.locator("article h3").textContent(),sample.records[0].title);
 await page.locator("#file").setInputFiles({name:"invalid.json",mimeType:"application/json",buffer:Buffer.from("{}")});
 await page.getByText("Import rejected:",{exact:false}).waitFor();
 assert.equal(await page.locator("article").count(),1);
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
 console.log(engine.name()+" mobile smoke passed");
 }finally{await browser.close()}
}
})().catch(e=>{console.error(e);process.exitCode=1});
