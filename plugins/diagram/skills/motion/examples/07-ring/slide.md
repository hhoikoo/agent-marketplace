<!-- _class: no-shrink -->

## Consistent hashing, node joins

![a fourth node joins the ring and six of its 17 keys change owner](figures/ring.webm)

<!--
Technique: a structure changing ownership. Keys stay at their hash positions; node D appears, the arc it takes over draws between the two node discs, and only the colour of the keys inside the arc changes.
Copy from: ring.py, render.sh.
Rule (Correctness 4): never move an object whose position encodes a fixed value; recolour it, or change which part owns it.
-->
