#!/usr/bin/env python3
"""Gera uma imagem com o Meshy (nano-banana-pro) e guarda-a em art/meshy/ui/<nome>.png com o pedido ao lado
(<nome>.json: modelo, modo, proporção, prompt, referências, id da tarefa).

Uso:
  python3 tools/meshy_img.py <nome> --aspect=16:9 --prompt="..."            (text-to-image)
  python3 tools/meshy_img.py <nome> --aspect=4:3 --ref=a.png,b.png --prompt=@ficheiro.txt   (image-to-image)

--model=nano-banana-2 escolhe outro modelo (por omissão nano-banana-pro, 9 créditos; nano-banana-2 custa 6).
Se o PNG já existe não volta a pedir (cada imagem custa créditos). --force pede outra vez.
A chave fica com o CLI do Meshy (~/.config/meshy); este script nunca a lê nem a mostra.
"""
import json, os, subprocess, sys, urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'art', 'meshy', 'ui')
MESHY = os.environ.get('MESHY_CLI', '/home/claude/.npm/_npx/4bba5d0bb899d8c9/node_modules/.bin/meshy')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    opt = dict(a[2:].split('=', 1) if '=' in a else (a[2:], '1') for a in sys.argv[1:] if a.startswith('--'))
    name = args[0]
    os.makedirs(OUT, exist_ok=True)
    png = os.path.join(OUT, name + '.png')
    if (os.path.exists(png) or os.path.exists(png[:-4] + '.jpg')) and 'force' not in opt:
        print('já existe', png)
        return
    prompt = opt['prompt']
    if prompt.startswith('@'):
        prompt = open(prompt[1:]).read().strip()
    refs = [r for r in opt.get('ref', '').split(',') if r]
    aspect = opt.get('aspect', '1:1')
    mode = 'image-to-image' if refs else 'text-to-image'
    model = opt.get('model', 'nano-banana-pro')
    cmd = [MESHY, mode, 'create', '--ai-model', model, '--prompt', prompt, '--aspect-ratio', aspect,
           '--timeout', '900']
    if refs:
        cmd += ['--reference-image-urls', ','.join(os.path.abspath(r) for r in refs)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
    except Exception:
        print('falhou:', r.stdout[-800:], r.stderr[-800:])
        sys.exit(1)
    task = d.get('task', d) if isinstance(d, dict) else d
    urls = task.get('image_urls') or (d.get('result', {}) or {}).get('image_urls') or []
    if not urls:
        def find(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k == 'image_urls' and v: return v
                    f = find(v)
                    if f: return f
            if isinstance(o, list):
                for v in o:
                    f = find(v)
                    if f: return f
        urls = find(d) or []
    if not urls:
        print('sem imagem:', json.dumps(d)[:1500])
        sys.exit(1)
    urllib.request.urlretrieve(urls[0], png)
    tid = task.get('id') or ''
    meta = {'model': model, 'mode': mode, 'aspect': aspect, 'prompt': prompt,
            'refs': [os.path.relpath(os.path.abspath(x), ROOT) for x in refs], 'task_id': tid}
    json.dump(meta, open(os.path.join(OUT, name + '.json'), 'w'), indent=1, ensure_ascii=False)
    print('ok', png, tid)


if __name__ == '__main__':
    main()
