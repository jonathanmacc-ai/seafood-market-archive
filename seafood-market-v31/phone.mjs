export function setupPhone(canvas,sound,choose,raise) {
  const el=id=>document.getElementById(id);
  const dialog=el('mobile'),button=el('phone'),rec=el('record'),stop=el('stop'),status=el('phoneNote'),
    preview=el('clip'),save=el('download'),input=el('code'),submit=el('applyCode');
  let video,url,timer,loading=false;
  const available=!!(canvas.captureStream&&window.MediaRecorder);
  if(!available){rec.disabled=true;rec.textContent='瀏覽器未支援錄影';}
  function toggle(){
    if(dialog.open){dialog.close();return;}
    if(button.hidden)return;
    if(video){finish();return;}
    raise(true);input.value='';
    dialog.showModal();
  }
  dialog.onclose=()=>{preview.pause();raise(false);};
  button.onclick=toggle;
  el('dismiss').onclick=toggle;
  el('switcher').onsubmit=async e=>{
    e.preventDefault();
    const entry=input.value.trim();
    const code=entry.toLowerCase()==='chen'?'Chen':entry;
    if(loading)return;
    if(!['001','Chen'].includes(code)){status.textContent='角色碼無效，請再試。';input.select();return;}
    loading=true;submit.disabled=rec.disabled=true;
    status.textContent='載入角色中…';
    try {
      await choose(code);
      status.textContent=code==='Chen'?'已切換至 Chen':'已切換至原角色';
      input.value='';input.blur();
    } catch(err){console.error(err);status.textContent='載入失敗，請再試。';}
    finally{loading=submit.disabled=false;rec.disabled=!available;}
  };
  function finish(){
    if(!video)return;
    clearInterval(timer);
    stop.hidden=true;
    if(video.state!=='inactive')video.stop();
  }
  stop.onclick=finish;
  rec.onclick=()=>{
    let stream;
    const clean=()=>{stream?.getTracks().forEach(t=>t.stop());clearInterval(timer);stop.hidden=true;video=null;};
    try {
      stream=canvas.captureStream(30);
      const audio=sound.capture?.();
      if(audio)stream.addTrack(audio);
      const mimeType=['video/mp4;codecs=avc1.42E01F,mp4a.40.2','video/mp4','video/webm;codecs=vp8,opus','video/webm']
        .find(type=>MediaRecorder.isTypeSupported(type));
      const recorder=new MediaRecorder(stream,mimeType?{mimeType}:{});
      const chunks=[];
      recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
      recorder.onstop=()=>{
        clean();
        if(chunks.length){
          const type=chunks[0].type||recorder.mimeType;
          if(url)URL.revokeObjectURL(url);
          url=URL.createObjectURL(new Blob(chunks,{type}));
          preview.src=save.href=url;
          save.download='Market-'+Date.now()+(type.includes('mp4')?'.mp4':'.webm');
          save.hidden=preview.hidden=false;
          status.textContent='錄影完成，請下載儲存。';
        }else status.textContent='未能錄影，請再試。';
        if(!button.hidden&&!dialog.open)toggle();
      };
      recorder.start(1000);
      video=recorder;
      dialog.close();
      const start=performance.now();
      const counter=()=>{
        const t=Math.floor((performance.now()-start)/1000);
        stop.textContent='■  停止  '+[Math.floor(t/60),t%60].map(i=>String(i).padStart(2,'0')).join(':');
      };
      stop.hidden=false;counter();timer=setInterval(counter,500);
    } catch(e){clean();status.textContent='瀏覽器未能啟動錄影。';}
  };
  return {toggle,finish,get recording(){return !!video;},get open(){return dialog.open;}};
}
