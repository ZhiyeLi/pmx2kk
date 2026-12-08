"""Conservative recovery for a missing image with a stale file extension."""
from pathlib import Path

IMAGE_EXTENSIONS={'.png','.tga','.jpg','.jpeg','.bmp','.tif','.tiff','.dds','.webp','.exr','.hdr'}

def alternative_image(path):
    path=Path(path)
    if path.exists() or not path.parent.is_dir():return None
    matches=[p for p in path.parent.iterdir() if p.is_file()
             and p.stem.casefold()==path.stem.casefold() and p.suffix.lower() in IMAGE_EXTENSIONS]
    # Do not guess between variants or search another character's directories.
    if len(matches)>1:raise ValueError('缺失贴图存在多个同名候选，请手动定位：'+str(path))
    return matches[0] if matches else None
