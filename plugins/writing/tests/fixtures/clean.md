# Queue stalls after midnight

The nightly export holds a lock on the jobs table for about 40 minutes, so workers that start in that window wait instead of failing. We moved the export to a read replica on 3 March. Since then the longest stall has been 12 seconds.

The replica lags the primary by up to five seconds. Reports that need fresher data still read from the primary, and we have not measured how often that happens.

`not just X, but Y` in code is ignored, and so is this:

```text
It's not just fast, it's seamless — truly.
```

<!-- slop-lint: off -->
In conclusion, quoted bad examples can sit between markers.
<!-- slop-lint: on -->
