"""Identifier patterns shared across the core. Lives in `domain` because domain is the leaf
package that everything else may import (architecture.md §3)."""

FACT_KEY_PATTERN = r"^[a-z][a-z0-9_]{0,63}$"  # lower_snake fact keys; nothing code-like
UPPER_KEY = r"^[A-Z][A-Z0-9_]{1,63}$"  # element, phrase and symbol keys
