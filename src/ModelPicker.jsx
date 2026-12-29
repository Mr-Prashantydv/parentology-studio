import React,{useEffect,useState} from 'react'
import {labels} from './tools'
import './model-picker.css'

// Mount with key={provider} so a late response cannot populate the other plan.
export default function ModelPicker({api,provider,model,onChange}){
 const [catalog,setCatalog]=useState(null)
 const [custom,setCustom]=useState(false)
 const [retry,refresh]=useState(0)
 useEffect(()=>{
   let active=true
   setCatalog(null)
   api('models/'+provider).then(data=>{if(active)setCatalog(data)})
     .catch(()=>{if(active)setCatalog({source:'error',models:[]})})
   return ()=>{active=false}
 },[provider,api,retry])
 const choices=catalog?.models||[]
 const manual=custom||!!(model&&catalog&&!choices.some(item=>item.id===model))
 const count=choices.length
 const status=!catalog?'Reading models…':catalog.source==='error'?'Model list unavailable.':
   count+(catalog.source==='cli'?' from '+labels[provider]:' saved choices · Plan access may vary')
 return <div className="modelPicker">
   <label>Model
     <select aria-label={'Model for '+labels[provider]} value={manual?'custom':model} onChange={e=>{
       const value=e.target.value
       setCustom(value==='custom')
       if(value!=='custom')onChange(value)
     }}>
       <option value="">Provider default</option>
       {!catalog&&model&&<option value={model}>{model}</option>}
       {choices.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
       <option value="custom">Custom model ID…</option>
     </select>
   </label>
   {manual&&(catalog||custom)&&<label>Custom model ID
     <input value={model} onChange={e=>{setCustom(true);onChange(e.target.value.trim())}}
       maxLength={91} placeholder="Provider default" spellCheck={false} autoCapitalize="none"/>
   </label>}
   <div className="modelInfo"><span aria-live="polite">{status}</span>
     <button type="button" disabled={!catalog} onClick={()=>refresh(x=>x+1)}
       title="Read the model list on this computer again">Refresh</button>
   </div>
 </div>
}
