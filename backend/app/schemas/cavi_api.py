"""Contrat des routes reprises du backend Cavi (`/resume/*`, `/ats/evaluate`).

Champs, noms camelCase et formes de reponse identiques a `cavi/backend/app/models`
pour que le frontend Cavi les consomme sans adaptation. Seules les valeurs par
defaut qui fabriquaient un contenu (« Avancé », « Courant / C1 », « Projet »,
« Auteur »...) sont remplacees par des valeurs vides : une information absente
reste absente, comme partout dans TunWork.
"""
import uuid
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

CaviTone = Literal['professional', 'executive', 'creative', 'concise', 'impactful']


def gen_id(prefix: str = "item") -> str:
    return "{0}-{1}".format(prefix, uuid.uuid4().hex[:8])


class _CaviModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class PersonalInfo(_CaviModel):
    fullName: str = ""
    jobTitle: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    website: Optional[str] = ""
    linkedin: Optional[str] = ""
    github: Optional[str] = ""
    photoUrl: Optional[str] = ""
    summary: str = ""


class ExperienceItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("exp"))
    role: str = ""
    company: str = ""
    location: str = ""
    startDate: str = ""
    endDate: str = ""
    current: bool = False
    bullets: List[str] = Field(default_factory=list)


class EducationItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("edu"))
    degree: str = ""
    institution: str = ""
    location: str = ""
    startDate: str = ""
    endDate: str = ""
    current: bool = False
    honors: Optional[str] = ""
    highlights: Optional[List[str]] = Field(default_factory=list)


class SkillItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("sk"))
    name: str = ""
    level: Optional[str] = ""


class SkillCategory(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("cat"))
    categoryName: str = ""
    skills: List[SkillItem] = Field(default_factory=list)


class LanguageItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("lg"))
    language: str = ""
    proficiency: str = ""


class CertificationItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("cert"))
    name: str = ""
    issuer: str = ""
    date: str = ""
    url: Optional[str] = ""


class ProjectItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("proj"))
    title: str = ""
    role: Optional[str] = ""
    description: str = ""
    technologies: List[str] = Field(default_factory=list)
    link: Optional[str] = ""
    github: Optional[str] = ""


class InterestItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("int"))
    name: str = ""
    details: Optional[str] = ""


class CustomSectionItem(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("csi"))
    title: str = ""
    subtitle: Optional[str] = ""
    date: Optional[str] = ""
    description: str = ""


class CustomSection(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("cs"))
    title: str = ""
    items: List[CustomSectionItem] = Field(default_factory=list)


class VisibleSectionsConfig(_CaviModel):
    summary: bool = True
    experience: bool = True
    education: bool = True
    skills: bool = True
    languages: bool = True
    certifications: bool = True
    projects: bool = True
    interests: bool = True
    custom: bool = True


class ThemeConfig(_CaviModel):
    template: str = 'modern'
    primaryColor: str = '#0284c7'
    secondaryColor: str = '#0f172a'
    accentColor: str = '#38bdf8'
    fontFamily: str = 'sans'
    fontSize: str = 'sm'
    spacing: str = 'normal'
    showPhoto: bool = False
    showIcons: bool = True
    sectionOrder: List[str] = Field(default_factory=lambda: [
        'summary', 'experience', 'education', 'skills', 'projects', 'certifications', 'languages', 'interests', 'custom'
    ])
    visibleSections: VisibleSectionsConfig = Field(default_factory=VisibleSectionsConfig)


class ResumeData(_CaviModel):
    id: str = Field(default_factory=lambda: gen_id("cv"))
    title: str = "CV Professionnel"
    lastModified: str = ""
    personalInfo: PersonalInfo = Field(default_factory=PersonalInfo)
    experiences: List[ExperienceItem] = Field(default_factory=list, max_length=30)
    education: List[EducationItem] = Field(default_factory=list, max_length=30)
    skillCategories: List[SkillCategory] = Field(default_factory=list, max_length=30)
    languages: List[LanguageItem] = Field(default_factory=list, max_length=30)
    certifications: List[CertificationItem] = Field(default_factory=list, max_length=30)
    projects: List[ProjectItem] = Field(default_factory=list, max_length=30)
    interests: List[InterestItem] = Field(default_factory=list, max_length=30)
    customSections: List[CustomSection] = Field(default_factory=list, max_length=30)
    theme: ThemeConfig = Field(default_factory=ThemeConfig)


class PromptRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=20000)
    tone: CaviTone = 'professional'
    onePageFit: bool = True
    language: Literal['fr', 'en'] = 'fr'
    targetRole: Optional[str] = Field(default=None, max_length=200)


class ImproveTextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    type: Literal['summary', 'bullet', 'skills'] = 'bullet'
    tone: CaviTone = 'impactful'


class ImproveTextResponse(BaseModel):
    original: str
    improved: str
    warnings: List[str] = Field(default_factory=list)


class SuggestionItem(BaseModel):
    type: Literal['success', 'warning', 'tip']
    message: str


class AtsScoreResponse(BaseModel):
    overallScore: int
    wordCountScore: int
    actionVerbsScore: int
    sectionsCompletenessScore: int
    quantifiedResultsScore: int
    formattingScore: int
    suggestions: List[SuggestionItem]
