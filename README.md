# Vikram-MTP

**Faster AI on the PC you already own.**

Vikram-MTP is my 1 GB helper file. It guesses the next words and the main model checks every guess, so the text comes out faster. It works with [V AI](https://huggingface.co/bikramjitsarkar/V-AI-35B-A3B-GGUF), my coding model, and with its base model. The tests on this page use the base model.

[![Download Vikram-MTP](https://img.shields.io/badge/Download-Vikram--MTP-257de0?style=for-the-badge&logo=huggingface&logoColor=white)](https://huggingface.co/bikramjitsarkar/Qwen4-35B-A3B-Vikram-MTP-16GB-GGUF)
[![Download V AI](https://img.shields.io/badge/Download-V%20AI-00907a?style=for-the-badge&logo=huggingface&logoColor=white)](https://huggingface.co/bikramjitsarkar/V-AI-35B-A3B-GGUF)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/bikramjitsk)

**63.5 → 175.9 tokens per second** on one RTX 4080 SUPER 16 GB, with the full 35 GB base model (UD-Q4_K_M) and the settings below, in normal llama.cpp. No fork and no other engine.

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

Use the computer you have. The settings below are from my PC, so change them freely for yours. The model takes about 40 GB of disk space.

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

If the speed suddenly falls to 70 tokens/s or lower, the graphics memory is full. Lower `--moe-cache-mib` by 512 and start again. On my card, 5632 gave 162 to 176. One step more, 6144, gave 70 in one test and 155 in another. Browsers, games and screen recorders use the same memory.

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

Every gigabyte the helper does not use can hold more experts. This test gives each MTP option the biggest expert cache that still fits. Tested again on 21 December 2026 with the updated model file. Median of 5 runs, 1,000 tokens, 4 draft tokens, 16K context.

| MTP source | Expert cache | Code tok/s | Chat tok/s | Guesses accepted (code / chat) | VRAM |
|---|---|---|---|---|---|
| No MTP | 6.5 GB | 86.7 | 88.2 | – | 15.0 GB |
| **Built into UD-Q4_K_M** (updated 7 Dec, no extra file) | 6.0 GB | **164.7** | **104.5** | 84% / 38% | 15.2 GB |
| Unsloth Q8_0 file (2.01 GB) | 4.5 GB | 152.6 | 97.6 | 84% / 39% | 15.1 GB |
| Unsloth Q4_K file (1.58 GB) | 5.0 GB | 155.3 | 98.5 | 81% / 38% | 15.1 GB |
| **Vikram-MTP (1.04 GB)** | 5.5 GB | **167.9** | **107.3** | 81% / 38% | 15.3 GB |

**What this shows**

- **Vikram-MTP and the updated built-in MTP are about equally fast.** The 2 to 3% between them is smaller than the normal difference from run to run.
- **Vikram-MTP is about 8 to 9% faster than the best of Unsloth's separate MTP files here,** because the smaller file leaves room for a bigger expert cache.

**Which one should you use?**

- **You downloaded the model after 7 December 2026:** you don't need an extra file. Leave out `-md Vikram-MTP.gguf` and set `--moe-cache-mib 6144` for the fastest result.
- **You have an older download:** the MTP layer inside it is much slower. It gave 107 tokens/s on 13 December. Use Vikram-MTP, or update your model with [Unsloth's script](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/MTP), which downloads only about 0.6 GB for UD-Q4_K_M.

Raw data: [results](results). Run the same test on your card:

```bash
python bench/test_mtp_sources.py --model-dir . --llama <folder with llama-server> --vikram Vikram-MTP.gguf
```

## Good to know

- One PC, short prompts and 3 to 5 runs per setting. Your numbers will be different.
- The main model checks every guess, so the helper changes the speed and not the quality level of the answers.
- Vikram-MTP is Unsloth's MTP file made smaller. I did not train it.

## Credits

- [Qwen](https://huggingface.co/Qwen/Qwen4-35B-A3B): the model and its MTP layer (Apache 2.0)
- [Unsloth](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF): the GGUF files this is made from
- [llama.cpp](https://github.com/ggml-org/llama.cpp): MTP and the expert cache

I test local AI on normal computers on YouTube: [IamVikramjit](https://youtube.com/@IamVikramjit). Have a different card? Open an issue with your card, RAM, command and tokens/s.

The scripts in this repo are under the MIT license. The model files keep their own Apache 2.0 license.
