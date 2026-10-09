"""Research-only tiny Transformer inference. This is not a clinical model."""
from functools import lru_cache
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(tags=['Custom model research'])
ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / 'medivista_custom_transformer' / 'checkpoints' / 'medivista_tinygpt.pt'


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=160)
    max_new_characters: int = Field(default=80, ge=1, le=300)


@lru_cache(maxsize=1)
def load_model():
    import torch
    from medivista_custom_transformer.model import TinyGPT
    # Only load your own locally trained checkpoint. Never load an untrusted checkpoint.
    checkpoint = torch.load(CHECKPOINT, map_location='cpu', weights_only=True)
    chars = checkpoint['chars']
    model = TinyGPT(len(chars), context_length=int(checkpoint['context']))
    model.load_state_dict(checkpoint['model'])
    model.eval()
    return model, chars


@router.get('/model-lab/status')
def status():
    return {
        'checkpoint_available': CHECKPOINT.is_file(),
        'model': 'MediVista TinyGPT (trained from scratch)',
        'research_only': True,
        'notice': 'Not trained or validated for medical questions; use Ollama for current chatbot.',
    }


@router.post('/model-lab/generate')
def generate_text(request: GenerateRequest):
    if not CHECKPOINT.is_file():
        raise HTTPException(409, 'Model not trained yet. Run model training before inference.')
    try:
        import torch
        model, chars = load_model()
        table = {ch: i for i, ch in enumerate(chars)}
        if any(c not in table for c in request.prompt):
            raise HTTPException(422, 'Some prompt characters are not in the model training vocabulary. Try words from the training text.')
        seed = torch.tensor([[table[c] for c in request.prompt]], dtype=torch.long)
        with torch.no_grad():
            generated = model.generate(seed, max_new_tokens=request.max_new_characters)
        output = ''.join(chars[i] for i in generated[0].tolist())
        return {'generated_text': output, 'model': 'MediVista TinyGPT', 'research_only': True}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, f'Custom model inference error: {type(exc).__name__}') from exc

