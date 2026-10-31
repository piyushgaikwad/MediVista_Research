"""Calculate transcription CER and WER from annotated CSV; no medical verification claims.

CSV columns: reference_text,predicted_text,reference_medicine,predicted_medicine
Medicine equality is exact normalized string matching on nonempty ground-truth rows.
"""
import csv
import argparse
import re


def edit_distance(a,b):
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        cur=[i]+[0]*len(b)
        for j,y in enumerate(b,1):
            cur[j]=min(cur[j-1]+1,prev[j]+1,prev[j-1]+(x!=y))
        prev=cur
    return prev[-1]


def evaluate(rows):
    chars=words=char_errors=word_errors=correct=with_gt=0
    for row in rows:
        reference=row['reference_text']; prediction=row['predicted_text']
        chars+=len(reference);char_errors+=edit_distance(reference,prediction)
        a=reference.split();b=prediction.split();words+=len(a);word_errors+=edit_distance(a,b)
        if row.get('reference_medicine','').strip():
            with_gt+=1
            correct+=int(row['reference_medicine'].strip().casefold()==row.get('predicted_medicine','').strip().casefold())
    return {'character_error_rate':char_errors/max(chars,1),
            'word_error_rate':word_errors/max(words,1),
            'exact_medicine_name_accuracy':(correct/with_gt if with_gt else None),
            'labeled_medicines':with_gt}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('csv_file')
    args=parser.parse_args()
    with open(args.csv_file,newline='',encoding='utf-8') as f: print(evaluate(list(csv.DictReader(f))))

