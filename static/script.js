const $=id=>document.getElementById(id);
const state={lat:28.8386,lon:78.7733,city:"Moradabad, India",rows:[],current:null,forecast:null,charts:{},source:"Live Open-Meteo"};
const weatherMap={0:["Clear sky","☀"],1:["Mainly clear","🌤"],2:["Partly cloudy","⛅"],3:["Overcast","☁"],45:["Fog","🌫"],48:["Fog","🌫"],51:["Light drizzle","🌦"],53:["Drizzle","🌧"],55:["Heavy drizzle","🌧"],61:["Light rain","🌦"],63:["Rain","🌧"],65:["Heavy rain","🌧"],71:["Light snow","🌨"],73:["Snow","❄"],75:["Heavy snow","❄"],80:["Rain showers","🌦"],81:["Rain showers","🌧"],82:["Heavy showers","🌧"],95:["Thunderstorm","⛈"],96:["Thunderstorm","⛈"],99:["Thunderstorm","⛈"]};
const desc=c=>weatherMap[c]||["Variable conditions","🌡"];
function toast(s){let t=$("toast");t.textContent=s;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),2600)}
function setStatus(s,error=false){$("statusLine").textContent=s;$("statusLine").classList.toggle("error",error)}
function fmt(n,d=1){if(n===null||n===undefined||n===""||!Number.isFinite(Number(n)))return "—";return Number(n).toFixed(d)}
function validNumber(n){return n!==null&&n!==undefined&&n!==""&&Number.isFinite(Number(n))}
function safeMax(a){const v=a.filter(validNumber).map(Number);return v.length?Math.max(...v):null}
function safeMin(a){const v=a.filter(validNumber).map(Number);return v.length?Math.min(...v):null}
function mean(a){let x=a.filter(validNumber).map(Number);return x.length?x.reduce((p,c)=>p+c,0)/x.length:null}
function dateText(s){return new Date(s+"T12:00:00").toLocaleDateString("en-IN",{day:"numeric",month:"short",year:"numeric"})}
function chart(id,type,labels,datasets,opts={}){if(state.charts[id])state.charts[id].destroy();let ctx=$(id);if(!ctx)return;state.charts[id]=new Chart(ctx,{type,data:{labels,datasets},options:{responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{display:datasets.length>1,labels:{usePointStyle:true,boxWidth:7,font:{size:9}}}},scales:type==="doughnut"?{}:{x:{grid:{display:false},ticks:{color:"#7c7f74",font:{size:9},maxTicksLimit:10}},y:{grid:{color:"#e4dfd1"},ticks:{color:"#7c7f74",font:{size:9}}}},...opts}})}
function monthly(key,method="mean"){let m={};state.rows.forEach(r=>{if(r[key]==null||!Number.isFinite(+r[key]))return;let k=r.date.slice(0,7);(m[k]??=[]).push(+r[key])});return Object.entries(m).sort().map(([k,a])=>({key:k,label:new Date(k+"-01T12:00:00").toLocaleDateString("en",{month:"short",year:"2-digit"}),value:method==="sum"?a.reduce((x,y)=>x+y,0):mean(a)}))}
function filtered(){let f=$("fromDate").value,t=$("toDate").value;return state.rows.filter(r=>r.date>=f&&r.date<=t)}
function render(){
 let rows=filtered();if(!rows.length){setStatus("No historical records in this date range. Choose a wider period.",true);return}
 setStatus(`${state.source} · ${rows.length.toLocaleString()} daily records · ${state.city}`);
 $("periodText").textContent=dateText(rows[0].date)+" — "+dateText(rows.at(-1).date);
 let temps=rows.map(r=>r.mean).filter(Number.isFinite),maxs=rows.map(r=>r.max).filter(Number.isFinite),mins=rows.map(r=>r.min).filter(Number.isFinite),rains=rows.map(r=>r.rain).filter(Number.isFinite),hums=rows.map(r=>r.humidity).filter(Number.isFinite);
 let peak=rows.reduce((a,b)=>b.max>a.max?b:a,rows[0]);
 $("avgTemp").innerHTML=fmt(mean(temps))+"<small>°C</small>";$("maxTemp").innerHTML=fmt(safeMax(maxs))+"<small>°C</small>";$("maxDate").textContent="Peak: "+dateText(peak.date);$("totalRain").innerHTML=fmt(rains.reduce((a,b)=>a+b,0))+"<small>mm</small>";
 $("tAvg").innerHTML=fmt(mean(temps))+"<small>°C</small>";$("tHigh").innerHTML=fmt(mean(maxs))+"<small>°C</small>";$("tLow").innerHTML=fmt(mean(mins))+"<small>°C</small>";$("tRange").innerHTML=fmt(validNumber(safeMax(maxs))&&validNumber(safeMin(mins))?safeMax(maxs)-safeMin(mins):null)+"<small>°C</small>";
 $("rTotal").innerHTML=fmt(rains.reduce((a,b)=>a+b,0))+"<small>mm</small>";$("rDays").innerHTML=rains.filter(v=>v>=1).length+'<small>days</small>';$("rPeak").innerHTML=fmt(safeMax(rains))+'<small>mm</small>';$("rAvg").innerHTML=fmt(mean(rains))+'<small>mm</small>';
 $("hAvg").innerHTML=fmt(mean(hums),0)+'<small>%</small>';$("hMax").innerHTML=fmt(safeMax(hums),0)+'<small>%</small>';
 const labels=rows.map(r=>r.date.slice(5));const sample=rows.length>700?rows.filter((r,i)=>i%Math.ceil(rows.length/700)===0):rows;
 chart("overviewTemp","line",sample.map(r=>r.date.slice(5)),[{label:"Mean",data:sample.map(r=>r.mean),borderColor:"#2f5d7c",backgroundColor:"#5579e91a",fill:true,tension:.25,pointRadius:0,borderWidth:2},{label:"Max",data:sample.map(r=>r.max),borderColor:"#c9822b",tension:.25,pointRadius:0,borderWidth:1.3},{label:"Min",data:sample.map(r=>r.min),borderColor:"#4f8a7b",tension:.25,pointRadius:0,borderWidth:1.3}]);
 let mr=monthly("rain","sum");chart("overviewRain","bar",mr.map(x=>x.label),[{label:"Rainfall",data:mr.map(x=>x.value),backgroundColor:"#2f5d7c",borderRadius:4}]);
 let mh=monthly("humidity");chart("overviewHumidity","line",mh.map(x=>x.label),[{label:"Humidity",data:mh.map(x=>x.value),borderColor:"#8a5a6b",backgroundColor:"#8b7ad722",fill:true,tension:.3,pointRadius:2}]);
 let seasonal={Winter:[],Summer:[],Monsoon:[],Autumn:[]};rows.forEach(r=>{let m=+r.date.slice(5,7);let s=[12,1,2].includes(m)?"Winter":[3,4,5,6].includes(m)?"Summer":[7,8,9].includes(m)?"Monsoon":"Autumn";seasonal[s].push(r.mean)});let ss=Object.entries(seasonal).map(([k,v])=>({k,v:mean(v)}));chart("seasonChart","bar",ss.map(x=>x.k),[{label:"Mean temperature",data:ss.map(x=>x.v),backgroundColor:["#2f5d7c","#c9822b","#4f8a7b","#8a5a6b"],borderRadius:5}]);
 let hottest=rows.reduce((a,b)=>b.max>a.max?b:a,rows[0]),wet=rains.filter(v=>v>=1).length;
 $("insights").innerHTML=`<div class="insight"><div class="insight-icon">☼</div><div><b>Warmest day</b><p>${dateText(hottest.date)} recorded a maximum of ${fmt(hottest.max)}°C.</p></div></div><div class="insight"><div class="insight-icon">☂</div><div><b>Rainfall activity</b><p>${wet} rainy days (at least 1 mm) across the selected period.</p></div></div><div class="insight"><div class="insight-icon">◌</div><div><b>Average humidity</b><p>${fmt(mean(hums),0)}% relative humidity for the selected period.</p></div></div>`;
 let metric=$("tempMetric")?.value||"mean";let metricLabel={mean:"Mean temperature",max:"Maximum temperature",min:"Minimum temperature"}[metric];chart("tempDaily","line",sample.map(r=>r.date.slice(5)),[{label:metricLabel,data:sample.map(r=>r[metric]),borderColor:"#2f5d7c",backgroundColor:"#5579e91b",fill:true,tension:.25,pointRadius:0}]);
 let mt=monthly(metric);chart("tempMonthly","bar",mt.map(x=>x.label),[{label:metricLabel,data:mt.map(x=>x.value),backgroundColor:"#2f5d7c",borderRadius:4}]);
 let bins=[0,0,0,0,0];temps.forEach(v=>bins[v<10?0:v<20?1:v<30?2:v<40?3:4]++);chart("tempDistribution","bar",["<10°C","10–20°C","20–30°C","30–40°C",">40°C"],[{label:"Days",data:bins,backgroundColor:"#2f5d7c",borderRadius:4}]);
 chart("rainMonthly","bar",mr.map(x=>x.label),[{label:"Rainfall",data:mr.map(x=>x.value),backgroundColor:"#2f5d7c",borderRadius:4}]);
 chart("rainSplit","doughnut",["Rainy days","Dry days"],[{data:[wet,rows.length-wet],backgroundColor:["#2f5d7c","#e4dfd1"],borderWidth:0}],{cutout:"68%"});
 let cal=Array.from({length:12},(_,i)=>({m:i+1,v:[]}));rows.forEach(r=>cal[+r.date.slice(5,7)-1].v.push(r.rain));chart("rainCalendar","bar",cal.map(x=>new Date(2024,x.m-1,1).toLocaleDateString("en",{month:"short"})),[{label:"Average monthly rainfall",data:cal.map(x=>x.v.reduce((a,b)=>a+b,0)/(Math.max(1,new Set(rows.map(r=>r.date.slice(0,4))).size))),backgroundColor:"#2f5d7c",borderRadius:4}]);
 let hd=rows.filter(r=>r.humidity!=null);chart("humidityDaily","line",hd.filter((r,i)=>i%Math.max(1,Math.ceil(hd.length/650))===0).map(r=>r.date.slice(5)),[{label:"Humidity",data:hd.filter((r,i)=>i%Math.max(1,Math.ceil(hd.length/650))===0).map(r=>r.humidity),borderColor:"#8a5a6b",backgroundColor:"#8b7ad71c",fill:true,tension:.25,pointRadius:0}]);
 chart("humidityMonthly","line",mh.map(x=>x.label),[{label:"Average humidity",data:mh.map(x=>x.value),borderColor:"#8a5a6b",backgroundColor:"#8b7ad722",fill:true,tension:.3,pointRadius:2}]);
}
async function geocode(name){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
 try{const res=await fetch("https://geocoding-api.open-meteo.com/v1/search?name="+encodeURIComponent(name)+"&count=10&language=en&format=json",{signal:controller.signal,headers:{Accept:"application/json"}});
 if(!res.ok)throw Error(`City search failed (${res.status}). Check internet connection.`);
 const j=await res.json(),results=(j.results||[]).filter(x=>validNumber(x.latitude)&&validNumber(x.longitude)&&x.name&&x.country);
 if(!results.length)throw Error("City not found. Please check the spelling and try again.");
 const q=name.toLocaleLowerCase();return results.find(x=>x.name.toLocaleLowerCase()===q)||results[0];
 }catch(e){if(e.name==="AbortError")throw Error("City search timed out. Please try again.");throw e}finally{clearTimeout(timer)}
}
async function loadLive(){
 const u=`https://api.open-meteo.com/v1/forecast?latitude=${state.lat}&longitude=${state.lon}&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto&forecast_days=5`;
 const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),15000);
 let r,j;try{r=await fetch(u,{signal:controller.signal,headers:{Accept:"application/json"}});if(!r.ok)throw Error(`Weather API error (${r.status}).`);j=await r.json();}
 catch(err){if(err.name==="AbortError")throw Error("Live weather request timed out. Please try again.");throw err}
 finally{clearTimeout(timer)}
 if(!j.current||!j.daily||!Array.isArray(j.daily.time)||!j.daily.time.length)throw Error("Live weather response was incomplete. Please retry.");
 const requiredCurrent=["temperature_2m","relative_humidity_2m","apparent_temperature","weather_code","wind_speed_10m"];
 if(!requiredCurrent.some(k=>validNumber(j.current[k])))throw Error("The weather service returned no usable current readings for this city.");
 state.current=j.current;state.forecast=j.daily;
 $("currentTemp").innerHTML=fmt(j.current.temperature_2m)+"<small>°C</small>";$("currentCondition").textContent=validNumber(j.current.weather_code)?desc(j.current.weather_code)[0]:"Condition unavailable";$("windNow").innerHTML=fmt(j.current.wind_speed_10m)+"<small>km/h</small>";$("feelsLike").innerHTML=fmt(j.current.apparent_temperature)+"<small>°C</small>";
 $("liveDetails").innerHTML=[["Humidity",fmt(j.current.relative_humidity_2m,0)+"%"],["Wind speed",fmt(j.current.wind_speed_10m)+" km/h"],["Feels like",fmt(j.current.apparent_temperature)+" °C"],["Condition",validNumber(j.current.weather_code)?desc(j.current.weather_code)[0]:"—"]].map(x=>`<div class="live-detail"><small>${x[0]}</small><b>${x[1]}</b></div>`).join("");
 $("forecastCity").textContent=state.city;$("forecastCondition").textContent=validNumber(j.current.weather_code)?desc(j.current.weather_code)[0]:"Condition unavailable";$("forecastIcon").textContent=validNumber(j.current.weather_code)?desc(j.current.weather_code)[1]:"🌡";$("forecastTemp").textContent=fmt(j.current.temperature_2m,0)+"°";
 $("forecastCards").innerHTML=j.daily.time.map((d,i)=>`<article class="forecast-card"><div class="day">${new Date(d+"T12:00:00").toLocaleDateString("en",{weekday:"short",day:"numeric",month:"short"})}</div><div class="icon">${validNumber(j.daily.weather_code?.[i])?desc(j.daily.weather_code[i])[1]:"🌡"}</div><strong>${fmt(j.daily.temperature_2m_max?.[i],0)}°</strong> <small>/ ${fmt(j.daily.temperature_2m_min?.[i],0)}°</small><p>${validNumber(j.daily.weather_code?.[i])?desc(j.daily.weather_code[i])[0]:"Condition unavailable"}</p><p>Rain chance ${fmt(j.daily.precipitation_probability_max?.[i],0)}%</p></article>`).join("");
 chart("forecastChart","line",j.daily.time.map(d=>new Date(d+"T12:00:00").toLocaleDateString("en",{weekday:"short"})),[{label:"Maximum",data:j.daily.temperature_2m_max,borderColor:"#c9822b",tension:.25},{label:"Minimum",data:j.daily.temperature_2m_min,borderColor:"#2f5d7c",tension:.25}],{plugins:{legend:{display:true,labels:{usePointStyle:true,boxWidth:7,font:{size:9}}}}});
 $("connectionText").textContent="Live connection active";document.querySelector(".connection i").style.background="#4d8f5b";
}
async function loadArchive(){
 let start=$("fromDate").value,end=$("toDate").value;if(!start||!end||start>end)throw Error("Select a valid date range.");
 // Open-Meteo archive data has a short publication delay; use yesterday as the latest safe end date.
 let safeEnd=new Date(Date.now()-86400000).toISOString().slice(0,10);if(end>safeEnd)end=safeEnd;
 if(start>end)throw Error("The selected period is not available yet. Choose an earlier end date.");
 let u=`https://archive-api.open-meteo.com/v1/archive?latitude=${state.lat}&longitude=${state.lon}&start_date=${start}&end_date=${end}&daily=temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum,relative_humidity_2m_mean&timezone=auto`;
 let r=await fetch(u);if(!r.ok)throw Error("Historical archive unavailable for this date range. Try a shorter range.");let j=await r.json();let d=j.daily;
 state.rows=d.time.map((date,i)=>({date,mean:d.temperature_2m_mean[i],max:d.temperature_2m_max[i],min:d.temperature_2m_min[i],rain:d.precipitation_sum[i]??null,humidity:d.relative_humidity_2m_mean[i]}));
 state.source="Live historical archive";render();
}
function makeDemo(){
 // Clearly labelled fallback dataset for charts if archive API is temporarily unavailable.
 let rows=[],start=new Date("2024-04-01"),end=new Date("2026-04-30"),i=0;
 for(let d=new Date(start);d<=end;d.setDate(d.getDate()+1),i++){let m=d.getMonth(),season=Math.cos((m-5)*Math.PI/6);let mean=25+season*8+Math.sin(i*.09)*3+(Math.random()-.5)*2;let rain=(m>=5&&m<=8)?Math.max(0,Math.random()*17-4):Math.max(0,Math.random()*3-2);rows.push({date:d.toISOString().slice(0,10),mean,max:mean+4+Math.random()*3,min:mean-4-Math.random()*3,rain,humidity:Math.min(98,Math.max(22,52+season*-16+Math.random()*22))})}
 state.rows=rows;state.source="DEMO DATA (API fallback)";if($("dataMode"))$("dataMode").textContent="DEMO FALLBACK";setStatus("Historical API could not be reached. Showing clearly labelled sample data; live weather may still work.",true);render();
}
async function refresh(){setStatus("Loading historical weather data…");if($("dataMode"))$("dataMode").textContent="LIVE DATA";try{await loadArchive();if($("dataMode"))$("dataMode").textContent="LIVE DATA";}catch(e){makeDemo();toast(e.message)}try{await loadLive()}catch(e){$("connectionText").textContent="Live API unavailable";document.querySelector(".connection i").style.background="#e8a34d";toast("Live weather unavailable: "+e.message)}}
async function searchCity(){let n=$("cityInput").value.trim();if(!n)return toast("Enter a city name.");$("searchBtn").disabled=true;setStatus("Searching city and updating dashboard…");try{let p=await geocode(n);if(!validNumber(p.latitude)||!validNumber(p.longitude))throw Error("Could not find valid map coordinates for that city.");state.lat=Number(p.latitude);state.lon=Number(p.longitude);state.city=p.name+(p.admin1?", "+p.admin1:"")+", "+p.country;if($("locationName"))$("locationName").textContent=state.city;await refresh();toast("Dashboard updated for "+p.name)}catch(e){setStatus(e.message,true);toast(e.message)}finally{$("searchBtn").disabled=false}}
function parseCSV(text){let lines=text.trim().split(/\r?\n/);let parseLine=s=>s.split(",").map(x=>x.replace(/^"|"$/g,"").trim());let h=parseLine(lines.shift()).map(x=>x.toLowerCase());let find=names=>names.map(n=>h.indexOf(n)).find(i=>i!==-1);let ix={date:find(["date","time"]),mean:find(["temperature_2m_mean","temperature_mean","avg_temp","temperature","temp"]),max:find(["temperature_2m_max","max_temp","tmax"]),min:find(["temperature_2m_min","min_temp","tmin"]),rain:find(["precipitation_sum","rainfall","rain","precipitation"]),humidity:find(["relative_humidity_2m_mean","humidity","relative_humidity"])};if(ix.date==null||ix.mean==null)throw Error("CSV needs date and temperature columns.");let num=(row,i)=>{if(i==null)return null;let v=row[i];return v===""||v==null||!Number.isFinite(Number(v))?null:Number(v)};return lines.map(l=>{let a=parseLine(l),avg=num(a,ix.mean);return{date:a[ix.date]?.slice(0,10),mean:avg,max:ix.max==null?avg:num(a,ix.max),min:ix.min==null?avg:num(a,ix.min),rain:num(a,ix.rain),humidity:num(a,ix.humidity)}}).filter(r=>r.date&&validNumber(r.mean)).sort((a,b)=>a.date.localeCompare(b.date))}
document.querySelectorAll(".nav[data-page]").forEach(b=>b.addEventListener("click",()=>{document.querySelectorAll(".nav[data-page]").forEach(x=>x.classList.remove("active"));b.classList.add("active");document.querySelectorAll(".page").forEach(x=>x.classList.remove("active"));$("page-"+b.dataset.page).classList.add("active");let names={overview:"Weather overview",temperature:"Temperature analysis",rainfall:"Rainfall analysis",humidity:"Humidity & wind",forecast:"5-day forecast",compare:"Two-city compare",citycompare:"City comparison",rainrisk:"Heavy rainfall risk",riskmap:"Risk map",modelperf:"Model performance"};$("pageTitle").textContent=names[b.dataset.page];if(b.dataset.page==="citycompare")runMultiCityCompare();if(b.dataset.page==="compare")runTwoCityCompare()}));
$("searchBtn").addEventListener("click",searchCity);$("cityInput").addEventListener("keydown",e=>{if(e.key==="Enter")searchCity()});$("applyBtn").addEventListener("click",async()=>{try{await loadArchive();toast("Date filters applied.")}catch(e){setStatus(e.message,true);toast(e.message)}});$("tempMetric").addEventListener("change",render);
$("uploadNav").addEventListener("click",()=>$("csvFile").click());$("csvFile").addEventListener("change",async e=>{let f=e.target.files[0];if(!f)return;try{state.rows=parseCSV(await f.text());state.source="Uploaded CSV";if($("dataMode"))$("dataMode").textContent="CUSTOM CSV";$("csvStatus").textContent=`${f.name} · ${state.rows.length} records loaded`;if(state.rows.length){$("fromDate").value=state.rows[0].date;$("toDate").value=state.rows.at(-1).date}render();toast("Your CSV dataset is loaded.")}catch(err){toast(err.message)}e.target.value=""});
$("downloadBtn").addEventListener("click",()=>{if(!state.rows.length)return toast("No data to export.");let csv="date,temperature_2m_mean,temperature_2m_max,temperature_2m_min,precipitation_sum,relative_humidity_2m_mean\n"+state.rows.map(r=>[r.date,r.mean,r.max,r.min,r.rain,r.humidity??""].join(",")).join("\n");let a=document.createElement("a");a.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));a.download="weather_analysis_data.csv";a.click();URL.revokeObjectURL(a.href)});
if($("resetNav"))$("resetNav").addEventListener("click",()=>{state.lat=28.8386;state.lon=78.7733;state.city="Moradabad, India";$("cityInput").value="Moradabad";if($("locationName"))$("locationName").textContent=state.city;$("fromDate").value="2024-04-01";$("toDate").value=new Date(Date.now()-86400000).toISOString().slice(0,10);refresh()});
$("today").textContent=new Date().toLocaleDateString("en-IN",{weekday:"short",day:"numeric",month:"short",year:"numeric"});$("toDate").value=new Date(Date.now()-86400000).toISOString().slice(0,10);

