# Colab native crash fix: stage isolation

## Observed failure

The old all-in-one PDF runner loaded MolDetV2 (PyTorch/Ultralytics) and DECIMER (TensorFlow), then crashed with `SIGSEGV` while importing `torchvision.ops.roi_align` via `torch._dynamo` and `triton.knobs`. The stack does **not** prove which package ABI is incompatible. A separate NumExpr thread warning was not fatal.

## Change

The new runner (`run_staged_pipeline.py`) uses **three independent Python processes**: PDF rendering (PyMuPDF), detection (Ultralytics/PyTorch), recognition and validation (DECIMER/TensorFlow/RDKit). After each stage completes, its process exits. The full six-PDF corpus runs in one invocation and is checkpointed.

## Logs

- `STAGE0_render.log`: input PDFs and page rendering
- `STAGE1_detector.log`: pretrained detector loading, page-by-page boxes
- `STAGE2_recognition.log`: DECIMER inference, RDKit validation and exports

If the detector stage still segfaults at `triton/knobs.py`, fix **PyTorch/torchvision/Triton compatibility with the actual Python version and CUDA runtime** before rerunning; model separation is not a guaranteed cure for incompatible native wheels. Avoid arbitrary TensorFlow upgrades.

## Scope and limitations

No real pretrained-model inference was run in the authoring environment. All 12 tests mock the neural models. Synthetic demonstration does not establish sponsor-level extraction performance. This patch does not add R-group/table enumeration or improve ground-truth precision/recall; that remains a required integration and evaluation workstream.
