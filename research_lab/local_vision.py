"""Local-only comparison of rendered frames against the script's visual concepts."""
from pathlib import Path
import sys
import re
from .discovery import ROOT, INTENTS, score, UNSUITABLE
from .reel_search import aspect, full_hd, relevance

VISION = ROOT/'runtime/vision'
sys.path.insert(0,str(VISION))
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from tokenizers import Tokenizer

MODELS = VISION/'models'
BACKENDS = (('CLIP ViT-B/32', MODELS), ('CLIP ViT-B/16', MODELS/'patch16'))
WEIGHTS = ('tokenizer.json','text_model_quantized.onnx','vision_model_quantized.onnx')
CONTROL = {
    'empty':'an empty room or landscape with nobody in it',
    'unrelated':'an office meeting of adult coworkers in a conference room',
    'graphic':'a logo, graphic or screen with text and no family',
    'object':'a still life of unrelated objects, no people',
    'wedding':'an adult bride in wedding clothes at a marriage ceremony',
    'formal':'two people standing straight facing the camera for a formal portrait',
}
ALTERNATES = {
    'care':'a baby in the arms of a caregiver who comforts the baby',
    'study':'a father helping his child do homework from a textbook with a pencil at a desk',
    'school':'a mother getting a little girl dressed or packing her backpack',
    'affection':'a little child and dad close together cuddling and kissing',
    'play':'a dad spending quality time outdoors with his young children by his side',
    'time':'a clock showing the time on a wall',
    'attention':'an adult and a little kid looking at a book together',
}
OBJECTS = {'time','question'}


def norm(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-9)


def model(name,folder=MODELS):
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    opt.inter_op_num_threads=1
    return ort.InferenceSession(str(folder/(name+'_model_quantized.onnx')),sess_options=opt,providers=['CPUExecutionProvider'])


PORTRAIT_SCENES = {
    'care':'a mother supporting a child in her arms or looking after her sleeping child on her lap',
    'attention':'a parent sharing a picture book or talking on a video call with a child',
    'play':'a parent playing with their child at home, doing crafts or doing a chore together',
    'time':'close-up of a watch showing time passing or sand flowing through an hourglass',
    'question':'a colorful puzzle cube held in a hand close up against a plain background',
    'study':'hands packing school supplies, an open school bag, pencils and books',
    'school':'a little girl getting ready for school and tying her shoes',
}

def captions(intents,portrait=False,clips=(),folder=MODELS):
    tok=Tokenizer.from_file(str(folder/'tokenizer.json'))
    if hasattr(tok,'compile'):
        tok=tok.compile()
    text=model('text',folder)
    prompts={k:INTENTS[k][2] for k in intents}
    prompts.update(CONTROL)
    vectors=[]
    for k,prompt in prompts.items():
        group=[]
        variants=[prompt]+([ALTERNATES[k]] if k in ALTERNATES else [])
        if portrait and k in PORTRAIT_SCENES:variants.append(PORTRAIT_SCENES[k])
        for variant in variants:
            ids=np.asarray([tok.encode('a photo of '+variant).ids],dtype=np.int64)
            group.append(text.run(None,{'input_ids':ids})[0][0])
        vectors.append(norm(np.stack(group)).mean(axis=0))
    if not portrait:
        return list(prompts),norm(np.stack(vectors))
    # Compare the actual action in a listing alongside the broader script cue.
    # Only the cue selected by the search can receive this extra evidence.
    actions={}
    for clip in clips:
        if not clip.get('reel') or 'hold' in clip:continue
        ids=tok.encode('a photo of '+clip['title'].lower()).ids
        if len(ids)<=77:
            vec=text.run(None,{'input_ids':np.asarray([ids],dtype=np.int64)})[0][0]
            actions[clip['id']]=norm(vec)
    return list(prompts),norm(np.stack(vectors)),actions


def features(frame,full_view=False):
    with Image.open(frame) as im:
        original=im.convert('RGB')
        small=np.asarray(original.resize((32,32)).convert('L'),dtype=np.float32)
        crop=(ImageOps.pad(original,(224,224),method=Image.Resampling.BICUBIC,color=(123,117,104)) if full_view
              else ImageOps.fit(original,(224,224),method=Image.Resampling.BICUBIC))
        arr=np.asarray(crop,dtype=np.float32)/255
    x=(arr-np.array([.48145466,.4578275,.40821073],dtype=np.float32))/np.array([.26862954,.26130258,.27577711],dtype=np.float32)
    return x.transpose(2,0,1),small


