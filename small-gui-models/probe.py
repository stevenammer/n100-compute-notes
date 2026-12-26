import glob, json, re, subprocess, sys, time
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-U', 'transformers>=5.12', 'accelerate'], check=True)
import torch
from transformers import AutoProcessor, AutoModelForImageTextToText
from PIL import Image
D = glob.glob('/kaggle/input/**/tasks.json', recursive=True)[0].rsplit('/', 1)[0]
tasks, system = json.load(open(D + '/tasks.json')), open(D + '/system.txt').read()
print('gpu', torch.cuda.get_device_name(0) if torch.cuda.is_available() else None, len(tasks), 'tasks', flush=True)
for name in ('microsoft/Sico-GUI-0.8B', 'microsoft/Sico-GUI-2B', 'microsoft/Sico-GUI-4B'):
    try:
        proc = AutoProcessor.from_pretrained(name)
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        model = AutoModelForImageTextToText.from_pretrained(name, dtype=dtype, device_map='cuda:0').eval()
        hit = 0; rows = []
        for t in tasks:
            msgs = [{'role': 'system', 'content': [{'type': 'text', 'text': system}]},
                    {'role': 'user', 'content': [{'type': 'text', 'text': f"Task:\n{t['task']}\n\nHistory:\n"}, {'type': 'image', 'image': Image.open(f"{D}/{t['image']}").convert('RGB')}]}]
            x = proc.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors='pt', enable_thinking=True).to(model.device)
            a = time.time()
            with torch.no_grad(): y = model.generate(**x, max_new_tokens=600, do_sample=False)
            out = proc.decode(y[0][x['input_ids'].shape[1]:], skip_special_tokens=False)
            m = re.findall(r'"coordinate"\s*:\s*\[\s*(\d+)\s*,\s*(\d+)', out); ok = False
            if m and '"click"' in out:
                px, py = map(int, m[-1]); b = t['box']; ok = b[0] <= px <= b[2] and b[1] <= py <= b[3]
            hit += ok; rows.append(dict(t, ok=ok, seconds=round(time.time() - a, 2), out=out[-400:]))
        json.dump(rows, open(f"/kaggle/working/{name.split('/')[1]}.json", 'w'), indent=1)
        print('RESULT', name, f'{hit}/{len(tasks)}', 'median_s', sorted(r['seconds'] for r in rows)[len(rows) // 2], flush=True)
        del model; torch.cuda.empty_cache()
    except Exception as e:
        print('FAILED', name, repr(e)[:400], flush=True)
