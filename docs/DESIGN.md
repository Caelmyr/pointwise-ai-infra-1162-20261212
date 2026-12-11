# Shop flow

Scanning records positions along the length of a strip and stores a confidence penalty with each observation. An overlap between worker surveys can carry the same observation identifier. Updates replace one worker's active survey after validating it against the others. A survey digest describes the normalized stock and its accepted observations.

The profile maps stock coordinates to integer margins. Window inspection groups contiguous clear stock and reports the run at the original edge alongside the longest available run. An issued sheet records both the surveyed edition and the requested range. The decoder needs only the sheet bytes. The file carries a content checksum, and the operator acknowledges its separate file checksum when seating the clamp.

One clamp session belongs to each physical strip. Feed requests advance its absolute position and attach receipts under the same transaction as the position update. A feed error rolls back the request. Completed pieces can be examined cell by cell or by the instruction that produced them. The shop log uses SQLite with a stock row per strip and numbered committed editions. The portable file preserves the coordinate grid when carried to another bench.
