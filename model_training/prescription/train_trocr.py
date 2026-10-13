"""Optional TrOCR fine-tuning on VERIFIED literal cropped-line transcriptions only.

Not the RxHandBD description_english labels. GPU/MPS recommended; CPU is slow.
"""
import argparse
import csv
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data'/'annotations'
MODEL=ROOT/'models'/'rxvision-trocr'
BASE='microsoft/trocr-base-handwritten'

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--epochs',type=int,default=3)
    p.add_argument('--batch-size',type=int,default=2)
    p.add_argument('--max-steps',type=int,default=-1)
    a=p.parse_args()
    import torch
    from PIL import Image
    from torch.utils.data import Dataset
    from transformers import TrOCRProcessor,VisionEncoderDecoderModel,Seq2SeqTrainer,Seq2SeqTrainingArguments
    for fn in ['train.csv','val.csv','test.csv']:
        if not (DATA/fn).is_file():raise SystemExit('Run prepare_splits.py before training. Missing '+fn)
    class Lines(Dataset):
        def __init__(self,file):
            with (DATA/file).open(encoding='utf-8',newline='') as f:self.rows=list(csv.DictReader(f))
        def __len__(self):return len(self.rows)
        def __getitem__(self,index):
            row=self.rows[index]
            with Image.open(DATA/'crops'/row['crop_file']) as im:
                pixels=processor(images=im.convert('RGB'),return_tensors='pt').pixel_values[0]
            # Tokenize only exact handwritten ground truth; not interpreted summaries.
            ids=processor.tokenizer(row['transcription'],max_length=96,padding='max_length',truncation=True).input_ids
            ids=[-100 if x==processor.tokenizer.pad_token_id else x for x in ids]
            return {'pixel_values':pixels,'labels':torch.tensor(ids,dtype=torch.long)}
    processor=TrOCRProcessor.from_pretrained(BASE)
    model=VisionEncoderDecoderModel.from_pretrained(BASE)
    model.config.decoder_start_token_id=processor.tokenizer.cls_token_id
    model.config.pad_token_id=processor.tokenizer.pad_token_id
    model.config.eos_token_id=processor.tokenizer.sep_token_id
    model.config.vocab_size=model.config.decoder.vocab_size
    model.generation_config.max_length=96
    train=Lines('train.csv');val=Lines('val.csv')
    if len(train)<10:raise SystemExit('Too few line labels; annotate more sources before fine-tuning.')
    MODEL.mkdir(parents=True,exist_ok=True)
    settings=Seq2SeqTrainingArguments(output_dir=str(MODEL/'checkpoints'),per_device_train_batch_size=a.batch_size,per_device_eval_batch_size=a.batch_size,num_train_epochs=a.epochs,max_steps=a.max_steps,learning_rate=5e-5,eval_strategy='epoch',save_strategy='epoch',save_total_limit=2,logging_steps=10,predict_with_generate=False,report_to='none',fp16=False,dataloader_num_workers=0)
    trainer=Seq2SeqTrainer(model=model,args=settings,train_dataset=train,eval_dataset=val)
    trainer.train()
    trainer.save_model(str(MODEL))
    processor.save_pretrained(str(MODEL))
    print('Model saved to',MODEL)
    print('IMPORTANT: Evaluate on held-out test prescriptions before use.')
if __name__=='__main__':main()

