// HeroOverlay — Dave-approved overlay (2026-12-19 21:11 EST), templated.
// Background MUST be real moving video (<Video>/<OffthreadVideo> B-roll).
// A still plate with scale/push is a pulse, not motion — validator rejects it
// (native/overlay.py MOTION_RULE). Geometry mirrors render.py verbatim.
import {AbsoluteFill,Video,interpolate,useCurrentFrame,useVideoConfig} from 'remotion';
export type HeroOverlayProps={videoSrc:string;headline:string;sub:string;script:string;
  slug?:string;credit:string};
export const HeroOverlay=({videoSrc,headline,sub,script,slug='REVOICED · MISTER WHO',credit}:HeroOverlayProps)=>{
 const f=useCurrentFrame(); const {durationInFrames,fps}=useVideoConfig();
 const t=f/fps, p=f/durationInFrames, words=script.trim().split(/\s+/);
 const wi=Math.min(words.length-1,Math.floor(p*words.length)), lo=Math.max(0,wi-3);
 const big=t<3, hs=big?150:104, hy=big?210:180;
 return <AbsoluteFill style={{background:'#03060a',overflow:'hidden'}}>
  <Video src={videoSrc} style={{width:'100%',height:'100%',objectFit:'cover',
    filter:'saturate(1.12) contrast(1.06)'}}/>
  <div style={{position:'absolute',inset:0,background:
    'linear-gradient(rgba(3,6,10,.47),transparent 22%,transparent 60%,rgba(3,6,10,.88))'}}/>
  <div style={{position:'absolute',left:56,top:64,color:'#00ffa0',fontFamily:'Barlow Condensed',
    fontWeight:800,fontSize:54}}>NOU GEN NEWS</div>
  <div style={{position:'absolute',left:56,top:126,color:'#ffd25a',fontFamily:'JetBrains Mono',
    fontWeight:700,fontSize:26}}>{slug}</div>
  {headline.split('\n').map((line,j)=>{
    const reveal=Math.min(1,Math.max(0,(t-j*0.18)/0.45));
    return <div key={j} style={{position:'absolute',left:56,top:hy+j*(hs+6),color:'#fff',
      fontFamily:'Barlow Condensed',fontWeight:800,fontSize:hs,lineHeight:1,
      clipPath:`inset(0 ${(1-reveal)*100}% 0 0)`}}>{line}</div>;})}
  <div style={{position:'absolute',left:56,top:hy+2*(hs+6)+18,width:220,height:10,background:'#00ffa0'}}/>
  <div style={{position:'absolute',left:56,top:hy+2*(hs+6)+44,color:'#ffd25a',
    fontFamily:'JetBrains Mono',fontWeight:700,fontSize:34}}>{sub}</div>
  <div style={{position:'absolute',left:56,top:1460,width:968,fontFamily:'Barlow Condensed',
    fontWeight:800,fontSize:76,lineHeight:1.16,textTransform:'uppercase'}}>
    {words.slice(lo,wi+4).map((w,k)=><span key={k} style={{
      color:lo+k===wi?'#ffd25a':'#fff',textShadow:'2px 2px 0 #000'}}>{w} </span>)}</div>
  <div style={{position:'absolute',left:56,top:1780,display:'flex',gap:10}}>
    {Array.from({length:28}).map((_,k)=><div key={k} style={{width:24,height:12,
      background:k/28<p?'#00ffa0':'rgba(255,255,255,.27)'}}/>)}</div>
  <div style={{position:'absolute',left:56,top:1820,color:'#dcdcdc',fontFamily:'JetBrains Mono',
    fontSize:25}}>{credit}</div>
 </AbsoluteFill>;};
