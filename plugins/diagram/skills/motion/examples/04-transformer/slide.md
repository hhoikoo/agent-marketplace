<!-- _class: transformer -->

## Transformer: tokens to next token

![](figures/transformer.svg)

<!--
Technique: a flow sequenced layer by layer. Each click adds one stage and the arrows into it: embedding, then the attention block, then the MLP, then unembed, then the next-token bars. Within a step the arrow draws first (tier 0) and the box it points at arrives when the arrow has landed (tier 1).
Files: f_transformer.py and fig.py (generator; run python3 f_transformer.py), transformera.svg to transformerf.svg (steps), out/transformer.svg (merged, copied to where the page keeps figures). No style.css.
Rule shown: "Correctness" 6 (a flow is sequenced layer by layer) and "Order inside a step" (a part is never shown before its incoming connector has landed).
-->
