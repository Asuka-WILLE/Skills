"""Check the bundled local fonts against a literal string or a UTF-8 copy file."""
from pathlib import Path
import argparse, unicodedata
from fontTools.ttLib import TTFont
parser=argparse.ArgumentParser()
parser.add_argument("copy",help="literal text, or @path to UTF-8 plain text")
parser.add_argument("--font",type=Path)
args=parser.parse_args()
s=Path(args.copy[1:]).read_text(encoding="utf-8-sig") if args.copy.startswith("@") else args.copy
chars=sorted(set(c for c in unicodedata.normalize("NFC",s) if not c.isspace()))
fonts=[args.font] if args.font else sorted((Path(__file__).resolve().parents[1]/'assets/fonts').glob('*.otf'))
if not fonts:raise SystemExit("No font files")
for path in fonts:
 with TTFont(path) as f:
  cmap=f.getBestCmap()
  missing=[c for c in chars if ord(c) not in cmap]
  print(f["name"].getDebugName(6),len(chars)-len(missing),"/",len(chars),"missing", " ".join(missing) or "-")

