window.__D = (() => {
const nz=(x,d=0)=>x==null||isNaN(x)?d:x, sg=Math.sign;
const sma0=(a,n)=>{let s=0;for(let i=0;i<n;i++)s+=a[i];return s/n;};
const ema=(a,n,st=0)=>{const r=Array(a.length).fill(NaN);if(a.length<st+n)return r;let s=0;for(let i=st;i<st+n;i++)s+=a[i];r[st+n-1]=s/n;const k=2/(n+1);for(let i=st+n;i<a.length;i++)r[i]=a[i]*k+r[i-1]*(1-k);return r;};
const rma=(a,n,st)=>{const r=Array(a.length).fill(NaN);let s=0;for(let i=st;i<st+n;i++)s+=a[i];r[st+n-1]=s/n;for(let i=st+n;i<a.length;i++)r[i]=(r[i-1]*(n-1)+a[i])/n;return r;};
const rsi=(c,n)=>{const u=[0],d=[0];for(let i=1;i<c.length;i++){const x=c[i]-c[i-1];u.push(Math.max(x,0));d.push(Math.max(-x,0));}const a=rma(u,n,1),b=rma(d,n,1);return c.map((_,i)=>isNaN(a[i])?NaN:b[i]===0?100:a[i]===0?0:100-100/(1+a[i]/b[i]));};
const piv=(a,i,k,s)=>{if(i<2*k)return NaN;const x=a[i-k];if(isNaN(x))return NaN;for(let j=i-2*k;j<=i;j++){if(j===i-k)continue;if(isNaN(a[j]))return NaN;if(j<i-k?(a[j]-x)*s>0:(a[j]-x)*s>=0)return NaN;}return x;};
const jambe=(B,atr,x,conf)=>{const pv=[],ps=[];let d=1,ha=-1e10,ba=1e10,o0=NaN,o1=NaN,rt=NaN,tj=0,tb=0,cf=0,tc=0;const G=[];const nv=[23.6,38.2,50,61.8,78.6,100];
for(let i=0;i<B.length;i++){const [,o,h,l,c]=B[i];const a=nz(atr[i-1],h-l);const hi=x===1?h:-l,lo=x===1?l:-h;
if(d===1){if(hi>ha)ha=hi;else if(ha-lo>=3*a){d=-1;ba=lo;}}else if(lo<ba)ba=lo;else if(hi-ba>=3*a){d=1;ha=hi;pv.push(ba);ps.push(hi);if(pv.length>30){pv.shift();ps.shift();}}
while(pv.length&&pv[pv.length-1]>lo){pv.pop();const m=ps.pop();if(ps.length)ps.push(Math.max(ps.pop(),m));}
let g=0;if(pv.length){const p0=pv[pv.length-1],p1=Math.max(ps[ps.length-1],hi);ps[ps.length-1]=p1;const neuf=isNaN(o0)||p0!==o0||p1!==o1;o0=p0;o1=p1;const re=hi>=p1?c*x:lo;rt=neuf?re:Math.min(rt,re);if(neuf){tj=0;cf=0;}
for(let k=0;k<5;k++)if(k>=tj&&rt<=p1-(p1-p0)*nv[k]/100){tj=k+1;tb=i;cf=0;}
const L=p1-(p1-p0)*nv[Math.max(tj-1,0)]/100;const rg=tj>0&&c*x>L&&(c-o)*x>0;
if(i<B.length-1||conf){if(cf===0&&rg&&i-tb<=3){cf=1;tc=i;}else if(cf===1&&c*x-L<-0.25*a){cf=2;tc=i;}}
const zone=re<=(p0+p1)/2;let e=cf===1&&i-tc<=5?5:cf===2&&i-tc<=3?6:tj>0&&cf===0&&i-tb<=3?(rg?3:2):zone?4:0;let j=tj;if(e===0&&tj<5){j=tj+1;e=c*x-p1+(p1-p0)*nv[tj]/100<=a?1:0;}
g=x*((zone?200:0)+(p1-rt<2*a?100:0)+10*e+j);if(i===B.length-1)G.info={bas:x===1?p0:-p1,haut:x===1?p1:-p0,retrace:(p1-rt)/(p1-p0)*100};}
G.push(g);}return G;};
const calc=(B,conf)=>{const c=B.map(b=>b[4]),n=c.length-1;const e20=ema(c,20),e50=ema(c,50),R=rsi(c,14);const d=c[n]>e20[n]&&e20[n]>e50[n]?1:c[n]<e20[n]&&e20[n]<e50[n]?-1:0;
const ret=R.map(()=>NaN);{const H=[],L=[];for(let i=0;i<R.length;i++){const ph=piv(R,i,3,1),pl=piv(R,i,3,-1);if(nz(ph)>50){H.push(ph);if(H.length>10)H.shift();}if(!isNaN(pl)&&pl<50){L.push(pl);if(L.length>10)L.shift();}const nh=H.length>=3?H.reduce((a,b)=>a+b)/H.length:70,nb=L.length>=3?L.reduce((a,b)=>a+b)/L.length:30,x=R[i];ret[i]=isNaN(x)?NaN:Math.min(100,x>=50?(x-50)/(nh-50)*100:(50-x)/(50-nb)*100);}}
const e12=ema(c,12),e26=ema(c,26),M=c.map((_,i)=>e12[i]-e26[i]),S=ema(M,9,25),H=M.map((m,i)=>m-S[i]);let pic=NaN,q=0;const Q=[];for(let i=0;i<H.length;i++){const h=H[i],cr=h*H[i-1]<0;pic=isNaN(h)?pic:cr?Math.abs(h):Math.max(nz(pic),Math.abs(h));const v=isNaN(h)?0:sg(h)*(cr?50:1+Math.round(48*(1-Math.abs(h)/pic)));Q.push(Math.trunc(nz(v)));}q=Q[n];
const tr=B.map((b,i)=>i?Math.max(b[2]-b[3],Math.abs(b[2]-c[i-1]),Math.abs(b[3]-c[i-1])):b[2]-b[3]),A=rma(tr,14,0);
const J1=jambe(B,A,1,conf),J2=jambe(B,A,-1,conf);const G=[];const lus=[];
for(let i=0;i<c.length;i++){const r=R[i],x=r>50?-1:1,g=Math.abs(x===1?J1[i]:J2[i]);lus.push(x*((ret[i]>=90?1:0)+(Math.abs(r-50)>=16?2:0)+(g>199?4:0)));if(i<n-8){G.push(0);continue;}const so=Math.max(...B.slice(i-5,i+1).map(b=>b[2])),cr=Math.min(...B.slice(i-5,i+1).map(b=>b[3]));const pres=(x===1?c[i]-cr:so-c[i])<=1.5*A[i];let z=0,m=0,u=0;for(let k=0;k<6;k++){const e=nz(lus[i-k])*x;if(e>0&&(k===0||pres)){m=Math.max(m,e%2);u=Math.max(u,Math.trunc(e/2)%2);z=Math.max(z,Math.trunc(e/4));}}G.push(x*(g%200+200*z+400*m+800*u));}
return {d,v:R[n],rt:ret[n],b:sg(c[n]-B[n][1]),q,g:G[n],rsi:R,H,f1:J1.info,f2:J2.info,atr:A[n],e20:e20[n],e50:e50[n],c:c[n]};};
const fl=v=>v>0?'▲':v<0?'▼':'—',rd=x=>Math.floor(Math.abs(x)+0.5)*sg(x);
const fibT=g=>{const m=g>0?' LONG':' SHORT',k=Math.abs(g)%100;return k===0?'-':fl(sg(g))+' '+['23.6','38.2','50','61.8','78.6'][k%10-1]+'%  '+['attente','approche'+m,'zone touchee','PRET'+m,'zone'+m,'CONFIRME'+m,'invalide'][Math.trunc(k/10)]+(Math.trunc(Math.abs(g)/100)%2===1?' ~':'');};
const cases=r=>{const {d,v,rt,b,q,g}=r;const pc=Math.floor((Math.abs(q)-1)/0.49+0.5);const al=v>50?-1:1,f=g*al>0?Math.trunc(Math.abs(g)/200):0;const nb=((nz(rt)>=90||Math.trunc(f/2)%2===1)?1:0)+((Math.abs(v-50)>=16||Math.trunc(f/4)%2===1)?1:0)+((q*al<0&&pc>=15||q*al>0&&pc>99)?1:0)+f%2;
return [fl(d),rd(v)+' '+fl((v>50)===(nz(rt)<99.5)?1:-1)+' '+rd(rt)+'%',(v>=70?'▼ TROP HAUT ':v<=30?'▲ TROP BAS ':v>50?'▲ ':'▼ ')+Math.min(100,Math.floor(Math.abs(v-50)*5))+'%',fl(b),fl(q)+' '+pc+'%',fibT(g),nb<2?'-':(al===1?'LONG ':'SHORT ')+(nb===4?'PRET':nb+'/4')];};
const UT=['1','3','5','15','60','240','1D','1W'];
const ouvre=(sym)=>{const S={B:{},etat:{},pret:0};const ws=new WebSocket('wss://prodata.tradingview.com/socket.io/websocket?from=chart&type=chart');S.ws=ws;const env=o=>{const m=typeof o==='string'?o:JSON.stringify(o);ws.send('~m~'+m.length+'~m~'+m);};const ses={};ws.onmessage=ev=>{for(const p of ev.data.split(/~m~\d+~m~/)){if(!p)continue;if(p.startsWith('~h~')){env(p);continue;}let j;try{j=JSON.parse(p);}catch(x){continue;}if(j.session_id){env({m:'set_auth_token',p:[window.user.auth_token]});UT.forEach((u,i)=>{const cs='cs_'+Math.random().toString(36).slice(2,14);ses[cs]=u;S.B[u]=new Map();env({m:'chart_create_session',p:[cs,'']});env({m:'switch_timezone',p:[cs,'Europe/Paris']});env({m:'resolve_symbol',p:[cs,'sy1','='+JSON.stringify({symbol:sym,adjustment:'splits'})]});env({m:'create_series',p:[cs,'s1','sr1','sy1',u,i>5?300:5000,'']});});}else if(j.m==='timescale_update'||j.m==='du'){const u=ses[j.p[0]],d=j.p[1]||{};if(u&&d.s1)for(const x of d.s1.s||[])S.B[u].set(x.v[0],x.v);}else if(j.m==='series_completed'){S.etat[ses[j.p[0]]]='ok';}else if(/error/.test(j.m))S.etat.err=j.m;}};return S;};
const bars=(S,u)=>[...S.B[u].values()].sort((a,b)=>a[0]-b[0]);
const table=()=>{const ch=TradingViewApi.activeChart();const o=ch.getStudyById(ch.getAllStudies().find(s=>/^TABLEAU/.test(s.name)).id);const g=(o._study||o).graphics().dwgtablecells();const T={};const vis=(m)=>{for(const v of m.values?m.values():m){if(v&&typeof v==='object'){if('text' in v||'t' in v&&'row' in v){const r=v.row??v.r,c=v.column??v.col??v.c;T[r+','+c]=String(v.text??v.t);}else vis(v.values?v:Object.values(v));}}};vis(g);return T;};
return {calc,cases,ouvre,bars,table,UT,rsi,ema};})();
