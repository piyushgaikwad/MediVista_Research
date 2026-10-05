import argparse
import json
import math
from pathlib import Path
import torch
from model import TinyGPT

parser = argparse.ArgumentParser()
parser.add_argument('--data', default=str(Path(__file__).resolve().parent / 'dataset' / 'train.txt'))
parser.add_argument('--steps', type=int, default=300)
parser.add_argument('--batch-size', type=int, default=16)
parser.add_argument('--context', type=int, default=128)
parser.add_argument('--lr', type=float, default=3e-4)
args = parser.parse_args()

torch.manual_seed(42)
text = Path(args.data).read_text(encoding='utf-8')
if len(text) < (args.context + 2) * 5:
    raise SystemExit(f'Dataset too small: need at least {(args.context+2)*5} characters; add more training text.')
chars = sorted(set(text))
stoi = {c: i for i, c in enumerate(chars)}
ids = torch.tensor([stoi[c] for c in text], dtype=torch.long)
split = int(0.9 * len(ids))
train_data, val_data = ids[:split], ids[split:]
if len(val_data) <= args.context:
    raise SystemExit('Validation split is too small; add more text or reduce --context.')

def batch(data):
    starts = torch.randint(0, len(data) - args.context - 1, (args.batch_size,))
    x = torch.stack([data[s:s+args.context] for s in starts])
    y = torch.stack([data[s+1:s+args.context+1] for s in starts])
    return x.to(device), y.to(device)

def pick_device():
    if torch.backends.mps.is_available(): return 'mps'
    if torch.cuda.is_available(): return 'cuda'
    return 'cpu'

device = pick_device()
model = TinyGPT(len(chars), context_length=args.context).to(device)
optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr)
print(f'Device: {device} | vocabulary: {len(chars)} | parameters: {sum(p.numel() for p in model.parameters()):,}', flush=True)
for step in range(1, args.steps + 1):
    model.train()
    xb, yb = batch(train_data)
    _, loss = model(xb, yb)
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    optimizer.step()
    if step == 1 or step % 50 == 0 or step == args.steps:
        model.eval()
        with torch.no_grad():
            vx, vy = batch(val_data)
            _, val_loss = model(vx, vy)
        print(f'step {step:4d} | train loss {loss.item():.3f} | val loss {val_loss.item():.3f} | val perplexity {math.exp(min(val_loss.item(), 20)):.2f}', flush=True)
outdir = Path(__file__).resolve().parent / 'checkpoints'
outdir.mkdir(exist_ok=True)
torch.save({'model': model.cpu().state_dict(), 'chars': chars, 'context': args.context}, outdir / 'medivista_tinygpt.pt')
(outdir / 'metrics.json').write_text(json.dumps({'steps': args.steps, 'parameters': sum(p.numel() for p in model.parameters()), 'final_validation_loss': val_loss.item(), 'final_validation_perplexity': math.exp(min(val_loss.item(), 20))}, indent=2))
print('Saved checkpoints/medivista_tinygpt.pt')

