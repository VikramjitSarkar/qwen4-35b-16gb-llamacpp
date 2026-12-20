"""Compare MTP sources for Qwen4-35B-A3B on a 16 GB GPU. Python 3.9+, no packages needed.

    python test_mtp_sources.py

It starts llama-server once per setup, asks the same code and chat prompts 3 times, and reads llama.cpp's own timings.
Round 1: same GPU expert cache for every source.  Round 2: every source gets the biggest cache that still fits.
It stops if another llama.cpp is running or the GPU is already in use. It only ever closes the server it started.
"""
import argparse, hashlib, json, os, shutil, statistics, subprocess, sys, time, urllib.request
from pathlib import Path

HF = 'https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/MTP/'
SHA = {'q8': '09ee7bbed8eb6e8108c4d5eadbfb34f24e899a74ebae65a6675e7b0d660d7cf6',
       'q4': '7f8c0bb48b83d2cb25bc97d1106c6d751a8be588ef8dd4a109b18b15e86e33aa'}
PROMPTS = {
    'code': 'Write a complete single-file HTML page with Three.js (from a CDN) that shows a futuristic robot garage: a rotating platform, a simple robot made of boxes and cylinders, neon floor rings, and an orbit camera. Output only the code.',
    'chat': 'Explain to a beginner, in about 500 words, how a mixture-of-experts language model decides which experts to use for each token, and why that makes it faster than a dense model of the same size.'}
WIN = os.name == 'nt'

ap = argparse.ArgumentParser()
ap.add_argument('--model-dir', default='.', help='folder where you ran hf download')
ap.add_argument('--llama', help='folder with llama-server')
ap.add_argument('--vikram', default='Vikram-MTP.gguf')
ap.add_argument('--out', default='mtp_test_results')
ap.add_argument('--runs', type=int, default=3)
ap.add_argument('--tokens', type=int, default=1000)
ap.add_argument('--port', type=int, default=8097)
ap.add_argument('--vram-limit', type=int, default=15850, help='MiB; above this the card is treated as full')
ap.add_argument('--skip-round2', action='store_true')
ap.add_argument('--report', help='optional address that gets the result files (for a second computer on your network)')
a = ap.parse_args()
MD, OUT = Path(a.model_dir), Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
if a.llama is None: a.llama = str(Path(shutil.which('llama-server') or 'llama-server').parent)  # results in this repo: build b13043
SERVER = Path(a.llama) / ('llama-server.exe' if WIN else 'llama-server')


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


