"""Held-out literal-crop OCR evaluation (no training on the test set)."""
import argparse
import csv
from pathlib import Path
from model_training.prescription.evaluate import scores
ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data'/'annotations'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--model',default='models/rxvision-trocr');a=ap.parse_args()
    from PIL import Image
    import torch
    from transformers import TrOCRProcessor,VisionEncoderDecoderModel
    model_path=Path(a.model)
    processor=TrOCRProcessor.from_pretrained(str(model_path))
    model=VisionEncoderDecoderModel.from_pretrained(str(model_path)).eval()
    if torch.backends.mps.is_available():device='mps'
    else:device='cpu'
    model.to(device)
    with (D/'test.csv').open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
    pairs=[];pred_rows=[]
    for row in rows:
        with Image.open(D/'crops'/row['crop_file']) as im:
            pixels=processor(images=im.convert('RGB'),return_tensors='pt').pixel_values.to(device)
        with torch.inference_mode():ids=model.generate(pixels,max_new_tokens=96)
        pred=processor.batch_decode(ids,skip_special_tokens=True)[0]
        pairs.append((row['transcription'],pred));pred_rows.append({'crop_file':row['crop_file'],'ground_truth':row['transcription'],'prediction':pred})
    output=D/'test_predictions.csv'
    with output.open('w',encoding='utf-8',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=['crop_file','ground_truth','prediction']);wr.writeheader();wr.writerows(pred_rows)
    print('Held-out metrics:',scores(pairs));print('Predictions saved:',output)
if __name__=='__main__':main()
