# ADR 0037: Screens is a standard module of CoThinker

- **Status:** accepted
- **Date:** 2026-12-13
- **Amends:** ADR 0032

## Context

Source: decision by Birk, 2026-12-13, after the real test of Meet Dev with two screens.

ADR 0032 added the `screens` block and surface, but treated them as an add-on that an instance wires up itself.
In practice this meant:

- The call profile only knows how to write screen content if the block's skill
  (`blocks/screens/profile/skills/screens/SKILL.md`) is copied into it by hand. The deployment kit does not do
  this.
- On the demo instance the block lived only in a local template edit, not in any repository.
- In the real test, the first order was refused with "not connected", because the screen pages were opened only
  after the order. This is ADR 0032 rule 5 working as designed. But the agent only learned about it from the
  refusal, and the pages did not reconnect on their own after a restart of the stack.

## Decision

Screens is a standard module of CoThinker: it ships with the core, is maintained and tested like the core
modules, and works as soon as a template switches it on, without any further instance work.

1. **Which templates switch it on is not decided here.** A template enables it with `[[blocks]] id = "screens"`,
   as today. Each template's choice is a separate decision. No template is changed by this ADR.
2. **No hand wiring.** When a template enables `screens`, the deployment kit installs the block's call-profile
   skill automatically. It copies every enabled block's `profile/skills/*` into the call lane's profile when it
   starts the stack. Nobody copies a skill by hand.
3. **Honest when no screen is open.** With no screen connected, the overview line in the call-lane turn says
   "no screens connected", so the agent answers an order with "no screen is open" instead of producing HTML that
   is then refused.
4. **Screens stay connected.** A screen page re-registers after a stack restart or a network gap without a reload,
   and the deployment kit's status shows which screens are connected.
5. **Standard-module obligations.** The module is listed among the standard modules in the module docs, has
   declared states and variants (ADR 0035), and runs in the level-3 scenarios of every template that enables it.
6. ADR 0032 stays in force otherwise: only on an order, the sandbox, the content route, and refusal of names that
   are not connected.

## Consequences

- The demo kit copies block profile skills into the call profile at start. A test checks that the screens skill
  is present after `demo.sh start` for a template that enables it, and absent for one that does not.
- The call-lane overview line handles the "no screen connected" case.
- `surfaces/screens/` re-registers on reconnect. A browser test restarts the contract under an open page.
- The block README and the module and instance-format docs call screens a standard module and describe how a
  template enables it. The sentence "an instance adds it" is removed.

## Rejected options

- **Keep it as an instance add-on** (ADR 0032 as written): every instance repeats the same template edit and the
  same manual skill copy.
- **Switch it on in every template now:** the maintainer decides per template later.