def match(item, values, keys, intents, times):
    # Cosine similarities are ranking signals, never probabilities or legal clearance.
    avg=values.mean(axis=0)
    result={k:round(float(v),4) for k,v in zip(keys,avg)}
    title=item['title'].lower()
    object_request=item['target'] in OBJECTS or (item['target']=='seed' and bool(re.search('clock|puzzle',title)))
    eligible=[k for k in intents if (k in OBJECTS)==object_request]
    if not eligible or re.search(UNSUITABLE,title):
        return {'hold':'No appropriate visual cue'}
    if item.get('reel'):
        supported=[k for k in eligible if relevance(item.get('evidence',title).lower(),k)]
    else:
        supported=[k for k in eligible if score(title,k)]
    def rank(k):
        return result[k]+.015*(k in supported)+.004*(item['target']==k)
    chosen=max(eligible,key=rank)
    best=int(np.argmax(values[:,keys.index(chosen)]))
    margin=round(result[chosen]-max(result[k] for k in CONTROL),4)
    out=dict(match=chosen,similarity=result[chosen],margin=margin,scores=result,
             strongest_sample=times[best],**intents[chosen])
    if item['kind']=='photo' and chosen=='care' and 'affection' in supported and result['affection']>=result[chosen]-.04:
        out.update(match='affection',similarity=result['affection'],**intents['affection'])
        chosen='affection'
        margin=out['margin']=round(result[chosen]-max(result[k] for k in CONTROL),4)
    if object_request and (chosen!=item['target'] or re.search(r'child|girl|boy|kid|face|parent',title)):
        out['hold']='Symbolic shot needs review'
    elif margin<.012 or result[chosen]<.205:
        out['hold']='Weak match against unrelated scene descriptions'
    elif item['kind']=='broll' and chosen not in supported and chosen!=item['target']:
        out['hold']='Frames and source description suggest different actions'
    elif item['kind']=='photo' and chosen not in supported and chosen not in ('play','affection','attention'):
        out['hold']='Specific action unclear in the photo credit'
    return out


def verify(data, checks, folder):
    # Use one full text/vision pair per attempt. A weak match is not an error.
    attempts=[]
    for name,weights in BACKENDS:
        if not all((weights/f).is_file() for f in WEIGHTS):
            attempts.append({'name':name,'status':'unavailable'})
            continue
        try:
            result=_score(data,checks,folder,weights)
        except Exception as exc:
            if type(exc).__module__.startswith(('onnxruntime','tokenizers')) or isinstance(exc,(RuntimeError,OSError,ValueError)):
                attempts.append({'name':name,'status':'failed','error':type(exc).__name__})
                continue
            raise
        attempts.append({'name':name,'status':'completed'})
        data.update(vision_model=name,model_attempts=attempts)
        return result
    raise RuntimeError('Both local CLIP models are unavailable. No remote model was called. '+str(attempts))


def _score(data,checks,folder,weights):
    keys,txt=captions(data['intents'],folder=weights)
    if any(a.get('reel') for a in data['items']):
        _,portrait_txt,actions=captions(data['intents'],True,data['items'],weights)
    vision=model('vision',weights)
    by_id={s['id']:s for s in checks}
    known=[]
    results=[]
    for row in data['items']:
        item=dict(row)
        results.append(item)
        if 'hold' in item:continue
        check=by_id.get(item['id'],{})
        item['check']={k:v for k,v in check.items() if k!='samples'}
        if item['kind']=='news':
            if not check.get('played'):
                item['hold']='No moving frames with the publisher’s expected runtime'
            else:
                beat=next((b for b in data['beats'] if 'gender' in b['dialogue'].lower()),data['beats'][0])
                if 'beat' in item:beat=next(b for b in data['beats'] if b['beat']==item['beat'])
                item.update(beat=beat['beat'],cue=beat['start'],label='News context')
            continue
        samples=check.get('samples',[])
        portrait=item.get('reel',False)
        if portrait and check.get('error') and len(samples)!=5:
            item['hold']=check['error']
            continue
        if portrait and (aspect(item)!='9:16' or not full_hd(item.get('formats',[]))):
            item['hold']='Could not confirm both the advertised and decoded 9:16 formats'
            continue
        if len(samples)!=(5 if portrait else 3 if item['kind']=='broll' else 1) or (item['kind']=='broll' and not check.get('played')):
            item['hold']=check.get('error','Incomplete sample set')
            continue
        arrays,small=zip(*(features(folder/s['file']) for s in samples))
        item['sample_times']=[s['time'] for s in samples]
        item['contrast']=round(float(np.median([a.std() for a in small])),2)
        if item['contrast']<7:
            item['hold']='Blank or low contrast samples'
            continue
        if item['kind']=='broll':
            delta=max(float(np.abs(a-b).mean()) for a,b in zip(small,small[1:]))
            item['change']=round(delta,2)
            if delta<.45:
                item['hold']='No visible change between samples'
                continue
        em=norm(vision.run(None,{'pixel_values':np.stack(arrays)})[0])
        if portrait:
            whole=np.stack([features(folder/s['file'],True)[0] for s in samples])
            whole_em=norm(vision.run(None,{'pixel_values':whole})[0])
            em=norm(.55*whole_em+.45*em)
        similarities=em@(portrait_txt if portrait else txt).T
        if portrait and item['id'] in actions and item['target'] in data['intents']:
            idx=keys.index(item['target'])
            action_scores=em@actions[item['id']]
            item.update(cue_similarity=round(float(similarities[:,idx].mean()),4),
                        action_similarity=round(float(action_scores.mean()),4))
            similarities[:,idx]=.70*similarities[:,idx]+.30*action_scores
        item.update(match(item,similarities,keys,data['intents'],item['sample_times']))
        if item.get('context_only'):
            if 'hold' not in item:item['supplement']=True
            item['hold']=item['context_only']
        elif portrait and item.get('match')=='care':
            from .reel_search import care_evidence
            if not care_evidence(item['title']+' '+item.get('description','')):
                item['hold']='Caregiving action unconfirmed'
        if 'hold' in item:continue
        pooled=norm(em.mean(axis=0))
        duplicate=next((other for other,v in known if float(pooled@v)>.978),None)
        if duplicate:item['hold']='Near duplicate of '+duplicate
        else:known.append((item['id'],pooled))
    return results