async function fetchCityLive(name){
 const place=await geocode(name);
 const url=`https://api.open-meteo.com/v1/forecast?latitude=${place.latitude}&longitude=${place.longitude}&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m&timezone=auto`;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000);
 try{
  const response=await fetch(url,{signal:controller.signal,headers:{Accept:"application/json"}});
  if(!response.ok)throw Error(`Weather API error (${response.status})`);
  const payload=await response.json();if(!payload.current||!["temperature_2m","relative_humidity_2m","apparent_temperature","wind_speed_10m"].some(k=>validNumber(payload.current[k])))throw Error("No usable current weather readings returned");
  return {name:place.name+(place.admin1?", "+place.admin1:""),country:place.country,lat:place.latitude,lon:place.longitude,...payload.current};
 }catch(e){if(e.name==="AbortError")throw Error("Weather request timed out");throw e}
 finally{clearTimeout(timer)}
}
function compareCard(c){
 const w=validNumber(c.weather_code)?desc(c.weather_code):["Condition unavailable","🌡"];
 return `<article class="compare-card"><div class="compare-card-head"><div><b>${c.name}</b><small>${c.country}</small></div><span class="compare-weather-icon">${w[1]}</span></div>
 <div class="compare-temp">${fmt(c.temperature_2m,1)}<small>°C</small></div><p class="compare-condition">${w[0]}</p>
 <div class="compare-stats"><div><small>FEELS LIKE</small><b>${fmt(c.apparent_temperature)} °C</b></div><div><small>HUMIDITY</small><b>${fmt(c.relative_humidity_2m,0)}%</b></div><div><small>WIND</small><b>${fmt(c.wind_speed_10m)} km/h</b></div></div></article>`;
}
async function runTwoCityCompare(){
 const a=$("compareCityA").value.trim(),b=$("compareCityB").value.trim();
 if(!a||!b)return toast("Enter both city names.");
 $("compareBtn").disabled=true;$("compareStatus").textContent="Fetching live weather for both cities…";
 try{
  const results=await Promise.all([fetchCityLive(a),fetchCityLive(b)]);
  $("compareCards").innerHTML=results.map(compareCard).join("");
  chart("twoCityChart","bar",["Current temperature","Feels like"],[
   {label:results[0].name,data:[results[0].temperature_2m,results[0].apparent_temperature],backgroundColor:"#2f5d7c",borderRadius:5},
   {label:results[1].name,data:[results[1].temperature_2m,results[1].apparent_temperature],backgroundColor:"#4f8a7b",borderRadius:5}
  ]);
  $("compareStatus").textContent=`Live conditions loaded successfully · Updated ${new Date().toLocaleTimeString()}`;
 }catch(e){$("compareStatus").textContent=e.message;toast("City comparison failed: "+e.message)}
 finally{$("compareBtn").disabled=false}
}
async function runMultiCityCompare(){
 const names=[...new Set($("multiCities").value.split(",").map(x=>x.trim()).filter(Boolean))].slice(0,5);
 if(names.length<2)return toast("Enter at least two cities, separated by commas.");
 $("multiCompareBtn").disabled=true;$("multiStatus").textContent=`Fetching live weather for ${names.length} cities…`;
 try{
  const settled=await Promise.allSettled(names.map(fetchCityLive));
  const results=settled.filter(x=>x.status==="fulfilled").map(x=>x.value);
  const failures=settled.map((x,i)=>x.status==="rejected"?`${names[i]}: ${x.reason.message}`:null).filter(Boolean);
  if(!results.length)throw Error(failures.join(" · ")||"No city weather data returned.");
  $("multiCityCards").innerHTML=results.map(compareCard).join("");
  chart("multiCityChart","bar",results.map(x=>x.name),[{label:"Current temperature (°C)",data:results.map(x=>x.temperature_2m),backgroundColor:"#2f5d7c",borderRadius:5}]);
  $("multiStatus").textContent=`${results.length} of ${names.length} cities loaded · ${failures.length?"Could not load: "+failures.join(" | "):"All live readings updated "+new Date().toLocaleTimeString()}`;
 }catch(e){$("multiStatus").textContent=e.message;toast("City comparison failed: "+e.message)}
 finally{$("multiCompareBtn").disabled=false}
}
$("compareBtn").addEventListener("click",runTwoCityCompare);
$("multiCompareBtn").addEventListener("click",runMultiCityCompare);

