// counting forwarder to the public RPC; control via files: /tmp.../mode (delay:ms | fail | pass)
const http=require('http'),fs=require('fs');
const UP='https://bsc-testnet-rpc.publicnode.com';
const log=fs.createWriteStream(__dirname+'/rpc.log',{flags:'a'});
http.createServer((req,res)=>{let b='';req.on('data',d=>b+=d);req.on('end',async()=>{
 let mode='pass';try{mode=fs.readFileSync(__dirname+'/mode','utf8').trim()}catch{}
 let ms;try{const j=JSON.parse(b);ms=(Array.isArray(j)?j:[j]).map(x=>x.method+(x.params&&x.params[0]&&typeof x.params[0]==='string'&&x.method.includes('Transaction')?':'+x.params[0].slice(0,10):'')).join(',')}catch{ms='?'}
 log.write(Date.now()+' '+mode+' '+ms+'\n');
 if(mode.startsWith('delay:'))await new Promise(r=>setTimeout(r,+mode.slice(6)));
 try{const j=JSON.parse(b);const one=Array.isArray(j)?j[0]:j;if(one.method==='eth_call')global.lc=Date.now();if(mode==='failsdk'&&one.method==='eth_getCode'&&Date.now()-(global.lc||0)<5000){res.statusCode=500;return res.end('boom')}}catch{}
 if(mode==='fail'){res.statusCode=429;return res.end('rate limited')}
 try{const r=await fetch(UP,{method:'POST',headers:{'content-type':'application/json'},body:b});res.statusCode=r.status;res.setHeader('content-type','application/json');let t=await r.text();if(mode==='badcode'){try{const j=JSON.parse(b);const one=Array.isArray(j)?j[0]:j;if(one.method==='eth_getCode'){const o=JSON.parse(t);o.result='0x6000';t=JSON.stringify(o)}}catch{}}res.end(t)}catch(e){res.statusCode=502;res.end(String(e))}
})}).listen(3999,'127.0.0.1');
