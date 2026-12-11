<!-- _class: pipe -->

## CPU pipeline with a stall

![](figures/pipe.svg)

<!--
Technique: caption replacement plus a basic move. On the last step the 12 cells of add, sub and or slide one cycle right together (twelve boxes, each with a data-key, so merge_steps.py marks them data-move and prints the move stub), then the dashed stall boxes fade in, then the caption arrives. Each caption has data-d set in fig_pipe.py (CAP_AT) so it appears after what it names has landed: step 3 after the hazard line has drawn (0.7 s), step 4 after the slide (2.3 s).
Files: fig_pipe.py and figlib.py (generator; run python3 fig_pipe.py), pipea.svg to pipee.svg (steps), style.css (the printed move stubs, pasted unchanged), out/pipe.svg (merged, copied to where the page keeps figures).
Rule shown: "Order inside a step" (a replacement waits for what it replaces) and "Stepped figures" (a move is written with the stub merge_steps.py prints, so stepping back snaps to the earlier state).
Captions stay within the diagram word budget (6 words). Full explanation: lw loads r1 in MEM at cycle 4, but add needs it in EX at cycle 4, so add waits one cycle in ID, and sub and or wait behind it.
-->
