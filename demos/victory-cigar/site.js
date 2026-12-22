(function(){
  var d=document,hdr=d.querySelector('.hdr');
  function onScroll(){hdr.classList.toggle('solid',window.scrollY>40)}
  onScroll();window.addEventListener('scroll',onScroll,{passive:true});

  // mobile menu
  var burger=d.querySelector('.burger'),menu=d.getElementById('menu');
  function setMenu(open){
    burger.setAttribute('aria-expanded',open);burger.setAttribute('aria-label',open?'Close menu':'Open menu');
    menu.hidden=!open;d.body.classList.toggle('lock',open);
    if(open){var f=menu.querySelector('a');f&&f.focus()}else{burger.focus()}
  }
  burger.addEventListener('click',function(){setMenu(menu.hidden)});
  menu.addEventListener('click',function(e){if(e.target.closest('a'))setMenu(false)});
  d.addEventListener('keydown',function(e){
    if(e.key==='Escape'){if(!menu.hidden)setMenu(false);closeLb()}
    if(e.key==='Tab'&&!menu.hidden){
      var f=[burger].concat([].slice.call(menu.querySelectorAll('a')));
      var i=f.indexOf(d.activeElement);
      if(e.shiftKey&&i<=0){e.preventDefault();f[f.length-1].focus()}
      else if(!e.shiftKey&&i===f.length-1){e.preventDefault();f[0].focus()}
    }
  });

  // live open/closed (Worcester time). Mon-Sat 12:00-02:00, Sun 13:00-02:00
  function nowET(){
    var p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',weekday:'short',hour:'numeric',minute:'numeric',hour12:false}).formatToParts(new Date());
    var o={};p.forEach(function(x){o[x.type]=x.value});
    var days={Sun:0,Mon:1,Tue:2,Wed:3,Thu:4,Fri:5,Sat:6};
    return {day:days[o.weekday],min:(parseInt(o.hour,10)%24)*60+parseInt(o.minute,10)};
  }
  var t=nowET(),openAt=function(day){return day===0?13*60:12*60};
  var isOpen,label,today=t.day;
  if(t.min<120){isOpen=true;today=(t.day+6)%7;label='Open now · until 2 AM'}
  else if(t.min>=openAt(t.day)){isOpen=true;label='Open now · until 2 AM'}
  else{isOpen=false;label='Opens at '+(t.day===0?'1 PM':'noon')}
  var live=d.querySelector('[data-live]');
  if(live){live.querySelector('b').textContent=label;live.classList.toggle('closed',!isOpen)}
  var td=d.querySelector('[data-today]');if(td)td.textContent=today===0?'1 PM to 2 AM':'Noon to 2 AM';
  var row=d.querySelector('.hours tr[data-d="'+today+'"]');if(row)row.classList.add('today');

  // reveal + count-up
  var io=new IntersectionObserver(function(es){es.forEach(function(e){
    if(!e.isIntersecting)return;e.target.classList.add('in');io.unobserve(e.target);
    var b=e.target.querySelector('[data-count]');if(b)count(b);
  })},{threshold:.15});
  d.querySelectorAll('.reveal').forEach(function(el){io.observe(el)});
  function count(b){
    var end=+b.dataset.count,suf=b.dataset.suffix||'',t0=null;
    if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    function step(ts){if(!t0)t0=ts;var k=Math.min(1,(ts-t0)/1400),v=Math.round(end*(1-Math.pow(1-k,3)));
      b.textContent=v.toLocaleString('en-US')+(k===1?suf:'');if(k<1)requestAnimationFrame(step)}
    requestAnimationFrame(step);
  }

  // bar tabs
  var tabs=[].slice.call(d.querySelectorAll('[role=tab]'));
  function sel(tab){
    tabs.forEach(function(x){var on=x===tab;x.setAttribute('aria-selected',on);x.tabIndex=on?0:-1;
      var p=d.getElementById(x.getAttribute('aria-controls'));p.hidden=!on;if(on){p.classList.remove('in');void p.offsetWidth;p.classList.add('in')}});
  }
  tabs.forEach(function(x,i){
    x.addEventListener('click',function(){sel(x)});
    x.addEventListener('keydown',function(e){
      if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();var n=tabs[(i+(e.key==='ArrowRight'?1:tabs.length-1))%tabs.length];sel(n);n.focus()}
    });
  });
  sel(tabs[0]);

  // lightbox
  var lb=d.querySelector('.lightbox'),lbImg=lb.querySelector('img'),lbCap=lb.querySelector('p'),last=null;
  d.querySelectorAll('.pol').forEach(function(p){p.addEventListener('click',function(){
    var i=p.querySelector('img');last=p;lbImg.src=i.src;lbImg.alt=i.alt;lbCap.textContent=p.querySelector('span').textContent;lb.hidden=false;d.body.classList.add('lock');lb.querySelector('.lb-x').focus();
  })});
  function closeLb(){if(lb.hidden)return;lb.hidden=true;d.body.classList.remove('lock');last&&last.focus()}
  lb.addEventListener('click',function(e){if(e.target===lb||e.target.closest('.lb-x'))closeLb()});
})();
