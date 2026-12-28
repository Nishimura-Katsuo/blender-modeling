"use strict";
const $ = id => document.getElementById(id);
const setup = JSON.parse($("data").textContent);
$("data").remove();
const cv = $("cv");
const gl = cv.getContext("webgl2", {alpha:true, antialias:true, preserveDrawingBuffer:true});
const modes = ["clay","bands","cage","edges","fit","max","min","variation","stripes","normal","tangent"];
const paired = setup.scenes.length === 2;
const limitKey = {max:"limit",min:"limit",variation:"rate",normal:"travel",tangent:"travel"};
const clamp = (v,a,b) => Math.max(a,Math.min(v,b)), wrap = x => ((x%360+540)%360)-180;
const rad = Math.PI/180;
const vertex = `#version 300 es
precision highp float;
layout(location=0) in vec3 position;
layout(location=1) in vec3 normal;
layout(location=2) in vec4 bend;
layout(location=3) in vec4 second;
layout(location=4) in vec2 travel;
uniform vec3 target;
uniform vec4 view;
uniform vec3 zoom;
uniform bool continuous;
out vec3 N;
out vec4 fields;
out vec2 changes;
vec3 project(vec3 p){
 float nearD=view.y*p.x-view.x*p.y;
 return vec3(view.x*p.x+view.y*p.y,view.z*p.z-view.w*nearD,view.w*p.z+view.z*nearD);
}
void main(){
 gl_Position=vec4(project(position-target)*zoom,1.);
 N=project(normal);
 fields=continuous ? second : bend;
 changes=travel;
}`;
const fragment = `#version 300 es
precision highp float;
precision highp int;
in vec3 N;
in vec4 fields;
in vec2 changes;
uniform vec3 lamp;
uniform int mode;
uniform int valid;
uniform float scale;
uniform float phase;
out vec4 pixel;
vec3 signedRamp(float a){
 return mix(vec3(245,239,211), a<0.?vec3(35,92,194):vec3(200,44,26),clamp(abs(a),0.,1.))/255.;
}
vec3 gold(float t){
 return mix(vec3(20,26,47),vec3(255,192,43),clamp(t,0.,1.))/255.;
}
void main(){
 vec3 n=normalize(N);
 float diffuse=dot(n,lamp);
 vec3 color;
 if(mode==-1) color=vec3(.025,.112,.125);
 else if(mode==1) color=mix(vec3(.48,.36,.32),vec3(1.,.857,.748),smoothstep(.055,.095,diffuse));
 else if(mode==4) color=valid<1?vec3(194,48,170)/255.:gold(fields.z/scale);
 else if(mode==5||mode==6) color=valid<2?vec3(110./255.):signedRamp((mode==5?fields.x:fields.y)/scale);
 else if(mode==7) color=valid<3?vec3(110./255.):gold(fields.w/scale);
 else if(mode==8){
   vec3 r=reflect(vec3(0.,0.,-1.),n);
   float stripe=sin(25.132741*dot(r,lamp)+phase);
   color=mix(vec3(.11,.153,.184),vec3(.948,.975,.98),smoothstep(.38,.86,stripe));
 }else if(mode==9) color=signedRamp(changes.x/scale);
 else if(mode==10) color=gold(changes.y/scale);
 else{
   float bounce=.35+.65*max(0.,n.y);
   float fill=.155*max(0.,dot(n,normalize(vec3(-lamp.x*.8,.26,.85))));
   float spot=pow(max(0.,dot(n,normalize(lamp+vec3(0.,0.,1.0001)))),32.);
   color=pow(vec3(.067,.096,.12)*bounce+vec3(.91,.94,.99)*fill+
             vec3(.67,.644,.61)*max(0.,(diffuse+.08)/1.08)+vec3(.09)*spot,vec3(.455));
   if(mode==2||mode==3) color=.14+.86*color;
 }
 pixel=vec4(color,1.);
}`;
function program(){
 const p=gl.createProgram();
 for(const [kind,src] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
   const s=gl.createShader(kind);
   gl.shaderSource(s,src);gl.compileShader(s);
   if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
   gl.attachShader(p,s);gl.deleteShader(s);
 }
 gl.linkProgram(p);
 if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
 gl.useProgram(p);
 gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.enable(gl.SCISSOR_TEST);
 gl.clearColor(0,0,0,0);
 return Object.fromEntries(["target","view","zoom","continuous","lamp","mode","valid","scale","phase"]
                            .map(k=>[k,gl.getUniformLocation(p,k)]));
}
async function unpack(row){
 const bytes=Uint8Array.fromBase64 ? Uint8Array.fromBase64(row.payload)
                                   : Uint8Array.from(atob(row.payload), ch=>ch.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
 const raw=await new Response(stream).arrayBuffer();
 let offset=0;
 function take(Type,n){
   const a=new Type(raw,offset,n);
   offset+=n*4;
   return a;
 }
 const vao=gl.createVertexArray();
 gl.bindVertexArray(vao);
 function upload(type,value){
   const b=gl.createBuffer();
   gl.bindBuffer(type,b);gl.bufferData(type,value,gl.STATIC_DRAW);
   return b;
 }
 function attr(slot,width){
   upload(gl.ARRAY_BUFFER,take(Float32Array,width*row.vertices));
   gl.enableVertexAttribArray(slot);gl.vertexAttribPointer(slot,width,gl.FLOAT,false,0,0);
 }
 attr(0,3);attr(1,3);
 for(let i=0;i<row.fields;i++)attr(i+2,4);
 if(row.change)attr(4,2);
 const triangles=upload(gl.ELEMENT_ARRAY_BUFFER,take(Uint32Array,row.triangles*3));
 const edges=upload(gl.ELEMENT_ARRAY_BUFFER,take(Uint32Array,row.edges*2));
 gl.bindVertexArray(null);
 if(offset!==raw.byteLength)throw Error("Invalid mesh buffer length");
 return {row,vao,triangles,edges};
}
function surface(item,mode){
 const {row,vao,triangles,edges}=item;
 if(!s.layers&&!row.support)return;
 const lines=mode===2||mode===3;
 gl.bindVertexArray(vao);
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,triangles);gl.uniform1i(u.mode,mode);
 if(lines){gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1.,1.)}
 if(mode>=4&&mode<=7){
   let offset=0;
   for(const [status,count] of row.batches){
     gl.uniform1i(u.valid,(status>>(s.continuous?2:0))&3);
     gl.drawElements(gl.TRIANGLES,count,gl.UNSIGNED_INT,offset);
     offset+=count*4;
   }
 }else gl.drawElements(gl.TRIANGLES,row.triangles*3,gl.UNSIGNED_INT,0);
 if(lines){
   gl.disable(gl.POLYGON_OFFSET_FILL);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,edges);
   gl.uniform1i(u.mode,-1);gl.drawElements(gl.LINES,row.edges*2,gl.UNSIGNED_INT,0);
 }
 gl.bindVertexArray(null);
}
let u,assets,stateFrame=0,animFrame=0,running=false,s;
function panes(){
 const current=setup.scenes.length-1;
 if(s.layout==="pair")return [0,1];
 if(s.layout==="detail")return [current,current];
 return [s.layout==="before"?0:current];
}
function stacked(){return panes().length===2&&matchMedia("(max-width:740px)").matches}
function paneHeight(){return cv.clientHeight/(stacked()?2:1)}
function paint(){
 stateFrame=0;
 if(!assets)return;
 const w=Math.max(1,Math.round(cv.clientWidth*Math.min(2,devicePixelRatio)));
 const h=Math.max(1,Math.round(cv.clientHeight*Math.min(2,devicePixelRatio)));
 if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
 const panesNow=panes(), mode=modes.indexOf(s.mode);
 const a=s.yaw*rad, b=s.pitch*rad, c=s.light*rad, d=s.altitude*rad;
 gl.uniform4f(u.view,Math.cos(a),Math.sin(a),Math.cos(b),Math.sin(b));
 gl.uniform3fv(u.target,s.target);
 gl.uniform1i(u.continuous,s.continuous?1:0);
 gl.uniform3f(u.lamp,Math.sin(c)*Math.cos(d),Math.sin(d),Math.cos(c)*Math.cos(d));
 gl.uniform1f(u.phase,s.phase*rad);
 gl.uniform1f(u.scale,s[limitKey[s.mode]]||setup.fitLimit);
 const depth=2*setup.extent+Math.hypot(...s.target.map((x,i)=>x-setup.center[i]));
 for(const [j,scene] of panesNow.entries()){
   const vertical=stacked(),cols=vertical?1:panesNow.length,rows=vertical?2:1;
   const col=vertical?0:j,row=vertical?1-j:0;
   const x=Math.round(w*col/cols),width=Math.round(w*(col+1)/cols)-x;
   const y=Math.round(h*row/rows),height=Math.round(h*(row+1)/rows)-y;
   gl.viewport(x,y,width,height);gl.scissor(x,y,width,height);
   gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
   gl.uniform3f(u.zoom,2*height/(width*s.height),2/s.height,-1/depth);
   const pass=s.layout==="detail"&&j===0?0:mode;
   for(const item of assets[scene][pass===2?"cage":"surface"])surface(item,pass);
 }
 if(gl.getError()!==gl.NO_ERROR)failure(Error("Graphics error while drawing this asset."));
}

