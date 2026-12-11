<!-- _class: vm -->

## Virtual memory page table walk

![](figures/vm.svg)

<!--
Technique: a repaint that holds. The hot row of each table recolours in place: the new copy fades in over the old one and the old one leaves when the new one is solid (data-hold), and data-d on the later parts (tables, frame) delays them until the arrow that points at them has landed.
Files: fig_vm.py and figlib.py (generator; run python3 fig_vm.py), vma.svg to vme.svg (steps), out/vm.svg (merged, copied to where the page keeps figures). The folder has no style.css: the figure has no moves.
Rule shown: "Order inside a step" (a part that only changes colour is repainted in place, with no dip to grey) and "Timing" (--m-after-link).
Captions stay within the diagram word budget (6 words). Full explanation: CR3 holds the top table's address and the L1 index picks a row in it; that row points to a second table, where the L2 index picks a row.
-->
