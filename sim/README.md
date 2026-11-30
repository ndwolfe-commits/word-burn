# Simulation: does Word Burn's way of choosing words teach faster?

Simulated readers practise the 707 words for 8 weeks, 10 minutes each weekday, under five schedulers. A week after the last session the whole list is tested. The score is how many more words the reader gets right, and right within 1.5 seconds, than the same reader with no practice.

Run: `node sim/compare.mjs 16` (16 simulated children; results also land in `sim/results.json`).

## What is compared
- **Word Burn**: the real rules, imported from `public/engine.js`.
- **Word Burn, no speed rule**: the same, but any right read counts as instant.
- **Strategic incremental rehearsal, incremental rehearsal, traditional drill**: the published flashcard procedures, each with a next-day check. A word that fails its check is taught again.

Every method pays the same time per card and meets the same simulated child.

## The simulated reader
The ACT-R memory model with activation-dependent decay (Pavlik & Anderson 2005, 2008), the model Khajah, Lindsey & Mozer (2014) used to compare review schedules. One activation number per word gives both the chance of reading it and how long the read takes.

## What the first run showed (16 children per cell)
- The ranking depends on one number nobody has measured for children reading words: how quickly a recently learned word comes to mind (`F`).
- With the adult value of `F`, Word Burn is mid-table on words read right a week later (64, against 110 for traditional drill and 64 for strategic incremental rehearsal), and almost no method produces instant reads.
- With quicker reads (`F` = 0.5), Word Burn is far ahead: 111 more instant words against 15 to 25 for the flashcard methods.
- The speed rule does not help in most of these worlds. Without it Word Burn covers more words. The model has no way for a demand for speed to build fluency beyond plain repetition, so it cannot credit the rule for that.
- In a world with no benefit from spacing, incremental rehearsal wins on instant reads and strategic incremental rehearsal on words read right.

## What this does not show
- Whether real children learn faster. The simulated reader behaves as the model says.
- The memory values are recalled from the 2008 paper (adults learning vocabulary) and have not been checked against it.
- Hearing mistakes by the phone, boredom, and attention are left out.

## Next
Fit the reader model to real game records (each read's word, result and time are already logged), then rerun.
