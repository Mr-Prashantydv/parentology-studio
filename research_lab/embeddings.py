"""Local image/text embeddings used in the editor and the offline lab."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
VISION = ROOT/'runtime/vision'
sys.path.insert(0,str(VISION))
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from tokenizers import Tokenizer

MODELS = VISION/'models'

def norm(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-9)


def model(name,folder=MODELS):
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    opt.inter_op_num_threads=1
    return ort.InferenceSession(str(folder/(name+'_model_quantized.onnx')),sess_options=opt,providers=['CPUExecutionProvider'])


def features(frame,full_view=False):
    with Image.open(frame) as im:
        original=im.convert('RGB')
        small=np.asarray(original.resize((32,32)).convert('L'),dtype=np.float32)
        crop=(ImageOps.pad(original,(224,224),method=Image.Resampling.BICUBIC,color=(123,117,104)) if full_view
              else ImageOps.fit(original,(224,224),method=Image.Resampling.BICUBIC))
        arr=np.asarray(crop,dtype=np.float32)/255
    x=(arr-np.array([.48145466,.4578275,.40821073],dtype=np.float32))/np.array([.26862954,.26130258,.27577711],dtype=np.float32)
    return x.transpose(2,0,1),small
