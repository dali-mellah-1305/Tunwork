"""End-to-end QA against workspace_smoke_server + Next on :3101.
Uses real auth, API, persistence, templates and PDF rendering, deterministic AI only.
"""
import json
import sys
import re
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect

BASE = 'http://127.0.0.1:3101'
OUTPUT = Path(__file__).resolve().parents[2] / '.integration-reference' / 'qa'
OUTPUT.mkdir(parents=True, exist_ok=True)


def run(export_all=True):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(viewport={'width': 1440, 'height': 1000}, accept_downloads=True)
        page = context.new_page()
        page.set_default_timeout(60000)
        expect.set_options(timeout=60000)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        email = f'workspace-{uuid4().hex[:8]}@example.com'
        password = 'TestWorkspace123!'
        response = context.request.post(BASE + '/api/auth/register', data={
            'full_name': 'Camille Test', 'email': email, 'password': password,
            'password_confirm': password, 'accept_terms': True})
        assert response.status == 201, response.text()
        page.goto(BASE + '/login', wait_until='domcontentloaded', timeout=180000)
        page.wait_for_load_state('networkidle')
        page.get_by_label('Email', exact=True).fill(email)
        page.get_by_label('Mot de passe', exact=True).fill(password)
        page.get_by_role('button', name='Se connecter', exact=True).click()
        page.wait_for_url('**/dashboard', timeout=180000)
        page.get_by_role('button', name=re.compile('Créer un nouveau CV|Créer mon CV')).click()
        expect(page.get_by_role('heading', name='Créez votre CV avec l’IA')).to_be_visible(timeout=180000)
        expect(page.get_by_label('Prénom', exact=True)).to_have_value('Camille')
        cv_id = int(page.url.split('/dashboard/')[1].split('?')[0])
        page.get_by_label('Votre parcours et le poste recherché').fill('Je développe des applications web en Python depuis 2022. Master informatique en 2022. Français courant.')
        page.get_by_role('button', name='Générer mon CV', exact=True).click()
        expect(page.get_by_role('dialog')).to_be_visible()
        page.get_by_role('button', name='Appliquer et sauvegarder', exact=True).click()
        expect(page.get_by_role('dialog')).not_to_be_visible()
        expect(page.get_by_label('Titre professionnel', exact=True)).to_have_value('Développeuse Python')
        page.screenshot(path=str(OUTPUT / 'workspace-desktop.png'), full_page=True)
        page.reload(wait_until='domcontentloaded')
        expect(page.get_by_label('Titre professionnel', exact=True)).to_have_value('Développeuse Python')
        page.get_by_label('Titre professionnel', exact=True).fill('Développeuse Full Stack')
        page.get_by_label('Titre professionnel', exact=True).blur()
        page.get_by_role('button', name='Modèles', exact=True).click()
        # Selecting a new model must preserve the content.
        page.get_by_role('button', name='Choisir le modèle Nordique', exact=True).click()
        expect(page.get_by_role('button', name='Nordique est le modèle sélectionné', exact=True)).to_be_visible()
        cv = context.request.get(BASE + f'/api/cv/{cv_id}').json()
        assert cv['headline'] == 'Développeuse Full Stack'
        assert cv['template_id'] == 'cavi_nordic'
        page.get_by_role('button', name='Aperçu seul', exact=True).click()
        page.screenshot(path=str(OUTPUT / 'nordic-preview.png'), full_page=True)
        page.get_by_role('button', name='Exporter mon CV', exact=True).click()
        with page.expect_download(timeout=180000) as download_info:
            page.get_by_role('button', name='Télécharger', exact=True).click()
        pdf_path = OUTPUT / 'nordic.pdf'
        download_info.value.save_as(str(pdf_path))
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        assert len(reader.pages) == 1
        assert 'Camille' in reader.pages[0].extract_text()
        # Every template is accepted by the style API and rendered by the print route.
        templates = context.request.get(BASE + '/api/cv-templates').json()
        assert len(templates) == 17
        for template in (templates if export_all else []):
            response = context.request.patch(BASE + f'/api/cv/{cv_id}/style', data={'template_id': template['id']})
            assert response.ok, response.text()
            page.goto(BASE + f'/cv/{cv_id}/print', wait_until='domcontentloaded', timeout=180000)
            expect(page.locator('#cv-print-root')).to_be_visible(timeout=60000)
            expect(page.locator('#cv-print-root')).to_contain_text('Développeuse Full Stack')
            response = context.request.get(BASE + f"/api/cv/{cv_id}/export?format=pdf", timeout=180000)
            assert response.ok, response.text()
            export_path = OUTPUT / (template['id'] + '.pdf')
            export_path.write_bytes(response.body())
            exported = PdfReader(str(export_path))
            assert len(exported.pages) == 1, template['id']
            assert 'Camille' in exported.pages[0].extract_text(), template['id']
            if template['id'].startswith('cavi_'):
                expect(page.locator('[data-cavi-template]')).to_have_attribute('data-cavi-template', template['id'][5:])
                page.screenshot(path=str(OUTPUT / (template['id'] + '.png')), full_page=True)
        page.goto(BASE + f'/dashboard/{cv_id}', wait_until='domcontentloaded')
        page.set_viewport_size({'width': 390, 'height': 844})
        expect(page.get_by_role('heading', name='Créez votre CV avec l’IA')).to_be_visible()
        page.screenshot(path=str(OUTPUT / 'workspace-mobile.png'), full_page=True)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        with page.expect_download() as backup_info:
            page.get_by_role('button', name='Sauvegarde JSON', exact=True).click()
        backup_path = OUTPUT / 'backup.json'
        backup_info.value.save_as(str(backup_path))
        page.locator('input[type=file][accept=".json,application/json"]').set_input_files(str(backup_path))
        expect(page.get_by_role('dialog')).to_be_visible()
        page.get_by_role('button', name='Appliquer et sauvegarder', exact=True).click()
        expect(page.get_by_role('dialog')).not_to_be_visible()
        page.goto(BASE, wait_until='networkidle', timeout=180000)
        page.get_by_role('button', name='Créer mon CV', exact=True).click()
        expect(page.get_by_role('heading', name='Créez votre CV avec l’IA')).to_be_visible(timeout=180000)
        assert page.url.split('/dashboard/')[1].split('?')[0] != str(cv_id)
        assert not errors, errors
        print('PASS: login, create, prefill, compose, preview, apply, reopen, edit, template switch, PDF, JSON roundtrip, mobile, home CTA.')
        print('All 17 template PDFs verified.' if export_all else 'Quick rerun: skipped 17-template PDF loop.')
        print('Artifacts:', OUTPUT)
        browser.close()


if __name__ == '__main__':
    run(export_all='--quick' not in sys.argv)
