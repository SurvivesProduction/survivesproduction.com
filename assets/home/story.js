"use strict";
const $=s=>document.querySelector(s),body=document.body,vid=$('video'),stage=$('.stage'),story=$('#start'),swap=$('#swap'),play=$('#play'),cue=$('#cue'),articles=[...document.querySelectorAll('article')],route=$('.route'),fill=$('#fill');
const phone=matchMedia('(orientation:portrait)'),reduce=matchMedia('(prefers-reduced-motion: reduce)');
const key='survives-motion',cuts=[0,4,10.36,14.05,16.65,22.55,23.8,27.78,31.25,37.5,41],desktop=[0,.88,2.38,3.16,3.85,4.63,4.86,5.34,5.93,6.58,7],mobile=[0,.24,2.23,3.15,3.87,4.67,4.9,5.36,5.92,6.58,7];
let manual='',motion=false,loaded=false,auto=false,remember=0,timer=0,destination=0,raf=0,pending=false;
try{manual=localStorage.getItem(key)||''}catch{}
const clamp=(v,m)=>Math.max(0,Math.min(m,v)),len=()=>story.offsetHeight-stage.offsetHeight;
function table(){
 // The phone crosses Main Street between 1.1 and 6.8 seconds, in 0.4 viewports.
 return phone.matches?[[0,1.1,6.8,10.36,...cuts.slice(3)],[0,.22,.62,2.12,...mobile.slice(3)]]:[cuts,desktop];
}
function map(v,a,b){let i=1;while(i<a.length-1&&v>a[i])i++;return b[i-1]+(b[i]-b[i-1])*clamp((v-a[i-1])/(a[i]-a[i-1]),1)}
const timeFor=x=>map(x,...table().reverse()),posFor=s=>map(s,...table()),scene=t=>Math.max(0,cuts.findLastIndex(v=>v<=Math.min(40.99,t)));
// Keep the hero and the first film frame in the same stage during the handoff.
// The eased progress can reverse mid-transition or follow a large wheel step.
let reveal=0,goal=0,from=0,started=0,frame=0;
const smooth=x=>x*x*(3-2*x);
function introFrame(ms){
 const step=clamp((ms-started)/Math.max(110,780*Math.abs(goal-from)),1);
 reveal=from+(goal-from)*smooth(step);
 const f=reveal;
 const zoom=smooth(f),street=smooth(clamp((f-.13)/.87,1));
 stage.style.setProperty('--copy',1-smooth(clamp(f/.52,1)));
 stage.style.setProperty('--rise',(-38*zoom)+'px');
 stage.style.setProperty('--orbit',1-smooth(clamp((f-.19)/.71,1)));
 stage.style.setProperty('--dive',1+zoom*.58);
 stage.style.setProperty('--street',street);
 stage.style.setProperty('--arrive',1.087-.087*street);
 stage.style.setProperty('--caption',smooth(clamp((f-.62)/.38,1)));
 stage.classList.toggle('arrived',f>.999);
 if(step<1)frame=requestAnimationFrame(introFrame);else frame=0;
}
function entrance(t){
 const next=clamp(t/1.58,1);
 if(next===goal)return;
 from=reveal;goal=next;started=performance.now();
 if(frame)cancelAnimationFrame(frame);
 frame=requestAnimationFrame(introFrame)
}

