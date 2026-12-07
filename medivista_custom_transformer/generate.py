from pathlib import Path
import argparse
import torch
from model import TinyGPT
parser = argparse.ArgumentParser()
parser.add_argument('--prompt', default='Blood pressure')
parser.add_argument('--tokens', type=int, default=180)
args = parser.parse_args()
checkpoint = torch.load(Path(__file__).resolve().parent / 'checkpoints' / 'medivista_tinygpt.pt', map_location='cpu', weights_only=True)
chars = checkpoint['chars']
stoi = {c: i for i, c in enumerate(chars)}
model = TinyGPT(len(chars), context_length=checkpoint['context'])
model.load_state_dict(checkpoint['model'])
model.eval()
# Character vocabulary cannot represent unseen characters; fail clearly rather than silently replacing.
unknown = sorted(set(args.prompt) - set(chars))
if unknown:
    raise SystemExit('Prompt uses characters not in training vocabulary: ' + repr(unknown))
idx = torch.tensor([[stoi[c] for c in args.prompt]], dtype=torch.long)
out = model.generate(idx, max_new_tokens=args.tokens)
print(''.join(chars[i] for i in out[0].tolist()))
