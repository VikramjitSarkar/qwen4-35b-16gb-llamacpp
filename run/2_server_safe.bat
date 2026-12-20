@echo off
rem Safe daily setting. Long sessions: change --spec-draft-n-max to 2.
llama-server -m UD-Q4_K_M\Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf -md Vikram-MTP.gguf --spec-type draft-mtp --spec-draft-n-max 4 -ngl 99 --n-cpu-moe 32 --moe-cache-mib 4608 --moe-cache-cpu-share 0.5 -c 16384 -b 512 -ub 512 -fa on -ctk q8_0 -ctv q8_0 -t 12 --load-mode none -np 1 --jinja --port 8097
pause