def smi(q):
    r = subprocess.run(['nvidia-smi', f'--query-gpu={q}', '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True)
    return r.stdout.strip().splitlines()[0]


def stop(msg): print('\nSTOPPED:', msg); sys.exit(1)


def preflight():
    name = 'Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf'
    main = next((p for p in (MD / 'UD-Q4_K_M' / name, MD / name) if p.exists()), MD / name)
    for p in (SERVER, main, Path(a.vikram)):
        if not p.exists(): stop(f'file not found: {p}')
    if WIN:
        t = subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower()
        if 'llama-server' in t or 'llama-cli' in t: stop('another llama.cpp is already running. Close it first.')
    used = int(smi('memory.used'))
    if used > 2500: stop(f'the GPU already uses {used} MiB. Close games, browsers and other models first.')
    q8 = next((p for p in (MD / 'mtp-Qwen4-35B-A3B-Q8_0-NEW1207.gguf', MD / 'MTP' / 'mtp-Qwen4-35B-A3B-Q8_0.gguf') if p.exists()), None)
    if not q8: stop('Unsloth Q8_0 MTP file not found')
    q4 = MD / 'mtp-Qwen4-35B-A3B-Q4_K.gguf'
    if not q4.exists():
        print('Downloading Unsloth Q4_K MTP file (1.58 GB)...'); part = q4.with_suffix('.part')
        urllib.request.urlretrieve(HF + 'mtp-Qwen4-35B-A3B-Q4_K.gguf', part)
        if sha256(part) != SHA['q4']: part.unlink(); stop('the download is damaged (SHA-256 mismatch). Run it again.')
        part.rename(q4)
    files = {'q8': q8, 'q4': q4, 'vikram': Path(a.vikram)}
    info = {k: {'path': p.name, 'bytes': p.stat().st_size, 'sha256': sha256(p)} for k, p in files.items()}
    for k in ('q8', 'q4'): info[k]['matches_huggingface'] = info[k]['sha256'] == SHA[k]
    v = subprocess.run([str(SERVER), '--version'], capture_output=True, text=True); ver = (v.stdout + v.stderr).strip().splitlines()
    info['llama_cpp'] = next((l for l in ver if 'version' in l.lower()), ver[0] if ver else '?')
    info['gpu'] = smi('name,driver_version'); info['vram_used_before_mib'] = used
    (OUT / 'environment.json').write_text(json.dumps(info, indent=1)); print(json.dumps(info, indent=1))
    return main, files


SOURCES = [('none', 'No MTP'), ('built-in', 'Built into UD-Q4_K_M'), ('q8', 'Unsloth Q8_0 (2.01 GB)'), ('q4', 'Unsloth Q4_K (1.58 GB)'), ('vikram', 'Vikram-MTP (1.03 GB)')]


def post(path, body, timeout=900):
    r = urllib.request.Request(f'http://127.0.0.1:{a.port}{path}', json.dumps(body).encode(), {'content-type': 'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def run(main, files, src, cache, jobs):
    """One server start; jobs = [(prompt name, seed)]. Returns (rows, peak VRAM); rows is [] if the model does not start."""
    cmd = [str(SERVER), '-m', str(main), '--port', str(a.port), '-np', '1', '--jinja', '-ngl', '99', '--n-cpu-moe', '32', '--moe-cache-mib', str(cache),
           '--moe-cache-cpu-share', '0.5', '-c', '16384', '-b', '512', '-ub', '512', '-fa', 'on', '-ctk', 'q8_0', '-ctv', 'q8_0', '-t', '12', '--load-mode', 'none']
    if src != 'none': cmd += ['--spec-type', 'draft-mtp', '--spec-draft-n-max', '4']
    if src in files: cmd += ['-md', str(files[src])]
    log = open(OUT / f'server_{src}_{cache}.log', 'w'); p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT); rows, peak = [], 0
    try:
        t0 = time.time()
        while True:
            if p.poll() is not None or time.time() - t0 > 300: print(f'  {src} cache {cache}: did not start, see {log.name}'); return [], 0
            try:
                if urllib.request.urlopen(f'http://127.0.0.1:{a.port}/health', timeout=2).status == 200: break
            except OSError: time.sleep(1)
        post('/v1/chat/completions', {'messages': [{'role': 'user', 'content': PROMPTS['code']}], 'max_tokens': 300, 'temperature': 0.6, 'seed': 1, 'cache_prompt': False})  # warm-up fills the cache
        for name, seed in jobs:
            t = post('/v1/chat/completions', {'messages': [{'role': 'user', 'content': PROMPTS[name]}], 'max_tokens': a.tokens, 'temperature': 0.6, 'top_p': 0.95, 'top_k': 20, 'seed': seed, 'cache_prompt': False})['timings']
            vram = int(smi('memory.used')); peak = max(peak, vram); dn, da = t.get('draft_n') or 0, t.get('draft_n_accepted') or 0
            row = {'source': src, 'cache_mib': cache, 'prompt': name, 'seed': seed, 'tok_s': round(t['predicted_per_second'], 1), 'tokens': t['predicted_n'], 'drafted': dn, 'accepted': da, 'vram_mib': vram}
            rows.append(row); print(f"  {src:9s} cache {cache}  {name}  {row['tok_s']:6.1f} tok/s  accepted {100 * da / dn if dn else 0:.0f}%  VRAM {vram}")
            with open(OUT / 'runs.jsonl', 'a') as f: f.write(json.dumps(row) + '\n')
    finally:
        p.terminate()
        try: p.wait(30)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
        log.close(); time.sleep(3)
    return rows, peak


def line(label, rows, cache):
    def med(n): v = [r['tok_s'] for r in rows if r['prompt'] == n]; return f'{statistics.median(v):.1f}' if v else 'failed'
    def acc(n): d = sum(r['drafted'] for r in rows if r['prompt'] == n); return f"{100 * sum(r['accepted'] for r in rows if r['prompt'] == n) / d:.0f}%" if d else '–'
    v = max((r['vram_mib'] for r in rows), default=0); return f"| {label} | {cache} | {med('code')} | {med('chat')} | {acc('code')} / {acc('chat')} | {v} |"


main, files = preflight()
jobs = [(n, 7 + i) for i in range(a.runs) for n in PROMPTS]
head = '| MTP source | Expert cache (MiB) | Code tok/s | Chat tok/s | Guesses accepted (code / chat) | VRAM (MiB) |\n|---|---|---|---|---|---|'
md = ['# MTP source test', '', f'Median of {a.runs} runs, {a.tokens} tokens each, 4 draft tokens, 16K context.', '', '## Round 1: same cache for everyone', '', head]
def save(): (OUT / 'RESULTS.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
print('\nROUND 1')
for s, label in SOURCES: rows, _ = run(main, files, s, 3072, jobs); md.append(line(label, rows, 3072)); save()
if not a.skip_round2:
    print('\nROUND 2: finding the biggest useful cache for each source'); md += ['', '## Round 2: the best cache that fits for each source', '', head]
    for s, label in SOURCES:
        best = (0, 3072)
        for c in range(3584, 6657, 512):
            rows, peak = run(main, files, s, c, [('code', 7)])
            if not rows or peak > a.vram_limit or rows[0]['tok_s'] < 0.8 * best[0]: break   # full card = the cliff
            best = max(best, (rows[0]['tok_s'], c))
        rows, _ = run(main, files, s, best[1], jobs); md.append(line(label, rows, best[1])); save()
print('\nDONE\n\n' + '\n'.join(md))
if a.report:
    body = json.dumps({n: (OUT / n).read_text(encoding='utf-8') for n in ('RESULTS.md', 'runs.jsonl', 'environment.json')}).encode()
    try: urllib.request.urlopen(urllib.request.Request(a.report, body, {'content-type': 'application/json'}), timeout=20); print('Results sent.')
    except OSError as e: print('Could not send the results:', e, '- they are in', OUT.resolve())
