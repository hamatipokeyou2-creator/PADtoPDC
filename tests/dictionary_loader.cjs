// Node-level regression for actual page loader and cache/failure behavior.
// This is not a substitute for browser recognition/QR tests.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'..');
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const code=html.slice(html.indexOf('const HEX256='),html.indexOf('let loadedDictionaryHash='));
const base=JSON.parse(fs.readFileSync(path.join(root,'dictionary.json'),'utf8'));
const arrayBuffer=b=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);
const bytes=Object.keys(base.image_pages).map(n=>arrayBuffer(fs.readFileSync(path.join(root,'dictionary-pages',String(n).padStart(3,'0')+'.png'))));
let meta=base, cache=null, calls=[], failPage=null, saves=0, opened=null;
globalThis.progress={textContent:''};
globalThis.fetch=async url=>{
 if(url==='dictionary.json')return {ok:true,json:async()=>meta};
 const n=Number(url.match(/dictionary-pages\/(\d+)\.png/)[1]);
 calls.push(n);
 if(n===failPage)return {ok:true,arrayBuffer:async()=>new ArrayBuffer(1)};
 return {ok:true,arrayBuffer:async()=>bytes[n-1]};
};
globalThis.storedDictionary=async record=>{if(record){cache=record;saves++}return cache};
globalThis.openAtlas=async()=>{throw Error('legacy atlas unexpectedly used')};
globalThis.dictionaryBlob=async()=>{throw Error('legacy atlas unexpectedly fetched')};
vm.runInThisContext(code);
globalThis.openPagedAtlas=async(m,pages)=>{
 const hashes=await verifyPageManifest(m);
 assert.equal(pages.length,hashes.length);
 for(let i=0;i<pages.length;i++)assert.equal(await hexHash(pages[i]),hashes[i]);
 opened=m.sha256;
};
(async()=>{
 assert(validDictionaryMeta(base));
 assert(!validDictionaryMeta({...base,image_pages:{}}));
 const m=JSON.parse(JSON.stringify(base));
 await getAtlas(); assert.equal(calls.length,bytes.length);assert.equal(saves,1);
 calls=[];await getAtlas();assert.equal(calls.length,0);assert.equal(saves,1);
 // Create changed bytes for fetch/cache test only; image dimensions are tested in Python.
 const n=bytes.length;
 const old=bytes[n-1]; bytes[n-1]=new Uint8Array([1,2,3,4]).buffer;
 m.image_pages[n]=await hexHash(bytes[n-1]);
 m.sha256=await hexHash(new TextEncoder().encode(Object.values(m.image_pages).join('\n')));
 meta=m;
 let r=await getAtlas();assert.deepEqual(calls,[n]);assert.equal(opened,m.sha256);assert.equal(saves,2);
 assert.equal(r[0].sha256,m.sha256);
 const bad=JSON.parse(JSON.stringify(m));
 bytes[n-1]=old;bad.image_pages[n]=base.image_pages[n];bad.sha256=base.sha256;
 meta=bad;failPage=n;calls=[];
 r=await getAtlas();assert.deepEqual(calls,[n]);assert.equal(r[0].sha256,m.sha256);
 assert.match(r[1],/保存版/);assert.equal(saves,2);assert.equal(cache.meta.sha256,m.sha256);
 meta=null;calls=[];
 r=await getAtlas();assert.equal(calls.length,0);assert.equal(r[0].sha256,m.sha256);
 console.log('OK: fresh pages, cache hit, single-page update, bad hash fallback and offline cache');
})().catch(e=>{console.error(e);process.exitCode=1});
