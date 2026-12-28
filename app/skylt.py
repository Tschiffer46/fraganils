"""Skyltarna mellan sajten och skrivbordet (docs/admin-design/skyltar.svg). Assistenten håller i dem.

Läggs in när sidan visas och bara för den som är inloggad, så besökarna och den byggda sajten påverkas inte.
"""
FIGUR = '<path d="M14 128c0-34 18-46 46-46s46 12 46 46z" fill="#fff" stroke="#1B1914" stroke-width="4"/><path d="M48 82l12 20 12-20z" fill="#26402F" stroke="#1B1914" stroke-width="3"/><path d="M60 102v26" stroke="#1B1914" stroke-width="3"/><circle cx="60" cy="48" r="32" fill="#F0CFA8" stroke="#1B1914" stroke-width="4"/><path d="M27 46C24 14 44 6 62 8c22 1 34 14 31 38-6-4-9-12-10-18-14 8-38 8-50 4-1 6-3 11-6 14z" fill="#5B3A22" stroke="#1B1914" stroke-width="3"/><g fill="#fff" stroke="#1B1914" stroke-width="3"><circle cx="47" cy="51" r="11"/><circle cx="73" cy="51" r="11"/><path d="M58 51h4"/></g><circle cx="50" cy="51" r="3.5"/><circle cx="76" cy="51" r="3.5"/><path d="M50 69q10 7 20 0" fill="none" stroke="#1B1914" stroke-width="3" stroke-linecap="round"/>'
BILD = {"skrivbordet": '<rect x="206" y="72" width="108" height="88" rx="6" fill="#FBF8F1"/><rect x="218" y="82" width="84" height="12" rx="4" fill="#F3ECDD"/><rect x="218" y="101" width="84" height="14" rx="7" fill="#26402F"/><rect x="218" y="120" width="84" height="14" rx="7" fill="#fff"/><rect x="218" y="139" width="84" height="14" rx="7" fill="#fff"/>',
        "Qvistig": '<rect x="206" y="300" width="108" height="88" rx="6" fill="#FBF8F1"/><rect x="206" y="300" width="108" height="16" rx="6" fill="#F3ECDD"/><rect x="218" y="324" width="58" height="12" rx="2" fill="#26402F"/><rect x="218" y="343" width="84" height="14" rx="7" fill="#fff"/><path d="M218 367h84M218 377h60"/>'}
PIL = {"skrivbordet": ("M2 16h30M20 2l14 14-14 14", "#E9C46A"), "Qvistig": ("M34 16H4M16 2L2 16l14 14", "#7A2F16")}
# All text är minst 24 px (Nils önskemål). Egna klassnamn, eftersom skylten visas ihop med både site.css och admin.css.
STIL = """<style>
.skylt-rad{display:flex;justify-content:center;padding:14px 16px 6px}
a.skylt{display:flex;align-items:center;max-width:100%;text-decoration:none;font:700 28px/1.2 'Atkinson Hyperlegible',system-ui,sans-serif;border-radius:14px}
a.skylt:focus-visible{outline:5px solid #E9C46A;outline-offset:3px}
.skylt-figur{width:104px;flex:none;margin-right:-6px}
.skylt-bricka{display:flex;align-items:center;gap:18px;position:relative;padding:12px 22px 12px 26px;border-radius:14px;border:4px solid #1B1914;background:#26402F;color:#fff}
.skylt-qvistig .skylt-bricka{border-color:#26402F;background:#fff;color:#26402F}
a.skylt:hover .skylt-bricka{background:#14241B}a.skylt-qvistig:hover .skylt-bricka{background:#F3ECDD}
.skylt-bricka::before{content:"";position:absolute;left:-16px;bottom:14px;width:26px;height:22px;border-radius:50%;background:#F0CFA8;border:3px solid #1B1914;box-sizing:border-box}
.skylt-bild{width:84px;flex:none}.skylt-pil{width:36px;flex:none}
@media(max-width:600px){a.skylt{font-size:24px}.skylt-figur{width:76px}.skylt-bild{display:none}.skylt-bricka{gap:12px;padding:14px 16px 14px 22px}}
</style>"""


def skylt(mot):
    """mot är "skrivbordet" eller "Qvistig"."""
    pil, farg = PIL[mot]
    pil = f'<svg class="skylt-pil" viewBox="-4 -4 44 40" fill="none" stroke="{farg}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{pil}"/></svg>'
    x, y = (206, 72) if mot == "skrivbordet" else (206, 300)
    bild = f'<svg class="skylt-bild" viewBox="{x - 1} {y - 1} 110 90" aria-hidden="true"><g stroke="#1B1914" stroke-width="2">{BILD[mot]}</g></svg>'
    text = f"<span>Till {mot}</span>"
    delar = bild + text + pil if mot == "skrivbordet" else bild + pil + text
    return (f'{STIL}<div class="skylt-rad"><a class="skylt skylt-{mot.lower()}" href="{"/admin/" if mot == "skrivbordet" else "/"}">'
            f'<svg class="skylt-figur" viewBox="8 0 104 130" aria-hidden="true">{FIGUR}</svg><span class="skylt-bricka">{delar}</span></a></div>')
