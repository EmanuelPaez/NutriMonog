"""
Componentes visuales reutilizables, generación de logo y estilos para NutriMonog.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import streamlit as st
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
CSS_PATH = ASSETS_DIR / "styles.css"
LOGO_PATH = ASSETS_DIR / "logo.png"

SPECIES_EMOJI = {
    "Gallinas": "🐔",
    "Gallinas/pollitas": "🐔",
    "Pollos": "🐥",
    "Codornices": "🐦",
    "Cerdos": "🐷",
    "Conejos": "🐰",
    "Patos": "🦆",
    "Perros": "🐶",
    "Gatos": "🐱",
    "Hámsteres": "🐹",
    "Hámster": "🐹",
    "Peces": "🐟",
    "Equinos": "🐴",
}


def format_species(species: Optional[str]) -> str:
    sp = (species or "").strip()
    if not sp:
        return "🐾 Sin definir"
    emoji = SPECIES_EMOJI.get(sp)
    if not emoji:
        sp_l = sp.lower()
        for key, em in SPECIES_EMOJI.items():
            if key.lower()[:4] in sp_l:
                emoji = em
                break
    return f"{emoji or '🐾'} {sp}"


def ensure_logo_png() -> Path:
    """Genera un logotipo profesional minimalista en PNG si no existe aún."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if LOGO_PATH.exists():
        return LOGO_PATH

    size = 256
    img = Image.new("RGBA", (size, size), (27, 67, 50, 255))
    draw = ImageDraw.Draw(img)

    # Borde dorado circular
    draw.ellipse((10, 10, size - 10, size - 10), fill=(27, 67, 50, 255), outline=(200, 155, 60, 255), width=8)
    # Anillo interior verde natural
    draw.ellipse((26, 26, size - 26, size - 26), fill=(45, 106, 79, 255), outline=(243, 217, 153, 180), width=3)

    # Hoja / grano estilizado en dorado y crema
    draw.polygon([(128, 52), (174, 128), (128, 188), (82, 128)], fill=(200, 155, 60, 255))
    draw.polygon([(128, 68), (160, 128), (128, 174), (96, 128)], fill=(250, 247, 240, 255))
    draw.line([(128, 64), (128, 198)], fill=(27, 67, 50, 255), width=5)

    # Texto NM
    try:
        font = ImageFont.load_default()
        draw.text((104, 200), "NutriMonog", fill=(250, 247, 240, 255), font=font)
    except Exception:
        pass

    img.save(str(LOGO_PATH), format="PNG")
    return LOGO_PATH


def load_custom_css() -> None:
    if CSS_PATH.exists():
        css = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def quality_badge_html(status: str) -> str:
    s = (status or "Preliminar").strip()
    if s == "Verificado":
        cls = "nm-badge-verificado"
    elif s == "Faltante":
        cls = "nm-badge-faltante"
    else:
        cls = "nm-badge-preliminar"
    return f'<span class="nm-badge {cls}">{s}</span>'


def render_kpi_card(label: str, value: str, sub: str = "", gold: bool = False) -> str:
    cls = "nm-kpi nm-kpi-gold" if gold else "nm-kpi"
    return (
        f'<div class="{cls}">'
        f'<div class="nm-kpi-label">{label}</div>'
        f'<div class="nm-kpi-value">{value}</div>'
        f'<div class="nm-kpi-sub">{sub}</div>'
        f"</div>"
    )


def render_module_header(title: str, subtitle: str, icon: str = "🧪") -> None:
    st.markdown(
        f"""
        <div style="background:#FFFFFF;border:1px solid #E2DACB;border-left:5px solid #C89B3C;
                    border-radius:14px;padding:14px 20px;margin-bottom:16px;
                    box-shadow:0 3px 10px rgba(27,67,50,0.05);">
            <div style="font-size:1.35rem;font-weight:700;color:#1B4332;">{icon} {title}</div>
            <div style="font-size:0.9rem;color:#5C6B62;margin-top:3px;">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
