# The kernel has no plugin switch and no approval gate

Turning a plugin on or off is the plugin's own business. An approval gate, where a person confirms before something happens, can be a plugin. Both stay out of the kernel to keep it small.

## Considered Options

- **Approval gates as a kernel capability.** Rejected. No current use needs them in the kernel.
