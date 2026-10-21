"""Character and word edit distance for held-out literal OCR transcriptions."""
import argparse
import csv
from pathlib import Path

def edit(a,b):
    old=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        new=[i]
        for j,y in enumerate(b,1):new.append(min(new[-1]+1,old[j]+1,old[j-1]+(x!=y)))
        old=new
    return old[-1]

def scores(pairs):
    pairs=list(pairs)
    if not pairs:raise ValueError('No examples to evaluate')
    ch_err=sum(edit(gt,pred) for gt,pred in pairs)
    ch_count=sum(len(gt) for gt,_ in pairs)
    wd_err=sum(edit(gt.split(),pred.split()) for gt,pred in pairs)
    wd_count=sum(len(gt.split()) for gt,_ in pairs)
    return {'cer':ch_err/max(1,ch_count),'wer':wd_err/max(1,wd_count),'examples':len(pairs)}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--predictions',type=Path,required=True,help='CSV with ground_truth and prediction columns');a=p.parse_args()
    with a.predictions.open(encoding='utf-8',newline='') as f:
        rows=list(csv.DictReader(f))
    print(scores((r['ground_truth'],r['prediction']) for r in rows))

