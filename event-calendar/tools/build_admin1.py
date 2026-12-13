"""Build the subdivision maps (states, provinces, regions...) shown when a
country is zoomed in, from Natural Earth's 1:10m admin-1 layer (public domain).

Needs node + mapshaper:  npm i mapshaper@0.6.102
Download the source once:
  curl -L -o ne_admin1.geojson https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson
Run from the event-calendar folder:
  python3 tools/build_admin1.py path/to/ne_admin1.geojson path/to/mapshaper
Writes site/data/admin1/<map id>.json (TopoJSON) and site/data/admin1/index.json.
"""
import json, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "admin1"

# map id: (NE adm0_a3, field to dissolve by or None, what one unit is called, description, simplify %)
C = {
 "840": ("USA", None, "State", "50 states and 1 federal district (Washington, D.C.)", 4),
 "124": ("CAN", None, "Province or territory", "10 provinces and 3 territories", 3),
 "036": ("AUS", None, "State or territory", "6 states and 2 mainland territories", 4),
 "826": ("GBR", "geonunit", "Country", "4 countries: England, Scotland, Wales and Northern Ireland", 6),
 "250": ("FRA", "region", "Region", "13 regions in mainland France, plus 5 overseas regions", 6),
 "380": ("ITA", "region", "Region", "20 regions", 6),
 "724": ("ESP", "region", "Autonomous community", "17 autonomous communities and 2 autonomous cities", 6),
 "620": ("PRT", None, "District", "18 districts on the mainland, plus 2 autonomous regions (Azores and Madeira)", 8),
 "372": ("IRL", None, "County", "26 counties, shown here by local council area", 10),
 "528": ("NLD", None, "Province", "12 provinces", 10),
 "756": ("CHE", None, "Canton", "26 cantons", 10),
 "040": ("AUT", None, "State", "9 states (Bundesländer)", 10),
 "246": ("FIN", None, "Region", "Regions (maakunta)", 8),
 "300": ("GRC", None, "Region", "13 regions, plus the self-governing monastic state of Mount Athos", 8),
 "784": ("ARE", None, "Emirate", "7 emirates", 15),
 "682": ("SAU", None, "Region", "13 regions", 6),
 "634": ("QAT", None, "Municipality", "Municipalities (baladiyat)", 25),
 "410": ("KOR", None, "Province or metropolitan city", "17 top-level divisions: 9 provinces and 8 special and metropolitan cities", 10),
 "344": ("HKG", None, "District", "18 districts", 30),
 "702": ("SGP", None, "District", "A city-state, divided into 5 community districts", 30),
 "492": ("MCO", None, "", "A city-state with no states or provinces", 0),
 "652": ("BLM", None, "", "An overseas collectivity of France, with no subdivisions", 0),
}
RENAME = {"Dubay": "Dubai", "Umm Al Qaywayn": "Umm Al Quwain", "Fujayrah": "Fujairah", "Ras Al Khaymah": "Ras Al Khaimah"}


def main(src, ms):
    OUT.mkdir(parents=True, exist_ok=True)
    index = {}
    for mid, (a3, field, unit, desc, pct) in C.items():
        index[mid] = {"unit": unit, "desc": desc, "map": bool(pct)}
        if not pct:
            continue
        dst = OUT / f"{mid}.json"
        cmd = [ms, src, "-filter", f'adm0_a3=="{a3}" && name!="Neutral Zone"']
        if field:
            cmd += ["-dissolve", field, "-rename-fields", f"name={field}"]
        else:
            cmd += ["-filter-fields", "name"]
        cmd += ["-each", f"name = ({json.dumps(RENAME)})[name] || name",
                "-simplify", f"{pct}%", "keep-shapes", "-rename-layers", "regions",
                "-o", "format=topojson", "quantization=1e5", str(dst)]
        subprocess.run(cmd, check=True, capture_output=True)
        print(mid, a3, dst.stat().st_size // 1024, "KB")
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "mapshaper")
