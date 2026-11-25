"""Untrusted text (document chunks, questions, history) on its way into a prompt: the chat model's and the guard's."""

# Untrusted text cannot open or close any tag, so it can never leave (or fake) the block it is wrapped in.
NEUTRAL = str.maketrans({"<": "\u2039", ">": "\u203a"})  # < > become single angle quotes
