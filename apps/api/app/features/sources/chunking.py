"""Pages become overlapping chunks of whole words, each within max_chars and never spanning two pages."""

import re


def chunk(
    pages: list[tuple[int | None, str]], max_chars: int = 1000, overlap: int = 200
) -> list[tuple[int | None, str]]:
    out = []
    for page, text in pages:
        # a "word" longer than max_chars is the only thing ever cut
        words = [m.span() for m in re.finditer(rf"\S{{1,{max_chars}}}", text)]
        i = 0
        while i < len(words):
            j = i
            while j + 1 < len(words) and words[j + 1][1] - words[i][0] <= max_chars:
                j += 1
            out.append((page, text[words[i][0] : words[j][1]]))
            if j + 1 == len(words):
                break
            end = words[j][1]
            i = next(n for n in range(i + 1, j + 2) if words[n][0] >= end - overlap)
    return out