refresh();

/* ===== NEW: Heavy Rainfall Risk Detection =====
   All names are prefixed "rr" / "rainrisk" to avoid clashing with existing code.
   The browser only talks to Django (/rainfall-risk/api/); Django calls Open-Meteo
   and runs the risk algorithm (rainfall_detection/services.py). */
const rrState={controller:null,autoLoaded:false,bound:false,seq:0,lastCity:"",lastDate:""};
const RR_API_URL="/rainfall-risk/api/";
const RR_TIMEOUT_MS=25000;

function rrSetStatus(message,isError=false,loading=false){
 const el=$("rrStatus");if(!el)return;
 el.textContent="";
 if(loading){const s=document.createElement("span");s.className="rr-spinner";el.appendChild(s)}
 el.appendChild(document.createTextNode(message));
 el.classList.toggle("error",isError);
}
function rrSetLoading(on){
 const btn=$("rrSearchBtn"),res=$("rrResults");
 if(btn){btn.disabled=on;btn.textContent=on?"Checking…":"Check rainfall risk ↗"}
 if(res)res.classList.toggle("rr-loading",on);
}
async function rrFetchRisk(city,date){
 // Cancel any request still in flight so an older response can never overwrite a newer one.
 if(rrState.controller)rrState.controller.abort();
 const controller=new AbortController();rrState.controller=controller;
 let timedOut=false;const timer=setTimeout(()=>{timedOut=true;controller.abort()},RR_TIMEOUT_MS);
 try{
  const res=await fetch(RR_API_URL+"?city="+encodeURIComponent(city)+(date?"&date="+encodeURIComponent(date):""),{signal:controller.signal,headers:{Accept:"application/json"}});
  let data=null;try{data=await res.json()}catch(_){}
  if(!res.ok)throw Error((data&&data.error)||`Request failed (${res.status}). Please try again.`);
  if(!data||!data.summary||!data.hourly)throw Error("The server returned an unexpected response.");
  return data;
 }catch(e){
  if(e.name==="AbortError"){if(timedOut)throw Error("The request timed out. Please try again.");const err=Error("superseded");err.superseded=true;throw err}
  if(e instanceof TypeError)throw Error("Could not reach the server. Check your connection and that Django is running.");
  throw e;
 }finally{clearTimeout(timer);if(rrState.controller===controller)rrState.controller=null}
}
function rrNum(v,d=1){return validNumber(v)?fmt(v,d):"—"}
function rrSetValue(id,value,unit){const el=$(id);if(!el)return;el.textContent=value;if(unit){const s=document.createElement("small");s.textContent=unit;el.appendChild(s)}}
function rrWindowText(w){
 if(!w||!w.start)return "No complete 3-hour window available";
 const f=t=>String(t).replace("T"," ");return `Peak 3-hour window: ${f(w.start)} → ${f(w.end)}`;
}
function rrRender(data){
 const s=data.summary,loc=data.location||{};
 const category=s.risk_category||"Unknown";
 $("rrResults").hidden=false;
 const banner=$("rrRiskBanner");
 banner.className="rr-risk-banner rr-"+category.toLowerCase();
 $("rrLocation").textContent=[loc.name,loc.admin1,loc.country].filter(Boolean).join(", ")||"—";
 $("rrWindowText").textContent=rrWindowText(s.max_3h_window);
 $("rrRiskCategory").textContent=category;
 const score=$("rrRiskScore");score.textContent=validNumber(s.risk_score)&&s.risk_score>0?String(s.risk_score):"—";
 if(score.textContent!=="—"){const u=document.createElement("span");u.textContent=" / 4";score.appendChild(u)}
 $("rrConfidence").textContent=(data.mode==="replay"&&(!s.confidence||s.confidence==="Unknown"))?"n/a in replay":(s.confidence||"—");
 rrSetValue("rrRain24",rrNum(s.expected_rain_24h_mm),"mm");
 $("rrRain72").textContent="Next 72 h: "+(validNumber(s.expected_rain_72h_mm)?rrNum(s.expected_rain_72h_mm)+" mm":"—");
 rrSetValue("rrMax3h",rrNum(s.max_3h_mm),"mm");
 $("rrRisk3h").textContent="3-hour risk: "+(s.risk_3h||"—");
 rrSetValue("rrMax24h",rrNum(s.max_24h_mm),"mm");
 $("rrRisk24h").textContent="24-hour risk: "+(s.risk_24h||"—");
 rrSetValue("rrProbability",rrNum(s.max_probability,0),"%");
 $("rrQuality").textContent="Data quality: "+(validNumber(s.data_quality_pct)?rrNum(s.data_quality_pct,0)+"%":"—");

 const alerts=$("rrAlerts");alerts.textContent="";
 (data.alerts||[]).forEach(a=>{
  const box=document.createElement("div");box.className="rr-alert rr-"+String(a.level||"info").toLowerCase().replace(/[^a-z]/g,"");
  const t=document.createElement("b");t.textContent=a.title||"";const p=document.createElement("p");p.textContent=a.message||"";
  box.append(t,p);alerts.appendChild(box);
 });
 const recos=$("rrRecommendations");recos.textContent="";
 (data.recommendations||[]).forEach(r=>{const li=document.createElement("li");li.textContent=r;recos.appendChild(li)});
 rrRenderChart(data.hourly);
}
function rrRenderChart(h){
 const labels=(h.time||[]).map(t=>{const d=new Date(t);return Number.isNaN(d.getTime())?String(t):d.toLocaleString("en",{weekday:"short",hour:"numeric",hour12:true})});
 // Uses the existing chart() helper, which destroys any previous chart on the same canvas.
 chart("rrHourlyChart","bar",labels,[
  {type:"bar",label:"Hourly rainfall (mm)",data:h.precipitation,backgroundColor:"#2f5d7c",borderRadius:3,yAxisID:"y",order:3},
  {type:"line",label:"Rolling 3-hour total (mm)",data:h.rolling_3h,borderColor:"#f07c22",backgroundColor:"#f07c22",tension:.25,pointRadius:0,borderWidth:2,spanGaps:false,yAxisID:"y",order:1},
  {type:"line",label:"Rain probability (%)",data:h.probability,borderColor:"#8a5a6b",backgroundColor:"#8a5a6b",borderDash:[5,4],tension:.25,pointRadius:0,borderWidth:1.5,spanGaps:false,yAxisID:"y1",order:2}
 ],{
  plugins:{legend:{display:true,labels:{usePointStyle:true,boxWidth:7,font:{size:9}}}},
  scales:{
   x:{grid:{display:false},ticks:{color:"#7c7f74",font:{size:9},maxTicksLimit:12,maxRotation:0}},
   y:{beginAtZero:true,position:"left",title:{display:true,text:"mm",font:{size:9}},grid:{color:"#e4dfd1"},ticks:{color:"#7c7f74",font:{size:9}}},
   y1:{beginAtZero:true,max:100,position:"right",title:{display:true,text:"%",font:{size:9}},grid:{drawOnChartArea:false},ticks:{color:"#7c7f74",font:{size:9}}}
  }
 });
}
async function rrSearchRisk(){
 const input=$("rrCityInput");if(!input)return;
 const city=input.value.trim().replace(/\s+/g," ");
 if(!city){rrSetStatus("Enter a city name.",true);return toast("Enter a city name.")}
 if(city.length>100){rrSetStatus("City name is too long.",true);return}
 const seq=++rrState.seq;
 const dateEl=$("rrDateInput"),date=dateEl&&dateEl.value?dateEl.value:"";
 rrSetLoading(true);rrSetStatus(date?`Replaying ${date} for ${city}…`:`Analysing rainfall risk for ${city}…`,false,true);
 rrLoadMl(city,date,seq); // ML panel loads in parallel; its failure never breaks the main page
 try{
  const data=await rrFetchRisk(city,date);
  if(seq!==rrState.seq)return;
  rrRender(data);
  rrState.lastCity=city;rrState.lastDate=date;
  const loc=data.location&&data.location.name?data.location.name:city;
  rrSetStatus((date?`REPLAY of ${date} (archived actual rain) · `:"")+`Rainfall risk updated for ${loc} · ${new Date().toLocaleTimeString()}`);
 }catch(e){
  if(e.superseded||seq!==rrState.seq)return;
  rrSetStatus(e.message,true);toast(e.message);
 }finally{
  if(seq===rrState.seq)rrSetLoading(false);
 }
}
function rrInit(){
 if(rrState.bound)return;rrState.bound=true; // guarantees listeners are attached only once
 const btn=$("rrSearchBtn"),input=$("rrCityInput"),nav=document.querySelector('.nav[data-page="rainrisk"]');
 if(!btn||!input)return;
 btn.addEventListener("click",rrSearchRisk);
 const dEl=$("rrDateInput");if(dEl){const mx=new Date(Date.now()-7*86400000);dEl.max=mx.toISOString().slice(0,10)}
 rrChatInit();
 input.addEventListener("keydown",e=>{if(e.key==="Enter")rrSearchRisk()});
 // First visit: pre-fill with the dashboard's current city and run the check once.
 if(nav)nav.addEventListener("click",()=>{
  if(rrState.autoLoaded)return;rrState.autoLoaded=true;
  if(!input.value.trim())input.value=String(state.city||"").split(",")[0].trim();
  if(input.value.trim())rrSearchRisk();
 });
}

