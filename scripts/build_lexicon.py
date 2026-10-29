"""Build lexicon/entities.json and lexicon/actions.json.

Entity ids are the ones used in annotation/curated/*.tsv. Each entry has:
  type      PERSON | DEITY | GROUP | PLACE | OBJECT | INSTITUTION | ANIMAL | ABSTRACT
  gender    m | f | n | pl | None  (used by the zero-subject resolver, E3)
  names     regexes for proper names (applied with a Tamil word-start boundary)
  epithets  [{pattern, scope:{epic, sections:[lo,hi]}, note}], so an epithet can only
            resolve inside its scope
  members   for GROUP ids that stand for named individuals
  distinct_from  known confusables

Patterns are matched against NFC Tamil text. Each one is written as a stem plus an
optional negative lookahead that blocks a known false positive. These cases were
found by checking the KWIC hits by hand: கோவலர் = cowherds, மாதவி = a creeper,
வஞ்சம் = deceit, இந்திர விழா = the festival rather than the god.
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]

S, M = "silappatikaram", "manimekalai"


def ep(p, epic=None, lo=None, hi=None, note=None):
    d = {"pattern": p}
    if epic:
        d["scope"] = {"epic": epic, "sections": [lo if lo is not None else 0, hi if hi is not None else 30]}
    if note:
        d["note"] = note
    return d


E = {
    # ---- shared protagonists -------------------------------------------------
    "kannaki": dict(type="PERSON", gender="f", label="Kaṇṇaki",
                    names=[r"கண்ணகி"],
                    epithets=[ep(r"பத்தினி(?!த்?\s*கோட்ட|க்\s*கோட்ட)", S, 24, 30, "Pattini, after deification"),
                              ep(r"மா\s*பத்தினி", M, 0, 30),
                              ep(r"கற்புக்\s*கடவுள்", S, 25, 30),
                              ep(r"ஒரு\s*மா\s*மணி", S, 1, 1)],
                    distinct_from=["kannaki_mother"]),
    "kovalan": dict(type="PERSON", gender="m", label="Kōvalaṉ",
                    names=[r"கோவல(?!ர்|ர)"],
                    epithets=[ep(r"மாசாத்துவான்\s*மகன்", S), ep(r"கொடை\s*கெழு\s*தாதை", M, 26, 26)],
                    distinct_from=["kovalan_ancestor", "aycciyar"]),
    "madhavi": dict(type="PERSON", gender="f", label="Mātavi",
                    names=[r"மாதவி(?!க்\s*கொடி|ப்\s*பந்தர்|ப்\s*பூ)"],
                    epithets=[],
                    distinct_from=["madhavi_creeper"]),
    "manimekalai": dict(type="PERSON", gender="f", label="Maṇimēkalai",
                        names=[r"மணிமேகலை(?!\s*த்?\s*தெய்வ)(?!யா)"],
                        epithets=[ep(r"மாதவி\s*(மட\s*)?மகள்", None),
                                  ep(r"இளங்\s*கொடி", M, 3, 30, "very frequent; also generic 'young creeper'"),
                                  ep(r"பூங்\s*கொடி", M, 3, 30),
                                  ep(r"மடக்\s*கொடி", M, 3, 30),
                                  ep(r"கோவலன்\s*மடந்தை", M)],
                        distinct_from=["manimekala_deity"]),
    "chenguttuvan": dict(type="PERSON", gender="m", label="Ceṅkuṭṭuvaṉ",
                         names=[r"செங்குட்டுவ"],
                         epithets=[ep(r"குட்டுவ", S, 25, 30), ep(r"சேரன்", S, 25, 30),
                                   ep(r"வானவன்", S, 25, 30, "Chera title; in MAN = Indra"),
                                   ep(r"வஞ்சி\s*வேந்த", S, 25, 30)]),
    "pandiyan": dict(type="PERSON", gender="m", label="Neṭuñceḻiyaṉ (Pāṇṭiyaṉ)",
                     names=[r"நெடுஞ்\s*செழிய", r"(?<!வெற்றிவேற்\s)(?<!வெற்றிவேல்\s)செழிய"],
                     epithets=[ep(r"பாண்டிய(ன|ன்|னை|ற்)", S, 11, 22), ep(r"தென்னவ", S, 11, 22),
                               ep(r"கூடல்\s*வேந்த", S, 11, 22), ep(r"மீனவ", S, 11, 22)],
                     distinct_from=["vetrivel_celiyan", "pandya_ancestor"]),
    "ilango": dict(type="PERSON", gender="m", label="Iḷaṅkō Aṭikaḷ", names=[r"இளங்கோ"],
                   distinct_from=["ilankilli"]),
    "sattan_poet": dict(type="PERSON", gender="m", label="Cīttalaic Cāttaṉ (poet)",
                        names=[r"சீத்தலைச்\s*சாத்த", r"தண்டமிழ்\s*ஆசான்\s*சாத்த"],
                        epithets=[ep(r"சாத்த(ன|ற்)", S, 0, 0), ep(r"சாத்த(ன|ற்)", M, 0, 0)],
                        distinct_from=["sattan_deity"]),
    "sattan_deity": dict(type="DEITY", gender="m", label="Cāttaṉ (deity)",
                         epithets=[ep(r"சாத்த(ன|ற்)", S, 9, 9), ep(r"சாத்த(ன|ற்)", S, 30, 30)]),
    "madurai": dict(type="PLACE", gender="n", label="Madurai", names=[r"மதுரை", r"மதுரா(?!பதி)"],
                    epithets=[ep(r"கூடல்(?!\s*வேந்த)", S, 11, 30)]),
    "puhar": dict(type="PLACE", gender="n", label="Pukār (Kāvirippūmpaṭṭiṉam)",
                  names=[r"புகார்", r"பூம்புகார்", r"காவிரிப்\s*(பூம்\s*)?பட்டின", r"பட்டினப்பாக்க"]),
    "vanji": dict(type="PLACE", gender="n", label="Vañci",
                  names=[r"வஞ்சி(?=யுள்|யில்|யின்|\s*மா\s*நகர|\s*மாநகர|\s*நகர|\s*மூதூர்|$|\s)(?!\s*வேந்த)"]),
    "kanchi": dict(type="PLACE", gender="n", label="Kāñci", names=[r"காஞ்சி", r"கச்சி"]),
    "madurapati": dict(type="DEITY", gender="f", label="Maturāpati", names=[r"மதுராபதி"]),
    "indra": dict(type="DEITY", gender="m", label="Indra",
                  names=[r"இந்திர(ன|ற்|னு|ர்)"],
                  epithets=[ep(r"ஆயிரம்\s*கண்ணோ", None), ep(r"தேவர்\s*கோ(ன|மா)", None),
                            ep(r"வானவர்\s*தலைவ", M), ep(r"வாசவ", None), ep(r"வானவன்", M, 0, 30, "Indra in MAN")],
                  distinct_from=["indra_festival"]),
    "buddha": dict(type="DEITY", gender="m", label="the Buddha",
                   names=[r"புத்த(ன|ர|னை|ற்)", r"பகவ(ன|ற்)", r"சுகத"],
                   epithets=[ep(r"மன்\s*உயிர்\s*முதல்வ", M), ep(r"அற\s*ஆழி", M)],
                   distinct_from=["buddha_seat", "bodhisattva_ancestor"]),
    "manimekala_deity": dict(type="DEITY", gender="f", label="goddess Maṇimēkalā",
                             names=[r"மணிமேகலா", r"மணிமேகலை\s*த்?\s*தெய்வ"],
                             epithets=[ep(r"மா\s*பெருந்\s*தெய்வ", M, 6, 10)],
                             distinct_from=["manimekalai"]),
    "masattuvan": dict(type="PERSON", gender="m", label="Mācāttuvāṉ", names=[r"மாசாத்துவா?ன"]),
    "killivalavan": dict(type="PERSON", gender="m", label="Kiḷḷivaḷavaṉ (Cilappatikāram)",
                         epithets=[ep(r"கிள்ளி\s*வளவ", S), ep(r"நெடு\s*முடிக்?\s*கிள்ளி", S)],
                         distinct_from=["mavankilli", "ilankilli"]),
    "kanaka_vijaya": dict(type="GROUP", gender="pl", label="Kaṉakaṉ and Vijayaṉ",
                          names=[r"கனக\s*விசய", r"கனகனும்\s*விசயனும்"], members=["kanaka", "vijaya"]),
    "sangaman": dict(type="PERSON", gender="m", label="Caṅkamaṉ", names=[r"சங்கம(ன|னை|ன்)"]),
    "sangaman_wife": dict(type="PERSON", gender="f", label="Nīli (Caṅkamaṉ's wife)", names=[r"நீலி"]),
    "agastya": dict(type="PERSON", gender="m", label="Agastya", names=[r"அகத்திய"]),
    "kaviri": dict(type="PLACE", gender="n", label="Kāviri river", names=[r"காவிரி(?!ப்\s*(பூம்\s*)?பட்டின)(?!ப்\s*படப்பை)"]),
    "kovalan_kannaki": dict(type="GROUP", gender="pl", label="Kōvalaṉ and Kaṇṇaki", members=["kovalan", "kannaki"]),
    "kovalan_ancestor": dict(type="PERSON", gender="m", label="the elder Kōvalaṉ (ancestor)"),
    "chera_king": dict(type="PERSON", gender="m", label="an earlier Chera king (embedded tales)"),
    "chola_king": dict(type="PERSON", gender="m", label="the Chola king of Pukār (SIL)"),
    "courtesans": dict(type="GROUP", gender="pl", label="courtesans"),
    "prisoners": dict(type="GROUP", gender="pl", label="prisoners", names=[r"சிறையோர்", r"சிறைக்\s*கோட்ட"]),
    "prison": dict(type="INSTITUTION", gender="n", label="the prison", names=[r"சிறைக்\s*கோட்ட", r"சிறைக்கோட்ட"]),
    "people": dict(type="GROUP", gender="pl", label="people (generic)"),
    "gods": dict(type="GROUP", gender="pl", label="the gods", names=[r"தேவர்(?!\s*கோ)", r"விண்ணவர்", r"அமரர்"]),
    "puhar_citizens": dict(type="GROUP", gender="pl", label="people of Pukār"),
    "mad_elephant": dict(type="ANIMAL", gender="n", label="a rogue elephant"),
    "cow": dict(type="ANIMAL", gender="n", label="a cow"),
    "travellers": dict(type="GROUP", gender="pl", label="travellers"),
    "kaval_bhutam": dict(type="DEITY", gender="m", label="the guardian Bhūta of Pukār",
                         distinct_from=["bhuta_catukkam"]),
    # ---- Silappatikaram ------------------------------------------------------
    "kavunti": dict(type="PERSON", gender="f", label="Kavunti Aṭikaḷ", names=[r"கவுந்தி"],
                    epithets=[ep(r"மா\s*தவத்\s*தாட்டி", S, 10, 15)]),
    "madari": dict(type="PERSON", gender="f", label="Mātari", names=[r"மாதரி"]),
    "madalan": dict(type="PERSON", gender="m", label="Māṭalaṉ", names=[r"மாடல"],
                    distinct_from=["madalan_brahmin"]),
    "madalan_brahmin": dict(type="PERSON", gender="m", label="the Brahmin from Māṅkāṭu (SIL 11)",
                            epithets=[ep(r"மாங்காட்டு\s*மறைய", S, 11, 11), ep(r"மறையோ(ன|ற்)", S, 11, 11)]),
    "devanti": dict(type="PERSON", gender="f", label="Tēvanti", names=[r"தேவந்தி"]),
    "koperundevi": dict(type="PERSON", gender="f", label="Kōpperuntēvi", names=[r"கோப்பெருந்\s*தேவி"]),
    "porkollan": dict(type="PERSON", gender="m", label="the goldsmith",
                      names=[r"பொற்\s*கொல்ல", r"பொற்கொல்ல", r"கொல்ல(ன|னை|ன்)"]),
    "kavalar": dict(type="GROUP", gender="pl", label="the guards", names=[r"காவலர்"]),
    "aycciyar": dict(type="GROUP", gender="pl", label="the herdswomen", names=[r"ஆய்ச்சியர்", r"ஆயர்"]),
    "kuravar": dict(type="GROUP", gender="pl", label="hill people (Kuravar)", names=[r"குறவர்", r"குன்றக்\s*குரவ"]),
    "eyinar": dict(type="GROUP", gender="pl", label="hunters (Eyiṉar)", names=[r"எயினர்", r"மறவர்"]),
    "korravai": dict(type="DEITY", gender="f", label="Koṟṟavai", names=[r"கொற்றவை", r"ஐயை"]),
    "kosikan": dict(type="PERSON", gender="m", label="Kōcikaṉ (SIL 13)", names=[r"கோசிக"]),
    "vasantamalai": dict(type="PERSON", gender="f", label="Vacantamālai (SIL)", names=[r"வசந்த\s*மாலை"]),
    "vetrivel_celiyan": dict(type="PERSON", gender="m", label="Veṟṟivēṟceḻiyaṉ", names=[r"வெற்றிவே[ற்ல்]\s*செழிய"]),
    "pandya_ancestor": dict(type="PERSON", gender="m", label="an earlier Pāṇṭiya king (embedded tales)"),
    "varttikan": dict(type="PERSON", gender="m", label="Vārttikaṉ", names=[r"வார்த்திக"]),
    "silambu": dict(type="OBJECT", gender="n", label="the anklet", names=[r"சிலம்பு", r"சிலம்பி(ன|னை)"]),
    "kannaki_mother": dict(type="PERSON", gender="f", label="Kaṇṇaki's mother"),
    "kovalan_mother": dict(type="PERSON", gender="f", label="Kōvalaṉ's mother"),
    "arugan": dict(type="DEITY", gender="m", label="the Arhat (Jain)", names=[r"அருக(ன|ற்)"]),
    "vaiyai": dict(type="PLACE", gender="n", label="Vaiyai river", names=[r"வையை(?!\s*ய?\s*தெய்வ)"]),
    "agni": dict(type="DEITY", gender="m", label="Agni (Fire god)", names=[r"அழல்\s*கடவுள்", r"அங்கி\s*தெய்வ", r"தீக்\s*கடவுள்"]),
    "salini": dict(type="PERSON", gender="f", label="Cāliṉi (oracle)", names=[r"சாலினி"]),
    "malati": dict(type="PERSON", gender="f", label="Mālati", names=[r"மாலதி"]),
    "vanacarini": dict(type="DEITY", gender="f", label="the forest goddess", names=[r"வனசாரிணி", r"வன\s*தெய்வ"]),
    "mayavan": dict(type="DEITY", gender="m", label="Māyavaṉ (Viṣṇu)", names=[r"மாயவ", r"மாயோ(ன|ன்)"]),
    "neelan": dict(type="PERSON", gender="m", label="Nīlaṉ (envoy)", names=[r"நீலன்"]),
    "northern_kings": dict(type="GROUP", gender="pl", label="the northern kings", members=["kanaka", "vijaya"]),
    "aryan_kings": dict(type="GROUP", gender="pl", label="the Aryan kings", names=[r"ஆரிய\s*மன்னர்", r"ஆரியர்"]),
    # ---- Manimekalai ---------------------------------------------------------
    "sutamati": dict(type="PERSON", gender="f", label="Sutamati", names=[r"சுதமதி"]),
    "udayakumaran": dict(type="PERSON", gender="m", label="Udayakumāraṉ",
                         names=[r"உதயகுமர"],
                         epithets=[ep(r"மன்னவன்\s*மக(ன|ற்)", M, 3, 22), ep(r"அரசிளங்\s*குமர", M, 3, 22),
                                   ep(r"இளங்கோ(ன|வேந்த)", M, 3, 22)]),
    "rajamadevi": dict(type="PERSON", gender="f", label="Rājamātēvi", names=[r"இராசமாதேவி"],
                       epithets=[ep(r"மா\s*பெருந்\s*தேவி|மாபெருந்தேவி", M, 21, 24)]),
    "aravana_adigal": dict(type="PERSON", gender="m", label="Aṟavaṇa Aṭikaḷ", names=[r"அறவண"]),
    "mavankilli": dict(type="PERSON", gender="m", label="Māvaṇkiḷḷi (Kiḷḷivaḷavaṉ, Neṭumuṭik Kiḷḷi)",
                       names=[r"மாவண்\s*கிள்ளி"],
                       epithets=[ep(r"கிள்ளி(?!\s*வளவ)", M, 19, 23), ep(r"கிள்ளி\s*வளவ", M),
                                 ep(r"நெடு\s*முடிக்?\s*கிள்ளி", M)],
                       note="Identified with Neṭumuṭik Kiḷḷi / Kiḷḷivaḷavaṉ following the expert review"),
    "aputtiran": dict(type="PERSON", gender="m", label="Āputtiraṉ / Puṇṇiyarācaṉ",
                      names=[r"ஆபுத்திர", r"புண்ணியராச"],
                      epithets=[ep(r"சாவக\s*மன்ன", M, 24, 28)]),
    "satuvan": dict(type="PERSON", gender="m", label="Cātuvaṉ", names=[r"சாதுவ"]),
    "chitrapati": dict(type="PERSON", gender="f", label="Cittirāpati", names=[r"சித்திராபதி"]),
    "kanchanan": dict(type="PERSON", gender="m", label="Kāñcaṉaṉ", names=[r"காஞ்சன"],
                      epithets=[ep(r"விஞ்சைய", M, 20, 22)]),
    "kayacandikai": dict(type="PERSON", gender="f", label="Kāyacaṇṭikai", names=[r"காயசண்டிகை"]),
    "tivatilakai": dict(type="DEITY", gender="f", label="Tīvatilakai", names=[r"தீவதிலகை"]),
    "champapati": dict(type="DEITY", gender="f", label="Campāpati", names=[r"சம்பாபதி"]),
    "atirai": dict(type="PERSON", gender="f", label="Ātirai", names=[r"ஆதிரை"]),
    "amudasurabhi": dict(type="OBJECT", gender="n", label="Amutacurapi (the bowl)", names=[r"அமுதசுரபி"],
                         epithets=[ep(r"பாத்திர", M, 11, 30)]),
    "gotami": dict(type="PERSON", gender="f", label="Kōtamai", names=[r"கோதமை"]),
    "visakai": dict(type="PERSON", gender="f", label="Vicākai", names=[r"விசாகை"]),
    "kantirpavai": dict(type="DEITY", gender="f", label="Kantiṟpāvai", names=[r"கந்திற்\s*பாவை"]),
    "vayantamalai": dict(type="PERSON", gender="f", label="Vayantamālai (MAN)", names=[r"வயந்த\s*மாலை"]),
    "kausikan": dict(type="PERSON", gender="m", label="Kaucikaṉ (MAN 5)", names=[r"கௌசிக"]),
    "brahmadharman": dict(type="PERSON", gender="m", label="Piramatarumaṉ", names=[r"பிரம\s*தரும"]),
    "dharmadatta": dict(type="PERSON", gender="m", label="Tarumatattaṉ", names=[r"தரும\s*தத்த"]),
    "sangadharman": dict(type="PERSON", gender="m", label="Caṅkatarumaṉ", names=[r"சங்க\s*தரும"]),
    "dharmasavakan": dict(type="PERSON", gender="m", label="Tarumacāvakaṉ", names=[r"தருமசாவக"]),
    "janamitran": dict(type="PERSON", gender="m", label="Caṉamittiraṉ", names=[r"சனமித்திர"]),
    "ilankilli": dict(type="PERSON", gender="m", label="Iḷaṅkiḷḷi", names=[r"இளங்\s*கிள்ளி"]),
    "pilivalai": dict(type="PERSON", gender="f", label="Pīlivaḷai", names=[r"பீலிவளை"]),
    "chinta_devi": dict(type="DEITY", gender="f", label="Cintātēvi", names=[r"சிந்தா\s*தேவி", r"கலைப்\s*பாவா"]),
    "maruti": dict(type="PERSON", gender="f", label="Maruti", names=[r"மருதி"]),
    "sadhucakra": dict(type="PERSON", gender="m", label="Cātucakkaraṉ", names=[r"சாது\s*சக்கர"]),
    "tuccayan": dict(type="PERSON", gender="m", label="Tuccayaṉ", names=[r"துச்சய"]),
    "kakantan": dict(type="PERSON", gender="m", label="Kākantaṉ", names=[r"காகந்த"]),
    "sarngalan": dict(type="PERSON", gender="m", label="Cārṅkalaṉ", names=[r"சார்ங்கல"]),
    "cholika_enadi": dict(type="PERSON", gender="m", label="Cōḻika Ēṉāti", names=[r"சோழிக\s*ஏனாதி"]),
    "bhuta_catukkam": dict(type="PLACE", gender="n", label="the Bhūta crossroads", names=[r"பூத\s*சதுக்க"]),
    "buddha_seat": dict(type="OBJECT", gender="n", label="the Buddha seat (pīṭikai)", names=[r"பீடிகை"]),
    "hungry_poor": dict(type="GROUP", gender="pl", label="the hungry and destitute",
                        names=[r"பசிப்\s*பிணி", r"பசி\s*நோய்\s*உற்றோர்", r"ஆற்றா\s*மாக்கள்"]),
    "all_beings": dict(type="GROUP", gender="pl", label="all living beings", names=[r"மன்\s*உயிர்க்கு\s*எல்லாம்", r"எல்லா\s*உயிரு?ம்"]),
    "naga_chief": dict(type="PERSON", gender="m", label="the Nāga chief (MAN 16)"),
    "vedic_brahmins": dict(type="GROUP", gender="pl", label="the Vedic Brahmins (MAN 13)"),
    "vidyadhara": dict(type="PERSON", gender="m", label="a Vidyādhara (SIL 6)"),
    "chakravala_monks": dict(type="GROUP", gender="pl", label="monks of the Cakravāḷa hall"),
    "aputtiran_kingdom": dict(type="PLACE", gender="n", label="Puṇṇiyarācaṉ's kingdom (Nākapuram)", names=[r"நாகபுர"]),
}

GROUPS_EXTRA = {"parattai_pair": ["parattai", "parattai_companion"],
                "kovalan_parents": ["masattuvan", "kovalan_mother"],
                "alumbil_vel_accountants": ["alumbil_vel", "ayakkanakkar"]}

# Entities introduced by the expert review (see annotation/expert_review/corrections.json).
E.update({
    "kovalan_parents": dict(type="GROUP", gender="pl", label="Kōvalaṉ's parents"),
    "alumbil_vel": dict(type="PERSON", gender="m", label="Aḻumpil Vēḷ", names=[r"அழும்பில்\s*வே"]),
    "ayakkanakkar": dict(type="GROUP", gender="pl", label="the revenue accountants (āyakkaṇakkar)",
                         names=[r"ஆயக்\s*கணக்க"]),
    "alumbil_vel_accountants": dict(type="GROUP", gender="pl", label="Aḻumpil Vēḷ and the accountants"),
    "chera_army": dict(type="GROUP", gender="pl", label="the Chera army"),
    "naval_fruit": dict(type="OBJECT", gender="n", label="the nāval fruit", names=[r"நாவல்\s*கனி"]),
    "charanar": dict(type="PERSON", gender="m", label="the Cāraṇar (Jain sage)", names=[r"சாரண"]),
    "amudapati": dict(type="PERSON", gender="f", label="Amutapati"),
})


def main():
    # every id used in the curated events gets at least a stub
    with open(ROOT / "data/processed/events_curated.jsonl", encoding="utf-8") as fh:
        events = [json.loads(row) for row in fh]
    ids = {e[k] for e in events for k in ("initiator", "target", "beneficiary", "addressee") if e[k]}
    out = {}
    for i in sorted(ids | set(E)):
        d = {"id": i, "type": None, "gender": None, "label": i.replace("_", " "), "names": [],
             "epithets": [], "members": [], "distinct_from": []}
        if i in E:
            d.update(E[i])
        else:
            d["stub"] = True
            if any(t in i for t in ("people", "citizens", "_kings", "monks", "women", "sages", "brahmins",
                                    "guards", "servants", "debaters", "prisoners", "_pair", "beings")):
                d["type"], d["gender"] = "GROUP", "pl"
        if i in GROUPS_EXTRA:
            d["members"] = GROUPS_EXTRA[i]
        out[i] = d
    (ROOT / "lexicon").mkdir(exist_ok=True)
    with open(ROOT / "lexicon/entities.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    n_pat = sum(1 for d in out.values() if d["names"] or d["epithets"])
    print(f"{len(out)} entities; {n_pat} with surface patterns; {sum(1 for d in out.values() if d.get('stub'))} stubs")


if __name__ == "__main__":
    main()
