"""The todo list: this app's one feature surface, served without a caller.

The access rule, cascading to every module here. Empty is the declaration, not an omission: the
app authenticates nobody itself — the Mistral apps gateway is the door, and the deployment's
workspace decides who may open it. A subtree that omits the declaration raises
``UndeclaredAccessRuleError``, so a future group cannot default to public by accident.
"""

from fastapi import params

dependencies: tuple[params.Depends, ...] = ()
