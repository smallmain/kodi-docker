"""Use loopback for Kodi's HTTP server. LAN clients enter through lan-remote."""
from pathlib import Path
src=Path('src/microhttpd/daemon.c')
s=src.read_text()
def replace_once(old,new):
    global s
    assert s.count(old)==1, 'Check libmicrohttpd listener defaults before using this version'
    s=s.replace(old,new)
replace_once('''        if (0 != INADDR_ANY)
          servaddr4.sin_addr.s_addr = htonl (INADDR_ANY);''',
             '''        servaddr4.sin_addr.s_addr = htonl (INADDR_LOOPBACK);''')
replace_once('''#ifdef IN6ADDR_ANY_INIT
        static const struct in6_addr static_in6any = IN6ADDR_ANY_INIT;
#endif''','')
replace_once('''#ifdef IN6ADDR_ANY_INIT
        servaddr6.sin6_addr = static_in6any;
#endif''','''        servaddr6.sin6_addr = in6addr_loopback;''')
src.write_text(s)
