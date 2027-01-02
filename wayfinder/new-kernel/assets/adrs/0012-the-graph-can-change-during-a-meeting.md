# The graph can change during a meeting

The kernel must allow changes to the graph while a meeting runs, with nothing stubbed to fake it. A fixed graph per meeting would be simpler, but later uses such as voice that changes the UI need live changes. Adding a plugin mid-meeting is a reference scenario for the kernel spec.
