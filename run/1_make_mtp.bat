@echo off
rem Run in the folder that holds the MTP folder. llama.cpp must be on PATH.
llama-quantize --allow-requantize --output-tensor-type q4_k --token-embedding-type q4_k MTP\mtp-Qwen4-35B-A3B-Q8_0.gguf Vikram-MTP.gguf IQ4_XS 12
pause
