"""Synthetic package, version 1.0: slug keeps dashes, title-cases words."""
def slug(s): return "-".join(s.lower().split())
def title(s): return " ".join(w.capitalize() for w in s.split())
