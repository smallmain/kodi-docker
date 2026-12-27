"""Use Kodi's bundled CJK-capable font in Estuary's Default text styles."""
from pathlib import Path
import xml.etree.ElementTree as ET


def patch_fonts(path, replacement="arial.ttf"):
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(path, parser)
    changed = 0
    for font in tree.findall("./fontset[@id='Default']/font"):
        filename = font.find("filename")
        if filename is None:
            continue
        name = Path((filename.text or "").strip()).name.lower()
        label = font.findtext("name", "").lower()
        if any(token in name or token in label for token in ("icon", "symbol", "cjk")):
            continue
        if name.startswith(("notosans", "roboto")) or "mono" in name:
            filename.text = replacement
            changed += 1
    if not changed:
        raise ValueError("Check Estuary's Default font set for this Kodi version")
    tree.write(path, encoding="utf-8", xml_declaration=True)
    return changed


if __name__ == "__main__":
    root = Path("/usr/local/share/kodi")
    skin = root / "addons/skin.estuary"
    replacement = "arial.ttf"
    if not (root / "media/Fonts/arial.ttf").is_file():
        # The general image also supplies WenQuanYi Micro Hei.
        source = Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc").resolve(strict=True)
        replacement = "wqy-microhei.ttf"
        (skin / "fonts" / replacement).symlink_to(source)
    print("Updated Estuary text fonts:", patch_fonts(skin / "xml/Font.xml", replacement))
