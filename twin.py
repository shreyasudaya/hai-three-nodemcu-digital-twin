"""Only timestamped receiver values enter this module."""
from collections import deque
from math import nan
TAGS = {'P1':'P1_TIT01','P2':'P2_SIT01','P3':'P3_LIT01'}
LIMITS = [0.25, 25, 200]
MODELS = ('chronos','persistence')
CHECKPOINT = 'amazon/chronos-t5-tiny@29d808298f1a62493e7b9a5e08529d0d930fa189'

class Chronos:
    def __init__(self):
        import torch
        from transformers import T5ForConditionalGeneration
        torch.set_num_threads(2)
        self.t = torch
        self.net = T5ForConditionalGeneration.from_pretrained('.model',local_files_only=True).eval()
        self.grid = torch.linspace(-15,15,4093)
        self.edges = (self.grid[1:] + self.grid[:-1])/2

    def __call__(self, histories):
        # Mean-scale bins, EOS, then median of the first-step numeric distribution.
        t = self.t
        with t.inference_mode():
            x = t.tensor(histories,dtype=t.float32)
            scale = x.abs().nanmean(1,keepdim=True)
            scale[~(scale>0)] = 1
            ids = (t.bucketize(x/scale,self.edges,right=True)+3).masked_fill(x.isnan(),0)
            eos = t.ones_like(ids[:,:1])
            ids = t.cat((ids,eos),1)
            logits = self.net(input_ids=ids,attention_mask=ids.ne(0).long(),
                              decoder_input_ids=eos*0,use_cache=False).logits[:,0,3:]
            ix = (logits.softmax(-1).cumsum(-1)<.5).sum(-1)
            return (self.grid[ix]*scale[:,0]).tolist()

class Twin:
    def __init__(self,predict):
        self.predict = predict
        self.history = {p:deque(maxlen=32) for p in TAGS}
        self.previous = {}

    def tick(self,i,held):
        # Preserve gaps. No backfill from a later observation.
        values = [held[p][1] if p in held and held[p][0]==i else None for p in TAGS]
        for p,v in zip(TAGS,values):
            self.history[p].append(nan if v is None else v)
        errors, decisions = {},{}
        for name in MODELS:
            pred = self.previous.get(name,[None]*3)
            err = [abs(a-b) if a is not None and b is not None else None
                   for a,b in zip(pred,values)]
            errors[name] = err
            decisions[name] = ('insufficient evidence' if None in err else
                               'attack' if any(e>l for e,l in zip(err,LIMITS)) else 'no attack')
        active = [k for k,v in enumerate(values) if v is not None and i>=7]
        future = [None]*3
        if active:
            inputs = [list(self.history[list(TAGS)[k]]) for k in active]
            for k,v in zip(active,self.predict(inputs)):
                future[k] = v
        self.previous = dict(chronos=future,persistence=values if i>=7 else [None]*3)
        return dict(next_state=self.previous,absolute_error=errors,security=decisions)
