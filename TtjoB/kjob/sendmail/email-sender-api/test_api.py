"""
Script de test pour l'API Email Sender
Exécutez: python test_api.py
"""
import requests
import json
import sys

# Configuration de l'encodage de la console pour Windows
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Configuration
BASE_URL = "http://127.0.0.1:8000"


def test_health():
    """Test le endpoint health"""
    print("\n" + "="*60)
    print("TEST 1: Health Check")
    print("="*60)
    
    response = requests.get(f"{BASE_URL}/health")
    print(f"Status: {response.status_code}")
    print(f"Réponse: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    return response.status_code == 200


def test_send_email():
    """Test l'envoi d'un email simple"""
    print("\n" + "="*60)
    print("TEST 2: Envoi d'email simple")
    print("="*60)
    
    payload = {
        "to_email": "ayied.ayied2003@gmail.com",
        "subject": "Test API Email Sender",
        "body": "Ceci est un test d'envoi d'email depuis l'API FastAPI!\n\nSi vous recevez ce message, l'API fonctionne parfaitement.",
        "is_html": False
    }
    
    response = requests.post(
        f"{BASE_URL}/send-email",
        json=payload
    )
    
    print(f"Status: {response.status_code}")
    print(f"Réponse: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    return response.status_code == 200


def test_send_html_email():
    """Test l'envoi d'un email HTML"""
    print("\n" + "="*60)
    print("TEST 3: Envoi d'email HTML")
    print("="*60)
    
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body { font-family: Arial, sans-serif; background: #f5f5f5; }
            .container { max-width: 600px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; }
            h1 { color: #4CAF50; }
            .highlight { background: #fff3cd; padding: 10px; border-radius: 5px; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>✅ API Email Sender - Test HTML</h1>
            <p>Bonjour,</p>
            <p>Ceci est un test d'envoi d'email au format <b>HTML</b>!</p>
            <div class="highlight">
                <p>Si vous voyez ce message stylisé, l'envoi HTML fonctionne parfaitement!</p>
            </div>
            <p>Cordialement,<br>Votre API Email Sender</p>
        </div>
    </body>
    </html>
    """
    
    payload = {
        "to_email": "ayied.ayied2003@gmail.com",
        "subject": "Test Email HTML - API FastAPI",
        "body": html_content,
        "is_html": True
    }
    
    response = requests.post(
        f"{BASE_URL}/send-email-html",
        json=payload
    )
    
    print(f"Status: {response.status_code}")
    print(f"Réponse: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    return response.status_code == 200


def test_send_to_yourself():
    """Test l'envoi d'email à soi-même"""
    print("\n" + "="*60)
    print("TEST 4: Envoi d'email à soi-même")
    print("="*60)
    
    response = requests.post(
        f"{BASE_URL}/send-to-yourself",
        data={
            "subject": "Test - M'envoyer un email à moi-même",
            "body": "Ceci est un test de l'endpoint send-to-yourself!",
            "is_html": "false"
        }
    )
    
    print(f"Status: {response.status_code}")
    print(f"Réponse: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    return response.status_code == 200


def run_all_tests():
    """Exécute tous les tests"""
    print("\n" + "🚀"*30)
    print("DÉMARRAGE DES TESTS - API EMAIL SENDER")
    print("🚀"*30)
    
    try:
        # Vérifier que le serveur est en ligne
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        print(f"\n✅ Serveur en ligne! ({response.status_code})")
    except requests.exceptions.ConnectionError:
        print(f"\n❌ Erreur: Le serveur n'est pas accessible à {BASE_URL}")
        print("Assurez-vous que le serveur est démarré: python main.py")
        return
    
    results = []
    
    # Tests
    results.append(("Health Check", test_health()))
    results.append(("Envoi email simple", test_send_email()))
    results.append(("Envoi email HTML", test_send_html_email()))
    results.append(("Envoi à soi-même", test_send_to_yourself()))
    
    # Résumé
    print("\n" + "="*60)
    print("RÉSUMÉ DES TESTS")
    print("="*60)
    
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {status} - {name}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    print(f"\nTotal: {passed}/{total} tests réussis")
    print("="*60)


if __name__ == "__main__":
    run_all_tests()
