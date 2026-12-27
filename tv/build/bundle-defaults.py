"""Verify the TV add-ons and register optional defaults in the image manifest."""
import ctypes
from pathlib import Path
import xml.etree.ElementTree as ET

POINTS = {
    "kodi.audiodecoder", "kodi.audioencoder", "kodi.imagedecoder", "kodi.vfs",
    "kodi.gameclient", "kodi.inputstream", "xbmc.ui.screensaver", "xbmc.player.musicviz",
}
root = Path("/usr/local/share/kodi")
manifest = root / "system/addon-manifest.xml"
tree = ET.parse(manifest)
known = {addon.text for addon in tree.findall("./addon")}
catalog = {}
for entry in (root / "addons").glob("*/addon.xml"):
    metadata = ET.parse(entry)
    catalog[metadata.getroot().get("id")] = entry.parent.name, metadata

addons = set(Path("/tmp/tv-addons.txt").read_text().split())
if len(addons) != 76:
    raise ValueError("Expected 76 distinct TV add-ons")
for addon_id in sorted(addons):
    folder, metadata = catalog[addon_id]
    extension = metadata.find("./extension")
    if extension.get("point") not in POINTS:
        raise ValueError(f"Unexpected extension type for {addon_id}")
    library = Path("/usr/local/lib/kodi/addons") / folder / extension.attrib["library_linux"]
    if not library.is_file():
        raise FileNotFoundError(library)
    if addon_id in ("audiodecoder.openmpt", "inputstream.ffmpegdirect"):
        # Loading the new libraries catches ABI and shared dependency failures.
        getattr(ctypes.CDLL(str(library)), "ADDON_Create")
    for dep in metadata.findall("./requires/import"):
        if dep.get("optional") != "true" and dep.get("addon") not in known | addons:
            raise ValueError(f"Missing dependency for {addon_id}: {dep.attrib}")
    if addon_id not in known:
        ET.SubElement(tree.getroot(), "addon", optional="true").text = addon_id
ET.indent(tree)
tree.write(manifest, encoding="utf-8")
print("Verified", len(addons), "optional TV add-ons.")
