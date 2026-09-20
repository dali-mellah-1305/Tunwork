"""Import des sauvegardes JSON Cavi vers le modèle natif, sans seconde base."""
import re
from app.schemas.cv_workspace import WorkspaceContent
from app.services.cv_template_catalog import get_template


def _date(value):
    if not value or str(value).lower() in ('présent', 'present', 'en poste', 'actuel'):
        return None, None
    value = str(value)
    if re.fullmatch(r'\d{4}', value):
        return value + '-01-01', 'year'
    if re.fullmatch(r'\d{4}-\d{2}', value):
        return value + '-01', 'month'
    return value, 'day'


def _dates(row):
    start, sp = _date(row.get('startDate'))
    end, ep = _date(row.get('endDate'))
    return dict(start_date=start, start_date_precision=sp, end_date=end,
                end_date_precision=ep, is_current=row.get('current', False))


def from_json(data):
    if not isinstance(data, dict):
        raise ValueError('Objet JSON attendu.')
    if data.get('format') == 'tunwork-cv-v1':
        return WorkspaceContent.model_validate(data['content'])
    if not isinstance(data.get('personalInfo'), dict):
        raise ValueError('Ce fichier n’est pas une sauvegarde Cavi ou TunWork.')
    p = data['personalInfo']
    first, _, last = p.get('fullName', '').strip().partition(' ')
    theme = data.get('theme') or {}
    template_id = 'cavi_' + theme.get('template', 'modern')
    template = get_template(template_id)
    if template['id'] != template_id:
        raise ValueError('Modèle Cavi inconnu.')
    design = dict(template['design_preset'])
    for old, new in [('primaryColor', 'primary_color'), ('accentColor', 'accent_color'),
                     ('secondaryColor', 'text_color'), ('showPhoto', 'show_photo'), ('showIcons', 'show_contact_icons')]:
        if old in theme:
            design[new] = theme[old]
    fonts = {'sans': 'Inter', 'outfit': 'Outfit', 'roboto': 'Roboto', 'serif': 'Georgia',
             'playfair': 'Playfair Display', 'poppins': 'Poppins'}
    if theme.get('fontFamily') in fonts:
        design['font'] = design['heading_font'] = fonts[theme['fontFamily']]
    design['font_size'] = {'xs': 'sm', 'sm': 'md', 'base': 'lg'}.get(theme.get('fontSize'), 'md')
    design['density'] = {'compact': 'compact', 'normal': 'comfortable', 'relaxed': 'spacious'}.get(theme.get('spacing'), 'comfortable')
    content = dict(name=data.get('title') or 'CV importé', first_name=first, last_name=last,
                   headline=p.get('jobTitle'), email=p.get('email'), phone=p.get('phone'),
                   city=p.get('location'), professional_summary=p.get('summary'),
                   template_id=template_id, design_settings=design)
    if (p.get('photoUrl') or '').startswith('data:'):
        content['photo_data'] = p['photoUrl']
    for old, new in [('website', 'website_url'), ('linkedin', 'linkedin_url'), ('github', 'github_url')]:
        value = p.get(old)
        content[new] = ('https://' + value if value and not re.match(r'^[a-zA-Z]+:', value) else value)
    content['experiences'] = [dict(job_title=e.get('role', ''), company=e.get('company', ''),
        city=e.get('location'), missions=e.get('bullets') or [], **_dates(e)) for e in data.get('experiences', [])]
    content['education_entries'] = [dict(degree=e.get('degree', ''), institution=e.get('institution', ''),
        city=e.get('location'), honors=e.get('honors'), projects=e.get('highlights') or [], **_dates(e))
        for e in data.get('education', [])]
    levels = {'Débutant': 'debutant', 'Intermédiaire': 'intermediaire', 'Avancé': 'avance', 'Expert': 'expert'}
    content['skills'] = [dict(name=s['name'], category='autre', category_label=c.get('categoryName'), level=levels.get(s.get('level')))
        for c in data.get('skillCategories', []) for s in c.get('skills', [])]
    content['languages'] = []
    for lang in data.get('languages', []):
        proficiency = lang.get('proficiency', '')
        cefr = re.search(r'\b[ABC][12]\b', proficiency)
        level = cefr.group() if cefr else next((v for k, v in [
            ('matern', 'maternelle'), ('natif', 'maternelle'), ('bilingue', 'bilingue'),
            ('courant', 'courant'), ('professionnel', 'professionnel'),
            ('intermédiaire', 'intermediaire'), ('notions', 'debutant')]
            if k in proficiency.lower()), None)
        content['languages'].append(dict(name=lang['language'], level=level, level_scale='cecrl' if cefr else 'descriptive'))
    content['certifications'] = []
    for cert in data.get('certifications', []):
        date, precision = _date(cert.get('date'))
        content['certifications'].append(dict(name=cert['name'], issuer=cert.get('issuer'),
            issue_date=date, issue_date_precision=precision, url=cert.get('url')))
    content['projects'] = [dict(name=p['title'], role=p.get('role'), description=p.get('description'),
        technologies=p.get('technologies') or [], url=p.get('link'), repository_url=p.get('github'))
        for p in data.get('projects', [])]
    content['custom_sections'] = [dict(title=s['title'], kind='custom', entries=[
        dict(title=i.get('title'), subtitle=i.get('subtitle'), description='\n'.join(
            str(v) for v in [i.get('date'), i.get('description')] if v)) for i in s.get('items', [])])
        for s in data.get('customSections', [])]
    if data.get('interests'):
        content['custom_sections'].append(dict(title='Centres d’intérêt', kind='interets',
            entries=[dict(title=i['name'], description=i.get('details')) for i in data['interests']]))
    # Both Cavi groups share the native custom section slot. Preserve their
    # relative order inside it, including the default interests-before-custom.
    source_order = theme.get('sectionOrder', [])
    if 'interests' in source_order and ('custom' not in source_order or
            source_order.index('interests') < source_order.index('custom')):
        content['custom_sections'].sort(key=lambda section: section['kind'] != 'interets')
    rename = lambda key: {'experience': 'experiences', 'interests': 'custom'}.get(key, key)
    order = list(dict.fromkeys(rename(k) for k in theme.get('sectionOrder', [])))
    if order:
        content['sections_order'] = order + [k for k in ('summary', 'experiences', 'education', 'skills', 'languages', 'certifications', 'projects', 'custom') if k not in order]
    visibility = theme.get('visibleSections', {})
    content['hidden_sections'] = [rename(k) for k, visible in visibility.items() if not visible and k not in ('custom', 'interests')]
    for section in content['custom_sections']:
        section['is_visible'] = visibility.get('interests' if section['kind'] == 'interets' else 'custom', True)
    return WorkspaceContent.model_validate(content)
