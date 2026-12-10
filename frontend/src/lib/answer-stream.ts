export const progressMessages:Record<string,string>={
  complex:'Researching a multi-part question…',
  understanding:'Understanding your question…',retrieving:'Searching official sources…',
  drafting:'Preparing an explanation…',verifying:'Checking claims and citations…',
  translating:'Checking the translated answer…',saving:'Saving your conversation…',
};

export async function readAnswerStream<T>(response:Response,onProgress:(text:string)=>void,signal?:AbortSignal):Promise<T>{
  // Mixed-version deployments can still return the old, fully verified JSON response.
  if(response.headers.get('Content-Type')?.includes('application/json')){
    const answer=await response.json();if(!answer||typeof answer.status!=='string')throw new Error('Invalid answer response.');return answer as T;
  }
  if(!response.body)throw new Error('Streaming is unavailable. Please retry.');
  const reader=response.body.getReader();const decoder=new TextDecoder();let pending='';
  const abort=()=>{void reader.cancel().catch(()=>{});};signal?.addEventListener('abort',abort,{once:true});
  try{
    while(true){
      if(signal?.aborted)throw new DOMException('Cancelled','AbortError');
      const {value,done}=await reader.read();pending+=decoder.decode(value,{stream:!done});
      if(signal?.aborted)throw new DOMException('Cancelled','AbortError');
      if(pending.length>2*1024*1024)throw new Error('The response was too large to read safely.');
      let newline:number;
      while((newline=pending.indexOf('\n'))>=0){
        const line=pending.slice(0,newline);pending=pending.slice(newline+1);if(!line.trim())continue;
        const event=JSON.parse(line);
        if(event.type==='progress'&&progressMessages[event.stage])onProgress(progressMessages[event.stage]);
        if(event.type==='error')throw new Error(typeof event.message==='string'?event.message:'The response was interrupted.');
        if(event.type==='answer'&&event.answer&&typeof event.answer.status==='string')return event.answer as T;
      }
      if(done)throw new Error('Connection ended before the verified answer arrived. Retry or reopen the saved chat.');
    }
  }finally{signal?.removeEventListener('abort',abort);await reader.cancel().catch(()=>{});reader.releaseLock();}
}
