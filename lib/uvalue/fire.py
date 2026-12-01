# -*- coding: utf-8 -*-
"""The fire line under the U-value: insulation Euroclass against building height (external walls only).

height: under_11 | 11_18 | 18_plus; building: dwelling | residential | other.
Approved Document B recommends A2-s1,d0 or better in external walls of residential buildings from 11 m;
Regulation 7(2) bans worse in external walls of relevant buildings 18 m and over (flats, student
accommodation, care homes, hospitals, boarding houses), which "other" buildings are not.
"""
LIMITED = ("A1", "A2-s1,d0")
RESIDENTIAL = ("dwelling", "residential")


def line(euroclass, height, building, external_wall):
    """(level, headline, detail); level info | warn | stop."""
    ok = euroclass in LIMITED
    kind = "non-combustible" if ok else "combustible"
    if ok or not external_wall or building not in RESIDENTIAL or height == "under_11":
        detail = u" No restriction under 11 m." if height == "under_11" and not ok and external_wall else u""
        return "info", u"Fire: Euroclass {} ({}).".format(euroclass, kind), detail
    if height == "11_18":
        return ("warn", u"Fire: Euroclass {} at 11-18 m.".format(euroclass),
                u" Approved Document B recommends A2-s1,d0 or better in external walls of residential "
                u"buildings at this height. Consider stone or glass wool.")
    return ("stop", u"Fire: not allowed at 18 m and over.",
            u" Regulation 7(2) requires A2-s1,d0 or better in external walls of relevant buildings 18 m and "
            u"over. Use stone or glass wool.")
