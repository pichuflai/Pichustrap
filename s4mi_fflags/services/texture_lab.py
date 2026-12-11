from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageOps
from typing import Iterable

OUTPUT_DIR = Path.home() / "Pichustrap-Texture-Packs"

def potato_texture(source: str | Path, *, size=(24, 24), colors=4,
                   grayscale=False, output_dir: str | Path = OUTPUT_DIR) -> Path:
    """Create a deliberately degraded PNG without modifying the source."""
    src = Path(source).expanduser()
    if not src.is_file():
        raise FileNotFoundError(f"No existe la imagen: {src}")
    if not (2 <= colors <= 256):
        raise ValueError("La paleta debe contener entre 2 y 256 colores.")
    if len(size) != 2 or any(type(x) is not int or x < 1 or x > 4096 for x in size):
        raise ValueError("Resolución inválida (1–4096 por dimensión).")
    outdir = Path(output_dir).expanduser()
    outdir.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as original:
        image = ImageOps.exif_transpose(original).convert("RGBA")
        alpha = image.getchannel("A")
        rgb = image.convert("RGB").resize(size, Image.Resampling.LANCZOS)
        if grayscale:
            rgb = ImageOps.grayscale(rgb).convert("RGB")
        quantized = rgb.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
        result = quantized.convert("RGBA")
        result.putalpha(alpha.resize(size, Image.Resampling.NEAREST))
        # Nearest-neighbor enlargement makes the low-resolution pixels visible.
        scale = max(1, min(32, 512 // max(size)))
        if scale > 1:
            result = result.resize((size[0]*scale, size[1]*scale), Image.Resampling.NEAREST)
        target = outdir / f"{src.stem}_PICHUSTRAP_POTATO.png"
        counter = 1
        while target.exists():
            target = outdir / f"{src.stem}_PICHUSTRAP_POTATO_{counter}.png"
            counter += 1
        result.save(target, format="PNG", optimize=True)
    return target

def batch_process(paths: Iterable[str | Path], **kwargs) -> list[Path]:
    """Validate every source before writing any output, then process in order."""
    sources = [Path(path).expanduser() for path in paths]
    if not sources:
        raise ValueError("Seleccioná al menos una imagen.")
    if len({str(path.resolve()) for path in sources}) != len(sources):
        raise ValueError("La selección contiene imágenes duplicadas.")
    for source in sources:
        if not source.is_file():
            raise FileNotFoundError(f"No existe la imagen: {source}")
        try:
            with Image.open(source) as image:
                image.verify()
        except Exception as exc:
            raise ValueError(f"Imagen inválida o no compatible ({source.name}): {exc}") from exc
    return [potato_texture(source, **kwargs) for source in sources]
