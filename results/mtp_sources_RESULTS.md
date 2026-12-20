# MTP source test

Median of 3 runs, 1000 tokens each, 4 draft tokens, 16K context.

## Round 1: same cache for everyone

| MTP source | Expert cache (MiB) | Code tok/s | Chat tok/s | Guesses accepted (code / chat) | VRAM (MiB) |
|---|---|---|---|---|---|
| No MTP | 3072 | 75.5 | 75.2 | – / – | 12228 |
| Built into UD-Q4_K_M | 3072 | 85.3 | 68.1 | 47% / 28% | 12978 |
| Unsloth Q8_0 (2.01 GB) | 3072 | 132.6 | 87.2 | 82% / 40% | 14401 |
| Unsloth Q4_K (1.58 GB) | 3072 | 132.8 | 83.7 | 83% / 38% | 13993 |
| Vikram-MTP (1.03 GB) | 3072 | 135.6 | 88.5 | 80% / 38% | 13684 |

## Round 2: the best cache that fits for each source

| MTP source | Expert cache (MiB) | Code tok/s | Chat tok/s | Guesses accepted (code / chat) | VRAM (MiB) |
|---|---|---|---|---|---|
| No MTP | 6656 | 87.5 | 87.6 | – / – | 15814 |
| Built into UD-Q4_K_M | 5632 | 107.2 | 86.3 | 46% / 30% | 15481 |
| Unsloth Q8_0 (2.01 GB) | 4608 | 151.7 | 98.5 | 83% / 39% | 15593 |
| Unsloth Q4_K (1.58 GB) | 5120 | 154.2 | 95.7 | 82% / 36% | 15519 |
| Vikram-MTP (1.03 GB) | 5632 | 162.8 | 107.5 | 80% / 38% | 15688 |

Note: the "Built into UD-Q4_K_M" row almost certainly used the old MTP layer, from before Unsloth's update of 7 December 2026. See the README.
