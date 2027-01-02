# A setup is a graph the user wires

A setup is a graph of plugins, with outputs wired to inputs. The user wires it at setup, with help from an AI assistant if they want, and the kernel checks every wire before the meeting starts. The graph is saved as JSON so a visual editor can read and write it, and its picture explains the system to people who do not write code. The kernel runs no phases.

## Considered Options

- **A method is a template that lists blocks per phase, and the core's phase engine runs the phases.** We did this in the old core, and dropped it. The phase engine hid the flow of data inside the core. A wired graph shows it.
