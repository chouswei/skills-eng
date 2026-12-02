# Static allocation, no heap, bounded loops

## Allocation

- All period-path state is `static` (file scope or function-static) or a
  caller-provided buffer whose lifetime is the process.
- After init, never call `malloc`, `calloc`, `realloc`, `free`, `new`, or an
  RTOS heap allocator (`pvPortMalloc` and equivalents).
- The linker may still reserve a **tiny** heap for a C library (`printf` on a
  debug UART is a common reason). Keep it small, check the map, and treat any
  growth as a defect. Size the stack with margin; a comment such as "avoid a
  silent smash into the heap" is a reminder, not a licence to allocate.
- Prefer not to link an RTOS heap into a cooperative binary at all. If a
  leftover RTOS port is in the tree for another target, do not add it to the
  deterministic image.

## Buffers

- Double-buffer anything a reader in another context (ISR, host UART, another
  core) might observe: fill the write slab, then flip a read index.
- Lock sizes with `_Static_assert` (or the family equivalent): payload bytes,
  ring length, average-window length and the shift used to divide by that
  window must stay consistent.
- A rolling average of `N` samples uses a wide accumulator; assert that
  `N * max_code` fits. Prefer a power-of-two `N` and a right shift over a
  divide.

## Loops

Every loop has a clearly finite bound:

- "While bytes remain" loops on a FIFO also test a cycle-counter deadline.
- Integer algorithms that iterate by construction (a bit-by-bit integer square
  root is about 32 iterations on a 64-bit input) are acceptable; document the
  bound and, if they are not cheap, **stripe** them: one channel or one step
  per epoch, not a burst of four on the same period.
- Never walk a list of unbounded host input on the period path. Parse into a
  fixed ring in the ISR; the Wheel drains a bounded amount at a gate.

## Striping

Expensive but periodic work is spread across the Wheel:

- Ingest of a fresh sample can be cheap enough to run in full every epoch
  (measure it). If you stripe ingest, make sure a "pending latch" cannot
  silently drop the other samples in the window.
- Publish (header, per-channel means, buffer flip) is usually the costly
  piece; one row per epoch is the default.
- A multi-channel actuator is refreshed one channel per epoch, rotating.
  "Write only when the code changed" is valid for quiet outputs; if the loop
  almost always produces a new code, a skip-if-unchanged path will rarely
  fire and can hide a missed refresh. Measure before keeping it.
