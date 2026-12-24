"""Finds swear words. Hungarian and English are built in; for any other language, or taste, there are your own lists."""
import re

# Beginnings of words, or whole words with \b behind them. Only strong ones: a wrong flag costs a look, so mild words are left out.
BUILT_IN = r'''
  kurv | (?:ki|el|meg|be|le|fel|rá|át|oda|szét|össze|bele|végig|vissza|agyon|körbe|anya)?bas+z(?!us|ur|al(?!om)|k(?:\b|o|f|u|i)) | fas+z(?!i|én|er|ob|eg|ál|agú|om[aá]?ny) | \w*fasz(?:om|od|a|ság|kalap|fej|szop)?\b | \w*geci | p[iu]cs[aá] | pin[aá](?:k|t|d|m|ja|j[aá]t|ban|ba|s)?\b | segg
  | (?:le|be|össze|ki|el|meg|szét|bele|ló|tehén|disznó|macska|kutya|leg)?szar(?!v|k|d[ií]n|u|of|ác) | (?:le|be|össze|el|ki|híg)?fos(?:ik|ni|ás|ol|t|sal|ok|ós)?\b | buzi | köcsög | ribanc | szop(?:ni|ás|d|ja|j|tam|sz|jon|jál|ik|at)\b | (?:el|be|szét|meg|le|fel)k[uú]r(?:ni|t|ta|tam|tad|ás|ja|od)?\b | csöcs
  | \w*fuck | (?:bull|horse|dip)?shit(?!ak|t[ai]) | bitch | \w*(?:ass|arse)(?:hole|holes)\b | bastard | cunt | dick(?:s|head|heads)?\b | puss(?:y|ies)\b | cock(?:s|sucker|suckers)?\b | slut | whore | twat | wank | pricks?\b | (?:god)?damn | nigg(?:a|er) | fag(?:s|got|gots)?\b
'''

def split(text): return [w for w in re.split(r'[\s,;]+', text.casefold()) if w.strip('*')]
def pattern(words):
    """"word" is that word only, "word*" every word that starts like it"""
    return re.compile('|'.join(re.escape(w.rstrip('*')) + ('' if w.endswith('*') else r'\Z') for w in words) or r'(?!)', re.I)

class Finder:
    def __init__(self, more='', fine=''): self.built = re.compile(BUILT_IN, re.I | re.X); self.more, self.fine = pattern(split(more)), pattern(split(fine))
    def __call__(self, word): w = word.casefold(); return not self.fine.match(w) and bool(self.built.match(w) or self.more.match(w))
