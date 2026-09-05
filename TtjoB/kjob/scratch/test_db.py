import os
import sys
import unittest

# Ajouter le chemin racine au sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scraper import database

class TestDatabaseDeduplication(unittest.TestCase):
    def setUp(self):
        # Utiliser un fichier de base de données de test distinct
        self.original_db_path = database.DB_PATH
        database.DB_PATH = os.path.join("data", "test_jobs.db")
        
        # Supprimer s'il existe déjà
        if os.path.exists(database.DB_PATH):
            os.remove(database.DB_PATH)
            
        database.init_db()

    def tearDown(self):
        # Nettoyer après le test et restaurer le chemin d'origine
        if os.path.exists(database.DB_PATH):
            os.remove(database.DB_PATH)
        database.DB_PATH = self.original_db_path

    def test_save_and_duplicate_handling(self):
        initial_jobs = [
            {
                "title": "Développeur Python Senior",
                "company": "Tech Solutions",
                "location": "Tunis",
                "date": "24/05/2026",
                "contract_type": "CDI",
                "salary": "3000 TND",
                "industry": "Informatique",
                "reference": "REF12345",
                "url": "https://example.com/job1",
                "source": "Keejob"
            },
            {
                "title": "Ingénieur DevOps",
                "company": "Cloud Systems",
                "location": "Ariana",
                "date": "23/05/2026",
                "contract_type": "CDI",
                "url": "https://example.com/job2",
                "source": "TunisieTravail"
            }
        ]
        
        # 1. Insertion initiale
        ins, dups, logs = database.save_jobs(initial_jobs)
        self.assertEqual(ins, 2)
        self.assertEqual(dups, 0)
        
        # Vérifier le nombre d'offres en BD
        db_jobs = database.load_all_jobs_dict()
        self.assertEqual(len(db_jobs), 2)
        
        # 2. Test Doublon par URL identique
        dup_url_job = [
            {
                "title": "Développeur Python Senior (Nouveau Titre)",
                "company": "Tech Solutions",
                "url": "https://example.com/job1",  # URL identique
                "source": "Keejob"
            }
        ]
        ins, dups, logs = database.save_jobs(dup_url_job)
        self.assertEqual(ins, 0)
        self.assertEqual(dups, 1)
        self.assertIn("URL identique", logs[0])
        
        # 3. Test Doublon par Similarité > 80% (Titre très proche + même entreprise)
        similar_job = [
            {
                "title": "Developpeur Python Sr.", # Légère variation
                "company": "Tech Solutions",       # Même entreprise
                "url": "https://example.com/job3",  # Nouvelle URL
                "source": "Keejob"
            }
        ]
        ins, dups, logs = database.save_jobs(similar_job)
        self.assertEqual(ins, 0)
        self.assertEqual(dups, 1)
        self.assertIn("Similarité titre/entreprise", logs[0])
        
        # 4. Test Insertion d'un job différent (similarité < 80% ou entreprise différente)
        different_job = [
            {
                "title": "Développeur Java",
                "company": "Tech Solutions",       # Même entreprise mais poste différent
                "url": "https://example.com/job4",
                "source": "Keejob"
            },
            {
                "title": "Développeur Python Senior",
                "company": "Autre Entreprise",     # Même titre mais entreprise différente
                "url": "https://example.com/job5",
                "source": "Keejob"
            }
        ]
        ins, dups, logs = database.save_jobs(different_job)
        self.assertEqual(ins, 2)
        self.assertEqual(dups, 0)
        
        # Vérifier le nombre total final
        final_jobs = database.load_all_jobs_dict()
        self.assertEqual(len(final_jobs), 4)

if __name__ == "__main__":
    unittest.main()
