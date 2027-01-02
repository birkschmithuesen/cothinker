# Model access runs through a gateway beside the kernel

Any plugin may call a model, but only through a model gateway beside the kernel. The kernel holds no model logic. It only grants a plugin access to a model, the same way it grants network or file access.

## Considered Options

- **No direct model calls; every call goes through the agent runtime.** This was the old rule, and we dropped it. Several old blocks already broke it with their own model clients.
- **Model logic inside the kernel.** Rejected. The kernel stays small and holds no feature or model logic.
