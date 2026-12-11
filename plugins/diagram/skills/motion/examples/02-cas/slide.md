<!-- _class: cas -->

## Lock-free queue CAS race

![](figures/cas.svg)

<!--
Technique: choreographed moves from merge_steps.py stubs. null, the new nodes and the tail pointer each slide to a new slot over several steps. Each is drawn at its own place in every step with a data-key, so merge_steps.py marks it data-move and prints the stub; the start delay in the stub is the only number edited, so one part leaves before the next arrives (DELAYS in fig_cas.py). The engine snaps data-move parts to their earlier state when the viewer steps back. Captions are delayed (CAP_AT in fig_cas.py) until the move they describe has landed: a lands 2.2 s into step 2, the caption is solid at 3.7 s.
Files: fig_cas.py and figlib.py (generator; run python3 fig_cas.py), casa.svg to case.svg (steps), style.css (the move stubs), out/cas.svg (merged, copied to where the page keeps figures).
Rule shown: "Stepped figures" (a move is written with the printed stub) and "Order inside a step" (a caption arrives after the move it describes has landed).
Captions stay within the diagram word budget (6 words). Full explanation: both threads see next == null and try to swing it to their own node; A's compare-and-swap wins and B's finds next is no longer null; the tail moves on and B retries on the new last node; B's retry succeeds and the queue holds both nodes.
-->
