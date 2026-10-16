"""Split manual line labels by ORIGINAL document to prevent train/test leakage."""
import csv
import random
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data'/'annotations'

def split(seed=42):
    path=D/'labels.csv'
    if not path.exists(): raise SystemExit('No literal labels. Run the annotation app first.')
    with path.open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    rows=[r for r in rows if r.get('transcription','').strip() and (D/'crops'/r['crop_file']).is_file()]
    grouped=defaultdict(list)
    for row in rows: grouped[row['source_image']].append(row)
    keys=list(grouped); random.Random(seed).shuffle(keys)
    if len(keys)<10:raise SystemExit('At least 10 separately labeled source prescriptions are required before splitting.')
    n=len(keys); train_end=max(1,int(n*0.8)); val_end=max(train_end+1,int(n*0.9))
    for name,names in [('train',keys[:train_end]),('val',keys[train_end:val_end]),('test',keys[val_end:])]:
        with (D/f'{name}.csv').open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=['crop_file','source_image','transcription']);writer.writeheader()
            writer.writerows(row for k in names for row in grouped[k])
        print(name, 'prescriptions:',len(names),'line labels:',sum(map(lambda k:len(grouped[k]),names)))
if __name__=='__main__':split()

