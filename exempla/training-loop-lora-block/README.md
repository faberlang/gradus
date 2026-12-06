# training-loop-lora-block

End-to-end 2-layer frozen-base LoRA Llama-architecture LM training exemplar:
- Frozen token embeddings + tied LM head (`embed_gather_2d`, `lm_head_forward`, `lm_head_backward_dh`)
- 2 stacked pre-norm transformer blocks (`gradus:lora_block`) with RMSNorm, Half-split RoPE, causal GQA (`H=2, HKV=1`), SwiGLU, and rank-2 LoRA adapters on all 7 linear projections per layer (28 trainable tensors total; zero base-weight mutation)
- 2 asymmetric prompt-masked microbatches per optimizer step (3 total valid assistant tokens; prompt tokens masked with exact `0.0` loss and gradient)
- Global L2 gradient clipping + decoupled AdamW (`gradus:optimize`) for 16 steps, verifying strict monotonic convergence including post-update-16 evaluation.
