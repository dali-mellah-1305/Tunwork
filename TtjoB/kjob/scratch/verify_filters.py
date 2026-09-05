import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from scraper.mailer import is_it_offer

# Test cases
test_jobs = [
    # Positive cases (IT)
    {
        "title": "Ingénieur Informatique Débutant",
        "industry": "Non précisé",
        "description_full": "Nous recrutons un ingénieur en informatique junior.",
        "expected_it": True
    },
    {
        "title": "Développeur Python Fullstack",
        "industry": "informatique / télécoms",
        "description_full": "Développement d'applications en Python et React.",
        "expected_it": True
    },
    {
        "title": "Administrateur Systèmes et Réseaux",
        "industry": "Non précisé",
        "description_full": "Administration système linux et réseaux cisco.",
        "expected_it": True
    },
    {
        "title": "Stage PFE Développement Web",
        "industry": "Non précisé",
        "description_full": "Stage PFE en développement d'applications web.",
        "expected_it": True
    },
    
    # Negative cases (non-IT but with tricky keywords)
    {
        "title": "Ingénieur Génie Civil",
        "industry": "architecture / immobilier / BTP",
        "description_full": "Ingénieur spécialisé en génie civil.",
        "expected_it": False
    },
    {
        "title": "Aide Pâtissière",
        "industry": "tourisme / hôtellerie / restauration / loisirs",
        "description_full": "Aide en cuisine et pâtisserie.",
        "expected_it": False
    },
    {
        "title": "Technicien Supérieur en Contrôle Qualité",
        "industry": "santé / paramédical / optique",
        "description_full": "Contrôle qualité de nos produits.",
        "expected_it": False
    },
    {
        "title": "Magasinier Dépôt",
        "industry": "Non précisé",
        "description_full": "Magasinier en charge de la gestion des stocks de produits chimiques.",
        "expected_it": False
    },
    {
        "title": "Chauffeur Minibus",
        "industry": "Non précisé",
        "description_full": "Chauffeur de bus.",
        "expected_it": False
    }
]

print("Running IT filter checks...")
passed = 0
for idx, tc in enumerate(test_jobs, 1):
    result = is_it_offer(tc)
    if result == tc["expected_it"]:
        print(f"✔ Test case {idx} passed: '{tc['title']}' -> IT={result}")
        passed += 1
    else:
        print(f"❌ Test case {idx} FAILED: '{tc['title']}' -> Expected={tc['expected_it']}, Got={result}")

print(f"\nResult: {passed}/{len(test_jobs)} test cases passed.")