function paint(t){
 const show=motion&&loaded&&t>.025;
 entrance(show?t:0);
 body.classList.toggle('playingStory',show);
 const i=scene(t);
 document.querySelectorAll('.flyby span').forEach((tag,j)=>{
   const a=clamp((t-35.63-j*.57)/1.65,1),q=a*a*(3-2*a);
   tag.hidden=!show||q<.22||q>.76;
   const w=Math.min(innerWidth,innerHeight*(phone.matches?9/16:16/9));
   const h=w*(phone.matches?16/9:9/16);
   tag.style.left=(innerWidth/2+(j?1:-1)*(124+184*q)*w/(phone.matches?934:1440))+'px';
   tag.style.top=(stage.offsetHeight/2+(60+720*q-405+71)*w/(phone.matches?934:1440))+'px';
 });
 articles.forEach((a,j)=>a.classList.toggle('on',show&&j===i&&!(t>34.5&&t<37.5)));
 const pct=100*posFor(t)/7;
 route.setAttribute('aria-valuenow',Math.round(pct));fill.setAttribute('stroke-dashoffset',100-pct);
 cue.textContent=t>=40?'Continue ↓':t>0?'Next scene ↓':'Scroll to explore ↓';
 if(window.v3paint)window.v3paint(t,show,i);
}
function pause(){auto=false;vid.pause();play.textContent='▶ Play story'}
function load(){
 if(vid.getAttribute('src'))return;
 vid.preload='auto';
 vid.src=phone.matches?'media/phone.mp4':'media/wide.mp4';
 vid.load();
 clearTimeout(timer);timer=setTimeout(()=>{if(!loaded&&motion)mode(false,true)},6500)
}
function seek(){
 pending=false;
 if(!motion||auto)return;
 destination=timeFor(clamp(scrollY/Math.max(1,len())*7,7));
 if(scrollY>=story.offsetHeight)return;
 if(destination>.025)load();
 if(loaded&&!vid.seeking&&Math.abs(vid.currentTime-destination)>.022)vid.currentTime=Math.min(40.96,destination);
 if(!loaded||destination<.025)paint(0);else if(!vid.seeking)paint(vid.currentTime);
}
function queue(){if(!pending){pending=true;requestAnimationFrame(seek)}}
vid.addEventListener('loadeddata',()=>{loaded=true;clearTimeout(timer);queue()});
vid.addEventListener('seeked',()=>{if(!auto&&motion){paint(destination<.025?0:vid.currentTime);if(Math.abs(vid.currentTime-Math.min(destination,40.96))>.045)queue()}});
vid.addEventListener('error',()=>{if(vid.getAttribute('src')&&motion)mode(false,true)});
function run(){
 if(!auto)return;
 const t=vid.currentTime;
 if(loaded){scrollTo(0,posFor(t)/7*len());paint(t)}
 requestAnimationFrame(run);
}
play.onclick=()=>{
 if(auto){pause();return}
 if(scrollY>=len()-3){scrollTo(0,0);if(loaded)vid.currentTime=0}
 auto=true;load();play.textContent='❚❚ Pause story';vid.play().then(run).catch(()=>{if(auto)mode(false,true)});
};
vid.onended=()=>{pause();scrollTo(0,len());paint(41)};
for(const ev of ['wheel','touchstart','pointerdown','keydown'])window.addEventListener(ev,e=>{
 // Clicks on the story's own buttons (narrator, calm switch, prev/next) must not stop autoplay.
 if(auto&&!(e.target&&e.target.closest&&e.target.closest('#play,#narr-btn,#swap,#prev,#cue,header,#tracker,#pops')))pause()
},{passive:true});
window.addEventListener('scroll',()=>{if(motion&&!auto)queue()},{passive:true});
function mode(want,keep){
 if(auto)destination=vid.currentTime;
 const before=motion,lower=scrollY>=story.offsetHeight-8,delta=scrollY-story.offsetHeight;
 let index=-1;
 if(keep&&!lower){
  if(before&&scrollY>5)index=scene(destination||vid.currentTime);
  if(!before)articles.forEach((a,i)=>{if(a.getBoundingClientRect().top<innerHeight*.64)index=i});
 }
 pause();motion=want;body.classList.toggle('motion',motion);swap.textContent=motion?'Calm version':'Motion version';swap.setAttribute('aria-pressed',String(!motion));
 if(!motion){cancelAnimationFrame(frame);from=reveal=goal=0;introFrame(performance.now()+1000);cancelAnimationFrame(raf);ctx.clearRect(0,0,800,696);clearTimeout(timer);body.classList.remove('playingStory');articles.forEach(a=>a.classList.remove('on'))}
 if(keep){
  if(lower)scrollTo(0,story.offsetHeight+delta);
  else if(index>=0){if(motion)scrollTo(0,posFor((cuts[index]+cuts[index+1])/2)*len()/7);else articles[index].scrollIntoView()}
  else scrollTo(0,0)
 }
 if(motion){queue();cancelAnimationFrame(raf);raf=requestAnimationFrame(twinkle)}
}
swap.hidden=false;swap.onclick=()=>{
 manual=motion?'calm':'motion';
 try{localStorage.setItem(key,manual)}catch{}
 mode(manual==='motion',true)
};
reduce.onchange=()=>{if(!manual)mode(!reduce.matches,true)};
phone.onchange=()=>{
 if(!motion)return;
 pause();loaded=false;vid.removeAttribute('src');vid.load();queue()
};
const canvas=$('canvas'),ctx=canvas.getContext('2d');
canvas.width=800;canvas.height=696;
let last=0;
function twinkle(ms){
 if(!motion)return;
 raf=requestAnimationFrame(twinkle);
 return; // v3: the live Orbit canvas replaces the dot twinkle
 if(document.hidden||reveal>.94||ms-last<40)return;
 last=ms;ctx.clearRect(0,0,800,696);
 for(let i=0;i<74;i++){
 const a=i*2.4+ms*.00012,r=100+44*(i%5),z=1+.16*Math.sin(a);
 ctx.beginPath();ctx.arc(400+Math.cos(a)*r*z,348+Math.sin(a)*r*.61*z,2.5*z,0,Math.PI*2);
 ctx.fillStyle=i%4?'#a9ddff':'#ffbd79';ctx.shadowColor=ctx.fillStyle;ctx.shadowBlur=8;ctx.fill()
 }
}
cue.onclick=e=>{e.preventDefault();pause();let t=timeFor(scrollY/len()*7);if(t>=40){$('#services').scrollIntoView();return}
 let i=scrollY<4?0:Math.min(9,scene(t)+1);scrollTo(0,len()*posFor((cuts[i]+cuts[i+1])/2)/7)};
$('#skip').onclick=e=>{e.preventDefault();pause();remember=scrollY;$('#contact').focus({preventScroll:true});$('#contact').scrollIntoView()};
$('#back').onclick=e=>{e.preventDefault();scrollTo(0,remember);swap.focus({preventScroll:true})};
$('#fields').hidden=!$('input:checked');
$('fieldset').onchange=()=>{$('#fields').hidden=false};
mode(!body.dataset.calm&&(manual?manual==='motion':!reduce.matches),false);

const samples=['A repair shop lists the appliance brands it services.','A homeowner requests a roof check from a phone.','Neighbors get a postcard after the job is done.','Noah handles hosting, updates and security.'];
const buttons=[...document.querySelectorAll('.planet')];
buttons.forEach((b,j)=>b.onclick=()=>{
 const open=b.getAttribute('aria-expanded')==='true';
 buttons.forEach(v=>v.setAttribute('aria-expanded','false'));
 b.setAttribute('aria-expanded',String(!open));
 $('#example').textContent=open?'':samples[j];
 $('#example').hidden=open;
});
