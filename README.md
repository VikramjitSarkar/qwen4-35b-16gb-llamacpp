# Qwen 4 35B at 175 tokens/s on a 16 GB graphics card

**63.5 → 175.9 tokens per second** on one RTX 4080 SUPER 16 GB, with the full 35 GB UD-Q4_K_M model, in normal llama.cpp. No fork and no other engine.

That number is for writing code, with a 16K context, after one warm-up request. Normal chat is slower, at about 95 to 107. Every command, the raw results and the test script are here, so you can check it on your own card.

![63.5 to 175.9 tokens per second, step by step](images/speed_chart.png)

![175.9 tokens/s with the server log](images/4_server_175.9_recorder_off.png)

## Results

| Setup | Prompt | Tokens/s |
|---|---|---|
| Plain llama.cpp | code | 63.5 |
| Vikram-MTP + 4.5 GB expert cache (the safe setting) | code | 155.2 |
| Vikram-MTP + 5.5 GB expert cache, `llama-cli`, three filmed runs | code | 164.0 / 162.9 / 164.6 |
| Same, `llama-server`, after one warm-up request, filmed | code | 170.5 |
| **Same, with the screen recorder off** | **code** | **175.9** |
| Similar setup, 2 draft tokens | chat | 95 |
| 55K-token session, 4 draft tokens | code | 70 |
| 55K-token session, 2 draft tokens | code | 81 |

RTX 4080 SUPER 16 GB, Core Ultra 7 265KF, 32 GB DDR5-4800, Windows 11, llama.cpp b13043. The same code prompt was used for the first five rows. The 55K rows come from a 128K-context setup. All rows: [results.csv](results.csv).

## How to run it

You need a 16 GB NVIDIA card, 32 GB of RAM and about 40 GB of free disk space.

**1. Download the model**

```bash
hf download unsloth/Qwen4-35B-A3B-GGUF --include "UD-Q4_K_M/*" --local-dir .
```

**2. Get the small MTP file (1.04 GB).** Download it:

```bash
hf download bikramjitsarkar/Qwen4-35B-A3B-Vikram-MTP-16GB-GGUF Vikram-MTP.gguf --local-dir .
```

Or make the same kind of file yourself in about 12 seconds:

```bash
hf download unsloth/Qwen4-35B-A3B-GGUF MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf --local-dir .
llama-quantize --allow-requantize --output-tensor-type q4_k --token-embedding-type q4_k \
  MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf Vikram-MTP.gguf IQ4_XS 12
```

**3. Start the server with the safe setting** (155 tokens/s in my test with `llama-cli`)

```bash
llama-server -m UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf -md Vikram-MTP.gguf \
  --spec-type draft-mtp --spec-draft-n-max 4 \
  -ngl 99 --n-cpu-moe 32 --moe-cache-mib 4608 --moe-cache-cpu-share 0.5 \
  -c 16384 -b 512 -ub 512 -fa on -ctk q8_0 -ctv q8_0 -t 12 --load-mode none \
  -np 1 --jinja --port 8097
```

Then connect OpenCode or any other app to `http://127.0.0.1:8097/v1`.

**4. Want the 170 to 175 result?** Change `--moe-cache-mib 4608` to `5632`, close everything else that uses the graphics card, and send one short request first as a warm-up.

On Windows, the files in [run](run) do steps 2 to 4 with a double-click. Put them next to the model folder, with llama.cpp on your PATH.

## If it suddenly gets slow

If the speed suddenly falls to 70 tokens/s or lower, the graphics memory is full. Lower `--moe-cache-mib` by 512 and start again. On my card, 5632 gave 162 to 176 and 6144 gave 70. Browsers, games and screen recorders use the same memory.

## What the settings do

| Setting | What it does |
|---|---|
| `-md Vikram-MTP.gguf --spec-type draft-mtp` | A small helper guesses the next tokens, and the main model checks them |
| `--spec-draft-n-max 4` | Guess 4 tokens at a time. Use 2 for long sessions |
| `--n-cpu-moe 32` | Keeps the experts of 32 layers in normal RAM, so the model fits |
| `--moe-cache-mib 4608` | Keeps the busiest experts in 4.5 GB of graphics memory |
| `--moe-cache-cpu-share 0.5` | The processor computes half of the experts that are not in that cache |
| `-ctk q8_0 -ctv q8_0` | Smaller context memory, which leaves more room for experts |
| `-t 12` | Processor threads. I used 12 on a 20-core chip |

## Why make the MTP file smaller?

Every gigabyte the helper does not use can hold more experts. This test gives each MTP option the biggest expert cache that still fits. Median of 3 runs, 1,000 tokens, 4 draft tokens, 16K context.

| MTP source | Expert cache | Code tok/s | Chat tok/s | Guesses accepted (code / chat) | VRAM |
|---|---|---|---|---|---|
| No MTP | 6.5 GB | 87.5 | 87.6 | – | 15.4 GB |
| Built into my UD-Q4_K_M copy (old MTP layer, see below) | 5.5 GB | 107.2 | 86.3 | 46% / 30% | 15.1 GB |
| Unsloth Q8_0 file (2.01 GB) | 4.5 GB | 151.7 | 98.5 | 83% / 39% | 15.2 GB |
| Unsloth Q4_K file (1.58 GB) | 5.0 GB | 154.2 | 95.7 | 82% / 36% | 15.2 GB |
| **Vikram-MTP (1.04 GB)** | **5.5 GB** | **162.8** | **107.5** | 80% / 38% | 15.3 GB |

The smaller file guesses almost as well, and the freed memory makes it 6% faster on code and 12% faster on chat than Unsloth's smallest MTP file.

**Please read this about the "built in" row.** Every Unsloth quant already has an MTP layer inside, and Unsloth replaced that layer with a better one on 7 December 2026. I checked my model file: it was the version from before that update. Its built-in layer got only 46% of its guesses accepted, while the updated separate files got over 80%. So that row shows the **old** layer. I am testing the updated built-in layer now and will add the result here. It may be much closer. If your download is new, try it first without `-md`, then with this file, and keep the faster one.

Raw data: [results](results). Run the same test on your card:

```bash
python bench/test_mtp_sources.py --model-dir . --llama <folder with llama-server> --vikram Vikram-MTP.gguf
```

## Good to know

- One PC, short prompts and 3 runs per setting. Your numbers will be different.
- The main model checks every guess, so the helper changes the speed and not the quality level of the answers.
- Vikram-MTP is Unsloth's MTP file made smaller. I did not train it.

## Credits

- [Qwen](https://huggingface.co/Qwen/Qwen4-35B-A3B): the model and its MTP layer (Apache 2.0)
- [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF): the GGUF files this is made from
- [llama.cpp](https://github.com/ggml-org/llama.cpp): MTP and the expert cache

I test local AI on normal computers on YouTube: [IamVikramjit](https://youtube.com/@IamVikramjit). Have a different card? Open an issue with your card, RAM, command and tokens/s.

The scripts in this repo are under the MIT license. The model files keep their own Apache 2.0 license.
