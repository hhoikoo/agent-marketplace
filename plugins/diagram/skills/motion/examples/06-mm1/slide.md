<!-- _class: no-shrink -->

## M/M/1 queue latency

![mean latency rises sharply as utilisation approaches capacity](figures/mm1.webm)

<!--
Technique: a plot whose readout follows the curve. A ValueTracker sweeps the load, S.redraw_fade rebuilds the curve, the point and the two-line readout each frame, and the sweep runs at constant speed along the curve on screen by mapping time to load by arc length.
Copy from: mm1.py, render.sh.
Rule (Continuous motion): a continuous sweep the argument needs may run longer than 1.6 s, marked '# lint: long' on its line and never over 6 s. Labels sit next to what they name and move with it.
-->
