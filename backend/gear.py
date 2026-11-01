"""Minimum riding gear per category. Base prices are USD-scale and converted per country (India gear is cheaper)."""
from currency import COUNTRIES, money
CORE = [("Helmet (ECE 22.06 / DOT)","Head injuries are the biggest killer; full-face is safest",120,True),
 ("Riding gloves (CE rated)","Hands hit the ground first in a fall",40,True),
 ("Riding jacket with armour (CE level 1+)","Protects shoulders, elbows and back",120,True),
 ("Riding pants or armoured jeans","Normal jeans shred in seconds on tarmac",90,True),
 ("Over-ankle riding boots","Protects ankles and gear-shift foot",90,True)]
EXTRA = {"Sports":[("Back protector (CE level 2)","Fast bikes mean higher-speed crashes",60,True),("Race-style gloves with knuckle guards","Better protection at speed",70,False)],
 "Naked":[("Back protector","No fairing means more exposure",50,False)],
 "Cruiser":[("Sunglasses or visor","Low wind protection on open-face helmets",30,False)],
 "Adventure":[("Knee guards","Gravel and off-road falls",45,True),("Waterproof liner / rain suit","Mixed weather riding",60,True)],
 "Touring":[("Rain suit","Long rides meet all weather",60,True),("Bluetooth helmet communicator","Navigation and safe calls",90,False),("Ear plugs","Wind noise causes hearing loss",5,True)],
 "Scrambler":[("Knee guards","Light off-road use",40,False)],
 "Classic":[("High-visibility vest / reflective strips","Be seen in mixed traffic",15,False)],
 "Commuter":[("Rain jacket / poncho","Monsoon and city rain",25,True),("Reflective strips / hi-vis vest","Be seen in dense traffic",15,False)],
 "Scooter":[("Rain jacket / poncho","Monsoon and city rain",25,True),("Knee guards","Low-speed city falls",30,False),("Reflective strips / hi-vis vest","Be seen in dense traffic",15,False)]}
def gear_for(category, country="IN"):
    C = COUNTRIES[country]; items = []
    light = category in ("Commuter", "Scooter")        # city riding: pants/boots recommended, not must
    for i,(n,w,p,e) in enumerate(CORE + EXTRA.get(category, [])):
        if light and n.startswith(("Riding pants","Over-ankle")): e = False
        if country == "IN" and i == 0: n = "ISI/ECE-certified helmet (helmet is mandatory by law in India)"
        price = p * C["gear_factor"]; price = round(price / 100) * 100 if country == "IN" else price
        items.append({"item":n,"why":w,"price":price,"price_text":money(price,country),"essential":e})
    tot = sum(i["price"] for i in items if i["essential"])
    return {"items":items,"min_budget":tot,"min_budget_text":money(tot,country)}
