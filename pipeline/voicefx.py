import re, numpy as np
SR=24000
def pace(text):
    """Return (speed, pause_after_sec) for a sentence, for a more dramatic delivery."""
    n=len(text.split())
    sp, pause = 0.93, 0.35
    if n<=4: sp, pause = 0.80, 0.75          # short punchy lines land slowly
    elif n<=8: sp, pause = 0.86, 0.5
    elif n>=22: sp = 0.98
    if text.endswith('?'): pause += 0.15
    if text.endswith('...'): sp, pause = sp-0.04, pause+0.5
    if re.search(r'\b(mine|dead|blood|name|names|whisper|died|skull)\b', text, re.I): sp -= 0.04
    return max(0.72, sp), pause
def voice(k, name):
    if '+' in name:
        a,b=name.split('+'); return 0.55*k.get_voice_style(a)+0.45*k.get_voice_style(b)
    return name
