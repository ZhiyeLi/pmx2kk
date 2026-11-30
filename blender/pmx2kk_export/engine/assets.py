"""Resolve source asset references conservatively; never rename source files."""
from pathlib import Path
import difflib
EXTENSIONS={'.png','.jpg','.jpeg','.bmp','.tga','.dds','.tif','.tiff','.webp'}
def resolve_texture(path,source_root=None):
 if not path:return '',None
 source=Path(path)
 if source.is_file():return str(source),None
 roots=[source.parent]
 if source_root and Path(source_root)!=source.parent:roots.append(Path(source_root))
 candidates={str(f.resolve()):f for root in roots if root.is_dir() for f in (root.glob('*') if root==source.parent else root.rglob('*')) if f.is_file() and f.suffix.lower() in EXTENSIONS}
 exact=[f for f in candidates.values() if f.name.casefold()==source.name.casefold()]
 if len(exact)==1:found=exact[0];method='unique basename under source directory'
 elif len(exact)>1:raise ValueError('贴图引用不唯一：'+str(source))
 else:
  matches=sorted([(difflib.SequenceMatcher(None,source.name.casefold(),f.name.casefold()).ratio(),str(f)) for f in candidates.values() if f.suffix.lower()==source.suffix.lower()],reverse=True)
  if not matches or matches[0][0]<.9 or len(matches)>1 and matches[0][0]-matches[1][0]<.06:raise ValueError('源贴图缺失或无法唯一匹配：'+str(source))
  found=Path(matches[0][1]);method='unique high-confidence spelling match'
 return str(found),dict(requested=str(source),resolved=str(found),method=method,source_modified=False)
