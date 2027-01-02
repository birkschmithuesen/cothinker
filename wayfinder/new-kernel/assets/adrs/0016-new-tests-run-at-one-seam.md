# New tests run at one seam: the kernel's graph run

A new test feeds recorded input into a graph run and checks the outputs. A port is tested by what its plugins output, not by their internals.

## Considered Options

- **Four test levels, with a tests directory in every component.** We did this in the old repository, and dropped it for new code. Tests per component pin internals that a port is free to change.
