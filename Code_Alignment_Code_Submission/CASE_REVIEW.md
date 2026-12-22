# Research evidence and limitations

This document accompanies the existing saved experiment, not a new model run.

## Findings reproduced from the saved run records

- 5 independently labelled historical code/documentation co-changes; 3 strategies; 3 repetitions; 45 total runs.
- 10 normal submissions out of 45; six target-file edits; zero exact historical documentation matches.
- The file-level F1 is 0.00 for path-order baseline and 0.20 for each relevance-aware strategy.
- Lexical and dependency-aware strategies produced identical selected evidence on all five cases.
- Changed-line word-overlap is a textual proxy, not factual validity. No named, blinded human reviewer has scored outputs.
- Example failure in `explosion/thinc`: the historical fix concerned the `zeros` parameter, while the model's generated update duplicated material concerning `seq2col`. Editing the target file was not equivalent to producing a correct correction.

## Experiment chronology qualification

At least 15 run records start prior to the archived `frozen_settings.json` timestamp (`2026-10-26T08:59:39Z`). The archive therefore cannot establish that all 45 executions were preceded by that particular freeze record. We retain the actual timestamps, do not invent a prior registration, and describe any comparisons as exploratory.

## Reproducibility scope

- Existing snapshots are relocated by `manifest_portable.json` relative to its own location.
- The new input archives are reconstructed from those verified snapshots and are hash-distinct from the historical input archives (not provided in the original upload).
- The re-scoring pipeline is reproducible on this package without model weights. New model trajectories can differ by hardware, dependencies, and model versions.
- The restricted editing interface was tested for its exposed operations; it does not offer OS-level sandbox isolation.

## Before claiming validated automatic documentation repair

Independent blinded reviewer scoring (ideally two reviewers) and a stronger agent/model or improved prompts should be evaluated on a new, pre-registered hold-out. Such work was **not performed** in preparing this submission.