rrInit();
/* ----- NEW: ML panel, flood indicator, assistant ----- */
function rrPct(p){return validNumber(p)?(p*100<1&&p>0?"<1%":Math.round(p*100)+"%"):"—"}
function rrSetProb(prefix,p,thr,alert){
 $(prefix).textContent=rrPct(p);
 const bar=$(prefix+"Bar"),badge=$(prefix+"Badge");
 bar.style.width=Math.min(100,validNumber(p)&&thr?p/thr*100:0)+"%";
 bar.className=alert?"rr-alert-on":"";
 badge.textContent=alert?"ALERT: above alert level":"Below alert level";
 badge.className="rr-mini "+(alert?"rr-mini-on":"");
 $(prefix+"Thr").textContent="alert level "+rrPct(thr);
}
function rrDrivers(list){return (list||[]).slice(0,3).map(x=>`${x.share_pct}% ${x.group.toLowerCase()}`).join(", ")||"no single dominant factor"}
function rrRenderMl(data,seq){
 const ml=data.ml||{};
 if(!ml.available){
  $("rrMl6").textContent=$("rrMl24").textContent="—";$("rrMl6Bar").style.width=$("rrMl24Bar").style.width="0";
  $("rrMlNote").textContent=ml.reason||"ML prediction unavailable.";$("rrMlWhy").textContent="—";
  return rrRenderFlood(null);
 }
 rrSetProb("rrMl6",ml.prob_6h,ml.threshold_6h,ml.alert_6h);
 rrSetProb("rrMl24",ml.prob_24h,ml.threshold_24h,ml.alert_24h);
 const e=ml.explain&&ml.explain["24h"]||{};
 $("rrMlWhy").textContent=`Pushing risk up: ${rrDrivers(e.raises_risk)}. Keeping it down: ${rrDrivers(e.lowers_risk)}.`;
 let note=(ml.mode==="replay"?"Replay · conditions at ":"Live · conditions at ")+String(ml.asof).replace("T"," ")+(validNumber(ml.temp_next24_c)?` · predicted temperature in 24 h: ${ml.temp_next24_c} °C`:"");
 if(ml.actual){
  const a=ml.actual,hit=validNumber(a.rain_next_24h_mm)?(a.rain_next_24h_mm>=64.5?(ml.alert_24h?"✓ heavy rain happened and the model alerted":"✗ heavy rain happened but the model did NOT alert"):(ml.alert_24h?"✗ false alarm (no heavy rain)":"✓ no heavy rain, no alert")):"";
  note+=` · ACTUAL rain that followed: ${rrNum(a.rain_next_6h_mm)} mm in 6 h, ${rrNum(a.rain_next_24h_mm)} mm in 24 h. ${hit}`;
 }
 $("rrMlNote").textContent=note;
 rrRenderFlood(ml.flood);
}
function rrRenderFlood(f){
 [1,2,3].forEach(i=>{const el=$("rrFlood"+i);el.className=f&&f.level===i?"rr-step-on rr-step-"+i:""});
 $("rrFloodTitle").textContent=f?f.label:"—";$("rrFloodDesc").textContent=f?f.description:"";
 const ul=$("rrFloodReasons");ul.textContent="";
 (f&&f.reasons||[]).forEach(r=>{const li=document.createElement("li");li.textContent=r;ul.appendChild(li)});
}
async function rrLoadMl(city,date,seq){
 try{
  const res=await fetch("/ml/predict/?city="+encodeURIComponent(city)+(date?"&date="+encodeURIComponent(date):""),{headers:{Accept:"application/json"}});
  const data=await res.json().catch(()=>null);
  if(seq!==rrState.seq)return;
  if(!res.ok)throw Error((data&&data.error)||"ML prediction failed.");
  rrRenderMl(data,seq);
 }catch(e){if(seq===rrState.seq){rrRenderMl({ml:{available:false,reason:e.message}},seq)}}
}
function rrCsrf(){const m=document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);return m?decodeURIComponent(m[1]):""}
function rrChatAdd(text,who,meta){
 const log=$("rrChatLog"),d=document.createElement("div");d.className="rr-msg "+(who==="me"?"rr-me":"rr-bot");d.textContent=text;
 if(meta){const s=document.createElement("small");s.textContent=meta;d.appendChild(s)}
 log.appendChild(d);log.scrollTop=log.scrollHeight;return d;
}
async function rrChatAsk(q){
 q=(q||"").trim();if(!q)return;
 if(!rrState.lastCity){rrChatAdd("Search a city first, then ask your question.","bot");return}
 rrChatAdd(q,"me");$("rrChatInput").value="";$("rrChatSend").disabled=true;
 const wait=rrChatAdd("Thinking…","bot");
 try{
  const res=await fetch("/ml/chat/",{method:"POST",headers:{"Content-Type":"application/json","X-CSRFToken":rrCsrf()},body:JSON.stringify({city:rrState.lastCity,date:rrState.lastDate||"",question:q})});
  const data=await res.json().catch(()=>null);
  if(!res.ok)throw Error((data&&data.error)||"The assistant could not answer.");
  wait.textContent=data.answer;const s=document.createElement("small");s.textContent=data.source==="gemini"?"answered by Gemini from the model's numbers":"built-in answer from the model's numbers";wait.appendChild(s);
 }catch(e){wait.textContent=e.message}
 finally{$("rrChatSend").disabled=false;$("rrChatLog").scrollTop=$("rrChatLog").scrollHeight}
}
function rrChatInit(){
 const input=$("rrChatInput");if(!input)return;
 $("rrChatSend").addEventListener("click",()=>rrChatAsk(input.value));
 input.addEventListener("keydown",e=>{if(e.key==="Enter")rrChatAsk(input.value)});
 $("rrChatSuggest").addEventListener("click",e=>{const b=e.target.closest("button[data-q]");if(b)rrChatAsk(b.dataset.q)});
}

