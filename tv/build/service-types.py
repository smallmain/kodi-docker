"""Give Kodi's legacy receivers distinct service types when UxPlay owns AirPlay."""
from pathlib import Path

source = Path("avahi-client/entrygroup.c")
text = source.read_text()
first = text.index("int avahi_entry_group_add_service_strlst(")
at = text.index("    client = group->client;", first)
source.write_text(text[:first] + "#include <stdlib.h>\n" + text[first:at] + """
    /* UxPlay uses the system client library and keeps the Apple types. */
    const char *tv_airplay = getenv("TV_AIRPLAY");
    if (tv_airplay && !strcmp(tv_airplay, "1")) {
        if (port == 36667 && !strcmp(type, "_airplay._tcp"))
            type = "_kodi-airplay._tcp";
        if (port == 36666 && !strcmp(type, "_raop._tcp"))
            type = "_kodi-raop._tcp";
    }

""" + text[at:])
