"""Stable, curated CareerMatch career catalog and recommendation logic."""
import json
from pathlib import Path
import re
import unicodedata

def slugify(name):
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")

CAREERS = json.loads(Path(__file__).with_name("career_catalog.json").read_text(encoding="utf-8"))
for career in CAREERS:
    career["slug"] = slugify(career["title"])

BY_SLUG = {career["slug"]: career for career in CAREERS}
ALIASES = {
    "software-engineer": "software-developer",
    "software-developers": "software-developer",
    "backend-developer-software-dev": "backend-developer",
    "ui-ux-designer-web": "ui-ux-designer",
}

def resolve_career(name):
    slug = slugify(name)
    return BY_SLUG.get(ALIASES.get(slug, slug))

INTERESTS = {
    "web": ["Full Stack Developer","Frontend Developer","Backend Developer","Full Stack Web Developer","Web Designer","UI/UX Designer"],
    "mobile": ["Mobile App Developer","UI/UX Designer","Software Developer"],
    "ai": ["Machine Learning Engineer","AI Research Scientist","Computer Vision Engineer","Natural Language Processing Engineer","Robotics Engineer"],
    "data": ["Data Scientist","Data Engineer","Business Intelligence Analyst","Statistician","Big Data Engineer"],
    "game": ["Game Developer","Game Designer","Game Programmer","3D Artist (Games)"],
    "security": ["Cybersecurity Analyst","Security Engineer","Penetration Tester","Information Security Officer","Cloud Security Engineer"],
    "cloud": ["Cloud Engineer","Cloud Architect","DevOps Engineer","Cloud Administrator","Cloud Security Engineer"],
    "embedded": ["Embedded Systems Engineer","IoT Solutions Architect","IoT Hardware Engineer","Robotics Engineer","IoT Data Scientist"],
}
SKILLS = {
    "frontend": ["Frontend Developer","Web Designer","Full Stack Web Developer","UI/UX Designer"],
    "backend": ["Backend Developer","Full Stack Developer","Software Developer","Data Engineer","DevOps Engineer"],
    "database": ["Data Engineer","Big Data Engineer","Business Intelligence Analyst","Backend Developer","Data Scientist"],
    "algorithms": ["Software Developer","Machine Learning Engineer","Data Scientist","Game Programmer","Embedded Systems Engineer"],
    "networking": ["Cybersecurity Analyst","Cloud Engineer","Security Engineer","Cloud Security Engineer","IoT Hardware Engineer"],
    "ui": ["UI/UX Designer","Web Designer","Frontend Developer","Game Designer"],
    "mobile": ["Mobile App Developer","UI/UX Designer","Software Developer"],
    "ai": ["Machine Learning Engineer","AI Research Scientist","Data Scientist","Computer Vision Engineer","Natural Language Processing Engineer"],
}
STRENGTHS = {
    "analytical": ["Data Scientist","Data Engineer","Statistician","Cybersecurity Analyst"],
    "creative": ["Game Designer","UI/UX Designer","Web Designer","Frontend Developer"],
    "practical": ["Software Developer","DevOps Engineer","Embedded Systems Engineer","Cloud Engineer"],
    "research": ["AI Research Scientist","Natural Language Processing Engineer","Computer Vision Engineer","Statistician"],
    "collaborative": ["Full Stack Developer","Cloud Architect","Business Intelligence Analyst","Robotics Engineer"],
}
PERSONALITY = {
    "startup": ["Full Stack Developer","Mobile App Developer","Software Developer"],
    "enterprise": ["Data Engineer","Cloud Architect","Security Engineer","Business Intelligence Analyst"],
    "remote": ["Frontend Developer","Backend Developer","Full Stack Web Developer","UI/UX Designer"],
    "research": ["AI Research Scientist","Data Scientist","Statistician","Computer Vision Engineer"],
    "agency": ["Web Designer","Full Stack Web Developer","UI/UX Designer","Mobile App Developer"],
}

def recommendations(interest, skill, strength, personality):
    """Rank careers using weighted answers; scores are relative preferences, not probabilities."""
    choices = [(INTERESTS, interest, 8), (SKILLS, skill, 4), (STRENGTHS, strength, 2), (PERSONALITY, personality, 1)]
    scores = {c["title"]: 0.0 for c in CAREERS}
    for options, answer, weight in choices:
        for i, title in enumerate(options.get(answer, [])):
            if title in scores:
                scores[title] += weight * (1 - .08*i)
    ranked = sorted(CAREERS, key=lambda c: -scores[c["title"]])
    return [c for c in ranked[:5] if scores[c["title"]] > 0]
