const test = require('node:test');
const assert = require('node:assert/strict');
const {sampleUntilDeadline, playbackAdvanced, stageOf} = require('../../tools/repository/verify_f_playback.cjs');

const sample = n => ({
  signaled:true, peer:2, pair:'selected', protocol:'udp', port:48101, ice:'connected',
  frames:30*n, bytes:5000*n, time:n, width:1280, height:720, paused:false,
});
function retryLog() {
  return {pass:false, sockets:[{expected:true,closedAtMs:5000},{expected:true}],
    errors:['previous attempt closed'], samples:[], handshake:[], media:48101};
}

test('late handshake succeeds after a failed first socket', async () => {
  const log=retryLog();
  let ms=0;
  await sampleUntilDeadline(log,async()=>{
    ms+=1000;
    if(ms<18000)return {ice:'closed'};
    if(ms===18000)log.handshake.push(101);
    return sample(ms/1000);
  },53000,()=>ms);
  assert.equal(ms,19000);
  assert.equal(log.stage,'decoded_playback');
});

test('an unfinished retry is distinguished from a closed socket', async () => {
  const log=retryLog();
  let ms=0;
  await sampleUntilDeadline(log,async()=>({ice:'closed',atMs:ms+=1000}),53000,()=>ms);
  assert.equal(log.samples.length,53);
  assert.equal(log.stage,'signaling_pending_at_deadline');
  log.sockets[1].closedAtMs=53000;
  assert.equal(stageOf(log),'signaling_failed');
});

test('rejects unrelated, stalled, or paused playback',()=>{
  for(const bad of [{peer:3},{pair:'old'},{protocol:'tcp'},{port:48102},{paused:true},
    {width:0},{time:1},{frames:30},{bytes:5000},{signaled:false},{ice:'closed'}]){
    assert.equal(playbackAdvanced(sample(1),{...sample(2),...bad},48101),false);
  }
});