/* ----- NEW: Risk map (Leaflet) ----- */
const rmState={map:null,layer:null,bound:false,loaded:false};
function rmSetStatus(m,err=false){const el=$("rmStatus");el.textContent=m;el.classList.toggle("error",err)}
async function rmLoad(){
 const city=$("rmCityInput").value.trim().replace(/\s+/g," ");
 if(!city)return rmSetStatus("Enter a city name.",true);
 $("rmBtn").disabled=true;rmSetStatus("Building zone grid and fetching terrain + rain data…");
 try{
  const rd=$("rmDateInput").value;
  const res=await fetch("/ml/zones/?city="+encodeURIComponent(city)+(rd?"&date="+encodeURIComponent(rd):""),{headers:{Accept:"application/json"}});
  const data=await res.json().catch(()=>null);
  if(!res.ok)throw Error((data&&data.error)||"Could not build the risk map.");
  rmRender(data);rmState.loaded=true;
  rmSetStatus((data.mode==="replay"?`REPLAY of ${data.date} (archived actual rain) · `:"")+`Risk map for ${data.location.name} · updated ${new Date().toLocaleTimeString()}`);
 }catch(e){rmSetStatus(e.message,true)}
 finally{$("rmBtn").disabled=false}
}
function rmRender(data){
 if(typeof L==="undefined")return rmSetStatus("Map library failed to load (check internet).",true);
 const c=data.center;
 if(!rmState.map){rmState.map=L.map("rmMap").setView([c.lat,c.lon],11);L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:"© OpenStreetMap contributors"}).addTo(rmState.map)}
 rmState.map.invalidateSize();
 if(rmState.layer)rmState.layer.remove();
 rmState.layer=L.layerGroup().addTo(rmState.map);
 const tb=$("rmTable").querySelector("tbody");tb.textContent="";
 data.zones.forEach(z=>{
  const circle=L.circle([z.lat,z.lon],{radius:4300,color:z.color,fillColor:z.color,fillOpacity:.45,weight:2}).addTo(rmState.layer);
  const pop=document.createElement("div");const t=document.createElement("b");t.textContent=`${z.name}: ${z.level} (${z.score})`;pop.appendChild(t);
  pop.appendChild(document.createElement("br"));pop.appendChild(document.createTextNode(`Rain 24 h: ${rrNum(z.rain_24h_mm)} mm · Soil: ${rrNum(z.saturation_pct,0)}% · Elevation ${z.elevation_m} m · Slope ${z.slope_pct}%`));
  circle.bindPopup(pop);
  const tr=document.createElement("tr");
  const cells=[z.name,null,rrNum(z.rain_24h_mm)+" mm",rrNum(z.saturation_pct,0)+"%",z.elevation_m+" m",z.slope_pct+"%"];
  cells.forEach((v,i)=>{const td=document.createElement("td");if(i===1){const b=document.createElement("span");b.className="rr-badge rm-score";b.style.background=z.color;b.style.color=z.level==="Medium"?"#3b3000":"#fff";b.textContent=`${z.level} (${z.score})`;td.appendChild(b)}else td.textContent=v;tr.appendChild(td)});
  tb.appendChild(tr);
 });
 rmState.map.setView([c.lat,c.lon],11);
 const w=data.weights||{};$("rmWeights").textContent="Score weights: "+Object.entries(w).map(([k,v])=>`${k.replace("_"," ")} ${Math.round(v*100)}%`).join(" · ");
}
function rmInit(){
 if(rmState.bound)return;rmState.bound=true;
 const rdEl=$("rmDateInput");if(rdEl)rdEl.max=new Date(Date.now()-7*86400000).toISOString().slice(0,10);
 const nav=document.querySelector('.nav[data-page="riskmap"]');
 $("rmBtn").addEventListener("click",rmLoad);
 $("rmCityInput").addEventListener("keydown",e=>{if(e.key==="Enter")rmLoad()});
 if(nav)nav.addEventListener("click",()=>{
  if(!$("rmCityInput").value.trim())$("rmCityInput").value=rrState.lastCity||String(state.city||"").split(",")[0].trim();
  if(!$("rmDateInput").value&&rrState.lastDate)$("rmDateInput").value=rrState.lastDate;
  if(!rmState.loaded)rmLoad();else if(rmState.map)setTimeout(()=>rmState.map.invalidateSize(),50);
 });
}
rmInit();

