# Anyone can ship a plugin from their own repository

A plugin can live in any repository, and anyone can install it. The setup says where each plugin is, and the kernel never assumes that it sits next to the kernel. Our own plugins get no special treatment. They live here for now, each in its own folder, and use no kernel code, so they can move out at any time.

## Considered Options

- **All plugins in the kernel's repository.** Rejected. Outsiders would need our approval to offer a plugin.
