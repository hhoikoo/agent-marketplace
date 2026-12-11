<!-- _class: figure-caption paged-kv -->

## Paged KV cache

![](images/paged-kv.svg)

<p class="cap" data-at="4">N: tokens per page. 256 B: key and value of one token in one head. 1 KiB: 1024 B.</p>

<!--
Technique: a ported figure (checked element by element against its source) whose two used pages turn blue in place. The box and its text keep their place and only the colour changes, once the line that points at them has drawn. A repaint, not a move: a page's position is part of the argument.
Files to copy from: src/08-paged-kv/paged_kv.py (figure, one item per element with its step; the used pages are drawn grey at step 2 and blue at step 3, so merge_steps.py makes the repaint), svgkit.py (helpers and merge call), slide.css (the key line delay), build.sh. The folder has no style.css, because the figure has no moves. The key line under the figure is an HTML caption with data-at="4" and a forward delay of 3 x --m-draw + --m-emph (slide.css, about 2.8 s with the caption's own exit wait), so it arrives after the brace label has landed and leaves at once on a step back.
Rule shown (docs/motion.md, Order inside a step): a part that only changes colour is repainted in place, and a part is never shown before its incoming connector has landed. Correctness rule 10: a ported figure is compared with its source before the steps are cut.
-->
