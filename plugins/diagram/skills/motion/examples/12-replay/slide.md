<!-- _class: replay -->

## A request sent twice

![](figures/replay.svg)

<!--
Technique: a resent message. The request arrow draws, nothing comes back before the timeout, and the client sends the same request again: the arrow carries data-replay="2" in that step (a different value from the step before), so the old copy dims to --m-ghost while the new draw sweeps over it and the arrow never disappears. The reply is a new arrow in the reply direction, drawn after the retry.
Files: fig_replay.py and figlib.py (generator; run python3 fig_replay.py), replaya.svg to replaye.svg (steps), out/replay.svg (merged, copied to where the page keeps figures). The replay attribute is set in fig_replay.py with g.tag(replay=2). The folder has no style.css, because the figure has no moves. slide.css sets --m-ghost to .55 for this slide, since the theme's .3 is faint on the dark theme.
Rule shown: "Order inside a step" (replay: a connector draws again for a new round of the same message) and "Correctness" 5 (a reply is a new arrow in the reply direction, not a label on the request arrow).
-->