const numbers=["height","yaw","pitch","light","altitude","phase","limit","rate","travel"];
function validate(value){
 const v=structuredClone(value);
 if(!v||!modes.includes(v.mode)||!["pair","single","before","detail"].includes(v.layout)||
    !Array.isArray(v.target)||v.target.length!==3||
    ![...v.target,...numbers.map(k=>v[k])].every(Number.isFinite)||
    !["height","limit","rate","travel"].every(k=>v[k]>0)||
    typeof v.continuous!=="boolean"||typeof v.layers!=="boolean"||
    Math.abs(v.pitch)>90||Math.abs(v.altitude)>90)throw Error("Invalid camera, lighting or mode.");
 if((!paired&&["pair","before"].includes(v.layout))||(!setup.changes&&["normal","tangent"].includes(v.mode))||
    (!setup.compare&&v.continuous)||(!setup.supports&&!v.layers))throw Error("The saved view requires options absent from this export.");
 return v;
}
function record(){
 return JSON.stringify({version:1,frame:setup.frame,units:setup.units,state:s});
}
function message(text,bad=false){
 $("message").setAttribute("role",bad?"alert":"status");$("message").textContent=text;
}
function failure(e){
 running=false;cancelAnimationFrame(animFrame);
 message(e.message||String(e),true);console.error(e);
}
function legend(){
 const key=limitKey[s.mode];
 $("range").hidden=!key;
 if(key&&document.activeElement!==$("limit"))$("limit").value=s[key];
 let text="",swatch="";
 if(["max","min","normal"].includes(s.mode)){
   swatch="linear-gradient(to right,#235cc2,#f5efd3,#c82c1a)";
   text=s.mode==="normal"?"Inward · zero · outward  /  ±"+s.travel+" BU along the earlier normal":
        "Concave · zero · convex  /  ±"+s.limit+" per BU · gray means unreliable";
 }else if(["fit","variation","tangent"].includes(s.mode)){
   swatch="linear-gradient(to right,#141a2f,#ffc02b)";
   text=s.mode==="fit"?"Fit residual 0 to "+setup.fitLimit+" · magenta means missing support":
        s.mode==="variation"?"Peak change per edge length 0 to "+s.rate+" per BU² · gray means unreliable":
        "Motion along the earlier tangent plane 0 to "+s.travel+" BU";
 }else{
   text={clay:"Inspect the broad planes, then move the light across each join.",
         bands:"Live test bands. Watch for extra lines and abrupt breaks as the light moves.",
         stripes:"Watch for a kink or hesitation as the reflections cross a transition.",
         cage:"Posed control edges with mesh generators disabled. Check generated details separately.",
         edges:"Evaluated mesh edges at render subdivision. Triangulation diagonals are omitted."}[s.mode];
 }
 $("swatch").hidden=!swatch;$("swatch").style.background=swatch;
 $("legend").textContent=text;
}
function update(){
 if(!stateFrame)stateFrame=requestAnimationFrame(paint);
 $("mode").value=s.mode;$("layout").value=s.layout;
 $("layers").setAttribute("aria-pressed",String(s.layers));
 $("continuous").setAttribute("aria-pressed",String(s.continuous));
 $("continuous").hidden=!setup.compare||!["max","min","fit","variation"].includes(s.mode);
 $("space").classList.toggle("stack",panes().length===2);
 $("left").textContent=s.layout==="detail"?"Clay":s.layout==="single"?"Current":"Before";
 $("right").textContent=s.layout==="detail"?$("mode").selectedOptions[0].textContent:"Current";
 $("split").hidden=$("right").hidden=panes().length!==2;
 $("sweep").hidden=["max","min","fit","variation","normal","tangent"].includes(s.mode);
 $("sweep").textContent=running?"Pause sweep":s.mode==="stripes"?"Sweep stripes":"Sweep light";
 $("sweep").setAttribute("aria-pressed",String(running));
 $("reading").textContent="Turn "+s.yaw.toFixed(1)+"°   Tilt "+s.pitch.toFixed(1)+"°";
 $("light").value=s.light;$("az").textContent=s.light.toFixed(1)+"°";
 $("altitude").value=s.altitude;$("el").textContent=s.altitude.toFixed(1)+"°";
 $("zoom").value=Math.log2(setup.extent/s.height);
 $("mag").textContent=(setup.extent/s.height).toFixed(2)+"×";
 legend();
 if($("detail").open)$("settings").value=record();
}
function restore(v){
 const next=validate(v);
 stop();s=next;update();
}
function stop(){running=false;cancelAnimationFrame(animFrame)}
function zoom(factor){s.height=clamp(s.height/factor,setup.extent/512,setup.extent*4)}
function pan(dx,dy){
 const a=rad*s.yaw,b=rad*s.pitch;
 const right=[Math.cos(a),Math.sin(a),0];
 const up=[-Math.sin(a)*Math.sin(b),Math.cos(a)*Math.sin(b),Math.cos(b)];
 s.target=s.target.map((v,i)=>v+(dy*up[i]-dx*right[i])*s.height/paneHeight());
}
function orbit(dx,dy){s.yaw=wrap(s.yaw-dx*.4);s.pitch=clamp(s.pitch+dy*.4,-90,90)}
function bind(){
 $("scene").textContent="Frame "+setup.frame+" · "+setup.scenes.at(-1).surface.length+" surfaces";
 if(!paired)for(const v of ["pair","before"])document.querySelector('option[value="'+v+'"]').remove();
 $("layers").hidden=!setup.supports;
 if(!setup.changes)for(const v of ["normal","tangent"])document.querySelector('option[value="'+v+'"]').remove();
 $("layout").onchange=e=>{s.layout=e.target.value;update()};
 $("mode").onchange=e=>{stop();s.mode=e.target.value;update()};
 $("limit").onchange=e=>{
   const k=limitKey[s.mode],n=Number(e.target.value);
   if(k&&Number.isFinite(n)&&n>0)s[k]=n;
   e.target.value=s[k];update();
 };
 for(const k of ["layers","continuous"])$(k).onclick=()=>{s[k]=!s[k];update()};
 for(const k of ["light","altitude"])$(k).oninput=e=>{stop();s[k]=Number(e.target.value);update()};
 $("zoom").oninput=e=>{s.height=setup.extent/2**Number(e.target.value);update()};
 $("sweep").onclick=()=>{
   if(running){stop();update();return}
   running=true;let last=performance.now();
   function tick(now){
     if(!running)return;
     const dt=Math.min(100,now-last);last=now;
     if(s.mode==="stripes")s.phase=wrap(s.phase+dt*.16);
     else s.light=wrap(s.light+dt*.044);
     update();animFrame=requestAnimationFrame(tick);
   }
   animFrame=requestAnimationFrame(tick);
 };
 for(const b of $("angles").querySelectorAll("button"))b.onclick=()=>{
   [s.yaw,s.pitch]=b.dataset.angle.split(",").map(Number);update();
 };
 $("reset").onclick=()=>restore(setup.start);
 $("fit").onclick=()=>{
   s.target=setup.center.slice();s.height=setup.extent*1.06*Math.max(1,paneHeight()*(stacked()?1:panes().length)/cv.clientWidth);update();
 };
 $("save").onclick=()=>{
   stop();update();
   const a=document.createElement("a"),url=URL.createObjectURL(new Blob([record()],{type:"application/json"}));
   a.download="surface-view.json";a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
   message("Saved the view settings. Load this JSON in a compatible inspection of the same pose.");
 };
 $("recall").onclick=()=>$("file").click();
 $("file").onchange=async e=>{
   try{
     const f=e.target.files[0];if(!f)return;
     if(f.size>32768)throw Error("Choose a saved view JSON.");
     const v=JSON.parse(await f.text());
     if(v.version!==1||v.frame!==setup.frame||v.units!==setup.units)throw Error("Match the frame and scene units.");
     restore(v.state);message("View restored.");
   }catch(err){message(err.message,true)}finally{e.target.value=""}
 };
 $("detail").ontoggle=()=>{$("settings").value=record()};
 const pointers=new Map();
 cv.oncontextmenu=e=>e.preventDefault();
 cv.addEventListener("pointerdown",e=>{
   cv.focus({preventScroll:true});cv.setPointerCapture(e.pointerId);
   pointers.set(e.pointerId,[e.clientX,e.clientY,e.button===2||e.button===1||e.shiftKey]);
 });
 cv.onpointerup=cv.onlostpointercapture=cv.onpointercancel=e=>pointers.delete(e.pointerId);
 cv.onpointermove=e=>{
   const p=pointers.get(e.pointerId);if(!p)return;
   const dx=e.clientX-p[0],dy=e.clientY-p[1];
   if(pointers.size===2){
     const other=[...pointers.values()].find(t=>t!==p);
     zoom(Math.hypot(e.clientX-other[0],e.clientY-other[1])/Math.max(1,Math.hypot(p[0]-other[0],p[1]-other[1])));
     pan(dx/2,dy/2);
   }else if(p[2]||e.shiftKey)pan(dx,dy);else orbit(dx,dy);
   p[0]=e.clientX;p[1]=e.clientY;update();
 };
 cv.addEventListener("wheel",e=>{e.preventDefault();zoom(Math.exp(-e.deltaY*(e.deltaMode ? .027 : .00145)));update()},{passive:false});
 cv.ondblclick=()=>restore(setup.start);
 cv.onkeydown=e=>{
   const delta={ArrowLeft:[-9,0],ArrowRight:[9,0],ArrowDown:[0,9],ArrowUp:[0,-9]}[e.key];
   if(delta)(e.shiftKey?pan:orbit)(...delta);
   else if(e.key==="+"||e.key==="=")zoom(1.12);
   else if(e.key==="-")zoom(1/1.12);
   else if(e.key==="Home")restore(setup.start);else return;
   e.preventDefault();update();
 };
 cv.addEventListener("webglcontextlost",()=>failure(Error("Graphics context lost. Reload to resume.")));
 new ResizeObserver(()=>update()).observe(cv);
}
async function start(){
 if(!gl||!window.DecompressionStream)throw Error("Use a recent browser with WebGL 2 and gzip decompression.");
 u=program();s=validate(setup.start);
 const result=[],rows=[];
 for(const [j,scene] of setup.scenes.entries()){
   const bundle={surface:[],cage:[]};
   for(const type of ["surface","cage"]){
     for(const row of scene[type]){
       bundle[type].push(await unpack(row));delete row.payload;
       const {name,vertices,triangles,edges,reports}=row;
       rows.push({version:paired&&j===0?"Before":"Current",type,name,vertices,triangles,edges,reports});
     }
   }
   result.push(bundle);
 }
 assets=result;$("stats").textContent=JSON.stringify(rows,null,2);
 bind();message("");update();
}
start().catch(failure);