/* ----- NEW: Model performance page ----- */
const mpState={bound:false,loaded:false};
function mpTable(id,headers,rows,boldRow){
 const t=$(id);t.textContent="";const thead=document.createElement("thead"),hr=document.createElement("tr");
 headers.forEach(h=>{const th=document.createElement("th");th.textContent=h;hr.appendChild(th)});thead.appendChild(hr);t.appendChild(thead);
 const tb=document.createElement("tbody");
 rows.forEach((r,i)=>{const tr=document.createElement("tr");if(i===boldRow)tr.className="mp-best";r.forEach(v=>{const td=document.createElement("td");td.textContent=v;tr.appendChild(td)});tb.appendChild(tr)});
 t.appendChild(tb);
}
function mpRainTable(id,res){
 const names=Object.keys(res.models),f=n=>res.models[n];
 let best=0,bs=-1;names.forEach((n,i)=>{if(f(n).f1>bs){bs=f(n).f1;best=i}});
 mpTable(id,["Model","Precision","Recall","F1","PR-AUC","Alert level","ms / prediction"],
  names.map(n=>[n,rrNum(f(n).precision,2),rrNum(f(n).recall,2),rrNum(f(n).f1,2),f(n).pr_auc!=null?rrNum(f(n).pr_auc,2):"—",f(n).threshold,f(n).ms]),best);
}
async function mpLoad(){
 try{
  const res=await fetch("/ml/metrics/",{headers:{Accept:"application/json"}});
  const data=await res.json().catch(()=>null);
  if(!res.ok)throw Error((data&&data.error)||"Could not load model results.");
  const m=data.metrics,c24=m.classification.y24,c6=m.classification.y6;
  $("mpBody").hidden=false;$("mpStatus").textContent=`Trained ${m.trained_at.replace("T"," ").slice(0,16)} UTC · train ${m.split.train}, tune ${m.split.validation}, test ${m.split.test} (the test year was never used for training or tuning)`;
  $("mpRain24Sub").textContent=`Target: ${m.targets.y24} · test events: ${c24.positives.test} of ${c24.test_rows.toLocaleString()} hours`;
  $("mpRain6Sub").textContent=`Target: ${m.targets.y6} · test events: ${c6.positives.test} of ${c6.test_rows.toLocaleString()} hours`;
  mpRainTable("mpRain24",c24);mpRainTable("mpRain6",c6);
  const tm=m.temperature.models,tn=Object.keys(tm);let tb=0,ts=1e9;tn.forEach((n,i)=>{if(tm[n].rmse<ts){ts=tm[n].rmse;tb=i}});
  mpTable("mpTemp",["Model","RMSE (°C)","MAE (°C)","ms / prediction"],tn.map(n=>[n,tm[n].rmse,tm[n].mae,tm[n].ms]),tb);
  mpTable("mpDataset",["City","Hourly rows","From","To","Elevation (m)"],data.dataset.map(d=>[d.city,d.rows.toLocaleString(),d.start,d.end,d.elevation]));
  const names=Object.keys(c24.models);
  chart("mpF1Chart","bar",names,[{label:"24 h heavy rain",data:names.map(n=>c24.models[n].f1),backgroundColor:"#2f5d7c",borderRadius:4},{label:"6 h heavy rain",data:c6?names.map(n=>c6.models[n]?c6.models[n].f1:null):[],backgroundColor:"#c9822b",borderRadius:4}],{scales:{x:{grid:{display:false},ticks:{font:{size:8},maxRotation:30}},y:{beginAtZero:true,max:1,title:{display:true,text:"F1",font:{size:9}}}},plugins:{legend:{display:true,labels:{usePointStyle:true,boxWidth:7,font:{size:9}}}}});
  const imp=Object.entries(m.feature_importance.y24).slice(0,10);
  chart("mpImpChart","bar",imp.map(x=>x[0]),[{label:"Importance (%)",data:imp.map(x=>x[1]),backgroundColor:"#8a5a6b",borderRadius:3}],{indexAxis:"y",plugins:{legend:{display:false}},scales:{x:{beginAtZero:true,grid:{color:"#e4dfd1"}},y:{grid:{display:false},ticks:{font:{size:9}}}}});
  $("mpNote").textContent="These numbers were measured by code on data the model never saw. Heavy rain is rare, so accuracy is misleading; precision (how many alerts were real), recall (how many storms were caught), F1 (balance) and PR-AUC (overall rare-event quality) are reported instead. Data: ERA5 reanalysis via Open-Meteo, not raw station readings.";
  mpState.loaded=true;
 }catch(e){$("mpStatus").textContent=e.message;$("mpStatus").classList.add("error")}
}
function mpInit(){
 if(mpState.bound)return;mpState.bound=true;
 const nav=document.querySelector('.nav[data-page="modelperf"]');
 if(nav)nav.addEventListener("click",()=>{if(!mpState.loaded)mpLoad()});
}
mpInit();
/* ===== END NEW: Heavy Rainfall Risk Detection ===== */

/* ===== Per-tab routes: /forecast/, /riskmap/ ... so reload keeps the page ===== */
(function(){
 const navs=Array.from(document.querySelectorAll(".nav[data-page]"));
 const pages=navs.map(b=>b.dataset.page);
 const pathOf=p=>p==="overview"?"/":"/"+p+"/";
 const pageFromPath=()=>{const s=location.pathname.replace(/^\/+|\/+$/g,"");return pages.includes(s)?s:"overview"};
 let restoring=false;
 function show(p){const b=navs.find(x=>x.dataset.page===p);if(b&&!b.classList.contains("active")){restoring=true;b.click();restoring=false}}
 navs.forEach(b=>b.addEventListener("click",()=>{
  if(restoring)return;
  const url=pathOf(b.dataset.page);
  if(location.pathname!==url)history.pushState({page:b.dataset.page},"",url+location.search);
 }));
 window.addEventListener("popstate",()=>show(pageFromPath()));
 show(pageFromPath());
})();
(function(){const el=document.getElementById("rmMap");if(el&&window.ResizeObserver)new ResizeObserver(()=>{if(typeof rmState!=="undefined"&&rmState.map)rmState.map.invalidateSize()}).observe(el)})();
