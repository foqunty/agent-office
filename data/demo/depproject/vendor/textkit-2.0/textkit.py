"""Synthetic package, version 2.0: slug switched to underscores (breaking change)."""
def slug(s): return "_".join(s.lower().split())
def title(s): return " ".join(w.capitalize() for w in s.split())
