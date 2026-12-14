"""Per-leaf keyword patterns for the heuristic title classifier (Phase 3c).

Each entry maps to a leaf in `docs/reference/job-taxonomy.md`. The classifier
applies these patterns case-insensitively, with `\b` word boundaries.

Design notes:
- Strict-to-medium aggression (precision-first). Better to leave a title
  ambiguous (kicked to LLM) than to mis-classify.
- Patterns intentionally cover the multilingual templates surfaced in
  `docs/investigation/role_phase3_cluster_review.md` — German, French,
  Italian, Spanish, Portuguese, Dutch, Polish, Czech, Hungarian variants
  where templates exist in those languages.
- `exclusions` per leaf: if a title matches both a leaf pattern AND an
  exclusion pattern, the leaf is NOT considered. Used to disambiguate
  cases like "Account Manager" (Sales) vs "Account Manager (Marketing)"
  where the latter sits in a different leaf.
- Apprenticeship handling: Phase 3a's strip already removed `Ausbildung`,
  `Werkstudent`, `Praktikum`, `Stagiaire`, `Estágio`, etc. The function
  word is already exposed in `stripped_title`. No extra prefix-strip here.

The classifier resolves multi-leaf matches by handing the title to the LLM
layer (Phase 3c step 3). Heuristic only assigns when EXACTLY ONE leaf matches.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Leaf:
    top_level: int          # 1..22
    leaf: int               # 1..N within top-level
    name: str               # display name
    path: str               # full path "Top-level > Leaf"
    patterns: tuple[str, ...]
    exclusions: tuple[str, ...] = ()


# -----------------------------------------------------------------------------
# 1. Software & Data Engineering
# -----------------------------------------------------------------------------
LEAVES: list[Leaf] = [
    Leaf(1, 1, "Backend Engineering",
         "Software & Data Engineering > Backend Engineering",
         patterns=(
             r"\bback[\s\-]?end\s+(?:software\s+)?(?:engineer|developer|dev)\b",
             r"\bjava\s+(?:developer|engineer)\b",
             r"\bspring\s*boot\b",
             r"\bgolang?\s+(?:developer|engineer)\b",
             r"\bnode(?:\.js)?\s+(?:developer|engineer)\b",
             r"\b\.NET\s+(?:developer|engineer)\b",
             r"\bphp\s+(?:laravel\s+)?(?:developer|engineer)\b",
             r"\blaravel\s+developer\b",
             r"\brust\s+(?:software\s+)?(?:developer|engineer)\b",
             r"\bkotlin\s+(?:developer|engineer)\b",
         ),
         exclusions=(r"\bfull[\s\-]?stack\b",)),
    Leaf(1, 2, "Frontend / Mobile Engineering",
         "Software & Data Engineering > Frontend / Mobile Engineering",
         patterns=(
             r"\bfront[\s\-]?end\s+(?:software\s+)?(?:engineer|developer|dev)\b",
             r"\bios\s+(?:engineer|developer)\b",
             r"\bandroid\s+(?:engineer|developer)\b",
             r"\bmobile\s+(?:software\s+)?(?:engineer|developer)\b",
             r"\b(?:react|angular|vue)\s+(?:developer|engineer)\b",
             r"\bswift\s+developer\b",
         ),
         exclusions=(r"\bfull[\s\-]?stack\b",)),
    Leaf(1, 3, "Full-Stack Engineering",
         "Software & Data Engineering > Full-Stack Engineering",
         patterns=(
             r"\bfull[\s\-]?stack\b",
         )),
    Leaf(1, 4, "Data Engineering",
         "Software & Data Engineering > Data Engineering",
         patterns=(
             r"\bdata\s+engineer(?:ing)?\b",
             r"\bcloud\s+data\s+engineer\b",
             r"\bkafka\s+(?:platform\s+)?engineer\b",
             r"\betl\s+(?:engineer|developer)\b",
             r"\bdata\s+platform\s+(?:engineer|architect)\b",
         )),
    Leaf(1, 5, "DevOps / Infrastructure / Security Engineering",
         "Software & Data Engineering > DevOps / Infrastructure / Security",
         patterns=(
             r"\bdevops\s+(?:engineer|developer)\b",
             r"\bdevsecops\b",
             r"\bsre\b",
             r"\bsite\s+reliability\s+engineer\b",
             r"\binfrastructure\s+engineer\b",
             r"\bsecurity\s+engineer\b",
             r"\binformation\s+security\s+engineer\b",
             r"\bcloud\s+(?:engineer|architect)\b",
             r"\bplatform\s+engineer\b",
             r"\bcyber(?:\s*security)?\s+engineer\b",
         )),
    Leaf(1, 6, "ML / AI Engineering",
         "Software & Data Engineering > ML / AI Engineering",
         patterns=(
             r"\bmachine\s+learning\s+(?:engineer|scientist)\b",
             r"\bml\s+engineer\b",
             r"\bdeep\s+learning\s+engineer\b",
             r"\bai\s+(?:engineer|developer|architect|agent\s+architect)\b",
             r"\bcomputer\s+vision\s+engineer\b",
             r"\bnlp\s+engineer\b",
             r"\bllm\s+(?:ai\s+)?engineer\b",
             r"\bapplied\s+ai\s+engineer\b",
             r"\bartificial\s+intelligence\s+engineer\b",
         )),
    # -------------------------------------------------------------------------
    # 2. Data & Analytics
    # -------------------------------------------------------------------------
    Leaf(2, 1, "Data Analyst",
         "Data & Analytics > Data Analyst",
         patterns=(
             r"\bdata\s+analyst\b",
             r"\baudit\s+data\s+analyst\b",
         )),
    Leaf(2, 2, "Data Scientist",
         "Data & Analytics > Data Scientist",
         patterns=(
             r"\bdata\s+scientist\b",
         )),
    Leaf(2, 3, "Business Analyst",
         "Data & Analytics > Business Analyst",
         patterns=(
             r"\bbusiness\s+analyst\b",
             r"\bfinance\s+business\s+analyst\b",
         )),
    Leaf(2, 4, "Pricing / Quantitative Analyst",
         "Data & Analytics > Pricing / Quantitative Analyst",
         patterns=(
             r"\bpricing\s+analyst\b",
             r"\bquant(?:itative)?\s+analyst\b",
             r"\bquant\s+(?:developer|portfolio\s+manager)\b",
         )),
    # -------------------------------------------------------------------------
    # 3. Industrial / Manufacturing Engineering
    # -------------------------------------------------------------------------
    Leaf(3, 1, "Mechanical Engineering",
         "Industrial / Manufacturing Engineering > Mechanical Engineering",
         patterns=(
             r"\bmechanical\s+engineer\b",
             r"\bmaschinenbauingenieur\b",
             r"\bingénieur\s+mécanique\b",
             # Standalone Mechatroniker — industrial. Automotive variants
             # (KFZ/Kraftfahrzeug/Daimler Truck/...) are excluded below so they
             # route to leaf 15.1 instead.
             r"\bmechatroniker\b",
             r"\bmaschinen\s+und\s+anlagenführer\b",
             r"\bzerspanungsmechaniker\b",
         ),
         exclusions=(
             r"\bkfz\b", r"\bkraftfahrzeug\b", r"\bnutzfahrzeug\b",
             r"\bdaimler\s+truck\b", r"\bdaimler\s+buses\b",
             r"\bvehicle\b", r"\bautomobile?\b", r"\btruck\b",
             r"\bmercedes\s+benz\b", r"\bservicetechniker\b",
         )),
    Leaf(3, 2, "Electrical / Electronics Engineering",
         "Industrial / Manufacturing Engineering > Electrical / Electronics",
         patterns=(
             r"\belectrical\s+engineer\b",
             r"\belektroingenieur\b",
             r"\belektroniker\s+für\s+(?:geräte|betriebstechnik|automatisierung)\b",
             r"\bpower\s+electronics\s+engineer\b",
             r"\basic\s+(?:designer|engineer)\b",
             r"\bpcb\s+(?:designer|engineer)\b",
             r"\beplan\s+electrical\s+design\b",
         )),
    Leaf(3, 3, "Production / Manufacturing Engineering",
         "Industrial / Manufacturing Engineering > Production / Manufacturing",
         patterns=(
             r"\bmanufacturing\s+engineer\b",
             r"\bproduction\s+engineer\b",
             r"\bproduktionsingenieur\b",
             r"\bfertigungsingenieur\b",
             r"\bindustrial\s+engineer\b",
         )),
    Leaf(3, 4, "Quality Engineering",
         "Industrial / Manufacturing Engineering > Quality Engineering",
         patterns=(
             r"\bquality\s+engineer\b",
             r"\bquality\s+assurance\s+engineer\b",
             r"\bqa\s+engineer\b",
             r"\bcertification\s+engineer\b",
         ),
         exclusions=(r"\bsoftware\b", r"\btest\b")),
    Leaf(3, 5, "Aerospace Engineering",
         "Industrial / Manufacturing Engineering > Aerospace Engineering",
         patterns=(
             r"\baerospace\s+engineer\b",
             r"\baircraft\s+(?:maintenance\s+)?(?:engineer|technician)\b",
             r"\b(?:a330|a350|a400m)\b",
             r"\bsatellite\s+(?:ground\s+segment|systems?)\b",
             r"\bairbus\s+(?:atlantic|protect|upnext)\b",
         )),
    # -------------------------------------------------------------------------
    # 4. Sales / Account Management
    # -------------------------------------------------------------------------
    Leaf(4, 1, "Sales Representative",
         "Sales / Account Management > Sales Representative",
         patterns=(
             r"\bsales\s+(?:representative|rep|exec|executive)\b",
             r"\bvertriebsmitarbeiter\b",
             r"\binside\s+sales\b",
             r"\bconseiller\s+commercial\b",
             r"\bconseiller\s+(?:expérimenté\s+)?en\s+gestion\s+de\s+patrimoine\b",
             r"\bwealth\s+management\s+(?:financial\s+)?advisor\b",
             r"\btelephone\s+sales\s+executive\b",
         ),
         exclusions=(
             r"\baccount\s+executive\b",
             # Field/territory/regional/Außendienst sales should route to 4.4
             # Field Sales, not 4.1 Sales Rep — even when "Sales Executive" or
             # "Vertriebsmitarbeiter" also appears in the title.
             r"\bfield\s+sales\b",
             r"\baußendienst\b",
             r"\bregional\s+sales\b",
             r"\barea\s+sales\s+manager\b",
             r"\bterritory\s+sales\b",
             r"\boutbound\s+sales\b",
         )),
    Leaf(4, 2, "Account Management",
         "Sales / Account Management > Account Management",
         patterns=(
             r"\baccount\s+(?:manager|executive)\b",
             r"\bkey\s+account\s+(?:manager|sales)\b",
             r"\benterprise\s+account\s+(?:manager|executive)\b",
             r"\baccountmanager\b",
         ),
         exclusions=(r"\baccountant\b", r"\baccounting\b")),
    Leaf(4, 3, "Business Development",
         "Sales / Account Management > Business Development",
         patterns=(
             r"\bbusiness\s+development\s+(?:manager|representative|director|specialist)\b",
             r"\bsales\s+development\s+(?:program|representative)\b",
             r"\bsdr\b",
             r"\bbdr\b",
         )),
    Leaf(4, 4, "Field Sales",
         "Sales / Account Management > Field Sales",
         patterns=(
             r"\bregional\s+sales\s+(?:manager|representative)\b",
             r"\barea\s+sales\s+manager\b",
             r"\bterritory\s+sales\s+manager\b",
             r"\bfield\s+sales\b",
             r"\boutbound\s+sales\b",
         )),
    # -------------------------------------------------------------------------
    # 5. Customer Service & Support
    # -------------------------------------------------------------------------
    Leaf(5, 1, "Customer Service Representative",
         "Customer Service & Support > Customer Service Representative",
         patterns=(
             r"\bcustomer\s+service\s+(?:representative|agent|rep)\b",
             r"\bcustomer\s+care\s+(?:agent|specialist|advisor)\b",
             r"\bkundenservice(?:mitarbeiter)?\b",
             r"\bcall\s+center\s+agent\b",
             r"\bcustomer\s+services\s+team\s+member\b",
             r"\batención\s+al\s+cliente\b",
         )),
    Leaf(5, 2, "Customer Success",
         "Customer Service & Support > Customer Success",
         patterns=(
             r"\bcustomer\s+success\s+(?:manager|specialist)\b",
             r"\bclient\s+success\b",
         )),
    Leaf(5, 3, "Technical Support",
         "Customer Service & Support > Technical Support",
         patterns=(
             r"\btechnical\s+support\s+(?:specialist|engineer|agent)\b",
             r"\b1st\s+level\s+support\b",
             r"\btier\s+1\s+support\b",
             r"\bpremium\s+support\s+specialist\b",
             r"\bremote\s+technical\s+support\b",
         )),
    Leaf(5, 4, "Claims Handling",
         "Customer Service & Support > Claims Handling",
         patterns=(
             r"\bclaims?\s+(?:handler|officer|hanlder)\b",
             r"\bgestionnaire\s+(?:de\s+)?sinistres?\b",
             r"\bschadenregulierung\b",
             r"\bschadensachbearbeiter\b",
         ),
         exclusions=(r"\bunderwriter\b", r"\bsenior\s+claims\s+specialist\b")),
    # -------------------------------------------------------------------------
    # 6. Marketing & Product Management
    # -------------------------------------------------------------------------
    Leaf(6, 1, "Product Management",
         "Marketing & Product Management > Product Management",
         patterns=(
             r"\bproduct\s+manager\b",
             r"\bproduct\s+owner\b",
             r"\bsenior\s+product\s+manager\b",
         ),
         exclusions=(r"\bproduct\s+designer\b", r"\bproduct\s+marketing\s+manager\b")),
    Leaf(6, 2, "Brand Management",
         "Marketing & Product Management > Brand Management",
         patterns=(
             r"\bbrand\s+(?:manager|management)\b",
             r"\bproduct\s+marketing\s+manager\b",
             r"\bglobal\s+(?:social\s+media|brand)\s+manager\b",
         )),
    Leaf(6, 3, "Digital Marketing",
         "Marketing & Product Management > Digital Marketing",
         patterns=(
             r"\bdigital\s+marketing\s+(?:specialist|manager)\b",
             r"\bperformance\s+marketing\b",
             r"\bseo\s+specialist\b",
             r"\bmarketing\s+automation\s+(?:specialist|it\s+specialist)\b",
             r"\bdigital\s+analytics\s+specialist\b",
         )),
    Leaf(6, 4, "Marketing Operations",
         "Marketing & Product Management > Marketing Operations",
         patterns=(
             r"\bmarketing\s+operations\b",
             r"\bcampaign\s+(?:strategy|manager)\b",
             r"\bmarketing\s+coordinator\b",
             r"\btrade\s+marketing\b",
             r"\bcommunications\s+manager\b",
         )),
    # -------------------------------------------------------------------------
    # 7. General / Cross-Functional Management
    # -------------------------------------------------------------------------
    Leaf(7, 1, "General Manager",
         "General / Cross-Functional Management > General Manager",
         patterns=(
             r"\bgeneral\s+manager\b",
             r"\bmanaging\s+director\b",
             r"\bcountry\s+manager\b",
             r"\bdirector\s+fp&a\b",
         )),
    Leaf(7, 2, "Operations Management",
         "General / Cross-Functional Management > Operations Management",
         patterns=(
             r"\boperations\s+manager\b",
             r"\bops\s+manager\b",
             r"\bservice\s+delivery\s+(?:manager|operations)\b",
         ),
         exclusions=(r"\bsales\b", r"\bhr\b")),
    Leaf(7, 3, "Department / Team Lead",
         "General / Cross-Functional Management > Department / Team Lead",
         patterns=(
             r"\bfirst\s+line\s+manager\b",
             r"\bfrontline\s+manager\b",
         ),
         exclusions=(
             # Domain-specific First Line Managers route to their domain leaf
             # (Warehouse FLM → 14.2, Transport FLM → 14.3, etc.)
             r"\bwarehouse\b",
             r"\btransport\b",
             r"\bcustoms\b",
         )),
    Leaf(7, 4, "Strategy / Transformation",
         "General / Cross-Functional Management > Strategy / Transformation",
         patterns=(
             r"\btransformation\s+(?:manager|consultant|projects)\b",
             r"\bchange\s+(?:manager|management)\b",
             r"\bstrategic\s+process\s+improvement\s+manager\b",
         )),
    # -------------------------------------------------------------------------
    # 8. Insurance & Compliance
    # -------------------------------------------------------------------------
    Leaf(8, 1, "Underwriting",
         "Insurance & Compliance > Underwriting",
         patterns=(
             r"\bunderwrit(?:er|ing)\b",
             r"\bdelegated\s+authority\s+underwriter\b",
         )),
    Leaf(8, 2, "Claims Adjuster",
         "Insurance & Compliance > Claims Adjuster",
         patterns=(
             r"\bclaims?\s+adjuster\b",
             r"\bsenior\s+claims\s+specialist\b",
         )),
    Leaf(8, 3, "Risk & Compliance",
         "Insurance & Compliance > Risk & Compliance",
         patterns=(
             r"\bcompliance\s+(?:manager|officer|investigator)\b",
             r"\brisk\s+(?:manager|specialist|officer)\b",
             r"\bgrc\s+(?:manager|specialist)\b",
             r"\bdata\s+protection\s+(?:officer|analyst)\b",
             r"\bit\s+compliance\s+&\s+data\s+protection\s+analyst\b",
         )),
    Leaf(8, 4, "Actuarial",
         "Insurance & Compliance > Actuarial",
         patterns=(
             r"\bactuar(?:y|ial|ie)\b",
             r"\bversicherungsmathematiker\b",
             r"\bactuarial\s+specialist\b",
         )),
    Leaf(8, 5, "Legal Counsel",
         "Insurance & Compliance > Legal Counsel",
         patterns=(
             r"\blegal\s+counsel\b",
             r"\bjustiziar\b",
         )),
    # -------------------------------------------------------------------------
    # 9. Category Management / Buying
    # -------------------------------------------------------------------------
    Leaf(9, 1, "Category Manager",
         "Category Management / Buying > Category Manager",
         patterns=(
             r"\bcategory\s+(?:manager|management|buyer)\b",
             r"\bassistant\s+category\s+manager\b",
         )),
    Leaf(9, 2, "Buyer / Procurement",
         "Category Management / Buying > Buyer / Procurement",
         patterns=(
             r"\bprocurement\s+(?:officer|manager|specialist)\b",
             r"\bpurchasing\s+manager\b",
             r"\beinkäufer\b",
             r"\bproject\s+buyer\b",
             r"\bbuyer\b",
         ),
         exclusions=(r"\bvisual\s+buyer\b", r"\bmedia\s+buyer\b", r"\bcategory\s+buyer\b")),
    Leaf(9, 3, "Sourcing",
         "Category Management / Buying > Sourcing",
         patterns=(
             r"\bsourcing\s+(?:manager|specialist)\b",
             r"\bstrategic\s+(?:sourcing|purchaser)\b",
             r"\bsupplier\s+management\b",
         )),
    # -------------------------------------------------------------------------
    # 10. Retail Sales (in-store)
    # -------------------------------------------------------------------------
    Leaf(10, 1, "Sales Associate",
         "Retail Sales (in-store) > Sales Associate",
         patterns=(
             r"\bverkäuf\w*\b",
             r"\bsales\s+associate\b",
             r"\baddetto\s+a?\s*vendita\b",
             r"\bempleado\s+(?:a)?\s+de\s+ventas\b",
             r"\bsprzedawca\b",
             r"\bvendeur\s+polyvalent\b",
             r"\bconseil(?:ler|lère)\s+de\s+vente\b",
             r"\bgrocery\s+associate\b",
             r"\bretail\s+assistant\b",
             r"\bsales\s+assistant\b",
             r"\bstockroom\s+associate\b",
             r"\bsupport\s+associate\b",
         ),
         exclusions=(
             # Inside Sales Associate is a B2B sales role, not in-store retail.
             r"\binside\s+sales\b",
         )),
    Leaf(10, 2, "Beauty / Cosmetics Advisor",
         "Retail Sales (in-store) > Beauty / Cosmetics Advisor",
         patterns=(
             r"\bbeauty\s+(?:advisor|expert|consultant)\b",
             r"\bparfümerie(?:fach)?verkäufer\b",
             r"\bl'oréal\s+luxe\b",
         )),
    Leaf(10, 3, "Visual Merchandiser",
         "Retail Sales (in-store) > Visual Merchandiser",
         patterns=(
             r"\bvisual\s+merchandiser\b",
         )),
    # -------------------------------------------------------------------------
    # 11. Retail Management (store/branch)
    # -------------------------------------------------------------------------
    Leaf(11, 1, "Store / Branch Manager",
         "Retail Management (store/branch) > Store / Branch Manager",
         patterns=(
             r"\bstore\s+manager\b",
             r"\bbranch\s+manager\b",
             r"\bfilial(?:leiter|verantwortlicher)\w*\b",
             r"\bfloor\s+manager\b",
             r"\bstoremanager\b",
             r"\bgrocery\s+store\s+manager\b",
         ),
         exclusions=(r"\bassistant\b", r"\bdeputy\b", r"\bstellvertretend",
                     r"\bstockroom\b")),
    Leaf(11, 2, "Assistant Store Manager",
         "Retail Management (store/branch) > Assistant Store Manager",
         patterns=(
             r"\bassistant\s+store\s+manager\b",
             r"\bdeputy\s+store\s+manager\b",
             r"\bstellvertretende?r?\s+(?:storemanager|filial(?:leiter|verantwortlich))\w*\b",
             r"\bassistant\s+manager\s+(?:wilmersdorfer|storemanager)\b",
         )),
    # -------------------------------------------------------------------------
    # 12. Postal Delivery
    # -------------------------------------------------------------------------
    Leaf(12, 1, "Postal Carrier",
         "Postal Delivery > Postal Carrier",
         patterns=(
             r"\bpostbote\b",
             r"\bpostal\s+(?:carrier|worker)\b",
             r"\bzusteller\s+für\s+(?:pakete|briefe)\b",
             r"\bbriefträger\b",
             r"\bfacteur\b",
             r"\bfactrice\b",
         )),
    Leaf(12, 2, "Parcel Courier",
         "Postal Delivery > Parcel Courier",
         patterns=(
             r"\bpaketzusteller\b",
             r"\bparcel\s+(?:courier|deliverer)\b",
             r"\bbezorger\b",
         ),
         exclusions=(r"\bpostbote\b",)),
    # -------------------------------------------------------------------------
    # 13. Driver / Heavy Goods / Logistics Field
    # -------------------------------------------------------------------------
    Leaf(13, 1, "HGV / Heavy Goods Vehicle Driver",
         "Driver / Heavy Goods / Logistics Field > HGV Driver",
         patterns=(
             r"\bhgv\s+(?:class\s+1|class\s+2|driver)\b",
             r"\blkw\s+fahrer\b",
             r"\bberufskraftfahrer\b",
             r"\btruck\s+driver\b",
             r"\bclass\s+1\s+driver\b",
             r"\bclass\s+2\s+driver\b",
             # Reverse word order: "Driver Class 1" / "Driver Class 2"
             r"\bdriver\s+class\s+[12]\b",
             r"\bchauffeur\s+(?:ce|spl|poids\s+lourds)\b",
         ),
         exclusions=(r"\bhome\s+delivery\b",)),
    Leaf(13, 2, "Last-Mile / Home Delivery Driver",
         "Driver / Heavy Goods / Logistics Field > Last-Mile Driver",
         patterns=(
             r"\bhome\s+delivery\s+driver\b",
             r"\bclass\s+2\s+home\s+delivery\b",
             r"\bdrivers?\s+mate\b",
             r"\bdelivery\s+driver\b",
         )),
    Leaf(13, 3, "Forklift Operator",
         "Driver / Heavy Goods / Logistics Field > Forklift Operator",
         patterns=(
             r"\bstaplerfahrer\b",
             r"\bforklift\s+operator\b",
             r"\bhochregalstapler(?:fahrer)?\b",
             r"\bschubmaststapler(?:fahrer)?\b",
         )),
    # -------------------------------------------------------------------------
    # 14. Warehouse & Inventory Operations
    # -------------------------------------------------------------------------
    Leaf(14, 1, "Warehouse Worker",
         "Warehouse & Inventory Operations > Warehouse Worker",
         patterns=(
             r"\blagermitarbeiter\b",
             r"\bwarehouse\s+(?:worker|operative|associate|administrator|operator)\b",
             r"\blagerhelfer\b",
             r"\bmagazijnmedewerker\b",
             r"\bskladn[ií]k\b",
             r"\bpracownik\s+magazynowy\b",
         ),
         exclusions=(r"\bsupervisor\b", r"\bteam\s+lead\b", r"\bmanager\b",
                     r"\bschichtleit", r"\bteamleiter\b")),
    Leaf(14, 2, "Warehouse Supervisor / Team Lead",
         "Warehouse & Inventory Operations > Warehouse Supervisor",
         patterns=(
             r"\bwarehouse\s+(?:supervisor|first\s+line\s+manager|shift)\b",
             r"\bschichtleiter\s+logistik\b",
             r"\bteamleiter\s+(?:lager|paketzentrum|wechselschicht\s+im\s+paketzentrum)\b",
             r"\bwarehouse\s+team\s+lead\b",
         )),
    Leaf(14, 3, "Logistics Coordinator",
         "Warehouse & Inventory Operations > Logistics Coordinator",
         patterns=(
             r"\blogistics\s+(?:coordinator|transport\s+planner)\b",
             r"\btransport\s+(?:planner|shift\s+manager)\b",
             r"\bdisponent\s+(?:in\s+)?logistik\b",
             r"\bsupply\s+chain\s+coordinator\b",
             # German Spedition / Logistikdienstleistung apprenticeship patterns
             r"\bkaufmann\s+(?:frau\s+)?für\s+spedition\b",
             r"\bspedition\s+und\s+logistikdienstleistung\b",
             r"\blogistikdienstleistung\b",
             r"\btransport\s+first\s+line\s+manager\b",
             r"\bfirst\s+line\s+manager\s+transport\b",
             r"\bcustoms\s+first\s+line\s+manager\b",
             r"\bfirst\s+line\s+manager\s+customs\b",
         )),
    # -------------------------------------------------------------------------
    # 15. Automotive Service / Vehicle Repair
    # -------------------------------------------------------------------------
    Leaf(15, 1, "Vehicle Mechanic / KFZ Mechatroniker",
         "Automotive Service / Vehicle Repair > Vehicle Mechanic",
         patterns=(
             r"\bkfz\s+(?:mechatroniker|mechaniker|elektriker|trainer)\b",
             r"\bkraftfahrzeugmechatroniker\b",
             r"\bvehicle\s+mechanic\b",
             r"\bauto\s+mechanic\b",
             r"\bmécanicien\s+automobile\b",
             r"\bmechanik\s+samochodowy\b",
             r"\bdiagnostic\s+technician\b",
         )),
    Leaf(15, 2, "Vehicle Inspector",
         "Automotive Service / Vehicle Repair > Vehicle Inspector",
         patterns=(
             r"\btasador\s+(?:a)?\s+comercial\s+v\.o\.\b",
             r"\binspetor\s+automóvel\b",
             r"\bperito\s+(?:a)?\s+de\s+vehículos\b",
         )),
    Leaf(15, 3, "Body Shop / Painter",
         "Automotive Service / Vehicle Repair > Body Shop / Painter",
         patterns=(
             r"\bkarosseriemechaniker\b",
             r"\blackier(?:er|ung)\b",
             r"\bpintor\s+(?:a)?\s+de\s+vehículos\b",
             r"\bdellentechniker\b",
         )),
    # -------------------------------------------------------------------------
    # 16. Healthcare
    # -------------------------------------------------------------------------
    Leaf(16, 1, "Audiologist / Hearing Aid Specialist",
         "Healthcare > Audiologist",
         patterns=(
             r"\baudiolog(?:ist|e|en|ue)\b",
             r"\bhearing\s+aid\s+(?:specialist|audiologist)\b",
             r"\baudicien\b",
             r"\baudioloog\b",
             r"\baudioprothésiste\b",
         )),
    Leaf(16, 2, "Medical Representative",
         "Healthcare > Medical Representative",
         patterns=(
             r"\bmedical\s+representative\b",
             r"\bclinical\s+engagement\s+representative\b",
         )),
    Leaf(16, 3, "Clinical Specialist",
         "Healthcare > Clinical Specialist",
         patterns=(
             r"\bclinical\s+specialist\b",
             r"\bmedical\s+editor\b",
             r"\bclinical\s+affairs\b",
         )),
    # -------------------------------------------------------------------------
    # 17. Project Management
    # -------------------------------------------------------------------------
    Leaf(17, 1, "Project Manager",
         "Project Management > Project Manager",
         patterns=(
             r"\bproject\s+manager\b",
             r"\bprojektmanager\b",
             r"\bchef\s+de\s+projet\b",
             r"\bprojektleiter\b",
         ),
         exclusions=(r"\bproject\s+coordinator\b", r"\bprogram(?:me)?\s+manager\b",
                     r"\bbusiness\s+process\s+manager\b")),
    Leaf(17, 2, "Program Manager",
         "Project Management > Program Manager",
         patterns=(
             r"\bprogram(?:me)?\s+manager\b",
             r"\bstrategic\s+programme\s+manager\b",
         )),
    Leaf(17, 3, "Project Coordinator",
         "Project Management > Project Coordinator",
         patterns=(
             r"\bproject\s+coordinator\b",
             r"\bprojektkoordinator\b",
             r"\bindustrial\s+projects\s+coordinator\b",
         )),
    # -------------------------------------------------------------------------
    # 18. Consulting
    # -------------------------------------------------------------------------
    Leaf(18, 1, "Strategy Consultant",
         "Consulting > Strategy Consultant",
         patterns=(
             r"\bstrategy\s+consultant\b",
             r"\btransformation\s+consultant\b",
             r"\ballianz\s+consulting\b",
         )),
    Leaf(18, 2, "Technology / IT Consultant",
         "Consulting > Technology / IT Consultant",
         patterns=(
             r"\bit\s+consultant\b",
             r"\btechnology\s+consultant\b",
             r"\bcrm\s+(?:sales\s+and\s+service\s+)?functional\s+consultant\b",
             r"\bsap\s+consultant\b",
             r"\bsuccess\s+factors\s+consultant\b",
             r"\bautomotive\s+security\s+consultant\b",
             r"\bprivacy\s+consultant\b",
             r"\bcybersecurity\s+(?:domain\s+)?consultant\b",
         )),
    Leaf(18, 3, "AI / Data Consultant",
         "Consulting > AI / Data Consultant",
         patterns=(
             r"\bai\s+(?:business\s+)?(?:solution\s+)?consultant\b",
             r"\bapplied\s+ai\s+(?:solution\s+)?consultant\b",
             r"\bdata\s+consultant\b",
         )),
    Leaf(18, 4, "Business Consultant",
         "Consulting > Business Consultant",
         patterns=(
             r"\bbusiness\s+consultant\b",
             r"\bsolutions\s+consultant\b",
         )),
    # -------------------------------------------------------------------------
    # 19. Finance & Accounting / Controlling
    # -------------------------------------------------------------------------
    Leaf(19, 1, "Accountant",
         "Finance & Accounting > Accountant",
         patterns=(
             r"\baccountant\b",
             r"\baccounting\s+(?:specialist|associate)\b",
             r"\bbuchhalter\b",
             r"\bcomptable\b",
             r"\bcontable\b",
         )),
    Leaf(19, 2, "Financial Controller",
         "Finance & Accounting > Financial Controller",
         patterns=(
             r"\bfinancial\s+controller\b",
             r"\bsales\s+controller\b",
             r"\bfinance\s+(?:and\s+)?control(?:ler|ling)\s+(?:manager|specialist)\b",
             r"\bcontrôleur\s+de\s+gestion\b",
             r"\bfp&a\s+(?:manager|analyst)\b",
             r"\bcontroller\b",
             # Standalone "Controlling" — German term for financial controlling
             # function, surfaces in apprenticeship-stripped titles like
             # "Praktikum Controlling" → "Controlling".
             r"\bcontrolling\b",
         ),
         exclusions=(r"\bdocument\s+controller\b", r"\binventory\s+controller\b",
                     r"\bcost\s+controller\b", r"\bcontrols\s+commissioning\b",
                     r"\bquality\s+control\b", r"\bcontrols\s+&\s+automation\b")),
    Leaf(19, 3, "Tax Specialist",
         "Finance & Accounting > Tax Specialist",
         patterns=(
             r"\btax\s+(?:specialist|manager|accountant|advisor)\b",
             r"\bsteuerberater\b",
         )),
    Leaf(19, 4, "Treasury / Investment",
         "Finance & Accounting > Treasury / Investment",
         patterns=(
             r"\btreasury\s+(?:specialist|manager|analyst)\b",
             r"\binvestment\s+treasury\s+specialist\b",
             r"\bcorporate\s+treasury\b",
             r"\bquant\s+portfolio\s+manager\b",
         )),
    # -------------------------------------------------------------------------
    # 20. Creative / Media / Content
    # -------------------------------------------------------------------------
    Leaf(20, 1, "Graphic / Visual Designer",
         "Creative / Media / Content > Graphic / Visual Designer",
         patterns=(
             r"\bgraphic\s+(?:designer|artist)\b",
             r"\bvisual\s+designer\b",
             r"\bux\s+designer\b",
             r"\bui\s+designer\b",
             r"\bproduct\s+designer\b",
         )),
    Leaf(20, 2, "Content Creator / Copywriter",
         "Creative / Media / Content > Content Creator / Copywriter",
         patterns=(
             r"\bcontent\s+creator\b",
             r"\bcopywriter\b",
             r"\bcontent\s+marketing\b",
             r"\bcontent\s+writer\b",
         )),
    Leaf(20, 3, "Editor (Publication / Video)",
         "Creative / Media / Content > Editor",
         patterns=(
             r"\bvideo\s+editor\b",
             r"\bsenior\s+(?:financial\s+)?editor\b",
             r"\btechnischer\s+redakteur\b",
             r"\bproject\s+editor\b",
         ),
         # "Associate Medical Editor" lives in 16.3 Healthcare > Clinical
         # Specialist (medical writing / clinical content). Excluding "medical"
         # context here keeps that signal where it belongs.
         exclusions=(r"\bmedical\b", r"\bclinical\b")),
    Leaf(20, 4, "Photographer / Videographer",
         "Creative / Media / Content > Photographer / Videographer",
         patterns=(
             r"\bphotographer\b",
             r"\bfotograf(?:o|a|in)?\b",
             r"\bvideographer\b",
             r"\bproduktfotograf\b",
         )),
    Leaf(20, 5, "Journalist / Communications",
         "Creative / Media / Content > Journalist / Communications",
         patterns=(
             r"\bjournalist\b",
             r"\bjournaliste\b",
             r"\bperiodista\b",
             r"\bpresse?\s+(?:officer|sprecher)\b",
         )),
    # -------------------------------------------------------------------------
    # 21. Facilities & Security
    # -------------------------------------------------------------------------
    Leaf(21, 1, "Cleaner / Sanitation",
         "Facilities & Security > Cleaner / Sanitation",
         patterns=(
             r"\breinigungskraft\b",
             r"\bcleaner\b",
             r"\bauto\s+poetser\b",
         )),
    Leaf(21, 2, "Security Guard",
         "Facilities & Security > Security Guard",
         patterns=(
             r"\bsicherheitsmitarbeiter\b",
             r"\bsecurity\s+guard\b",
             r"\bagent\s+de\s+sécurité\b",
             r"\bvigile\b",
             r"\bfeuerwehr(?:angestellte|specialist)?\b",
         )),
    Leaf(21, 3, "Facilities Coordinator",
         "Facilities & Security > Facilities Coordinator",
         patterns=(
             r"\bfacility\s+(?:manager|coordinator|management)\b",
             r"\bgebäudemanagement\b",
             r"\bhealth\s+and\s+safety\s+(?:officer|associate)\b",
             r"\bhse\s+(?:specialist|engineer|associate)\b",
         )),
    # -------------------------------------------------------------------------
    # 22. HR / People Operations
    # -------------------------------------------------------------------------
    Leaf(22, 1, "HR Generalist",
         "HR / People Operations > HR Generalist",
         patterns=(
             r"\bhr\s+generalist\b",
             r"\bpeople\s+generalist\b",
             r"\bhuman\s+resources\s+generalist\b",
         )),
    Leaf(22, 2, "Talent Acquisition / Recruiter",
         "HR / People Operations > Talent Acquisition / Recruiter",
         patterns=(
             r"\btalent\s+acquisition\b",
             r"\brecruiter\b",
             r"\bcorporate\s+recruiter\b",
         )),
    Leaf(22, 3, "HR Business Partner",
         "HR / People Operations > HR Business Partner",
         patterns=(
             r"\bhr\s+business\s+partner\b",
             r"\bhrbp\b",
             r"\bpeople\s+(?:partner|business\s+partner)\b",
         )),
    Leaf(22, 4, "Compensation & Benefits",
         "HR / People Operations > Compensation & Benefits",
         patterns=(
             r"\bcompensation\s+(?:&|and)\s+benefits\b",
             r"\bcomp\s+(?:&|and)\s+ben\b",
             r"\bpayroll\s+(?:specialist|manager)\b",
             r"\bcz&sk\s+payroll\s+manager\b",
             r"\bcore\s+hr\s+and\s+payroll\s+specialist\b",
         )),
    Leaf(22, 5, "People Operations / HRIS",
         "HR / People Operations > People Operations / HRIS",
         patterns=(
             r"\bpeople\s+operations\b",
             r"\bpeople\s+ops\b",
             r"\bhr\s+operations\b",
             r"\bhr\s+ops\b",
             r"\bhris\b",
             r"\bhr\s+shared\s+services\b",
         )),
]


# Compile patterns once for performance.
_COMPILED: list[tuple[Leaf, list[re.Pattern[str]], list[re.Pattern[str]]]] = []
for leaf in LEAVES:
    pos = [re.compile(p, re.IGNORECASE) for p in leaf.patterns]
    neg = [re.compile(p, re.IGNORECASE) for p in leaf.exclusions]
    _COMPILED.append((leaf, pos, neg))


def match_leaves(text: str) -> list[tuple[Leaf, list[str]]]:
    """Return all leaves whose pattern matches AND whose exclusions don't match.

    Returns a list of (Leaf, list_of_matched_pattern_strings) tuples.
    Empty list = no match (ambiguous → LLM).
    Length 1 = confident assignment.
    Length >1 = multi-match (also → LLM).
    """
    if not text:
        return []
    out: list[tuple[Leaf, list[str]]] = []
    for leaf, pos_pats, neg_pats in _COMPILED:
        matched: list[str] = []
        for p in pos_pats:
            m = p.search(text)
            if m:
                matched.append(m.group(0))
        if not matched:
            continue
        # Exclusion check
        if any(np.search(text) for np in neg_pats):
            continue
        out.append((leaf, matched))
    return out


__all__ = ["Leaf", "LEAVES", "match_leaves"]
