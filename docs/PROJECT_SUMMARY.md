# MathMind-AI — Project Summary

**Vietnamese Math Tutoring Assistant** — RAG + LangGraph agent + fine-tuned LLM.
`Python` · `PyTorch` · `Transformers/PEFT` · `LangGraph` · `FastAPI` · `React` · `FAISS` · `SymPy` · `llama.cpp` · `Docker`

- **RAG:** Built a Vietnamese math retrieval system (BKAI embeddings, FAISS, BM25 + RRF hybrid
  search, optional reranker) that finds similar solved problems to guide the LLM and reduce
  made-up answers.
- **Fine-tuned LLM:** Fine-tuned Qwen3-4B with QLoRA on a self-built Vietnamese math dataset
  (16.5K samples; cleaned, deduplicated, no train/test leakage); merged and quantized (Q4_K_M)
  to write step-by-step solutions locally with llama.cpp.
- **Agent (LangGraph):** Designed a 9-node workflow (retrieve → math tools → local solve →
  evaluate → retry → cloud fallback → verify) that decides when to use tools, retry, or call a
  cloud model.
- **Math tools:** Used SymPy and a geometry solver for problems with exact answers, so the LLM
  only explains the solution.
- **Hallucination control:** Built an evaluator (PASS / NEED_RETRY / NEED_CLOUD) that checks
  answers with verifiable signals (SymPy recomputation, tool cross-check, format and step-count
  checks) instead of the model's own confidence, then retries or escalates to a cloud model
  when needed.
- **Vision (OCR):** Added image input with a VLM that reads the problem, with a preview so users
  can fix OCR errors before solving.
- **Speed & product:** Sped up the local model with a persistent llama.cpp server and 4-bit
  quantization; shipped as a working web app (FastAPI + React) with automated tests.

## Evidence

| Area | Where to look |
|---|---|
| RAG | `build_vector_db.py`, `retrieval.py`, `ai_engine/rag/` |
| Fine-tuned LLM | `kaggle_out_v14/logs/training_report.json`, `models/qwen3-4b-v5-adapter/`, `tools/gguf/` (merge + quantize) |
| Agent (LangGraph) | `ai_engine/orchestration/graph.py`, `ai_engine/orchestration/nodes.py` |
| Math tools | `ai_engine/math_tools/`, `ai_engine/geometry/`, `solver_first.py` |
| Hallucination control | `verifier.py`, `ai_engine/verification/answer_evaluator.py` |
| Vision (OCR) | `vision.py`, `backend/app/api/vision.py` |
| Speed & product | `local_llm.py`, `ai_engine/llm/`, `backend/`, `frontend/` |
| Tests & reports | `tests/`, `reports/full_system_test/` |

## Training facts

Source: `kaggle_out_v14/logs/training_report.json` and the adapter config.

| Item | Value |
|---|---|
| Base model | `Qwen/Qwen3-4B` |
| Method | QLoRA (4-bit NF4), LoRA r=16, alpha=32, 7 target modules |
| Train rows | 16,503 (13,595 geometry + 2,908 V1 replay) |
| Val rows | 300 |
| Epochs | 2 |
| Global step | 4,076 |
| Max length | 1,536 |
| Train loss | 0.42 |
| Deployed form | merged adapter → GGUF `Q4_K_M`, served by `llama-server` |
