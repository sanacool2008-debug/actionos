const {bundle}=require('@remotion/bundler')
const {renderMedia,selectComposition,renderStill,openBrowser}=require('@remotion/renderer')
const path=require('path'),fs=require('fs')
async function main(){
 const serveUrl=await bundle({entryPoint:path.resolve('src.jsx')})
 const browserExecutable=process.env.CHROME_BIN||null
 const puppeteerInstance=await openBrowser('chrome',{browserExecutable})
 const options={serveUrl,browserExecutable,puppeteerInstance}
 try{
 const composition=await selectComposition({...options,id:'Resolution05'})
 if(process.argv.includes('--preview')){
 fs.mkdirSync('tmp',{recursive:true})
 for (const [i,s] of require('./scenes.json').entries()){
 await renderStill({...options,composition,frame:Math.floor((s.start+s.dur*.84)*30),output:'tmp/p'+String(i).padStart(2,'0')+'.jpg',imageFormat:'jpeg',scale:0.25})
 }
 }else{
 let last=-1
 await renderMedia({...options,composition,outputLocation:'ActionOS.mp4',codec:'h264',audioCodec:'aac',audioBitrate:'224k',crf:17,x264Preset:'veryfast',concurrency:4, jpegQuality:93,onProgress:({progress})=>{const n=Math.floor(progress*100);if(n!==last){console.log(n+'%');last=n}}})
 }
 }finally{await puppeteerInstance.close({silent:true})}
}
main().catch(e=>{console.error(e);process.exit(1)})
