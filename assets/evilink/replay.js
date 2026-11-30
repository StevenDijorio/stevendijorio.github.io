/* Display the archived sample axis and receiver wall clock as separate timelines. */
(async function () {
  const el = id => document.getElementById(id);
  try {
    const response = await fetch('/assets/evilink/replay.txt');
    if (!response.ok) throw Error('Missing replay');
    const data = await response.json();
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const rate = data.rateHz, size = data.blockSize;
    const format = n => n.toLocaleString('en-US');
    const scenarios = Object.fromEntries(data.qualification.map(row => [row.case, row]));
    const explanations = {
      fault: 'Synthetic ECG · recorded host test',
      full_length: 'Synthetic fixture · zero-valued input',
      early_stop: 'Synthetic fixture · zero-valued input',
      swapped_plan_policy: 'Synthetic fixture · zero-valued input'
    };
    const arrivals = new Set(data.events.filter(event => event[1] === 'arrived').map(event => event[2]));
    const missingStart = data.receiver.findIndex(value => value === null);

    // Align arrivals by block identity on the source axis. The event log keeps receiver time.
    function drawPackets(start, end, n) {
      const canvas = el('packet-chart');
      const w = canvas.clientWidth, h = canvas.clientHeight;
      const scale = Math.min(devicePixelRatio || 1, 2);
      if (canvas.width !== Math.round(w * scale) || canvas.height !== Math.round(h * scale)) {
        canvas.width = Math.round(w * scale);
        canvas.height = Math.round(h * scale);
      }
      const ctx = canvas.getContext('2d');
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      ctx.clearRect(0, 0, w, h);
      ctx.font = '12px system-ui';
      if (mode !== 'fault') {
        ctx.fillStyle = '#d5dbea';
        ctx.fillText('No frame log for this fixture', 39, h / 2 + 4);
        return;
      }
      const x = i => 39 + (i - start) * (w - 47) / (end - start);
      for (let i = Math.floor(start / size) * size; i < Math.min(n, end); i += size) {
        const left = x(Math.max(start, i));
        const width = x(Math.min(i + size, n)) - left;
        if (width <= 3) continue;
        const arrived = arrivals.has(i);
        ctx.fillStyle = arrived ? '#9eafe6' : '#523e42';
        ctx.fillRect(left, h / 2 - 6, width - 2, 12);
        if (!arrived && width > 16) {
          ctx.fillStyle = '#ffe3bd';
          ctx.fillText('×', left + width / 2 - 4, h / 2 + 4);
        }
      }
    }
    let source, stored, total, matches, position, mode, playing = false, last = 0, frame;
    const canvases = [el('source-chart'), el('receiver-chart')];
    function setPlaying(value) {
      playing = value;
      el('play').textContent = value ? 'Pause' : 'Play';
      cancelAnimationFrame(frame);
      if (value) { last = performance.now(); frame = requestAnimationFrame(tick); }
    }
    function tick(now) {
      position = Math.min(total, position + (now-last)*rate*Number(el('speed').value)/1000);
      last = now;
      render();
      if (position >= total) setPlaying(false);
      else frame = requestAnimationFrame(tick);
    }
    function trace(canvas, samples, color, start, end, n) {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return;
      const dpr = Math.min(devicePixelRatio || 1, 2);
      if (canvas.width !== Math.round(w*dpr) || canvas.height !== Math.round(h*dpr)) {
        canvas.width = Math.round(w*dpr); canvas.height = Math.round(h*dpr);
      }
      const ctx = canvas.getContext('2d');
      ctx.setTransform(dpr,0,0,dpr,0,0);
      ctx.clearRect(0,0,w,h);
      const left = 39, right = w-8;
      const x = i => left+(i-start)*(right-left)/(end-start);
      const y = uv => h*.73 - uv*h*.00115;
      ctx.strokeStyle = '#354a5f'; ctx.lineWidth = .75;
      ctx.beginPath();
      for (let i = Math.ceil(start/125)*125; i<=end; i+=125) {
        ctx.moveTo(x(i),2); ctx.lineTo(x(i),h);
      }
      for (const uv of [0,500]) {
        ctx.moveTo(left,y(uv)); ctx.lineTo(right,y(uv));
        ctx.fillStyle='#c4d6e3'; ctx.font='11px system-ui'; ctx.fillText(String(uv),6,y(uv)+4);
      }
      ctx.stroke();
      ctx.beginPath(); ctx.lineWidth=1.8; ctx.strokeStyle=color;
      let connected=false, gapStart=null;
      for (let i=start; i<Math.min(end,n); i++) {
        const v=samples[i];
        if (v == null) {
          if (gapStart === null) gapStart=i;
          connected=false;
        } else {
          if (gapStart !== null) { shade(gapStart,i); gapStart=null; }
          if (connected && !(mode==='fault' && i===data.epochOffsets[1])) ctx.lineTo(x(i),y(v*.5));
          else ctx.moveTo(x(i),y(v*.5));
          connected=true;
        }
      }
      if (gapStart !== null) shade(gapStart,Math.min(end,n));
      ctx.stroke();
      function shade(a,b) {
        ctx.fillStyle='#513f43'; ctx.fillRect(x(a),1,x(b)-x(a),h-1);
        if (x(b)-x(a)>35) { ctx.fillStyle='#ffe3bd';ctx.fillText('Gap',x(a)+4,15); }
      }
    }
    function render() {
      const n = Math.floor(position), completed=Math.floor(n/size);
      const observed = Math.min(n,source.length);
      const received = matches[completed];
      const start = Math.max(0,n-rate*4), end=start+rate*4;
      trace(canvases[0],source,'#83e8d4',start,end,n);
      drawPackets(start,end,n);
      trace(canvases[1],stored,'#ffce89',start,end,n);
      el('axis-start').textContent=(start/rate).toFixed(1)+' s';
      el('axis-end').textContent=(end/rate).toFixed(1)+' s';
      el('timeline').value=n;
      const time=(n/rate).toFixed(2)+' / '+(total/rate).toFixed(1)+' s';
      el('time').textContent=time;
      el('timeline').setAttribute('aria-valuetext',time);
      el('acquired').textContent=format(observed);
      el('exact').textContent=received+' / '+Math.floor(observed/size);
      el('planned').textContent=total/size;
      const final=n===total;
      const policyOK=mode!=='swapped_plan_policy';
      const pass=observed===total && received===total/size && policyOK;
      el('verdict').textContent=final ? (pass?'Pass · acquisition complete':'Fail · '+({fault:'receiver gap',early_stop:'acquisition stopped early',swapped_plan_policy:'encoding policy mismatch'}[mode] || 'incomplete acquisition')) : ({fault: n > missingStart ? 'Gap found at 12 s' : 'Following the signal', full_length:'Checking the full run', early_stop:'Checking the planned length', swapped_plan_policy:'Checking the encoding'}[mode]);
      el('interpretation').textContent=final ? ({
        fault:'125 witnessed source samples have no receiver record at cutoff.',
        early_stop:'Every observed block matched. The planned final block was never acquired.',
        full_length:'All 10,000 planned samples formed exact blocks under the expected policy.',
        swapped_plan_policy:'All 80 blocks matched. The expected-policy criterion failed.'
      }[mode]) : ({fault: n > missingStart ? 'The input continues through the gap in storage.' : 'Compare the input with the stored trace.', early_stop:'Watch the final half-second of the 40-second plan.', full_length:'The fixture calls for 80 blocks in 40 seconds.', swapped_plan_policy:'The blocks match, but the plan requires a different encoding.'}[mode]);
    }
    function choose(initial=false) {
      setPlaying(false); mode=el('scenario').value;
      if (mode==='fault') { source=data.source; stored=data.receiver; total=source.length; }
      else {
        const row=scenarios[mode]; total=row.planned_positions;
        source=new Array(row.source_positions).fill(0);
        stored=new Array(row.observed_exact_blocks*size).fill(0);
      }
      matches=[0];
      for (let i=0;i<total;i+=size) {
        const exact=i+size<=source.length && source.slice(i,i+size).every((v,j)=>v===stored[i+j]);
        matches.push(matches[matches.length-1]+Number(exact));
      }
      el('basis').textContent=mode==='fault'?'Witnessed blocks in run':'Planned blocks in run';
      el('scenario-description').textContent=explanations[mode];
      el('inspect').textContent=mode==='fault'?'Find the gap':'Show outcome';
      el('packet-chart').setAttribute('aria-label', mode==='fault' ? 'Frame arrivals by source time. The block at 12 seconds has no logged arrival.' : 'No frame arrival log for this fixture.');
      el('timeline').max=total; position=initial?rate*3:0;
      render();
      if (!reduced.matches) setPlaying(true);
    }
    el('play').onclick=()=>{ if(position>=total) position=0; setPlaying(!playing); render(); };
    el('restart').onclick=()=>{ position=0; render(); setPlaying(!reduced.matches); };
    el('timeline').oninput=()=>{setPlaying(false);position=Number(el('timeline').value);render();};
    el('inspect').onclick=()=>{setPlaying(false);position=mode==='fault' ? Math.min(total, missingStart + rate*2) : total;render();};
    el('scenario').onchange=()=>choose();
    new ResizeObserver(render).observe(canvases[0]);
    choose(true);

    const events=data.events, eventRange=el('event-range'), cells=[], map=el('block-map');
    const labels={arrived:'Frame arrived',saved:'Durable witness',duplicate:'Duplicate retry',withheld:'Application ACK withheld',conflict:'Conflict rejected',damaged:'Damaged payload rejected'};
    const notes={
      arrived:'Original bytes reached the receiver. The durable witness follows the first storage commit.',
      saved:'The receiver recorded its first provable storage witness for this block.',
      duplicate:'An identical retry reused the stored record. The unique block count stayed the same.',
      withheld:'The host intentionally suppressed the outbound application ACK after storage. The sender retried the original frame.',
      conflict:'A different frame claimed an existing identity. The receiver rejected the conflicting content.',
      damaged:'The receiver rejected a payload with invalid length or CRC before assigning a trusted block identity.'
    };
    for(let i=0;i<data.source.length/size;i++) cells.push(map.appendChild(document.createElement('i')));
    eventRange.max=events.length-1;
    let eventIndex=0,eventFrame,eventPlaying=false;
    function showEvent(i) {
      eventIndex=i; eventRange.value=i;
      const [us,kind,start]=events[i], saved=new Set(events.slice(0,i+1).filter(e=>e[1]==='saved').map(e=>e[2]));
      const recovered=kind==='saved' && start===2625;
      cells.forEach((cell,b)=>{cell.dataset.saved=saved.has(b*size);cell.dataset.active=b*size===start;});
      el('event-label').textContent=(recovered?'Recovered block':labels[kind])+' · +'+(us/1e6).toFixed(3)+' s';
      let identity='';
      if(start!==null) {
        const second=start>=data.epochOffsets[1];
        identity='Epoch '+(second?'2':'1')+', starting sample '+format(start-(second?data.epochOffsets[1]:0))+'. ';
      }
      el('event-detail').textContent=identity+(recovered?'The original block arrived after restart and retained its original source position.':notes[kind])+' '+saved.size+' / '+cells.length+' blocks stored.';
      el('event-position').textContent=(i+1)+' / '+events.length;
      eventRange.setAttribute('aria-valuetext','Event '+(i+1)+', '+labels[kind]);
      el('prev').disabled=i===0; el('next').disabled=i===events.length-1;
      el('event-preset').value=recovered?'backfill':kind;
    }
    function stopEvents(){
      eventPlaying=false;cancelAnimationFrame(eventFrame);el('event-play').textContent='Play events';
    }
    el('event-play').onclick=()=>{
      if(eventPlaying){stopEvents();return;}
      if(eventIndex===events.length-1) showEvent(0);
      const origin=performance.now()-events[eventIndex][0]/1000;
      eventPlaying=true;el('event-play').textContent='Pause events';
      function update(now){
        let i=eventIndex;
        while(i+1<events.length && events[i+1][0]<=(now-origin)*1000)i++;
        if(i!==eventIndex)showEvent(i);
        if(i===events.length-1)stopEvents(); else eventFrame=requestAnimationFrame(update);
      }
      eventFrame=requestAnimationFrame(update);
    };
    el('prev').onclick=()=>{stopEvents();showEvent(Math.max(0,eventIndex-1));};
    el('next').onclick=()=>{stopEvents();showEvent(Math.min(events.length-1,eventIndex+1));};
    eventRange.oninput=()=>{stopEvents();showEvent(Number(eventRange.value));};
    el('event-preset').onchange=()=>{
      stopEvents();const kind=el('event-preset').value;
      const index=events.findIndex(e=>kind==='backfill'?e[1]==='saved' && e[2]===2625:e[1]===kind);
      if(index>=0)showEvent(index);
    };
    showEvent(0);

    const ageSelect=el('age-block');
    for (const [start,timely,late,missing] of data.ageBlocks) {
      const epoch=start>=data.epochOffsets[1]?2:1;
      const local=start-(epoch===2?data.epochOffsets[1]:0);
      const disposition=missing?'missing':timely && late?'mixed':late?'late':'timely';
      ageSelect.add(new Option('Epoch '+epoch+' · samples '+format(local)+'–'+format(local+size-1)+' · '+disposition, start));
    }
    function showAge(){
      const [,timely,late,missing]=data.ageBlocks[Number(ageSelect.value)/size];
      [...el('age-bar').children].forEach((bar,i)=>bar.style.width=([timely,late,missing][i]/size*100)+'%');
      el('age-reading').textContent=timely+' timely · '+late+' late · '+missing+' missing';
    }
    ageSelect.selectedIndex=data.ageBlocks.findIndex(row=>row[1]>0 && row[2]>0);
    ageSelect.onchange=showAge;
    showAge();
    el('locate-age').onclick=()=>{
      el('scenario').value='fault'; choose();setPlaying(false);
      position=Number(ageSelect.value)+size;
      render();el('timeline').focus();el('scope-name').scrollIntoView({block:'start'});
    };
    document.addEventListener('visibilitychange',()=>{if(document.hidden){setPlaying(false);stopEvents();}});
    reduced.addEventListener('change',()=>{if(reduced.matches){setPlaying(false);stopEvents();}});
  } catch (error) {
    el('verdict').textContent='Replay unavailable';
    el('notice').textContent='Reload to retry. The verified results and public data are available below.';
    console.error(error);
  }
})();
