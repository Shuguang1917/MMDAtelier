import {colors,extract} from './monet.core.js';
self.onmessage=({data:{id,op,payload}})=>{
    try{self.postMessage({id,data:op==='extract'?extract(payload):colors(payload)})}
    catch(e){self.postMessage({id,error:e.message})}
};
