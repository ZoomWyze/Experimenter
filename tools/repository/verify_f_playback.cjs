// Workstation-only acceptance test for the six already configured Shanghai viewer clients.
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
const root = path.resolve(__dirname, '../..');
const clients = path.join(root, 'runs/f_stage_codex_20261223');
let out;
const longTest = process.env.F03_LONG_SIGNIN === '1';
const direct = process.env.F03_DIRECT === '1';
const matchViewport = process.env.F03_VIEWPORT === '1';
const started = () => Date.now();
function playbackAdvanced(a, z, media) {
  return !!(a && a.peer === z.peer && z.peer > 0 && a.pair === z.pair && z.pair &&
    [a,z].every(s => s.signaled && ['connected','completed'].includes(s.ice) &&
      s.protocol === 'udp' && s.port === media && s.width > 0 && s.height > 0 && s.paused === false) &&
    z.frames > a.frames && z.bytes > a.bytes && z.time > a.time);
}

function stageOf(log) {
  if (log.pass) return 'decoded_playback';
  if (!log.sockets.some(s => s.expected)) return 'no_matching_socket';
  if (!log.handshake.includes(101))
    return log.sockets.some(s => s.expected && s.closedAtMs == null && s.status == null)
      ? 'signaling_pending_at_deadline' : 'signaling_failed';
  return log.samples.some(s => s.pair) ? 'media_unverified' : 'ice_failed';
}
function save(name, data) {
  fs.writeFileSync(path.join(out, name + '.json'), JSON.stringify(data, null, 2), {flag:'wx'});
}
async function sampleUntilDeadline(log, readSample, budgetMs, now=started) {
  log.sampleBudgetMs=budgetMs;
  const deadline=now()+budgetMs;
  while(now()<deadline){
    const z=await readSample();
    z.signaled=log.handshake.includes(101);
    const previous=log.samples.at(-1);
    log.samples.push(z);
    if(playbackAdvanced(previous,z,log.media)){
      log.pass=true;
      break;
    }
  }
  log.stage=stageOf(log);
}
async function probe(browser, i) {
  const dir = path.join(clients, 'web', String(i));
  const server = http.createServer((req,res)=>{
    const url = req.url === '/' ? '/index.html' : req.url;
    if (url === '/favicon.ico') return res.writeHead(204).end();
    if (!/^\/(index\.html|assets\/[\w.-]+\.(js|css))$/.test(url)) return res.writeHead(404).end();
    const file = path.join(dir, url);
    if (!fs.existsSync(file)) return res.writeHead(404).end();
    let data=fs.readFileSync(file);
    if(matchViewport && url.endsWith('.js')){
      const js=data.toString('utf8');
      const marker='forceWSS:!1,width:1920,height:1080,fps:60,onStart:';
      if(js.split(marker).length!==2)return res.writeHead(500).end();
      data=Buffer.from(js.replace(marker,'forceWSS:!1,width:1280,height:720,fps:30,onStart:'));
      log.requestedViewport=[1280,720,30];
    }
    if (longTest && url.endsWith('.js')) {
      const js=data.toString('utf8');
      const marker='dN(){let t=1e4;S.Do.signInTimeout';
      if(js.split(marker).length!==2)return res.writeHead(500).end();
      data=js.replace(marker,'dN(){let t=35e3;S.Do.signInTimeout');
      log.signInOverrideMs=35000;
    }
    res.writeHead(200, {'Content-Type':url.endsWith('.js')?'text/javascript':url.endsWith('.css')?'text/css':'text/html'});
    res.end(data);
  });
  const log = {route:i, time:new Date().toISOString(), signal:49300+i, media:48100+i,
    sockets:[], handshake:[], errors:[], samples:[], direct, pass:false};
  const t0=started();
  let page;
  try {
    await new Promise((resolve,reject)=>{server.on('error',reject);server.listen(0,'127.0.0.1',resolve)});
    page = await browser.newPage({viewport:{width:1280,height:720}});
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Network.enable');
    const signalIds = new Map();
    cdp.on('Network.webSocketCreated', e=>{
      const u = new URL(e.url);
      const expected = u.hostname==='100.103.173.14' && Number(u.port)===log.signal && u.pathname==='/sign_in';
      const attempt={atMs:started()-t0,path:u.pathname,host:u.hostname,port:u.port,protocol:u.protocol,expected};
      log.sockets.push(attempt);
      if(expected)signalIds.set(e.requestId,attempt);
    });
    cdp.on('Network.webSocketHandshakeResponseReceived', e=>{
      const attempt=signalIds.get(e.requestId);
      if(attempt){
        attempt.status=e.response.status;
        attempt.handshakeAtMs=started()-t0;
        log.handshake.push(attempt.status);
      }
    });
    cdp.on('Network.webSocketClosed', e=>{
      const attempt=signalIds.get(e.requestId);
      if(attempt)attempt.closedAtMs=started()-t0;
    });
    cdp.on('Network.webSocketWillSendHandshakeRequest', e=>{
      const attempt=signalIds.get(e.requestId);
      if(attempt)attempt.requestAtMs=started()-t0;
    });
    cdp.on('Network.webSocketFrameError', e=>{
      if(signalIds.has(e.requestId))log.errors.push(e.errorMessage.slice(0,120));
    });
    page.on('pageerror', e=>log.errors.push(e.message.slice(0,120)));
    await page.addInitScript(()=>{
      window.testPeers=[];
      window.RTCPeerConnection=class extends RTCPeerConnection {
        constructor(...opts){super(...opts); window.testPeers.push(this)}
      }
    });
    await page.goto('http://127.0.0.1:'+server.address().port+'/',{timeout:8000});
    await page.waitForTimeout(1200);
    const button = page.locator('button:visible').first();
    if (!log.sockets.length && await button.count()) {
      log.button = await button.innerText();
      if (/start|connect|play|观看|启动|连接|播放/i.test(log.button) && !/disconnect|断开|stop/i.test(log.button))
        await button.click({timeout:3000});
    }
    // A failed attempt may leave a closed peer while another socket is still connecting.
    await sampleUntilDeadline(log,async()=>{
      await page.waitForTimeout(1000);
      const z=await page.evaluate(async()=>{
        const v=document.querySelector('video'), pcs=window.testPeers;
        const track=v?.srcObject?.getVideoTracks?.()[0];
        const pc=track ? pcs.find(p=>p.getReceivers().some(r=>r.track===track)) : pcs.at(-1);
        const stats={peer:pcs.indexOf(pc)+1,time:v?.currentTime,width:v?.videoWidth,height:v?.videoHeight,
          paused:v?.paused,ice:pc?.iceConnectionState};
        if(!pc)return stats;
        const report=await pc.getStats(), all=Array.from(report.values());
        const transport=all.find(s=>s.type==='transport' && s.selectedCandidatePairId);
        const pair=transport?report.get(transport.selectedCandidatePairId):all.find(
          s=>s.type==='candidate-pair' && s.nominated && s.state==='succeeded');
        if(pair){
          const remote=report.get(pair.remoteCandidateId);
          stats.protocol=remote?.protocol;stats.port=remote?.port;stats.pair=pair.id;
        }
        const video=all.find(s=>s.type==='inbound-rtp' && s.kind==='video' && s.framesDecoded &&
          track && s.trackIdentifier===track.id);
        if(video){stats.frames=video.framesDecoded;stats.bytes=video.bytesReceived;stats.codec=report.get(video.codecId)?.mimeType}
        return stats;
      });
      z.atMs=started()-t0;
      return z;
    },longTest?53000:16000);
    await page.screenshot({path:path.join(out,'route-'+i+'.png'),timeout:4000});
  } catch(e) {
    log.pass=false;log.stage='client_error';log.errors.push(e.message.slice(0,250));
  } finally {
    if(page)await page.close().catch(()=>{});
    server.closeAllConnections(); server.close();
    save('route-'+i,log);
  }
  console.log(i,log.stage,log.handshake,log.errors.slice(-1));
  return log.pass;
}
async function main(){
  const ids=process.argv.slice(2).map(Number);
  if(!ids.length || new Set(ids).size!==ids.length || !ids.every(i=>Number.isInteger(i)&&i>=1&&i<=6))
    throw Error('Specify unique route numbers in 1..6');
  const browserLib = require(require.resolve('playwright-core', { paths: [clients] }));
  const browser=await browserLib.chromium.launch({channel:'chrome',headless:true,
    args:['--autoplay-policy=no-user-gesture-required',...(direct?['--no-proxy-server']:[])]});
  let count=0;
  try{
    for(const i of ids)if(await probe(browser,i))count++;
  } finally { await browser.close() }
  save('summary',{ids,passed:count,total:ids.length});
  if(count!==ids.length)process.exitCode=1;
}
module.exports={sampleUntilDeadline,playbackAdvanced,stageOf};
if(require.main===module){
  out=fs.mkdtempSync(path.join(root, 'runs/f_browser_'));
  console.log(out);
  main().catch(e=>{save('error',{message:e.message.slice(0,240)});console.error(e.message.slice(0,240));process.exitCode=1});
}
